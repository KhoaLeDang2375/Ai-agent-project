from abc import ABC, abstractmethod
from typing import Any, Dict


class BaseTool(ABC):
    """Lớp cơ sở định nghĩa chuẩn cho các Tool trong hệ thống."""

    name: str = ""
    description: str = ""
    parameters: Dict[str, Any] = {}

    @abstractmethod
    def execute(self, **kwargs) -> Dict[str, Any]:
        """Thực thi tool với các tham số truyền vào và trả về dữ liệu kết quả."""
        pass

    def to_openai_tool(self) -> Dict[str, Any]:
        """Xuất định dạng schema theo chuẩn OpenAI / Ollama Function Calling."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }

    def __call__(self, **kwargs) -> Dict[str, Any]:
        return self.execute(**kwargs)
