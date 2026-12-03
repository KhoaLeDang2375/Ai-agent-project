import sys
from pathlib import Path

# Add project root to sys.path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

from app.agent import run_agent
from app.config import LLM_MODEL


def test_agent():
    print("=" * 70)
    print(f"KIỂM TRA QWEN AGENT VỚI WEATHER TOOL (Model: {LLM_MODEL})")
    print("=" * 70)

    test_queries = [
        "Thời tiết ở Hà Nội hôm nay thế nào?",
        "Hôm nay tại Đà Nẵng trời có mưa không, nhiệt độ bao nhiêu độ C?",
        "Xin chào bạn! Bạn có thể làm được những việc gì?",
    ]

    for q in test_queries:
        print(f"\n💬 Người dùng: '{q}'")
        print("🤖 Agent đang suy nghĩ và xử lý...")
        response = run_agent(q)

        if not response.get("success"):
            print(f"❌ Lỗi: {response.get('error')}")
            continue

        tools = response.get("executed_tools", [])
        if tools:
            print(f"🛠️  Qwen đã kích hoạt {len(tools)} Tool:")
            for t in tools:
                print(f"   👉 Tool: `{t['tool_name']}`")
                print(f"      Tham số: {t['arguments']}")
                print(f"      Kết quả API: {t['result'].get('summary', t['result'])}")
        else:
            print("ℹ️  Qwen trả lời trực tiếp (không cần gọi Tool).")

        print(f"\n💡 Câu trả lời từ Qwen:")
        print(response.get("answer"))
        print("-" * 70)


if __name__ == "__main__":
    test_agent()
