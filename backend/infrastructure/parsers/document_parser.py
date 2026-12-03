import re
from pathlib import Path
from typing import List, Optional

import fitz
from pydantic import BaseModel

from backend.core.exceptions import DocumentParsingError, UnsupportedMediaTypeError
from backend.core.models import PageOrSegment, SourceType
from backend.infrastructure.parsers.ocr_engine import OCREngine


class ParsedDocumentResult(BaseModel):
    """Normalized extraction output for PDF or DOCX documents."""

    source_type: SourceType
    segments: List[PageOrSegment]
    page_count: int
    ocr_pages_count: int = 0


class HybridDocumentParser:
    """Parse PDF (with smart per-page hybrid OCR) and DOCX files."""

    def __init__(
        self,
        ocr_engine: Optional[OCREngine] = None,
        min_text_chars_per_page: int = 50,
        render_dpi: int = 200,
        docx_section_chars: int = 2000,
    ) -> None:
        self.ocr_engine = ocr_engine
        self.min_text_chars_per_page = min_text_chars_per_page
        self.render_dpi = render_dpi
        self.docx_section_chars = docx_section_chars

    def parse(self, file_path: Path) -> ParsedDocumentResult:
        """Dispatch parsing by file extension."""
        path = Path(file_path)
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            return self.parse_pdf(path)
        if suffix == ".docx":
            return self.parse_docx(path)
        raise UnsupportedMediaTypeError(
            f"Định dạng tài liệu '{suffix}' chưa được hỗ trợ (chỉ hỗ trợ .pdf, .docx)."
        )

    def parse_pdf(self, file_path: Path) -> ParsedDocumentResult:
        """Extract text per page from PDF, activating OCR only on sparse/scanned pages."""
        segments: List[PageOrSegment] = []
        ocr_pages_count = 0

        try:
            with fitz.open(str(file_path)) as doc:
                total_pages = doc.page_count
                for idx in range(total_pages):
                    page = doc.load_page(idx)
                    native_text = (page.get_text("text") or "").strip()
                    non_ws_len = len(re.sub(r"\s+", "", native_text))

                    final_text = native_text
                    used_ocr = False

                    if (
                        non_ws_len < self.min_text_chars_per_page
                        and self.ocr_engine is not None
                    ):
                        pix = page.get_pixmap(dpi=self.render_dpi)
                        png_bytes = pix.tobytes("png")
                        ocr_text = self.ocr_engine.extract_text_from_image(png_bytes).strip()
                        if len(ocr_text) > len(native_text):
                            final_text = ocr_text
                            used_ocr = True
                            ocr_pages_count += 1

                    segments.append(
                        PageOrSegment(
                            index=idx,
                            text=final_text,
                            page_number=idx + 1,
                            is_ocr=used_ocr,
                        )
                    )
        except DocumentParsingError:
            raise
        except Exception as exc:
            raise DocumentParsingError(
                f"Không thể đọc file PDF '{file_path.name}': {exc}"
            ) from exc

        return ParsedDocumentResult(
            source_type=SourceType.PDF,
            segments=segments,
            page_count=total_pages,
            ocr_pages_count=ocr_pages_count,
        )

    def parse_docx(self, file_path: Path) -> ParsedDocumentResult:
        """Extract paragraphs and tables in reading order from DOCX and group into sections."""
        try:
            import docx
            from docx.oxml.table import CT_Tbl
            from docx.oxml.text.paragraph import CT_P
            from docx.table import Table
            from docx.text.paragraph import Paragraph

            document = docx.Document(str(file_path))
            blocks: List[str] = []

            for child in document.element.body.iterchildren():
                if isinstance(child, CT_P):
                    text = Paragraph(child, document).text.strip()
                    if text:
                        blocks.append(text)
                elif isinstance(child, CT_Tbl):
                    table = Table(child, document)
                    for row in table.rows:
                        cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                        if any(cells):
                            blocks.append(" | ".join(cells))
        except Exception as exc:
            raise DocumentParsingError(
                f"Không thể đọc file DOCX '{file_path.name}': {exc}"
            ) from exc

        if not blocks:
            return ParsedDocumentResult(
                source_type=SourceType.DOCX,
                segments=[],
                page_count=0,
                ocr_pages_count=0,
            )

        sections: List[str] = []
        current_parts: List[str] = []
        current_len = 0

        for block in blocks:
            added_len = len(block) + (1 if current_parts else 0)
            if current_parts and current_len + added_len > self.docx_section_chars:
                sections.append("\n".join(current_parts))
                current_parts = [block]
                current_len = len(block)
            else:
                current_parts.append(block)
                current_len += added_len

        if current_parts:
            sections.append("\n".join(current_parts))

        segments = [
            PageOrSegment(
                index=idx,
                text=section_text,
                page_number=idx + 1,
                is_ocr=False,
            )
            for idx, section_text in enumerate(sections)
        ]
        return ParsedDocumentResult(
            source_type=SourceType.DOCX,
            segments=segments,
            page_count=len(segments),
            ocr_pages_count=0,
        )
