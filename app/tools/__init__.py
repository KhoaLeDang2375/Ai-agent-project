from typing import Any, Dict, List, Optional
from app.tools.base import BaseTool
from app.tools.weather_tool import WeatherTool, weather_tool
from app.tools.currency_tool import CurrencyTool, currency_tool

# Registry lưu trữ toàn bộ các tools sẵn có trong hệ thống
TOOLS_REGISTRY: Dict[str, BaseTool] = {
    weather_tool.name: weather_tool,
    currency_tool.name: currency_tool,
}


def register_tool(tool: BaseTool) -> None:
    """Đăng ký một tool mới vào hệ thống."""
    TOOLS_REGISTRY[tool.name] = tool


def get_tool(name: str) -> Optional[BaseTool]:
    """Lấy tool theo tên."""
    return TOOLS_REGISTRY.get(name)


def get_available_tools() -> List[BaseTool]:
    """Lấy danh sách tất cả các tool hiện có."""
    return list(TOOLS_REGISTRY.values())


def get_tools_openai_schema() -> List[Dict[str, Any]]:
    """Xuất danh sách schema của toàn bộ tools theo chuẩn OpenAI / Ollama Function Calling."""
    return [t.to_openai_tool() for t in TOOLS_REGISTRY.values()]


def execute_tool(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    """Thực thi tool theo tên với tham số truyền vào."""
    tool = get_tool(name)
    if not tool:
        return {
            "success": False,
            "error": f"Tool '{name}' không tồn tại trong hệ thống.",
        }
    try:
        return tool.execute(**arguments)
    except Exception as e:
        return {
            "success": False,
            "error": f"Lỗi trong quá trình thực thi tool '{name}': {str(e)}",
        }


__all__ = [
    "BaseTool",
    "WeatherTool",
    "weather_tool",
    "CurrencyTool",
    "currency_tool",
    "TOOLS_REGISTRY",
    "register_tool",
    "get_tool",
    "get_available_tools",
    "get_tools_openai_schema",
    "execute_tool",
]
