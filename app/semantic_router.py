from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import numpy as np

from app.embeddings import get_embeddings


@dataclass
class Route:
    name: str
    tool_name: Optional[str]
    description: str
    utterances: List[str]
    embeddings: Optional[np.ndarray] = None


# Tập hợp các câu mẫu neo ngữ nghĩa (Anchor Utterances) cho từng Route
DEFAULT_ROUTES: List[Route] = [
    Route(
        name="weather",
        tool_name="get_current_weather",
        description="Tra cứu thông tin thời tiết, nhiệt độ, dự báo mưa nắng, khí hậu ngoài trời.",
        utterances=[
            "thời tiết hôm nay thế nào",
            "trời ngoài kia có mưa không",
            "nhiệt độ hiện tại ở địa điểm này là bao nhiêu",
            "dự báo thời tiết ngày mai và cuối tuần",
            "ra đường có cần mang ô hay áo mưa không",
            "trời đang nắng hay mưa gió giông bão",
            "khí hậu hôm nay nóng hay lạnh mát mẻ",
            "nhiệt độ ngoài trời bao nhiêu độ C",
            "bầu trời u ám quá liệu sắp có mưa dông không",
            "thời tiết ở Hà Nội, Sài Gòn, Đà Nẵng, Tokyo thế nào",
            "hôm nay có lạnh không cần mặc áo ấm",
            "check weather forecast and temperature",
        ],
    ),
    Route(
        name="currency",
        tool_name="convert_currency",
        description="Tra cứu tỷ giá ngoại tệ, quy đổi tiền tệ giữa USD, VND, EUR, JPY, GBP, CNY,...",
        utterances=[
            "100 USD đổi ra bao nhiêu tiền Việt",
            "tỷ giá đồng đô la Mỹ hôm nay thế nào",
            "quy đổi 50 EUR sang tiền VND",
            "tỷ giá đồng Yên Nhật so với Việt Nam đồng",
            "giá USD hôm nay bao nhiêu tiền một đô",
            "chuyển đổi ngoại tệ bảng Anh sang VND",
            "đổi 500 nghìn tiền Việt sang đô la Mỹ được bao nhiêu",
            "tỷ giá hối đoái ngoại tệ ngân hàng hôm nay",
            "1000 bath Thái Lan bằng bao nhiêu tiền Việt",
            "tỷ giá nhân dân tệ Trung Quốc hôm nay",
            "convert currency exchange rate dollar euro vnd",
        ],
    ),
    Route(
        name="rag_document",
        tool_name=None,
        description="Hỏi đáp, tra cứu và trích xuất nội dung từ tài liệu PDF đã nạp vào hệ thống.",
        utterances=[
            "tài liệu PDF nói gì về vấn đề này",
            "tóm tắt nội dung tài liệu vừa tải lên",
            "theo báo cáo đã nạp thì kết luận và mục tiêu là gì",
            "tìm kiếm thông tin trong văn bản tài liệu đã nạp",
            "nội dung chính trong bài tập tiểu luận file PDF",
            "các giải pháp được đề xuất trong tài liệu là gì",
            "theo văn bản thì định nghĩa này được giải thích ra sao",
            "mục tiêu nghiên cứu chính được nêu trong tài liệu là gì",
            "vấn đề cần giải quyết trong tài liệu PDF nạp vào",
            "kết quả nghiên cứu và số liệu trong báo cáo",
        ],
    ),
]


class SemanticRouter:
    """Bộ định tuyến ngữ nghĩa bằng Vector Cosine Similarity."""

    def __init__(self, routes: Optional[List[Route]] = None, threshold: float = 0.60):
        self.routes = routes if routes is not None else DEFAULT_ROUTES
        self.threshold = threshold
        self._is_initialized = False

    def initialize(self) -> None:
        """Tạo vector embeddings cho tất cả các câu mẫu và lưu vào bộ nhớ đệm (Cache)."""
        if self._is_initialized:
            return

        for route in self.routes:
            if not route.utterances:
                continue
            # Lấy vector embeddings cho danh sách câu mẫu
            raw_embs = get_embeddings(route.utterances)
            emb_matrix = np.array(raw_embs, dtype=np.float32)
            # Chuẩn hóa L2-norm để tính cosine similarity bằng tích vô hướng dot product
            norms = np.linalg.norm(emb_matrix, axis=1, keepdims=True)
            norms[norms == 0] = 1e-10
            route.embeddings = emb_matrix / norms

        self._is_initialized = True

    def route(self, query: str) -> Dict[str, Any]:
        """
        Định tuyến câu hỏi:
        - Tính vector embedding cho câu hỏi
        - Tính Cosine Similarity với toàn bộ anchor utterances của từng Route
        - Trả về Route có điểm tương đồng cao nhất
        """
        if not self._is_initialized:
            self.initialize()

        # 1. Tạo embedding cho câu hỏi
        query_embs = get_embeddings([query])
        q_vec = np.array(query_embs[0], dtype=np.float32)
        q_norm = np.linalg.norm(q_vec)
        if q_norm > 0:
            q_vec = q_vec / q_norm

        route_scores: Dict[str, float] = {}
        best_route: Optional[Route] = None
        best_score = -1.0

        # 2. Tính điểm tương đồng Cosine Similarity với từng Route
        for r in self.routes:
            if r.embeddings is None or len(r.embeddings) == 0:
                continue
            # Dot product giữa ma trận các câu mẫu và vector câu hỏi
            sims = np.dot(r.embeddings, q_vec)
            # Lấy điểm cao nhất trong các câu mẫu của route đó
            max_sim = float(np.max(sims))
            route_scores[r.name] = round(max_sim, 4)

            if max_sim > best_score:
                best_score = max_sim
                best_route = r

        # 3. Đánh giá ngưỡng threshold
        is_matched = best_score >= self.threshold and best_route is not None
        selected_route_name = best_route.name if (is_matched and best_route) else "general_chat"
        selected_tool_name = best_route.tool_name if (is_matched and best_route) else None

        return {
            "query": query,
            "selected_route": selected_route_name,
            "tool_name": selected_tool_name,
            "best_score": round(best_score, 4),
            "threshold": self.threshold,
            "is_matched": is_matched,
            "all_scores": route_scores,
        }


# Singleton Semantic Router
semantic_router = SemanticRouter()
