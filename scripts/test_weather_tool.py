import json
import sys
from pathlib import Path

# Add project root to sys.path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

from app.tools import get_tools_openai_schema, execute_tool, weather_tool


def test_weather_tool():
    print("=" * 60)
    print("1. KIỂM TRA SCHEMA KHAI BÁO FUNCTION CALLING")
    print("=" * 60)
    schemas = get_tools_openai_schema()
    print(json.dumps(schemas, ensure_ascii=False, indent=2))
    print()

    print("=" * 60)
    print("2. KIỂM TRA GỌI WEATHER API VỚI CÁC ĐỊA ĐIỂM")
    print("=" * 60)
    test_locations = [
        {"location": "Hà Nội"},
        {"location": "Hồ Chí Minh"},
        {"location": "Đà Nẵng"},
        {"location": "Tokyo", "unit": "celsius"},
        {"location": "New York", "unit": "fahrenheit"},
        {"location": "Thành phố không tồn tại 123456789xyz"},
    ]

    for item in test_locations:
        loc = item["location"]
        print(f"\n--- Đang tra cứu thời tiết: '{loc}' ---")
        result = execute_tool(weather_tool.name, item)
        if result.get("success"):
            print(f"✅ Thành công!")
            print(f"   Địa điểm : {result.get('location')}")
            print(f"   Nhiệt độ : {result.get('temperature')}{result.get('temperature_unit')} (Cảm giác như: {result.get('apparent_temperature')}{result.get('temperature_unit')})")
            print(f"   Thời tiết: {result.get('condition')}")
            print(f"   Độ ẩm    : {result.get('humidity_percent')}%")
            print(f"   Gió      : {result.get('wind_speed_kmh')} km/h")
            print(f"   Tóm tắt  : {result.get('summary')}")
        else:
            print(f"❌ Kết quả: {result.get('error')}")

    print("\n" + "=" * 60)
    print("KIỂM TRA HOÀN TẤT!")
    print("=" * 60)


if __name__ == "__main__":
    test_weather_tool()
