# Research Studio — Autonomous Multimodal AI Agent Workspace

> **Personal Portfolio Project**: Trợ lý Nghiên cứu & Học tập Đa phương thức (`PDF`, `PDF Scan/OCR`, `DOCX`, `Audio`) xây dựng theo **Kiến trúc Layered 4 Tầng**, điều phối suy luận nhiều bước bằng **LangGraph**, hỗ trợ **Human-in-the-Loop (HITL)** duyệt dàn ý xuất báo cáo `.docx`/`.md`, **SSE Streaming** và tối ưu chạy trên **Kaggle / Colab GPU T4**.

---

## Điểm nhấn Kỹ thuật (Engineering Highlights)

- **Clean Layered 4-Layer Architecture**: Tách bạch rõ ràng `api/` (Presentation) $\rightarrow$ `services/` (Async Application) $\rightarrow$ `agent/` (LangGraph Orchestration) $\rightarrow$ `infrastructure/` (SQLite, ChromaDB, OCR, Whisper, Groq, DuckDuckGo) + `core/` (Pydantic V2 Settings, Models, Typed Exceptions).
- **Stateful Agentic RAG (`LangGraph` + `SqliteSaver`)**:
  - **Supervisor Intent Router**: Điều phối câu hỏi vào 5 nhánh (`general_chat`, `knowledge_qa`, `cross_compare`, `study_kit`, `report_generation`).
  - **Self-Corrective RAG**: Tự chấm điểm độ liên quan ngữ cảnh (`RelevanceGrade`) và tự viết lại truy vấn tối đa 1 vòng hoặc kích hoạt bổ sung kiến thức ngoài qua **DuckDuckGo Web Search**.
  - **Cross-Source Comparison**: Truy xuất cân bằng trên từng tài liệu khi đối chiếu giữa slide PDF/Word và file ghi âm bài giảng.
  - **Structured Study Artifacts**: Sinh **Quiz trắc nghiệm** (chấm điểm tại chỗ) và **Flashcards** (lật 3D) dưới dạng Pydantic JSON schema.
  - **Human-in-the-Loop (`interrupt()` / `Command(resume=...)`)**: Tạm dừng đồ thị để người dùng sửa/duyệt dàn ý ngay trên UI trước khi tổng hợp và xuất báo cáo `.docx` / `.md`.
- **Multimodal Ingestion Pipeline**:
  - **Smart Hybrid PDF/DOCX + `EasyOCR`**: Trang PDF chữ điện tử được đọc ngay qua `PyMuPDF`; chỉ trang ảnh scan (`< 50` ký tự) mới bật `EasyOCR` (`['vi', 'en']`). Hỗ trợ đọc cả bảng biểu trong `.docx`.
  - **Dual-Mode Whisper STT**: Chuyển đổi qua `.env` giữa **`faster-whisper`** (chạy GPU T4 / CPU kèm PyAV 19+ compatibility shim) và **Groq Whisper API** (`whisper-large-v3-turbo`), tự gộp câu thoại kèm mốc `[MM:SS–MM:SS]` để trích dẫn chính xác phút:giây.
- **Hierarchical Parent-Child RAG**: Tìm kiếm chính xác trên Child chunks (`intfloat/multilingual-e5-small`), lọc ngưỡng cosine, xếp hạng lại bằng `CrossEncoder` (`ms-marco-MiniLM-L-6-v2`) và mở rộng ngược ra Parent context (`ChromaDB` hỗ trợ xóa/lọc theo từng `document_id`).
- **Editorial Research Studio UI (`React 18 + TypeScript + Vite`)**: Hỗ trợ đọc **SSE Stream**, thu âm giọng nói gửi Whisper (`VoiceRecorderButton`), ngăn kéo đối chiếu trích dẫn (`CitationInspector`), và kết nối linh hoạt **Local Proxy** hoặc **Kaggle Tunnel** (`ngrok-skip-browser-warning`).

---

## Sơ đồ Kiến trúc & Luồng LangGraph

```text
[React 18 + TypeScript UI]  ── HTTPS / SSE / Blob ──►  [FastAPI Backend (backend/main.py)]
(Local Vite hoặc Static SPA)   (Cloudflared / Ngrok)       ├── api/routes/ (REST + SSE + FileResponse)
                                                           ├── services/   (IngestionService, WorkspaceService)
                                                           ├── agent/      (LangGraph StateGraph + SqliteSaver)
                                                           └── infrastructure/
                                                                ├── ChromaDB (E5 + CrossEncoder)
                                                                ├── SQLite (Metadata + Sessions)
                                                                ├── Hybrid PDF/DOCX + EasyOCR
                                                                ├── Dual Whisper STT
                                                                └── Groq LLM (120B/20B) + DuckDuckGo
```

```text
User Query ─► [Supervisor Router]
                  ├──► general_chat ──────────────────────────────────────► [END]
                  ├──► knowledge_qa ──► [Retrieve] ──► [Grader (20B)] ──(rewrite ≤ 1)──┐
                  │                                           │                        │
                  │                                     (pass / web fallback) ◄────────┘
                  ├──► cross_compare ─► [Per-Doc Retrieve] ──► [Synthesize + Citations] ► [END]
                  ├──► study_kit ─────► [Retrieve] ──► [Quiz / Flashcards JSON] ───────► [END]
                  └──► report_gen ────► [Retrieve] ──► [Plan Outline] ──► ⏸ interrupt()
                                                                               │
                                                           User Approve/Edit ◄─┘
                                                                 │
                                                                 ▼
                                                     [Write Report + Export .docx/.md] ► [END]
```

---

## Cấu trúc Thư mục

