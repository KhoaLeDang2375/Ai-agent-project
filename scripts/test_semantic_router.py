import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

from app.semantic_router import semantic_router
from app.tools import execute_tool


def test_semantic_router_benchmarks():
    print("=" * 75)
    print("KIỂM THỬ ĐỐI CHUẨN SEMANTIC ROUTER QUA VECTOR SIMILARITY")
    print("=" * 75)

    print("🚀 Đang khởi tạo và nhúng vector các Route Anchors...")
    start_init = time.perf_counter()
    semantic_router.initialize()
    init_time = (time.perf_counter() - start_init) * 1000
    print(f"✅ Khởi tạo xong toàn bộ Route Vectors trong {init_time:.2f} ms!\n")

    # Danh sách câu hỏi kiểm thử phức tạp (có cả câu ẩn ý không chứa từ khóa trực tiếp)
    test_queries = [
        # Nhóm 1: Thời tiết (Ẩn ý & Trực tiếp)
        {"query": "Trời ngoài kia âm u thế này liệu có phải mặc áo mưa không?", "expected": "weather"},
        {"query": "Nhiệt độ hiện tại ở Tokyo khoảng bao nhiêu độ C?", "expected": "weather"},
        {"query": "Ra đường bây giờ có bị ướt không?", "expected": "weather"},
        {"query": "Thời tiết Đà Nẵng hôm nay thế nào?", "expected": "weather"},

        # Nhóm 2: Ngoại tệ & Tỷ giá (Đa dạng cách gọi)
        {"query": "100 đô la Mỹ bây giờ ăn được bao nhiêu tiền Việt?", "expected": "currency"},
        {"query": "Tỷ giá đồng Yên Nhật hôm nay thế nào so với VND?", "expected": "currency"},
        {"query": "Đổi 50 Euro sang tiền đồng được bao nhiêu?", "expected": "currency"},
        {"query": "Quy đổi 2 triệu VND sang USD", "expected": "currency"},

        # Nhóm 3: Tài liệu PDF (RAG)
        {"query": "Mục tiêu nghiên cứu chính được nêu trong tài liệu là gì?", "expected": "rag_document"},
        {"query": "Tóm tắt các giải pháp đề xuất trong văn bản báo cáo đã nạp", "expected": "rag_document"},

        # Nhóm 4: Trò chuyện thông thường (Không gọi Tool)
        {"query": "Xin chào bạn, hôm nay bạn cảm thấy thế nào?", "expected": "general_chat"},
        {"query": "Kể cho tôi nghe một câu chuyện cười ngắn", "expected": "general_chat"},
    ]

    correct_count = 0
    total_routing_time = 0.0

    print(f"{'CÂU HỎI THỬ NGHIỆM':<52} | {'ROUTE CHỌN':<12} | {'ĐIỂM':<6} | {'KẾT QUẢ'}")
    print("-" * 85)

    for item in test_queries:
        q = item["query"]
        expected = item["expected"]

        t0 = time.perf_counter()
        res = semantic_router.route(q)
        dt = (time.perf_counter() - t0) * 1000
        total_routing_time += dt

        selected = res["selected_route"]
        score = res["best_score"]
        is_correct = selected == expected
        if is_correct:
            correct_count += 1
            status = "✅ ĐÚNG"
        else:
            status = f"❌ SAI (Kỳ vọng: {expected})"

        short_q = (q[:48] + "..") if len(q) > 50 else q
        print(f"{short_q:<52} | {selected:<12} | {score:<6.3f} | {status} ({dt:.1f}ms)")
        # In chi tiết điểm số từng route
        scores_str = ", ".join([f"{k}: {v:.3f}" for k, v in res["all_scores"].items()])
        print(f"   ↳ Điểm chi tiết: [{scores_str}]")

    print("-" * 85)
    acc = (correct_count / len(test_queries)) * 100
    avg_time = total_routing_time / len(test_queries)
    print(f"📊 ĐỘ CHÍNH XÁC: {correct_count}/{len(test_queries)} ({acc:.1f}%)")
    print(f"⚡ TỐC ĐỘ ĐỊNH TUYẾN TRUNG BÌNH: {avg_time:.2f} ms / câu hỏi")
    print("=" * 85)


if __name__ == "__main__":
    test_semantic_router_benchmarks()
