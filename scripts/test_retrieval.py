import sys
from pathlib import Path

# Fix console encoding for Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.chunking import document_to_chunks
from app.embeddings import get_embeddings
from app.vectorstore import add_documents, get_collection_count, client
from app.retriever import retrieve
from app.prompt_builder import build_prompt
from app.llm import call_llm


def run_pipeline_test():
    print("=" * 60)
    print("KIỂM TRA TOÀN DIỆN PIPELINE PARENT-CHILD CHUNKING & RERANKER")
    print("=" * 60)

    # 1. Giả lập một tài liệu PDF có 2 trang
    mock_doc = {
        "doc_id": "test_doc",
        "filename": "CV_Le_Dang_Khoa.pdf",
        "pages": [
            {
                "page_number": 1,
                "text": (
                    "Le Dang Khoa. AI Engineer tại Thu Duc, Ho Chi Minh. "
                    "Sinh viên năm 3 ngành Công nghệ Thông tin tại UIT. "
                    "Nghiên cứu về generative art và diffusion models. "
                    "Bài báo khoa học về visual balance trong image generation được chấp nhận tại MAPR 2026. "
                    "Kỹ năng lập trình: Python, PyTorch, LangChain, RAG, Computer Vision."
                )
            },
            {
                "page_number": 2,
                "text": (
                    "Kinh nghiệm dự án: Xây dựng hệ thống Local RAG hỗ trợ tra cứu tài liệu thông minh. "
                    "Sử dụng ChromaDB làm vector store, mô hình Qwen làm LLM và Cross-Encoder làm Reranker. "
                    "Đạt giải thưởng nghiên cứu khoa học sinh viên cấp trường năm 2025."
                )
            }
        ]
    }

    # 2. Test Parent-Child Chunking
    chunks = document_to_chunks(mock_doc)
    print(f"[+] Tạo thành công {len(chunks)} Child chunks từ tài liệu mock:")
    for i, c in enumerate(chunks[:2]):
        print(f"   Child {i+1} [ID: {c['chunk_id']}]: \"{c['text'][:60]}...\"")
        print(f"   --> Parent ID: {c['parent_id']}")

    # 3. Nạp vào ChromaDB
    print("\n[*] Nạp embeddings vào ChromaDB...")
    client.delete_collection("pdf_chunks")
    embeddings = get_embeddings([c["text"] for c in chunks])
    add_documents(chunks, embeddings)
    print(f"[+] Đã index {get_collection_count()} vectors vào ChromaDB.")

    # 4. Test Case 1: Câu hỏi trong phạm vi tài liệu (In-Domain)
    q1 = "Lê Đăng Khoa có bài báo khoa học nào được nhận tại hội nghị nào không?"
    print(f"\n--- TEST 1 (IN-DOMAIN): \"{q1}\" ---")
    retrieved_1 = retrieve(q1)
    print(f"[+] Số Parent context tìm được: {len(retrieved_1)}")
    for r in retrieved_1:
        print(f"   - Parent text ({r['metadata']['filename']} - Trang {r['metadata']['page_number']}): \"{r['text'][:80]}...\"")
        print(f"   - Vector Distance: {r.get('score'):.4f} | Rerank Score: {r.get('rerank_score'):.4f}")
    
    prompt_1 = build_prompt(q1, retrieved_1)
    ans_1 = call_llm(prompt_1)
    print(f"[+] Câu trả lời LLM:\n{ans_1}\n")

    # 5. Test Case 2: Câu hỏi ngoài phạm vi (Out-of-Domain - đạo hàm của x^2)
    q2 = "Bạn có giải được bài tập này giúp tôi không? Câu hỏi: đạo hàm của x**2"
    print(f"\n--- TEST 2 (OUT-OF-DOMAIN): \"{q2}\" ---")
    retrieved_2 = retrieve(q2)
    print(f"[+] Số Parent context sau khi lọc Distance Threshold (>0.9): {len(retrieved_2)}")
    if not retrieved_2:
        print("[+] ĐÃ LỌC THÀNH CÔNG: Toàn bộ chunk không liên quan đã bị loại bỏ (Context rỗng).")
    
    prompt_2 = build_prompt(q2, retrieved_2)
    ans_2 = call_llm(prompt_2)
    print(f"[+] Câu trả lời LLM:\n{ans_2}")


if __name__ == "__main__":
    run_pipeline_test()
