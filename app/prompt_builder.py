from typing import List, Dict

SYSTEM_PROMPT = (
    "Bạn là một trợ lý AI chuyên nghiệp phân tích tài liệu, chỉ được phép trả lời dựa trên thông tin có trong phần 'Context' dưới đây.\n"
    "NGUYÊN TẮC BẮT BUỘC (GUARDRAILS):\n"
    "1. Chỉ trả lời các câu hỏi mà câu trả lời có thể suy ra trực tiếp từ phần Context được cung cấp.\n"
    "2. TUYỆT ĐỐI KHÔNG sử dụng kiến thức bên ngoài, không tự giải toán, không bịa đặt hoặc suy đoán ngoài tài liệu.\n"
    "3. Nếu phần Context không chứa thông tin để trả lời câu hỏi (hoặc Context trống), bạn BẮT BUỘC phải trả lời chính xác câu sau: "
    "'Không tìm thấy thông tin liên quan trong tài liệu.'\n"
    "4. Nếu có thông tin trong Context: Trả lời ngắn gọn, rõ ràng bằng tiếng Việt và trích dẫn nguồn ở cuối câu: [Tên file] - Trang X.\n"
    "5. Không in ra suy nghĩ nội bộ hay các thẻ suy nghĩ."
)


def build_prompt(question: str, retrieved: List[Dict]) -> str:
    """Combine system prompt, retrieved context snippets, and user question."""
    parts = [f"System:\n{SYSTEM_PROMPT}\n\nContext:"]
    
    if not retrieved:
        parts.append("(Trống - Không tìm thấy đoạn văn bản nào phù hợp trong cơ sở dữ liệu)")
    else:
        for idx, r in enumerate(retrieved, start=1):
            meta = r.get("metadata", {})
            filename = meta.get("filename", "Tài liệu không tên")
            page = meta.get("page_number", "?")
            content = r.get("text", "").strip()
            parts.append(f"--- Đoạn {idx} [{filename} - Trang {page}] ---\n{content}\n")

    parts.append(f"\nUser Question:\n{question}\n\nAnswer:")
    return "\n".join(parts)

