import sys
import time
from pathlib import Path
import requests

# Fix Windows console encoding for Unicode/Vietnamese
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

# Ensure project root is on sys.path so `import app` works when running this script directly
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import OLLAMA_HOST, EMBEDDING_MODEL, LLM_MODEL


def check_ollama_status():
    print("=" * 60)
    print("1. KIỂM TRA KẾT NỐI VÀ DANH SÁCH MÔ HÌNH TRONG OLLAMA")
    print("=" * 60)
    try:
        r = requests.get(f"{OLLAMA_HOST}/api/tags", timeout=5)
        r.raise_for_status()
        data = r.json()
        models = [m.get("name") for m in data.get("models", [])]
        print(f"[*] Ollama đang chạy tại: {OLLAMA_HOST}")
        print(f"[*] Các mô hình hiện có: {models}")

        # Kiểm tra mô hình cấu hình
        for role, model_name in [("Embedding", EMBEDDING_MODEL), ("LLM", LLM_MODEL)]:
            status = "[OK] Đã cài đặt" if any(model_name in m for m in models) else "[CẢNH BÁO] Chưa tìm thấy trong Ollama"
            print(f"  - {role} Model ({model_name}): {status}")
        return True
    except Exception as e:
        print(f"[!] Không thể kết nối tới Ollama tại {OLLAMA_HOST}")
        print(f"    Lỗi: {e}")
        return False


def test_embedding_latency():
    print("\n" + "=" * 60)
    print("2. TEST THỜI GIAN TẠO EMBEDDING")
    print("=" * 60)
    sample_text = "Hệ thống RAG (Retrieval-Augmented Generation) kết hợp tìm kiếm ngữ nghĩa và mô hình ngôn ngữ lớn."
    url = f"{OLLAMA_HOST}/api/embeddings"
    payload = {
        "model": EMBEDDING_MODEL,
        "prompt": sample_text
    }

    print(f"[*] Đang gửi request embedding tới '{EMBEDDING_MODEL}'...")
    start_time = time.perf_counter()
    try:
        resp = requests.post(url, json=payload, timeout=60)
        elapsed = time.perf_counter() - start_time
        resp.raise_for_status()
        data = resp.json()
        embedding = data.get("embedding", [])
        print(f"[+] Hoàn thành trong: {elapsed:.3f}s")
        print(f"[+] Số chiều vector: {len(embedding)}")
    except Exception as e:
        print(f"[!] Lỗi khi test embedding: {e}")


def test_llm_latency(prompt: str, description: str, max_tokens: int = 512):
    print("\n" + "=" * 60)
    print(f"3. TEST THỜI GIAN TRẢ LỜI CỦA LLM ({description})")
    print("=" * 60)
    url = f"{OLLAMA_HOST}/api/generate"
    payload = {
        "model": LLM_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "num_predict": max_tokens,
            "temperature": 0.2,
        },
    }

    print(f"[*] Mô hình LLM : {LLM_MODEL}")
    print(f"[*] Giới hạn tokens: {max_tokens}")
    print(f"[*] Prompt input: \"{prompt[:100]}...\" (Tổng {len(prompt)} ký tự)")
    print("[*] Đang sinh câu trả lời, vui lòng chờ...")

    start_wall = time.perf_counter()
    try:
        resp = requests.post(url, json=payload, timeout=180)
        wall_time = time.perf_counter() - start_wall
        resp.raise_for_status()
        data = resp.json()

        response_text = data.get("response", "").strip()
        total_dur = data.get("total_duration", 0) / 1e9
        load_dur = data.get("load_duration", 0) / 1e9
        prompt_eval_count = data.get("prompt_eval_count", 0)
        prompt_eval_dur = data.get("prompt_eval_duration", 0) / 1e9
        eval_count = data.get("eval_count", 0)
        eval_dur = data.get("eval_duration", 0) / 1e9

        prompt_speed = prompt_eval_count / prompt_eval_dur if prompt_eval_dur > 0 else 0
        gen_speed = eval_count / eval_dur if eval_dur > 0 else 0

        print("\n--- KẾT QUẢ ĐO LƯỜNG ---")
        print(f"• Tổng thời gian đo thực tế (Wall time) : {wall_time:.2f} s")
        print(f"• Thời gian load model vào RAM/VRAM     : {load_dur:.2f} s")
        print(f"• Tokens input (Prompt tokens)           : {prompt_eval_count} tokens ({prompt_speed:.2f} tokens/s)")
        print(f"• Tokens output (Sinh ra)                : {eval_count} tokens ({gen_speed:.2f} tokens/s)")
        print(f"• Thời gian sinh câu trả lời (Inference): {eval_dur:.2f} s")
        print(f"\n--- CÂU TRẢ LỜI CỦA LLM ({len(response_text)} ký tự) ---")
        print(response_text[:300] + ("..." if len(response_text) > 300 else ""))

        # Phân tích đánh giá tốc độ
        print("\n--- ĐÁNH GIÁ HIỆU NĂNG CPU/GPU ---")
        if gen_speed < 15:
            print(f"[!] Tốc độ sinh: {gen_speed:.1f} tokens/s (Khá chậm - điển hình khi chạy LLM trên CPU).")
            print("    -> Nguyên nhân: CPU không có lõi Tensor/CUDA chuyên dụng cho phép nhân ma trận lớn.")
            print("    -> Giải pháp tối ưu: Giảm model size (1.5B/2B/3B), giảm max_tokens hoặc tận dụng GPU (nếu có).")
        else:
            print(f"[+] Tốc độ sinh: {gen_speed:.1f} tokens/s (Khá tốt).")

    except Exception as e:
        print(f"[!] Lỗi khi test LLM: {e}")


def main():
    if not check_ollama_status():
        return

    # 1. Test embedding model
    test_embedding_latency()

    # 2. Test LLM với câu hỏi ngắn
    short_prompt = "Hãy giới thiệu ngắn gọn trong 2 câu về công nghệ RAG."
    test_llm_latency(short_prompt, description="Prompt ngắn")

    # 3. Test LLM với câu hỏi có ngữ cảnh dài (mô phỏng RAG thực tế)
    rag_context = """
    Ngữ cảnh:
    RAG (Retrieval-Augmented Generation) là một kỹ thuật AI kết hợp việc truy xuất thông tin từ cơ sở dữ liệu bên ngoài
    với mô hình tạo sinh ngôn ngữ lớn. Thay vì dựa hoàn toàn vào kiến thức tĩnh được lưu trong trọng số của mô hình,
    RAG cho phép tìm kiếm các đoạn văn bản liên quan nhất từ kho dữ liệu riêng rồi nạp vào prompt của LLM.
    Nhờ vậy, LLM có thể đưa ra câu trả lời chính xác, cập nhật và giảm thiểu hiện tượng ảo giác (hallucination).
    """
    rag_prompt = f"{rag_context}\nDựa vào ngữ cảnh trên, hãy giải thích ngắn gọn 2 ưu điểm chính của RAG."
    test_llm_latency(rag_prompt, description="Prompt có Context RAG", max_tokens=256)


if __name__ == '__main__':
    main()

