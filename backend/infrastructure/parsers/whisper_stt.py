from pathlib import Path
from typing import List, Literal, Optional, Protocol, runtime_checkable

from pydantic import BaseModel

from backend.core.config import resolve_device
from backend.core.exceptions import ConfigurationError, TranscriptionError
from backend.core.models import PageOrSegment


class RawTranscriptUtterance(BaseModel):
    """Single timestamped phrase emitted by Whisper."""

    start_sec: float
    end_sec: float
    text: str


class TranscriptResult(BaseModel):
    """Complete transcription result with grouped segments for hierarchical indexing."""

    full_text: str
    segments: List[PageOrSegment]
    duration_sec: float
    provider_used: str


def merge_utterances_into_segments(
    utterances: List[RawTranscriptUtterance],
    max_group_sec: float = 60.0,
    max_group_chars: int = 1200,
) -> List[PageOrSegment]:
    """Merge consecutive short Whisper utterances into coherent time-window segments."""
    cleaned = [u for u in utterances if (u.text or "").strip()]
    if not cleaned:
        return []

    segments: List[PageOrSegment] = []
    group_texts: List[str] = []
    group_start = cleaned[0].start_sec
    group_end = cleaned[0].end_sec
    group_chars = 0

    for utt in cleaned:
        text = utt.text.strip()
        candidate_len = group_chars + len(text) + (1 if group_texts else 0)
        candidate_span = utt.end_sec - group_start

        if group_texts and (
            candidate_span > max_group_sec or candidate_len > max_group_chars
        ):
            segments.append(
                PageOrSegment(
                    index=len(segments),
                    text=" ".join(group_texts),
                    start_sec=group_start,
                    end_sec=group_end,
                    is_ocr=False,
                )
            )
            group_texts = [text]
            group_start = utt.start_sec
            group_end = utt.end_sec
            group_chars = len(text)
        else:
            group_texts.append(text)
            group_end = max(group_end, utt.end_sec)
            group_chars = candidate_len

    if group_texts:
        segments.append(
            PageOrSegment(
                index=len(segments),
                text=" ".join(group_texts),
                start_sec=group_start,
                end_sec=group_end,
                is_ocr=False,
            )
        )

    return segments


@runtime_checkable
class SpeechToTextProvider(Protocol):
    """Protocol for audio transcription providers."""

    def transcribe_file(
        self, file_path: Path, language: Optional[str] = "vi"
    ) -> TranscriptResult: ...

    def transcribe_short_audio(
        self, file_path: Path, language: Optional[str] = "vi"
    ) -> str: ...


