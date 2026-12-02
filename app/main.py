import sys
from pathlib import Path

# Ensure project root is on sys.path so `import app` works when Streamlit runs this file
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import streamlit as st
from app.pdf_loader import load_pdf
from app.chunking import document_to_chunks
from app.embeddings import get_embeddings, EmbeddingError
from app.vectorstore import add_documents, get_collection_count, client
from app.retriever import retrieve
from app.prompt_builder import build_prompt
from app.llm import call_llm, stream_llm
from app.agent import run_agent
from app.tools import get_available_tools
from app.config import EMBEDDING_MODEL, LLM_MODEL, RERANKER_MODEL, DISTANCE_THRESHOLD

st.set_page_config(page_title="Local AI Assistant & PDF RAG", page_icon="⚡", layout="wide")

st.title("⚡ AI Assistant & RAG (Semantic Router)")
st.caption(
    f"Embedding: `{EMBEDDING_MODEL}` | LLM: `{LLM_MODEL}` | Reranker: `{RERANKER_MODEL}` | Active Tools: `{len(get_available_tools())}`"
)

# Sidebar
with st.sidebar:
    st.header("🛠️ Tools & Semantic Router")
    st.info("🧠 **Semantic Router (Vector Similarity)** tự động nhận diện câu hỏi để điều phối sang đúng công cụ.")
    
    st.subheader("Danh sách Tools sẵn có:")
    for t in get_available_tools():
        with st.expander(f"🔹 `{t.name}`", expanded=False):
            st.write(t.description)
            st.caption(f"Tham số: `{list(t.parameters.get('properties', {}).keys())}`")

    st.divider()
    st.header("📂 Nạp tài liệu PDF")
    uploaded = st.file_uploader("Chọn file PDF", type=["pdf"], accept_multiple_files=False)
    
    if uploaded:
        save_path = Path("data/raw_pdfs")
        save_path.mkdir(parents=True, exist_ok=True)
        dest = save_path / uploaded.name
        with open(dest, "wb") as f:
            f.write(uploaded.getbuffer())
        st.success(f"Đã tải lên: `{uploaded.name}`")
        
        if st.button("🚀 Process / Index tài liệu (Parent-Child)", use_container_width=True):
            with st.spinner("Đang trích xuất văn bản từ PDF và phân đoạn Parent-Child..."):
                try:
                    # 1. Trích xuất text từ PDF
                    doc = load_pdf(str(dest))
                    total_pages = len(doc.get("pages", []))
                    
                    # 2. Parent-Child Chunking
                    chunks = document_to_chunks(doc)
                    if not chunks:
                        st.warning("Tài liệu không có nội dung văn bản để trích xuất.")
                    else:
                        parent_count = len(set(c.get("parent_id") for c in chunks if c.get("parent_id")))
                        # 3. Tạo Embeddings cho Child Chunks
                        st.info(f"Đang tạo vector embedding cho {len(chunks)} Child chunks (từ {parent_count} Parent chunks)...")
                        texts = [c["text"] for c in chunks]
                        embeddings = get_embeddings(texts)
                        
                        # 4. Lưu vào ChromaDB
                        add_documents(chunks, embeddings)
                        st.success(f"✅ Hoàn tất! Đã nạp {total_pages} trang ({len(chunks)} Child vectors, {parent_count} Parent context) vào Vector DB.")
                except EmbeddingError as ee:
                    st.error(f"Lỗi khi gọi Embedding Ollama: {ee}")
                except Exception as e:
                    st.error(f"Lỗi trong quá trình Index: {e}")

    st.divider()
    st.subheader("📊 Trạng thái cơ sở dữ liệu")
    total_indexed = get_collection_count()
    st.metric(label="Tổng số Child Vectors đã index", value=total_indexed)

    if total_indexed > 0:
        if st.button("🗑️ Xóa toàn bộ dữ liệu Index", type="secondary", use_container_width=True):
            client.delete_collection("pdf_chunks")
            st.warning("Đã xóa toàn bộ Vector Collection.")
            st.rerun()

# Main area for Querying
st.header("💬 Trò chuyện & Đặt câu hỏi")
st.markdown("""
Bạn có thể tự do đặt các câu hỏi đa dạng:
- 🌤️ **Thời tiết**: *"Thời tiết ở Hà Nội hôm nay thế nào?"*, *"Ra đường có cần mang ô không?"*
- 💱 **Ngoại tệ**: *"100 USD đổi ra bao nhiêu tiền Việt?"*, *"Tỷ giá đồng Yên Nhật hôm nay?"*
- 📄 **Tài liệu PDF**: *"Tóm tắt nội dung chính trong tài liệu vừa nạp"*
- 💭 **Trò chuyện**: *"Hôm nay bạn thế nào?"*, *"Kể một câu chuyện cười"*
""")

