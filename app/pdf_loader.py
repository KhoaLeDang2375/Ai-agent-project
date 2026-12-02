import fitz  # pymupdf
from pathlib import Path
import uuid
import json
from app.config import RAW_PDF_DIR

RAW_PDF_DIR.mkdir(parents=True, exist_ok=True)


def load_pdf(path: str) -> dict:
    """Extract per-page text from PDF and return a Document dict."""
    doc = fitz.open(path)
    pages = []
    for i in range(doc.page_count):
        page = doc.load_page(i)
        text = page.get_text("text")
        pages.append({"page_number": i + 1, "text": text})
    doc_id = str(uuid.uuid4())
    filename = Path(path).name
    out = {"doc_id": doc_id, "filename": filename, "pages": pages}
    out_path = RAW_PDF_DIR / f"{doc_id}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    return out