class DualModeWhisperTranscriber:
    """Whisper Speech-to-Text supporting local faster-whisper and Groq Whisper API."""

    def __init__(
        self,
        provider: Literal["local", "groq"] = "local",
        local_model_name: str = "small",
        groq_model_name: str = "whisper-large-v3-turbo",
        groq_api_key: str = "",
        device: str = "auto",
        segment_group_sec: float = 60.0,
        max_group_chars: int = 1200,
    ) -> None:
        self.provider = provider
        self.local_model_name = local_model_name
        self.groq_model_name = groq_model_name
        self.groq_api_key = (groq_api_key or "").strip()
        self.device_pref = device
        self.segment_group_sec = segment_group_sec
        self.max_group_chars = max_group_chars
        self._local_model = None

    @staticmethod
    def _ensure_pyav_compat_shim() -> None:
        """PyAV 19+ removed 'metadata_errors' from av.open(), which faster-whisper 1.2.1 still passes."""
        import inspect
        import av

        if getattr(av.open, "_compat_patched", False):
            return
        try:
            sig = inspect.signature(av.open)
            needs_patch = "metadata_errors" not in sig.parameters
        except (TypeError, ValueError):
            needs_patch = True

        if needs_patch:
            orig_open = av.open

            def _compat_open(*args, **kwargs):
                kwargs.pop("metadata_errors", None)
                return orig_open(*args, **kwargs)

            _compat_open._compat_patched = True  # type: ignore[attr-defined]
            av.open = _compat_open

    def _get_local_model(self):
        if self._local_model is None:
            try:
                self._ensure_pyav_compat_shim()
                from faster_whisper import WhisperModel

                resolved = resolve_device(self.device_pref)
                compute_type = "float16" if resolved == "cuda" else "int8"
                self._local_model = WhisperModel(
                    self.local_model_name,
                    device=resolved,
                    compute_type=compute_type,
                )
            except Exception as exc:
                raise TranscriptionError(
                    f"Không thể khởi tạo faster-whisper '{self.local_model_name}': {exc}"
                ) from exc
        return self._local_model

    def _transcribe_local(
        self, file_path: Path, language: Optional[str]
    ) -> TranscriptResult:
        model = self._get_local_model()
        lang_arg = None if not language or language == "auto" else language
        try:
            raw_segments, info = model.transcribe(
                str(file_path),
                language=lang_arg,
                vad_filter=True,
            )
            utterances = [
                RawTranscriptUtterance(
                    start_sec=float(seg.start),
                    end_sec=float(seg.end),
                    text=(seg.text or "").strip(),
                )
                for seg in raw_segments
                if (seg.text or "").strip()
            ]
            grouped = merge_utterances_into_segments(
                utterances,
                max_group_sec=self.segment_group_sec,
                max_group_chars=self.max_group_chars,
            )
            full_text = " ".join(u.text for u in utterances).strip()
            duration = float(getattr(info, "duration", 0.0) or 0.0)
            if duration <= 0.0 and utterances:
                duration = utterances[-1].end_sec
            return TranscriptResult(
                full_text=full_text,
                segments=grouped,
                duration_sec=duration,
                provider_used=f"local:{self.local_model_name}",
            )
        except TranscriptionError:
            raise
        except Exception as exc:
            raise TranscriptionError(
                f"Lỗi chép lời local Whisper cho '{file_path.name}': {exc}"
            ) from exc

    def _transcribe_groq(
        self, file_path: Path, language: Optional[str]
    ) -> TranscriptResult:
        if not self.groq_api_key:
            raise ConfigurationError(
                "GROQ_API_KEY chưa được cấu hình để dùng chế độ STT_PROVIDER=groq."
            )
        try:
            from groq import Groq

            client = Groq(api_key=self.groq_api_key)
            file_bytes = Path(file_path).read_bytes()
            kwargs = {
                "file": (file_path.name, file_bytes),
                "model": self.groq_model_name,
                "response_format": "verbose_json",
            }
            if language and language != "auto":
                kwargs["language"] = language

            response = client.audio.transcriptions.create(**kwargs)
            raw_segments = getattr(response, "segments", None) or []
            utterances: List[RawTranscriptUtterance] = []
            for seg in raw_segments:
                if isinstance(seg, dict):
                    start_v = float(seg.get("start", 0.0))
                    end_v = float(seg.get("end", 0.0))
                    text_v = str(seg.get("text", "")).strip()
                else:
                    start_v = float(getattr(seg, "start", 0.0))
                    end_v = float(getattr(seg, "end", 0.0))
                    text_v = str(getattr(seg, "text", "")).strip()
                if text_v:
                    utterances.append(
                        RawTranscriptUtterance(
                            start_sec=start_v,
                            end_sec=end_v,
                            text=text_v,
                        )
                    )

            full_text = str(getattr(response, "text", "") or "").strip()
            if not full_text and utterances:
                full_text = " ".join(u.text for u in utterances).strip()

            duration = float(getattr(response, "duration", 0.0) or 0.0)
            if duration <= 0.0 and utterances:
                duration = utterances[-1].end_sec

            if not utterances and full_text:
                utterances = [
                    RawTranscriptUtterance(
                        start_sec=0.0,
                        end_sec=duration,
                        text=full_text,
                    )
                ]

            grouped = merge_utterances_into_segments(
                utterances,
                max_group_sec=self.segment_group_sec,
                max_group_chars=self.max_group_chars,
            )
            return TranscriptResult(
                full_text=full_text,
                segments=grouped,
                duration_sec=duration,
                provider_used=f"groq:{self.groq_model_name}",
            )
        except ConfigurationError:
            raise
        except Exception as exc:
            raise TranscriptionError(
                f"Lỗi chép lời Groq Whisper cho '{file_path.name}': {exc}"
            ) from exc

    def transcribe_file(
        self, file_path: Path, language: Optional[str] = "vi"
    ) -> TranscriptResult:
        """Transcribe an audio file into grouped timestamped segments."""
        path = Path(file_path)
        if not path.is_file():
            raise TranscriptionError(f"Không tìm thấy file âm thanh: {path}")
        if self.provider == "groq":
            return self._transcribe_groq(path, language)
        return self._transcribe_local(path, language)

    def transcribe_short_audio(
        self, file_path: Path, language: Optional[str] = "vi"
    ) -> str:
        """Transcribe a short voice-chat clip into plain text."""
        return self.transcribe_file(file_path, language=language).full_text