```text
AI-agent-project/
├── backend/
│   ├── core/            # config.py (Pydantic Settings), models.py, exceptions.py
│   ├── infrastructure/  # db/, vector/, parsers/ (PDF/DOCX/OCR/Whisper/Exporter), external/ (Groq/DDG)
│   ├── agent/           # state.py, tools.py, nodes.py, graph.py
│   ├── services/        # ingestion_service.py, workspace_service.py
│   ├── api/             # dependencies.py, schemas.py, error_handlers.py, routes/
│   └── main.py          # FastAPI app factory + lifespan DI + static SPA mount
├── frontend/            # React 18 + TypeScript + Vite + Vitest (Editorial Research Studio)
├── notebooks/
│   └── kaggle_colab_server.ipynb  # Notebook 1-click chạy trên GPU T4 + Cloudflared/Ngrok
├── scripts/
│   ├── start_tunnel_server.py     # Khởi chạy Uvicorn + mở tunnel Cloudflared/Ngrok
│   └── generate_demo_kit.py       # Tạo bộ 4 file mẫu tiếng Việt (PDF, Scan OCR, DOCX, Audio)
├── tests/               # Bộ kiểm thử phân tầng theo Phase 1–4
├── requirements-backend.txt
└── requirements-kaggle.txt
```

---

## Hướng dẫn Chạy trên Máy Cá nhân (Local)

### 1. Cài đặt Backend & Biến môi trường
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-backend.txt
copy .env.example .env
# Mở .env và điền GROQ_API_KEY của bạn
```

### 2. Build Frontend & Chạy Trọn gói trên 1 Cổng (Khuyên dùng)
```powershell
npm --prefix frontend install
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```
Mở trình duyệt tại `http://127.0.0.1:8000` (giao diện React) hoặc `http://127.0.0.1:8000/docs` (Swagger API).

*(Nếu muốn chạy tách 2 server để dev UI: chạy `uvicorn backend.main:app --reload --port 8000` ở terminal 1 và `npm --prefix frontend run dev` ở terminal 2 tại `http://localhost:5173`.)*

### 3. Tạo bộ dữ liệu mẫu tiếng Việt để test nhanh
```powershell
.\.venv\Scripts\python.exe scripts/generate_demo_kit.py
```
Lệnh trên tạo thư mục `data/demo_kit/` gồm đủ 4 loại file (`01_slide_kien_truc_rag.pdf`, `02_phu_luc_scan_ocr.pdf`, `03_bang_so_sanh_mo_hinh.docx`, `04_bai_giang_langgraph.mp3`) để bạn kéo vào test trọn vẹn OCR, Whisper, Cross-Compare, Quiz và xuất báo cáo `.docx`.

---

## Hướng dẫn Chạy Backend trên Kaggle / Google Colab GPU T4

1. Tải hoặc mở file [`notebooks/kaggle_colab_server.ipynb`](notebooks/kaggle_colab_server.ipynb) trên Kaggle.
2. Trong bảng cài đặt bên phải của Kaggle:
   - **Accelerator**: chọn **GPU T4 x2** (hoặc P100).
   - **Internet**: bật **On**.
   - **Add-ons → Secrets**: thêm secret `GROQ_API_KEY`.
3. Bấm **Run All**. Notebook sẽ tự clone nhánh `dev`, cài `requirements-kaggle.txt`, tạo bộ `data/demo_kit/`, chạy `uvicorn` trên GPU CUDA và in ra link HTTPS công khai (`https://xxx.trycloudflare.com`).
4. Nếu Kaggle không có sẵn Node.js để build UI tại chỗ, bạn mở giao diện React ở máy cá nhân (`http://localhost:5173`), bấm nút **`Local` / `Tunnel`** ở góc trên bên trái Sidebar và dán link `https://xxx.trycloudflare.com` vào để kết nối thẳng tới GPU Kaggle!

---

## Danh sách API Endpoints Chính (`/api/v1`)

| Nhóm | Endpoint | Chức năng |
| :--- | :--- | :--- |
| **Health** | `GET /api/v1/health` | Trạng thái server, cấu hình Groq, số nguồn & vectors |
| **Sources** | `POST /api/v1/sources/upload` | Upload & index PDF, DOCX, Audio (`MP3`/`WAV`/`M4A`) |
| **Sources** | `GET /api/v1/sources` · `DELETE /api/v1/sources/{doc_id}` | Danh sách & xóa đồng bộ từng tài liệu khỏi SQLite + ChromaDB |
| **Audio** | `POST /api/v1/audio/transcribe` | Chuyển giọng nói từ micro thành văn bản (Whisper STT) |
| **Chat** | `POST /api/v1/chat` · `POST /api/v1/chat/stream` | Hỏi đáp Agent (REST hoặc SSE `step`/`token`/`complete`/`interrupted`) |
| **HITL** | `POST /api/v1/chat/resume` | Gửi quyết định duyệt/chỉnh sửa dàn ý để tiếp tục xuất báo cáo |
| **Sessions** | `GET/POST /api/v1/sessions` · `GET .../messages` · `DELETE` | Quản lý phiên hội thoại & khôi phục lịch sử kèm artifacts |
| **Exports** | `GET /api/v1/exports/{filename}` | Tải file báo cáo `.docx` hoặc `.md` đã sinh |

---

## Kiểm thử Tự động (Automated Test Suites)

```powershell
# Backend (Phases 1–4: Infra, PDF/OCR/DOCX/Whisper, LangGraph + HITL, FastAPI + SSE)
.\.venv\Scripts\python.exe -m pytest tests/phase1 tests/phase2 tests/phase3 tests/phase4 -v

# Frontend (Typecheck + Vitest component & SSE parser tests)
npm --prefix frontend run typecheck
npm --prefix frontend test
```
