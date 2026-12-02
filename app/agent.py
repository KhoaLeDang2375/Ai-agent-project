import json
import re
from typing import Any, Dict, List, Optional
import requests

from app.config import OLLAMA_HOST, LLM_MODEL, LLM_TEMPERATURE
from app.llm import _postprocess_output, call_llm
from app.semantic_router import semantic_router
from app.tools import execute_tool
from app.retriever import retrieve
from app.prompt_builder import build_prompt
from app.vectorstore import get_collection_count


def _extract_currency_params(query: str) -> Dict[str, Any]:
    """Trích xuất số tiền, tiền tệ gốc và đích từ câu hỏi."""
    extract_prompt = f"""Hãy trích xuất số tiền, loại tiền gốc và loại tiền đích từ câu hỏi sau.

QUY TẮC:
- Trả về DUY NHẤT một chuỗi JSON theo định dạng:
{{"amount": <số tiền kiểu số>, "from_currency": "<mã hoặc tên tiền gốc>", "to_currency": "<mã hoặc tên tiền đích>"}}
- Nếu không nhắc tới số tiền, mặc định "amount" = 1.
- Nếu không nhắc tới tiền đích, mặc định "to_currency" = "VND".

Ví dụ: "100 đô đổi ra bao nhiêu tiền việt" -> {{"amount": 100, "from_currency": "USD", "to_currency": "VND"}}
Ví dụ: "Tỷ giá Yên Nhật hôm nay" -> {{"amount": 1, "from_currency": "JPY", "to_currency": "VND"}}

Câu hỏi: "{query}"
JSON:"""
    try:
        raw = call_llm(extract_prompt, max_tokens=100, temperature=0.1).strip()
        match = re.search(r"\{[^{}]*\}", raw)
        if match:
            return json.loads(match.group(0))
    except Exception:
        pass
    return {"amount": 1, "from_currency": "USD", "to_currency": "VND"}


def _extract_location_param(query: str) -> str:
    """Trích xuất tên địa điểm từ câu hỏi thời tiết."""
    extract_prompt = f"""Hãy trích xuất tên thành phố hoặc địa điểm từ câu hỏi thời tiết sau.
Chỉ trả về tên địa điểm, không thêm bất kỳ từ nào khác.
Nếu không có tên địa điểm cụ thể, chỉ trả về: Hà Nội

Câu hỏi: "{query}"
Địa điểm:"""
    try:
        raw = call_llm(extract_prompt, max_tokens=30, temperature=0.1).strip()
        # Lấy dòng đầu tiên sạch
        clean_loc = raw.split("\n")[0].strip().strip("\"'.,")
        if clean_loc:
            return clean_loc
    except Exception:
        pass
    return "Hà Nội"


def run_agent(
    user_query: str,
    system_prompt: Optional[str] = None,
    chat_history: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Chạy Agent thông minh hoàn toàn qua Semantic Router:
    1. Định tuyến bằng Vector Similarity (~5ms)
    2. Kích hoạt đúng Tool tương ứng (Weather, Currency, Document RAG hoặc General Chat)
    3. Tổng hợp câu trả lời tự nhiên
    """
    executed_tools: List[Dict[str, Any]] = []

    # BƯỚC 1: Định tuyến câu hỏi qua Semantic Router
    route_info = semantic_router.route(user_query)
    selected_route = route_info.get("selected_route")
    best_score = route_info.get("best_score", 0.0)

    # BƯỚC 2: Xử lý theo từng Route được định tuyến

    # Trường hợp 1: Route THỜI TIẾT
    if selected_route == "weather":
        location = _extract_location_param(user_query)
        tool_res = execute_tool("get_current_weather", {"location": location})
        executed_tools.append({
            "tool_name": "get_current_weather",
            "arguments": {"location": location},
            "result": tool_res,
        })
        return _synthesize_response(user_query, executed_tools, route_info)

    # Trường hợp 2: Route TỶ GIÁ NGOẠI TỆ
    elif selected_route == "currency":
        params = _extract_currency_params(user_query)
        tool_res = execute_tool("convert_currency", params)
        executed_tools.append({
            "tool_name": "convert_currency",
            "arguments": params,
            "result": tool_res,
        })
        return _synthesize_response(user_query, executed_tools, route_info)

    # Trường hợp 3: Route TÀI LIỆU PDF (RAG)
    elif selected_route == "rag_document":
        doc_count = get_collection_count()
        if doc_count == 0:
            return {
                "success": True,
                "answer": (
                    "Câu hỏi của bạn liên quan đến tài liệu, nhưng hiện tại trong hệ thống chưa có tài liệu PDF nào được nạp (Index). "
                    "Vui lòng tải file PDF và bấm 'Process / Index' ở thanh bên trái trước khi đặt câu hỏi tra cứu tài liệu."
                ),
                "executed_tools": [],
                "route_info": route_info,
            }
        
        # Thực hiện Retrieve & Rerank từ Vector Store
        retrieved = retrieve(user_query)
        prompt = build_prompt(user_query, retrieved)
        answer = call_llm(prompt, temperature=LLM_TEMPERATURE)
        return {
            "success": True,
            "answer": answer,
            "executed_tools": [],
            "retrieved_contexts": retrieved,
            "route_info": route_info,
        }

    # Trường hợp 4: TRÒ CHUYỆN THÔNG THƯỜNG (General Chat)
    else:
        direct_answer = call_llm(user_query, temperature=LLM_TEMPERATURE)
        return {
            "success": True,
            "answer": direct_answer,
            "executed_tools": [],
            "route_info": route_info,
        }


def _synthesize_response(
    user_query: str,
    executed_tools: List[Dict[str, Any]],
    route_info: Dict[str, Any],
) -> Dict[str, Any]:
    """Sử dụng LLM để tổng hợp câu trả lời tự nhiên từ dữ liệu thực tế."""
    tool_summaries = []
    for t in executed_tools:
        res = t.get("result", {})
        if res.get("success"):
            tool_summaries.append(f"- Dữ liệu thực tế từ {t['tool_name']}: {res.get('summary')}")
        else:
            tool_summaries.append(f"- Lỗi khi lấy dữ liệu: {res.get('error')}")

    context_str = "\n".join(tool_summaries)

    synth_prompt = f"""Bạn là trợ lý AI thông minh. Dưới đây là dữ liệu thực tế vừa được tra cứu tự động từ hệ thống:

{context_str}

CÂU HỎI CỦA NGƯỜI DÙNG:
{user_query}

Hãy dựa vào dữ liệu thực tế trên để trả lời người dùng bằng tiếng Việt thật tự nhiên, chính xác, ngắn gọn và hữu ích. Tuyệt đối không nói rằng bạn không biết hoặc không có khả năng tra cứu."""

    answer = call_llm(synth_prompt, temperature=LLM_TEMPERATURE)
    return {
        "success": True,
        "answer": answer,
        "executed_tools": executed_tools,
        "route_info": route_info,
    }
