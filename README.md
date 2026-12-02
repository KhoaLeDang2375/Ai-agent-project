# Ai-agent-project

**Autonomous Study & Research Workspace Agent** — Trợ lý Nghiên cứu & Học tập Đa phương thức được thiết kế theo **Kiến trúc Layered 4 Tầng**, sử dụng **LangGraph**, **Groq API**, **ChromaDB**, **EasyOCR** và **Faster-Whisper**, tối ưu để chạy cả trên máy cá nhân lẫn **Kaggle / Colab GPU**.

---

## Kiến trúc 4 Tầng (4-Layer Architecture)

```text
backend/
├── core/            # Pydantic Settings (.env), Domain Models, Typed Exceptions
├── infrastructure/  # SQLite Metadata Repo, ChromaDB (Parent-Child), E5 Embedding,
│                    # Cross-Encoder Reranker, Hybrid PDF/DOCX + EasyOCR, Dual Whisper STT,
│                    # Groq LLM (70B/8B tiers), DuckDuckGo Web Search, DOCX/MD Exporter
├── agent/           # LangGraph StateGraph (Router, Self-Corrective RAG, Cross-Compare,
│                    # Structured Quiz/Flashcards, Human-in-the-Loop Outline Approval)
├── services/        # Async Application Services (IngestionService, WorkspaceService)
└── api/             # FastAPI REST + SSE Streaming Endpoints (Phase 4)
```

---

## Tính năng Chính & Tech Stack

- **Agent Orchestration**: `LangGraph` (`StateGraph` + `SqliteSaver`) hỗ trợ hội thoại nhiều lượt có trí nhớ, tự viết lại câu hỏi 1 vòng khi truy xuất chưa đạt (`Self-Corrective RAG`), đối chiếu chéo đa nguồn (PDF/DOCX vs Audio), sinh **Quiz / Flashcards** dạng JSON có cấu trúc, và **Human-in-the-Loop** (`interrupt()` / `Command(resume=...)`) duyệt dàn ý trước khi xuất báo cáo `.docx` / `.md`.
- **LLM (Groq Free Tier)**: Kết hợp `llama-3.3-70b-versatile` (tổng hợp, lập dàn ý, tạo học liệu) và `llama-3.1-8b-instant` (định tuyến & chấm điểm truy xuất).
- **Multimodal Ingestion**:
  - `PyMuPDF` + `python-docx` + **Smart Hybrid `EasyOCR`** (`['vi', 'en']`) chỉ kích hoạt OCR cho trang PDF scan.
  - **Dual-mode Whisper STT**: Chạy local/GPU với `faster-whisper` hoặc gọi `Groq Whisper API` (`whisper-large-v3-turbo`), gộp timestamp `[MM:SS–MM:SS]` để trích dẫn chính xác phút:giây.
- **Hierarchical RAG**: Parent-Child Chunking + `intfloat/multilingual-e5-small` + `cross-encoder/ms-marco-MiniLM-L-6-v2` + `ChromaDB` (hỗ trợ lọc & xóa vector theo từng tài liệu).

---

## Lộ trình Triển khai (6 Phases)

- [x] **Phase 1**: Dựng khung 4 tầng, cấu hình Pydantic, SQLite Repo, E5 Embedding, Reranker, ChromaDB, Groq LLM (`tests/phase1`).
- [x] **Phase 2**: Pipeline nạp đa phương thức (PDF, DOCX, Hybrid EasyOCR tiếng Việt, Dual Whisper STT, `IngestionService` async) (`tests/phase2`).
- [x] **Phase 3**: Đồ thị `LangGraph` Agent, Self-Corrective RAG, Cross-Compare, Study Kit (Quiz/Flashcards), HITL xuất `.docx`/`.md` & đồ thị `graphify-out/` (`tests/phase3`).
- [ ] **Phase 4** (`feat/phase4-fastapi-backend`): Tầng `FastAPI` REST + SSE Streaming + Swagger UI.
- [ ] **Phase 5** (`feat/phase5-react-frontend`): Giao diện `React + TypeScript + TailwindCSS` (Citations, Voice Mic, Interactive Quiz/Flashcards, Outline Approval).
- [ ] **Phase 6** (`feat/phase6-kaggle-deployment-docs`): Notebook 1-click chạy trên Kaggle/Colab GPU qua `cloudflared`/`ngrok` & hoàn thiện Portfolio.

---

## Cài đặt & Chạy Test Hiện tại (Phases 1–3)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-backend.txt
copy .env.example .env
# Điền GROQ_API_KEY vào file .env nếu chạy test gọi Groq trực tiếp

python -m pytest tests/phase1 tests/phase2 tests/phase3 -v
```