question = st.text_input("Nhập câu hỏi của bạn:", placeholder="Gõ câu hỏi bất kỳ tại đây...")

col1, col2 = st.columns([1, 5])
with col1:
    ask_button = st.button("🚀 Gửi câu hỏi", type="primary", use_container_width=True)

if ask_button and question:
    with st.spinner("🤖 Semantic Router đang phân tích ngữ nghĩa và điều phối..."):
        try:
            res = run_agent(question)
            if not res.get("success"):
                st.error(f"Lỗi: {res.get('error')}")
            else:
                route_info = res.get("route_info", {})
                selected_route = route_info.get("selected_route", "general_chat")
                best_score = route_info.get("best_score", 0.0)
                all_scores = route_info.get("all_scores", {})

                # Hiển thị thanh thông tin định tuyến (Semantic Routing Badge)
                route_labels = {
                    "weather": "🌤️ Thời tiết (Weather Tool)",
                    "currency": "💱 Tỷ giá Ngoại tệ (Currency Tool)",
                    "rag_document": "📄 Tra cứu Tài liệu PDF (RAG)",
                    "general_chat": "💭 Trò chuyện thông thường (LLM Direct)",
                }
                badge_text = route_labels.get(selected_route, selected_route)
                
                with st.container():
                    st.caption(
                        f"🧠 **Semantic Route:** `{badge_text}` | **Cosine Similarity:** `{best_score:.3f}` | "
                        f"Chi tiết: `[Thời tiết: {all_scores.get('weather', 0):.2f} | Tiền tệ: {all_scores.get('currency', 0):.2f} | RAG: {all_scores.get('rag_document', 0):.2f}]`"
                    )

                # Hiển thị kết quả Tool nếu có
                tools = res.get("executed_tools", [])
                if tools:
                    for t in tools:
                        t_name = t.get("tool_name")
                        t_args = t.get("arguments")
                        t_res = t.get("result", {})
                        
                        # Widget cho Weather Tool
                        if t_name == "get_current_weather" and t_res.get("success"):
                            with st.status(f"🌤️ Đã kích hoạt `{t_name}`: {t_res.get('location')}", expanded=True, state="complete"):
                                col_w1, col_w2, col_w3 = st.columns(3)
                                with col_w1:
                                    st.metric("Nhiệt độ", f"{t_res.get('temperature')}{t_res.get('temperature_unit')}", f"Cảm giác: {t_res.get('apparent_temperature')}{t_res.get('temperature_unit')}")
                                with col_w2:
                                    st.metric("Thời tiết", t_res.get("condition"))
                                with col_w3:
                                    st.metric("Độ ẩm / Gió", f"{t_res.get('humidity_percent')}%", f"{t_res.get('wind_speed_kmh')} km/h")
                        
                        # Widget cho Currency Tool
                        elif t_name == "convert_currency" and t_res.get("success"):
                            with st.status(f"💱 Đã kích hoạt `{t_name}`: {t_res.get('from_currency')} ➔ {t_res.get('to_currency')}", expanded=True, state="complete"):
                                col_c1, col_c2, col_c3 = st.columns(3)
                                with col_c1:
                                    st.metric("Số tiền quy đổi", t_res.get("formatted_from"))
                                with col_c2:
                                    st.metric("Kết quả", t_res.get("formatted_converted"))
                                with col_c3:
                                    st.metric(f"Tỷ giá (1 {t_res.get('from_currency')})", f"{t_res.get('rate'):,.2f} {t_res.get('to_currency')}")

                # Hiển thị Context nếu là RAG Document
                retrieved_contexts = res.get("retrieved_contexts", [])
                if retrieved_contexts:
                    with st.expander(f"🔎 Xem trích dẫn từ tài liệu ({len(retrieved_contexts)} Parent Contexts)", expanded=False):
                        for i, r in enumerate(retrieved_contexts, start=1):
                            meta = r.get("metadata", {})
                            filename = meta.get("filename", "N/A")
                            page = meta.get("page_number", "N/A")
                            dist = r.get("score")
                            rerank_sc = r.get("rerank_score")
                            dist_str = f"{dist:.4f}" if dist is not None else "N/A"
                            rerank_str = f"{rerank_sc:.4f}" if rerank_sc is not None else "N/A"
                            st.markdown(f"**Đoạn {i}: `{filename}` - Trang {page}** | *Vector Distance: {dist_str}* | *Cross-Encoder: {rerank_str}*")
                            st.code(r.get("text", ""), language=None)
                            st.divider()

                # Hiển thị Câu trả lời chính
                st.subheader("💡 Phản hồi từ Trợ lý AI:")
                st.write(res.get("answer"))

        except Exception as e:
            st.error(f"Đã xảy ra lỗi: {e}")
