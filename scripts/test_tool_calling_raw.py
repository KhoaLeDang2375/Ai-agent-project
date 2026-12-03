import json
import requests
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

from app.tools import get_tools_openai_schema

tools = get_tools_openai_schema()
print("Tools:", json.dumps(tools, ensure_ascii=False, indent=2))

# Test 1: /api/chat with tools
url = "http://localhost:11434/api/chat"
payload = {
    "model": "qwen2.5:1.5b",
    "messages": [
        {"role": "user", "content": "Thời tiết Hà Nội hôm nay thế nào?"}
    ],
    "tools": tools,
    "stream": False
}
resp = requests.post(url, json=payload).json()
print("\n--- Test /api/chat ---")
print(json.dumps(resp, ensure_ascii=False, indent=2))

# Test 2: /v1/chat/completions with tools
v1_url = "http://localhost:11434/v1/chat/completions"
v1_payload = {
    "model": "qwen2.5:1.5b",
    "messages": [
        {"role": "user", "content": "Thời tiết Hà Nội hôm nay thế nào?"}
    ],
    "tools": tools
}
v1_resp = requests.post(v1_url, json=v1_payload).json()
print("\n--- Test /v1/chat/completions ---")
print(json.dumps(v1_resp, ensure_ascii=False, indent=2))
