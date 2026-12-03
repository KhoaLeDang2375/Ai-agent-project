"""Generate a cohesive Vietnamese multimodal demo kit in data/demo_kit/."""

import asyncio
import math
import struct
import wave
from pathlib import Path

import fitz
from docx import Document as DocxDocument
from PIL import Image, ImageDraw, ImageFont


def _create_digital_pdf(target: Path) -> None:
    with fitz.open() as doc:
        p1 = doc.new_page()
        p1.insert_text(
            (56, 72),
            "SLIDE 1: KIEN TRUC PARENT-CHILD RAG\n\n"
            "- Van ban goc duoc tach thanh Parent chunk (1500 ky tu) de giu tron ngu canh.\n"
            "- Moi Parent duoc chia nho thanh nhieu Child chunk (350 ky tu) de embedding.\n"
            "- Embedding model: intfloat/multilingual-e5-small (384 chieu) luu tren ChromaDB.\n"
            "- Cross-Encoder ms-marco-MiniLM-L-6-v2 cham diem rerank truoc khi nap LLM.",
            fontsize=12,
        )
        p2 = doc.new_page()
        p2.insert_text(
            (56, 72),
            "SLIDE 2: DIEU PHOI AGENT VOI LANGGRAPH\n\n"
            "- Supervisor Router phan loai 5 nhom tac vu (QA, Cross-Compare, Quiz, Report).\n"
            "- Self-Corrective RAG: Grader cham diem do lien quan, viet lai query toi da 1 lan.\n"
            "- DuckDuckGo Web Search tu dong bo sung kien thuc ngoai khi tai lieu thieu.",
            fontsize=12,
        )
        doc.save(str(target))


def _create_scanned_ocr_pdf(target: Path) -> None:
    img = Image.new("RGB", (1500, 560), color="white")
    draw = ImageDraw.Draw(img)
    font = None
    for candidate in (
        Path(r"C:\Windows\Fonts\arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ):
        if candidate.is_file():
            font = ImageFont.truetype(str(candidate), 38)
            break
    if font is None:
        font = ImageFont.load_default()

    lines = [
        "PHỤ LỤC TÀI LIỆU SCAN (TEST EASYOCR)",
        "1. Hybrid OCR chỉ chạy trên trang PDF có dưới 50 ký tự.",
        "2. Trang có sẵn chữ điện tử được đọc trực tiếp trong vài ms.",
        "3. Trên GPU T4 Kaggle, EasyOCR và Whisper chạy nhanh gấp 10x.",
    ]
    y = 70
    for line in lines:
        draw.text((50, y), line, fill="black", font=font)
        y += 95

    png_tmp = target.with_suffix(".png")
    img.save(png_tmp)
    try:
        with fitz.open() as doc:
            page = doc.new_page(width=820, height=320)
            page.insert_image(fitz.Rect(20, 20, 800, 300), filename=str(png_tmp))
            doc.save(str(target))
    finally:
        png_tmp.unlink(missing_ok=True)


def _create_docx_table(target: Path) -> None:
    doc = DocxDocument()
    doc.add_heading("Bảng So Sánh Thành Phần Hệ Thống", level=1)
    doc.add_paragraph(
        "Tài liệu này mô tả vai trò từng tầng trong kiến trúc Layered 4 tầng và các mô hình AI sử dụng."
    )
    table = doc.add_table(rows=5, cols=3)
    headers = ["Thành phần", "Công nghệ / Mô hình", "Vai trò chính"]
    rows_data = [
        ["LLM Chính & Nhanh", "openai/gpt-oss-120b & 20b", "Suy luận Agent, Router, Grading"],
        ["Embedding & Rerank", "multilingual-e5-small + MiniLM", "Tìm kiếm vector & sắp xếp lại"],
        ["OCR Đa phương thức", "PyMuPDF + EasyOCR (vi, en)", "Đọc trang chữ và trang ảnh scan"],
        ["Speech-to-Text", "faster-whisper / Groq Whisper", "Chép lời kèm mốc phút:giây"],
    ]
    for col_idx, h in enumerate(headers):
        table.cell(0, col_idx).text = h
    for r_idx, row in enumerate(rows_data, start=1):
        for c_idx, val in enumerate(row):
            table.cell(r_idx, c_idx).text = val
    doc.save(str(target))


def _create_audio_lecture(demo_dir: Path) -> Path:
    spoken_script = (
        "Chào các bạn, trong buổi thảo luận hôm nay ngoài nội dung về Parent-Child RAG trên slide, "
        "mình muốn nhấn mạnh hai điểm thực chiến rất quan trọng khi triển khai LangGraph Agent. "
        "Thứ nhất là cơ chế Human-in-the-Loop sử dụng hàm interrupt và Command resume, "
        "giúp hệ thống tạm dừng để người dùng chỉnh sửa dàn ý trước khi xuất file Word. "
        "Thứ hai là việc lưu checkpoint bằng SqliteSaver giúp giữ trí nhớ hội thoại qua nhiều lượt hỏi đáp."
    )
    mp3_path = demo_dir / "04_bai_giang_langgraph.mp3"
    try:
        import edge_tts  # type: ignore[import-not-found]

        async def _synth() -> None:
            comm = edge_tts.Communicate(spoken_script, "vi-VN-HoaiMyNeural")
            await comm.save(str(mp3_path))

        asyncio.run(_synth())
        if mp3_path.is_file() and mp3_path.stat().st_size > 1000:
            return mp3_path
    except Exception as exc:
        print(f"edge-tts fallback to WAV tone ({exc})")

    wav_path = demo_dir / "04_bai_giang_langgraph.wav"
    sr = 16000
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(sr * 2):
            val = int(1200 * math.sin(2.0 * math.pi * 440.0 * i / sr))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    return wav_path


def generate_demo_kit(output_dir: Path = Path("data/demo_kit")) -> list[Path]:
    """Create 4 sample files (PDF, scanned PDF, DOCX, Audio) for quick end-to-end testing."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    pdf_digital = out / "01_slide_kien_truc_rag.pdf"
    pdf_scan = out / "02_phu_luc_scan_ocr.pdf"
    docx_file = out / "03_bang_so_sanh_mo_hinh.docx"

    _create_digital_pdf(pdf_digital)
    _create_scanned_ocr_pdf(pdf_scan)
    _create_docx_table(docx_file)
    audio_file = _create_audio_lecture(out)

    created = [pdf_digital, pdf_scan, docx_file, audio_file]
    for p in created:
        print(f"Created demo file: {p} ({p.stat().st_size} bytes)")
    return created


if __name__ == "__main__":
    generate_demo_kit()
