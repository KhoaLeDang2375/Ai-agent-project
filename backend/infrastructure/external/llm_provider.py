import json
import logging
import re
from typing import Iterator, List, Literal, Optional, Protocol, Type, TypeVar, runtime_checkable

from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel

from backend.core.config import Settings, get_settings
from backend.core.exceptions import ConfigurationError, LLMProviderError

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)
STRUCTURED_MIN_TOKENS_PRIMARY = 6144
STRUCTURED_MIN_TOKENS_FAST = 2048


@runtime_checkable
class AgentLLMBackend(Protocol):
    """Protocol for structured, synchronous, and streaming LLM interactions."""

    def generate_structured(
        self,
        schema: Type[T],
        system_prompt: str,
        user_prompt: str,
        tier: Literal["primary", "fast"] = "primary",
        max_tokens: Optional[int] = None,
    ) -> T: ...

    def generate_chat(
        self,
        messages: List[BaseMessage],
        tier: Literal["primary", "fast"] = "primary",
        temperature: Optional[float] = None,
    ) -> str: ...

    def stream_chat(
        self,
        messages: List[BaseMessage],
        tier: Literal["primary", "fast"] = "primary",
        temperature: Optional[float] = None,
    ) -> Iterator[str]: ...


class GroqLLMProvider:
    """Factory and helper for Groq-hosted LLMs (primary 70B & fast 8B tiers)."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        primary_model: Optional[str] = None,
        fast_model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        cfg = settings or get_settings()
        self.api_key = (cfg.GROQ_API_KEY if api_key is None else api_key).strip()
        self.primary_model = primary_model or cfg.LLM_PRIMARY_MODEL
        self.fast_model = fast_model or cfg.LLM_FAST_MODEL
        self.default_temperature = (
            cfg.LLM_TEMPERATURE if temperature is None else temperature
        )
        self.default_max_tokens = (
            cfg.LLM_MAX_TOKENS if max_tokens is None else max_tokens
        )

    def _require_api_key(self) -> str:
        if not self.api_key:
            raise ConfigurationError(
                "GROQ_API_KEY chưa được cấu hình. Vui lòng thiết lập GROQ_API_KEY trong file .env."
            )
        return self.api_key

    def get_chat_model(
        self,
        tier: Literal["primary", "fast"] = "primary",
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> ChatGroq:
        """Build a configured ChatGroq instance for the requested tier."""
        key = self._require_api_key()
        model_name = self.primary_model if tier == "primary" else self.fast_model
        return ChatGroq(
            api_key=key,
            model=model_name,
            temperature=(
                self.default_temperature if temperature is None else temperature
            ),
            max_tokens=(
                self.default_max_tokens if max_tokens is None else max_tokens
            ),
        )

    def generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        tier: Literal["primary", "fast"] = "fast",
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """Invoke Groq LLM synchronously and return plain text content."""
        messages: List[BaseMessage] = []
        if system_prompt:
            messages.append(SystemMessage(content=system_prompt))
        messages.append(HumanMessage(content=prompt))
        return self.generate_chat(
            messages=messages,
            tier=tier,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    def generate_chat(
        self,
        messages: List[BaseMessage],
        tier: Literal["primary", "fast"] = "primary",
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        """Invoke Groq LLM on a message list and return stripped response text."""
        model = self.get_chat_model(
            tier=tier, temperature=temperature, max_tokens=max_tokens
        )
        try:
            response = model.invoke(messages)
            content = response.content
            if isinstance(content, list):
                return "".join(str(part) for part in content).strip()
            return str(content).strip()
        except Exception as exc:
            raise LLMProviderError(f"Groq LLM invocation failed: {exc}") from exc

    def stream_chat(
        self,
        messages: List[BaseMessage],
        tier: Literal["primary", "fast"] = "primary",
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Iterator[str]:
        """Stream token chunks from Groq LLM."""
        model = self.get_chat_model(
            tier=tier, temperature=temperature, max_tokens=max_tokens
        )
        try:
            for chunk in model.stream(messages):
                content = chunk.content
                if isinstance(content, list):
                    text = "".join(str(part) for part in content)
                else:
                    text = str(content or "")
                if text:
                    yield text
        except Exception as exc:
            raise LLMProviderError(f"Groq LLM streaming failed: {exc}") from exc

    @staticmethod
    def _extract_json_payload(raw_text: str) -> str:
        cleaned = raw_text.strip()
        fence_match = re.search(
            r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL
        )
        if fence_match:
            return fence_match.group(1).strip()
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            return cleaned[start : end + 1]
        return cleaned

    def _structured_max_tokens(
        self,
        tier: Literal["primary", "fast"],
        requested: Optional[int] = None,
    ) -> int:
        floor = (
            STRUCTURED_MIN_TOKENS_PRIMARY
            if tier == "primary"
            else STRUCTURED_MIN_TOKENS_FAST
        )
        base = self.default_max_tokens if requested is None else requested
        return max(base, floor)

    def generate_structured(
        self,
        schema: Type[T],
        system_prompt: str,
        user_prompt: str,
        tier: Literal["primary", "fast"] = "primary",
        max_tokens: Optional[int] = None,
    ) -> T:
        """Return a validated Pydantic model instance via tool-calling or JSON fallback."""
        effective_max_tokens = self._structured_max_tokens(tier, max_tokens)
        model = self.get_chat_model(
            tier=tier, temperature=0.1, max_tokens=effective_max_tokens
        )
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]
        try:
            structured_llm = model.with_structured_output(schema)
            result = structured_llm.invoke(messages)
            if isinstance(result, schema):
                return result
            if isinstance(result, dict):
                return schema.model_validate(result)
        except Exception as exc:
            logger.warning(
                "Primary with_structured_output failed for %s (%s); falling back to JSON mode.",
                schema.__name__,
                exc,
            )

        schema_json = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        fallback_messages = [
            SystemMessage(
                content=(
                    f"{system_prompt}\n\n"
                    "BẮT BUỘC trả về DUY NHẤT một đối tượng JSON hợp lệ khớp chính xác JSON Schema sau, "
                    f"không kèm markdown hay giải thích:\n{schema_json}"
                )
            ),
            HumanMessage(content=user_prompt),
        ]
        try:
            raw = self.generate_chat(
                fallback_messages,
                tier=tier,
                temperature=0.1,
                max_tokens=effective_max_tokens,
            )
            payload = self._extract_json_payload(raw)
            return schema.model_validate_json(payload)
        except Exception as exc:
            raise LLMProviderError(
                f"Structured output parsing failed for {schema.__name__}: {exc}"
            ) from exc
