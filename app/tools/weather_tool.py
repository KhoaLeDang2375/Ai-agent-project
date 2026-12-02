import requests
from typing import Any, Dict, Optional
from app.tools.base import BaseTool

# Bảng dịch mã thời tiết WMO (World Meteorological Organization) sang tiếng Việt
WMO_WEATHER_CODES: Dict[int, str] = {
    0: "Trời quang đãng, không mây",
    1: "Chủ yếu quang đãng",
    2: "Có mây rải rác",
    3: "Trời nhiều mây (u ám)",
    45: "Sương mù",
    48: "Sương mù đóng băng",
    51: "Mưa phùn nhẹ",
    53: "Mưa phùn vừa",
    55: "Mưa phùn dày đặc",
    56: "Mưa phùn đóng băng nhẹ",
    57: "Mưa phùn đóng băng dày",
    61: "Mưa nhẹ",
    63: "Mưa vừa",
    65: "Mưa to",
    66: "Mưa lạnh đóng băng nhẹ",
    67: "Mưa lạnh đóng băng nặng",
    71: "Tuyết rơi nhẹ",
    73: "Tuyết rơi vừa",
    75: "Tuyết rơi dày",
    77: "Hạt tuyết",
    80: "Mưa rào nhẹ",
    81: "Mưa rào vừa",
    82: "Mưa rào rất to",
    85: "Mưa rào tuyết nhẹ",
    86: "Mưa rào tuyết nặng",
    95: "Dông bão (có sấm sét)",
    96: "Dông bão kèm mưa đá nhẹ",
    99: "Dông bão kèm mưa đá lớn",
}


def _get_weather_description(code: Optional[int]) -> str:
    if code is None:
        return "Không có thông tin"
    return WMO_WEATHER_CODES.get(code, f"Mã thời tiết WMO {code}")


class WeatherTool(BaseTool):
    """Tool tra cứu thông tin thời tiết hiện tại qua Open-Meteo API."""

    name: str = "get_current_weather"
    description: str = (
        "Lấy thông tin thời tiết hiện tại (nhiệt độ, độ ẩm, sức gió, trạng thái thời tiết) "
        "cho một thành phố, tỉnh hoặc địa điểm cụ thể."
    )
    parameters: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "location": {
                "type": "string",
                "description": "Tên thành phố, tỉnh thành hoặc địa điểm cần tra cứu (ví dụ: 'Hà Nội', 'Hồ Chí Minh', 'Đà Nẵng', 'Tokyo', 'Paris').",
            },
            "unit": {
                "type": "string",
                "enum": ["celsius", "fahrenheit"],
                "default": "celsius",
                "description": "Đơn vị nhiệt độ: 'celsius' (°C) hoặc 'fahrenheit' (°F). Mặc định là 'celsius'.",
            },
        },
        "required": ["location"],
    }

    def _geocode(self, location: str) -> Optional[Dict[str, Any]]:
        """Chuyển đổi tên địa điểm thành tọa độ (latitude, longitude)."""
        url = "https://geocoding-api.open-meteo.com/v1/search"
        params = {
            "name": location.strip(),
            "count": 1,
            "language": "vi",
            "format": "json",
        }
        try:
            resp = requests.get(url, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            results = data.get("results")
            if results and len(results) > 0:
                return results[0]
        except Exception:
            # Thử lại với ngôn ngữ tiếng Anh nếu không tìm thấy
            try:
                params["language"] = "en"
                resp = requests.get(url, params=params, timeout=10)
                resp.raise_for_status()
                data = resp.json()
                results = data.get("results")
                if results and len(results) > 0:
                    return results[0]
            except Exception:
                pass
        return None

    def execute(self, location: str, unit: str = "celsius", **kwargs) -> Dict[str, Any]:
        """Gọi Open-Meteo API để lấy thời tiết hiện tại."""
        if not location or not location.strip():
            return {
                "success": False,
                "error": "Vui lòng cung cấp tên địa điểm (location).",
            }

        geo = self._geocode(location)
        if not geo:
            return {
                "success": False,
                "error": f"Không tìm thấy tọa độ địa lý cho địa điểm '{location}'. Vui lòng kiểm tra lại tên thành phố.",
            }

        name = geo.get("name", location)
        country = geo.get("country", "")
        admin1 = geo.get("admin1", "")
        lat = geo.get("latitude")
        lon = geo.get("longitude")

        display_location = f"{name}"
        if admin1 and admin1 != name:
            display_location += f", {admin1}"
        if country:
            display_location += f", {country}"

        weather_url = "https://api.open-meteo.com/v1/forecast"
        temperature_unit = "fahrenheit" if unit.lower() == "fahrenheit" else "celsius"
        params = {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m",
            "temperature_unit": temperature_unit,
            "timezone": "auto",
        }

        try:
            resp = requests.get(weather_url, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            current = data.get("current", {})

            temp = current.get("temperature_2m")
            apparent_temp = current.get("apparent_temperature")
            humidity = current.get("relative_humidity_2m")
            wind_speed = current.get("wind_speed_10m")
            precipitation = current.get("precipitation")
            weather_code = current.get("weather_code")
            condition = _get_weather_description(weather_code)
            temp_symbol = "°F" if temperature_unit == "fahrenheit" else "°C"

            summary = (
                f"Thời tiết tại {display_location}: {condition}. "
                f"Nhiệt độ hiện tại: {temp}{temp_symbol} (Cảm giác như: {apparent_temp}{temp_symbol}), "
                f"Độ ẩm: {humidity}%, Gió: {wind_speed} km/h, Lượng mưa: {precipitation} mm."
            )

            return {
                "success": True,
                "location": display_location,
                "temperature": temp,
                "temperature_unit": temp_symbol,
                "apparent_temperature": apparent_temp,
                "humidity_percent": humidity,
                "wind_speed_kmh": wind_speed,
                "precipitation_mm": precipitation,
                "condition": condition,
                "weather_code": weather_code,
                "summary": summary,
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Lỗi khi truy vấn dữ liệu thời tiết: {str(e)}",
            }


# Instance mặc định để sử dụng nhanh
weather_tool = WeatherTool()
