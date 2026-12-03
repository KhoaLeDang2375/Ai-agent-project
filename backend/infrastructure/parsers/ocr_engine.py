from contextlib import contextmanager
import io
from typing import Iterator, List, Optional, Protocol, runtime_checkable
import warnings

import numpy as np
from PIL import Image

from backend.core.config import resolve_device
from backend.core.exceptions import DocumentParsingError


@contextmanager
def _suppress_easyocr_cpu_warnings() -> Iterator[None]:
    """Silence noisy PyTorch CPU quantization/pin_memory warnings emitted inside EasyOCR."""
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            category=DeprecationWarning,
            module=r"^(easyocr|torch\.ao\.quantization)\b",
        )
        warnings.filterwarnings(
            "ignore",
            message=r".*quantize_per_tensor.*",
            category=UserWarning,
        )
        warnings.filterwarnings(
            "ignore",
            message=r".*pin_memory.*no accelerator is found.*",
            category=UserWarning,
        )
        yield


@runtime_checkable
class OCREngine(Protocol):
    """Protocol for image OCR engines."""

    def extract_text_from_image(self, image_bytes: bytes) -> str: ...


class EasyOCREngine:
    """Lazy-loaded EasyOCR wrapper supporting Vietnamese and English."""

    def __init__(
        self,
        languages: Optional[List[str]] = None,
        device: str = "auto",
    ) -> None:
        self.languages = languages or ["vi", "en"]
        self.device_pref = device
        self._reader = None

    @staticmethod
    def _ensure_pillow_antialias_shim() -> None:
        """EasyOCR references PIL.Image.ANTIALIAS which was removed in Pillow 10+."""
        if not hasattr(Image, "ANTIALIAS"):
            setattr(Image, "ANTIALIAS", Image.Resampling.LANCZOS)

    def _get_reader(self):
        if self._reader is None:
            try:
                self._ensure_pillow_antialias_shim()
                import easyocr

                use_gpu = resolve_device(self.device_pref) == "cuda"
                with _suppress_easyocr_cpu_warnings():
                    self._reader = easyocr.Reader(
                        self.languages,
                        gpu=use_gpu,
                        verbose=False,
                    )
            except Exception as exc:
                raise DocumentParsingError(
                    f"Failed to initialize EasyOCR reader: {exc}"
                ) from exc
        return self._reader

    def extract_text_from_image(self, image_bytes: bytes) -> str:
        """Recognize text paragraphs from raw PNG/JPEG image bytes."""
        if not image_bytes:
            return ""
        try:
            reader = self._get_reader()
            with Image.open(io.BytesIO(image_bytes)) as img:
                rgb_image = img.convert("RGB")
                image_array = np.asarray(rgb_image)
            with _suppress_easyocr_cpu_warnings():
                lines = reader.readtext(image_array, detail=0, paragraph=True)
            return "\n".join(str(line).strip() for line in lines if str(line).strip())
        except DocumentParsingError:
            raise
        except Exception as exc:
            raise DocumentParsingError(f"EasyOCR image extraction failed: {exc}") from exc
