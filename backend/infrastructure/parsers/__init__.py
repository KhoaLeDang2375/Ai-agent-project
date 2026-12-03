"""Multimodal document parsers, OCR, Whisper STT, and report exporters."""

from backend.infrastructure.parsers.document_parser import (
    HybridDocumentParser,
    ParsedDocumentResult,
)
from backend.infrastructure.parsers.ocr_engine import EasyOCREngine, OCREngine
from backend.infrastructure.parsers.report_exporter import (
    ExportedReport,
    ReportExporter,
    ReportSection,
)
from backend.infrastructure.parsers.whisper_stt import (
    DualModeWhisperTranscriber,
    RawTranscriptUtterance,
    SpeechToTextProvider,
    TranscriptResult,
    merge_utterances_into_segments,
)

__all__ = [
    "OCREngine",
    "EasyOCREngine",
    "ParsedDocumentResult",
    "HybridDocumentParser",
    "RawTranscriptUtterance",
    "TranscriptResult",
    "SpeechToTextProvider",
    "DualModeWhisperTranscriber",
    "merge_utterances_into_segments",
    "ReportSection",
    "ExportedReport",
    "ReportExporter",
]
