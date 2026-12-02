import re
import unicodedata
import uuid
from pathlib import Path
from typing import List, Literal, Optional

from docx import Document as DocxDocument
from pydantic import BaseModel


class ReportSection(BaseModel):
    """Single heading + body block in an exported research report."""

    heading: str
    content: str


class ExportedReport(BaseModel):
    """Metadata for a generated DOCX or Markdown report saved to disk."""

    filename: str
    file_path: str
    format: Literal["docx", "md"]
    size_bytes: int


class ReportExporter:
    """Export synthesized research reports to DOCX or Markdown files."""

    def __init__(self, exports_dir: Path) -> None:
        self.exports_dir = Path(exports_dir)
        self.exports_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _build_filename(title: str, ext: str) -> str:
        normalized = (
            unicodedata.normalize("NFKD", title or "report")
            .encode("ascii", "ignore")
            .decode("ascii")
        )
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", normalized).strip("_").lower()[:48]
        if not slug:
            slug = "research_report"
        return f"{slug}_{uuid.uuid4().hex[:8]}.{ext}"

    def export_markdown(
        self,
        title: str,
        executive_summary: str,
        sections: List[ReportSection],
        citations: Optional[List[str]] = None,
    ) -> ExportedReport:
        filename = self._build_filename(title, "md")
        target = self.exports_dir / filename

        lines: List[str] = [f"# {title}", ""]
        if executive_summary.strip():
            lines.extend(["## Tóm tắt điều hành", "", executive_summary.strip(), ""])

        for sec in sections:
            lines.extend([f"## {sec.heading.strip()}", "", sec.content.strip(), ""])

        if citations:
            lines.extend(["## Nguồn trích dẫn", ""])
            for cite in citations:
                lines.append(f"- {cite}")
            lines.append("")

        target.write_text("\n".join(lines), encoding="utf-8")
        return ExportedReport(
            filename=filename,
            file_path=str(target.resolve()),
            format="md",
            size_bytes=target.stat().st_size,
        )

    def export_docx(
        self,
        title: str,
        executive_summary: str,
        sections: List[ReportSection],
        citations: Optional[List[str]] = None,
    ) -> ExportedReport:
        filename = self._build_filename(title, "docx")
        target = self.exports_dir / filename

        doc = DocxDocument()
        doc.add_heading(title, level=0)

        if executive_summary.strip():
            doc.add_heading("Tóm tắt điều hành", level=1)
            for para in executive_summary.strip().splitlines():
                if para.strip():
                    doc.add_paragraph(para.strip())

        for sec in sections:
            doc.add_heading(sec.heading.strip(), level=1)
            for para in sec.content.strip().splitlines():
                if para.strip():
                    doc.add_paragraph(para.strip())

        if citations:
            doc.add_heading("Nguồn trích dẫn", level=1)
            for cite in citations:
                doc.add_paragraph(cite, style="List Bullet")

        doc.save(str(target))
        return ExportedReport(
            filename=filename,
            file_path=str(target.resolve()),
            format="docx",
            size_bytes=target.stat().st_size,
        )

    def export(
        self,
        title: str,
        executive_summary: str,
        sections: List[ReportSection],
        fmt: Literal["docx", "md"] = "docx",
        citations: Optional[List[str]] = None,
    ) -> ExportedReport:
        if fmt == "md":
            return self.export_markdown(title, executive_summary, sections, citations)
        return self.export_docx(title, executive_summary, sections, citations)
