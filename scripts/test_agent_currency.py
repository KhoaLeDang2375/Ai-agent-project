import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

from app.agent import run_agent


def test_agent_currency():
    print("=" * 70)
    print("KIỂM THỬ AGENT VỚI CURRENCY TOOL & SEMANTIC ROUTER")
    print("=" * 70)

    test_queries = [
        "100 đô la Mỹ bây giờ đổi ra được bao nhiêu tiền Việt?",
        "Tỷ giá 50000 Yên Nhật sang VND hôm nay thế nào?",
        "Trời ngoài kia u ám thế này ở Hà Nội liệu có mưa không?",
        "Xin chào bạn, hôm nay bạn có khỏe không?",
    ]

    for q in test_queries:
        print(f"\n💬 Query: '{q}'")
        res = run_agent(q)
        route_info = res.get("route_info", {})
        print(f"🎯 Route: {route_info.get('selected_route')} (Score: {route_info.get('best_score')})")
        
        tools = res.get("executed_tools", [])
        if tools:
            for t in tools:
                print(f"🛠️  Tool: {t['tool_name']} (args: {t['arguments']})")
                print(f"   Dữ liệu: {t['result'].get('summary')}")
        else:
            print("ℹ️  Không gọi tool.")

        print(f"💡 Phản hồi: {res.get('answer')}")
        print("-" * 70)


if __name__ == "__main__":
    test_agent_currency()
