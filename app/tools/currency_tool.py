import re
from typing import Any, Dict, Optional
import requests
from app.tools.base import BaseTool

# Bảng ánh xạ tên tiền tệ thông dụng bằng tiếng Việt sang mã chuẩn ISO-4217
CURRENCY_ALIASES: Dict[str, str] = {
    "usd": "USD",
    "đô": "USD",
    "đô la": "USD",
    "đô mỹ": "USD",
    "dollar": "USD",
    "dollars": "USD",
    "vnd": "VND",
    "vnđ": "VND",
    "tiền việt": "VND",
    "đồng": "VND",
    "việt nam đồng": "VND",
    "dong": "VND",
    "eur": "EUR",
    "euro": "EUR",
    "tiền âu": "EUR",
    "jpy": "JPY",
    "yên": "JPY",
    "yên nhật": "JPY",
    "yen": "JPY",
    "gbp": "GBP",
    "bảng": "GBP",
    "bảng anh": "GBP",
    "pound": "GBP",
    "cny": "CNY",
    "rmb": "CNY",
    "tệ": "CNY",
    "nhân dân tệ": "CNY",
    "yuan": "CNY",
    "krw": "KRW",
    "won": "KRW",
    "won hàn": "KRW",
    "aud": "AUD",
    "đô úc": "AUD",
    "cad": "CAD",
    "đô canada": "CAD",
    "sgd": "SGD",
    "đô sing": "SGD",
    "đô singapore": "SGD",
    "thb": "THB",
    "baht": "THB",
    "bạt thái": "THB",
}


def normalize_currency_code(code_or_name: str, default: str = "VND") -> str:
    """Chuẩn hóa tên hoặc ký hiệu tiền tệ sang mã ISO-4217 chuẩn (USD, VND, EUR...)."""
    if not code_or_name:
        return default
    clean = code_or_name.strip().lower()
    if clean in CURRENCY_ALIASES:
        return CURRENCY_ALIASES[clean]
    # Nếu là mã 3 ký tự viết tắt
    upper = code_or_name.strip().upper()
    if len(upper) == 3 and upper.isalpha():
        return upper
    return default


class CurrencyTool(BaseTool):
    """Tool tra cứu tỷ giá và chuyển đổi ngoại tệ thời gian thực qua Open Exchange Rate API."""

    name: str = "convert_currency"
    description: str = (
        "Tra cứu tỷ giá ngoại tệ thời gian thực và chuyển đổi số tiền giữa các đơn vị tiền tệ "
        "(USD, VND, EUR, JPY, GBP, CNY, KRW, v.v.)."
    )
    parameters: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "amount": {
                "type": "number",
                "default": 1.0,
                "description": "Số tiền cần chuyển đổi (ví dụ: 100, 50, 2500000). Mặc định là 1.",
            },
            "from_currency": {
                "type": "string",
                "description": "Mã hoặc tên tiền tệ gốc cần chuyển đổi (ví dụ: 'USD', 'EUR', 'JPY', 'đô', 'yên').",
            },
            "to_currency": {
                "type": "string",
                "default": "VND",
                "description": "Mã hoặc tên tiền tệ đích cần quy đổi sang (ví dụ: 'VND', 'USD', 'EUR'). Mặc định là 'VND'.",
            },
        },
        "required": ["from_currency"],
    }

    def execute(
        self,
        from_currency: str,
        to_currency: str = "VND",
        amount: float = 1.0,
        **kwargs,
    ) -> Dict[str, Any]:
        """Gọi API lấy tỷ giá và tính toán số tiền quy đổi."""
        from_code = normalize_currency_code(from_currency, default="USD")
        to_code = normalize_currency_code(to_currency, default="VND")

        try:
            amount_val = float(amount)
        except (ValueError, TypeError):
            amount_val = 1.0

        url = f"https://open.er-api.com/v6/latest/{from_code}"
        try:
            resp = requests.get(url, timeout=10)
            resp.raise_for_status()
            data = resp.json()

            if data.get("result") != "success":
                return {
                    "success": False,
                    "error": f"Không thể lấy tỷ giá cho mã tiền tệ '{from_code}'.",
                }

            rates = data.get("rates", {})
            if to_code not in rates:
                return {
                    "success": False,
                    "error": f"Không tìm thấy tỷ giá chuyển đổi sang '{to_code}'.",
                }

            rate = rates[to_code]
            converted_amount = amount_val * rate

            # Định dạng số tiền đẹp mắt
            if to_code == "VND":
                formatted_converted = f"{converted_amount:,.0f} VND"
            else:
                formatted_converted = f"{converted_amount:,.2f} {to_code}"

            if from_code == "VND":
                formatted_from = f"{amount_val:,.0f} VND"
            else:
                formatted_from = f"{amount_val:,.2f} {from_code}"

            summary = (
                f"Tỷ giá ngoại tệ hiện tại: 1 {from_code} = {rate:,.2f} {to_code}. "
                f"Quy đổi {formatted_from} = {formatted_converted}."
            )

            return {
                "success": True,
                "from_currency": from_code,
                "to_currency": to_code,
                "rate": rate,
                "amount": amount_val,
                "converted_amount": converted_amount,
                "formatted_from": formatted_from,
                "formatted_converted": formatted_converted,
                "summary": summary,
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Lỗi khi truy vấn API tỷ giá ngoại tệ: {str(e)}",
            }


currency_tool = CurrencyTool()
