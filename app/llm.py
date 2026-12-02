import json
import re
import subprocess
from typing import Generator
import requests
from app.config import OLLAMA_HOST, LLM_MODEL, LLM_MAX_TOKENS, LLM_TEMPERATURE


def call_llm(prompt: str, max_tokens: int = LLM_MAX_TOKENS, temperature: float = LLM_TEMPERATURE) -> str:
    """Call Ollama LLM to generate response from prompt."""
    url = f"{OLLAMA_HOST}/api/generate"
    payload = {
        "model": LLM_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "num_predict": max_tokens,
            "temperature": temperature,
        },
    }
    try:
        resp = requests.post(url, json=payload, timeout=120)
        resp.raise_for_status()
        data = resp.json()
        out = data.get("response", "")
        return _postprocess_output(out)
    except Exception as api_err:
        # Fallback 1: Try OpenAI compatible endpoint /v1/chat/completions
        try:
            v1_url = f"{OLLAMA_HOST}/v1/chat/completions"
            v1_payload = {
                "model": LLM_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
            v1_resp = requests.post(v1_url, json=v1_payload, timeout=120)
            v1_resp.raise_for_status()
            v1_data = v1_resp.json()
            out = v1_data["choices"][0]["message"]["content"]
            return _postprocess_output(out)
        except Exception:
            pass

        # Fallback 2: Ollama CLI
        try:
            completed = subprocess.run(
                ["ollama", "run", LLM_MODEL, prompt],
                capture_output=True,
                text=True,
                timeout=120,
                encoding="utf-8",
                errors="replace",
            )
            if completed.returncode == 0:
                return _postprocess_output(completed.stdout)
            else:
                raise RuntimeError(f"Ollama CLI error: {completed.stderr}")
        except FileNotFoundError as e:
            raise RuntimeError(f"Ollama REST API failed ({api_err}) and `ollama` CLI not found on PATH") from e


def stream_llm(prompt: str, max_tokens: int = LLM_MAX_TOKENS, temperature: float = LLM_TEMPERATURE) -> Generator[str, None, None]:
    """Stream response tokens from Ollama LLM in real-time."""
    url = f"{OLLAMA_HOST}/api/generate"
    payload = {
        "model": LLM_MODEL,
        "prompt": prompt,
        "stream": True,
        "options": {
            "num_predict": max_tokens,
            "temperature": temperature,
        },
    }
    try:
        with requests.post(url, json=payload, stream=True, timeout=120) as resp:
            resp.raise_for_status()
            in_think_block = False
            for line in resp.iter_lines(decode_unicode=True):
                if not line:
                    continue
                data = json.loads(line)
                token = data.get("response", "")
                if "<think>" in token:
                    in_think_block = True
                if "</think>" in token:
                    in_think_block = False
                    parts = token.split("</think>")
                    token = parts[-1]
                    if token:
                        yield token
                    continue
                if not in_think_block and token:
                    yield token
    except Exception as e:
        # Fallback to non-streaming call if stream fails
        yield call_llm(prompt, max_tokens=max_tokens, temperature=temperature)


def _postprocess_output(text: str) -> str:
    """Clean up verbose internal reasoning produced by thinking models (e.g. Qwen / DeepSeek)."""
    if not text:
        return ""
    t = text.strip()

    # 1. If output contains </think>, take text after </think>
    if "</think>" in t:
        after_think = t.split("</think>")[-1].strip()
        if after_think:
            return after_think
        # Fallback: if everything was inside think tags, strip them and return inner content
        inner = re.sub(r"</?think>", "", t).strip()
        if inner:
            return inner

    # 2. Strip unclosed <think> if at start
    if t.startswith("<think>"):
        t = t[len("<think>"):].strip()

    # 3. Common marker seen in some models
    marker = "...done thinking."
    if marker in t:
        parts = t.split(marker)
        candidate = parts[-1].strip()
        if candidate:
            return candidate

    return t


