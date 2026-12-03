"""Launch FastAPI backend and expose it via Cloudflare Quick Tunnel or Ngrok."""

import argparse
import atexit
import os
import platform
import re
import stat
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Literal, Optional

_CLOUDFLARED_LINUX_URL = (
    "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64"
)
_TRYCLOUDFLARE_PATTERN = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
_TUNNEL_PROCESS: Optional[subprocess.Popen] = None


def load_notebook_secret(name: str) -> str:
    """Read a secret from Kaggle Secrets, Colab userdata, or environment variables."""
    try:
        from kaggle_secrets import UserSecretsClient  # type: ignore[import-not-found]

        val = UserSecretsClient().get_secret(name)
        if val:
            return str(val).strip()
    except Exception:
        pass

    try:
        from google.colab import userdata  # type: ignore[import-not-found]

        val = userdata.get(name)
        if val:
            return str(val).strip()
    except Exception:
        pass

    return os.environ.get(name, "").strip()


def print_gpu_diagnostics() -> None:
    """Print CUDA / GPU availability and active model settings."""
    try:
        import torch

        cuda_ok = torch.cuda.is_available()
        gpu_name = torch.cuda.get_device_name(0) if cuda_ok else "CPU only"
        print(f"PyTorch: {torch.__version__} | CUDA: {cuda_ok} | Device: {gpu_name}")
    except Exception as exc:
        print(f"PyTorch diagnostics unavailable: {exc}")

    stt = os.environ.get("STT_PROVIDER", "local")
    emb_dev = os.environ.get("EMBEDDING_DEVICE", "auto")
    print(f"Configured EMBEDDING_DEVICE={emb_dev} | STT_PROVIDER={stt}")


def ensure_cloudflared_binary(bin_path: Path = Path("/tmp/cloudflared")) -> Path:
    """Download the Linux amd64 cloudflared binary when running on Kaggle/Colab."""
    target = Path(bin_path)
    if target.is_file():
        return target

    if platform.system().lower() != "linux":
        raise RuntimeError(
            "Auto-download of cloudflared is configured for Linux (Kaggle/Colab). "
            "On Windows/macOS, install cloudflared locally or use --provider ngrok."
        )

    target.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading cloudflared to {target}...")
    urllib.request.urlretrieve(_CLOUDFLARED_LINUX_URL, str(target))
    mode = target.stat().st_mode
    target.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return target


def _tail_file(path: Path, max_lines: int = 30) -> str:
    if not path.is_file():
        return ""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(lines[-max_lines:])


def start_uvicorn_background(
    host: str = "0.0.0.0",
    port: int = 8000,
    log_file: Path = Path("uvicorn.log"),
    timeout_sec: int = 90,
) -> subprocess.Popen:
    """Start uvicorn backend.main:app in the background and wait until /api/v1/health responds 200."""
    log_path = Path(log_file)
    log_handle = open(log_path, "w", encoding="utf-8")
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "backend.main:app",
            "--host",
            host,
            "--port",
            str(port),
        ],
        stdout=log_handle,
        stderr=subprocess.STDOUT,
    )

    def _cleanup() -> None:
        if proc.poll() is None:
            proc.terminate()
        try:
            log_handle.close()
        except Exception:
            pass

    atexit.register(_cleanup)

    health_url = f"http://127.0.0.1:{port}/api/v1/health"
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if proc.poll() is not None:
            log_handle.flush()
            tail = _tail_file(log_path)
            raise RuntimeError(
                f"Uvicorn exited prematurely with code {proc.returncode}.\n{tail}"
            )
        try:
            with urllib.request.urlopen(health_url, timeout=2) as resp:
                if resp.status == 200:
                    print(f"FastAPI server ready at {health_url}")
                    return proc
        except Exception:
            time.sleep(1.0)

    log_handle.flush()
    tail = _tail_file(log_path)
    proc.terminate()
    raise TimeoutError(
        f"Uvicorn did not respond healthy within {timeout_sec}s.\n{tail}"
    )


def stop_tunnel() -> None:
    """Terminate an active cloudflared subprocess if running."""
    global _TUNNEL_PROCESS
    if _TUNNEL_PROCESS is not None and _TUNNEL_PROCESS.poll() is None:
        _TUNNEL_PROCESS.terminate()
    _TUNNEL_PROCESS = None


def start_tunnel(
    port: int = 8000,
    provider: Literal["cloudflared", "ngrok"] = "cloudflared",
    ngrok_token: str = "",
    cloudflared_bin: Path = Path("/tmp/cloudflared"),
) -> str:
    """Expose local port over HTTPS via cloudflared Quick Tunnel or pyngrok."""
    global _TUNNEL_PROCESS

    if provider == "ngrok":
        from pyngrok import ngrok

        token = (ngrok_token or load_notebook_secret("NGROK_AUTHTOKEN")).strip()
        if token:
            ngrok.set_auth_token(token)
        tunnel = ngrok.connect(port, "http")
        return str(tunnel.public_url)

    binary = ensure_cloudflared_binary(cloudflared_bin)
    proc = subprocess.Popen(
        [
            str(binary),
            "tunnel",
            "--url",
            f"http://127.0.0.1:{port}",
            "--no-autoupdate",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    _TUNNEL_PROCESS = proc
    atexit.register(stop_tunnel)

    deadline = time.time() + 45
    captured_lines = []
    assert proc.stdout is not None
    while time.time() < deadline:
        line = proc.stdout.readline()
        if not line:
            if proc.poll() is not None:
                break
            time.sleep(0.2)
            continue
        captured_lines.append(line.strip())
        match = _TRYCLOUDFLARE_PATTERN.search(line)
        if match:
            return match.group(0)

    stop_tunnel()
    recent = "\n".join(captured_lines[-15:])
    raise RuntimeError(f"Failed to obtain cloudflared tunnel URL:\n{recent}")


def run_server_with_tunnel(
    port: int = 8000,
    provider: Literal["cloudflared", "ngrok"] = "cloudflared",
    ngrok_token: str = "",
    block: bool = True,
) -> str:
    """Start diagnostics, background Uvicorn, and public HTTPS tunnel."""
    print_gpu_diagnostics()
    server_proc = start_uvicorn_background(port=port)
    public_url = start_tunnel(port=port, provider=provider, ngrok_token=ngrok_token)

    print("\n" + "=" * 68)
    print(f"PUBLIC TUNNEL URL : {public_url}")
    print(f"SWAGGER API DOCS  : {public_url}/docs")
    print(f"HEALTH CHECK      : {public_url}/api/v1/health")
    print("Paste PUBLIC TUNNEL URL into the React 'Tunnel' button if running UI locally.")
    print("=" * 68 + "\n")

    if block:
        try:
            while server_proc.poll() is None:
                time.sleep(5)
        except KeyboardInterrupt:
            print("Shutting down server and tunnel...")
        finally:
            stop_tunnel()
            if server_proc.poll() is None:
                server_proc.terminate()
    return public_url


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Start FastAPI Research Studio server with Cloudflared or Ngrok tunnel."
    )
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--provider",
        choices=["cloudflared", "ngrok"],
        default="cloudflared",
    )
    parser.add_argument("--ngrok-token", default="")
    args = parser.parse_args()
    run_server_with_tunnel(
        port=args.port,
        provider=args.provider,
        ngrok_token=args.ngrok_token,
        block=True,
    )


if __name__ == "__main__":
    main()
