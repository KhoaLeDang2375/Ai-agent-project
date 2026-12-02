import json
import requests
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

prompt = """Bạn là trợ lý AI. Bạn có công cụ sau:
- get_current_weather(location="<tên địa điểm>"): Tra cứu thời tiết hiện tại.

Nếu câu hỏi cần tra cứu thời tiết, hãy trả về DUY NHẤT một JSON theo mẫu:
{"tool_call": "get_current_weather", "arguments": {"location": "<tên địa điểm>"}}

Nếu không cần tra cứu thời tiết, hãy trả lời câu hỏi bình thường.

Câu hỏi của người dùng: "Thời tiết Hà Nội hôm nay thế nào?"
Phản hồi của bạn:"""

url = "http://localhost:11434/api/generate"
payload = {
    "model": "qwen2.5:1.5b",
    "prompt": prompt,
    "stream": False,
    "options": {"temperature": 0.1}
}
resp = requests.post(url, json=payload).json()
print("Response:\n", resp.get("response"))
