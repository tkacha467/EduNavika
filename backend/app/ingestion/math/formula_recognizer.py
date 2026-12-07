"""
Provider-Independent 2D Mathematical Formula Recognition Interface (Phase CE.3A).

Decouples ingestion/recovery services from any specific OCR/VLM library.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
import time
from typing import Optional, Tuple

from backend.app.models.textbook_models import RegionProcessingStatus


@dataclass
class FormulaRecognitionResult:
    source_document_id: str
    pdf_page_number: int
    bbox: Tuple[float, float, float, float]
    recognized_latex: Optional[str]
    recognition_method: str
    provider_name: str
    model_version: str
    processing_duration_s: float
    confidence: Optional[float] = None
    error_reason: Optional[str] = None
    verification_status: str = RegionProcessingStatus.RECOVERED_UNVERIFIED


class FormulaRecognitionProvider(ABC):
    """Replaceable provider interface for 2D mathematical expression image recognition."""

    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @property
    @abstractmethod
    def model_version(self) -> str: ...

    @abstractmethod
    def recognize_image_bytes(
        self,
        image_bytes: bytes,
        *,
        source_document_id: str,
        pdf_page_number: int,
        bbox: Tuple[float, float, float, float],
    ) -> FormulaRecognitionResult: ...


class RapidLaTeXOCRProvider(FormulaRecognitionProvider):
    """MIT-licensed ONNX CPU 2D formula recognizer (rapid_latex_ocr)."""

    def __init__(self) -> None:
        self._model = None

    @property
    def provider_name(self) -> str:
        return "rapid_latex_ocr"

    @property
    def model_version(self) -> str:
        return "0.0.9-onnx"

    def _ensure_loaded(self) -> None:
        if self._model is None:
            from rapid_latex_ocr import LaTeXOCR

            self._model = LaTeXOCR()

    def recognize_image_bytes(
        self,
        image_bytes: bytes,
        *,
        source_document_id: str,
        pdf_page_number: int,
        bbox: Tuple[float, float, float, float],
    ) -> FormulaRecognitionResult:
        t0 = time.time()
        try:
            self._ensure_loaded()
            latex_out, _ = self._model(image_bytes)
            elapsed = round(time.time() - t0, 4)
            cleaned = (latex_out or "").strip()
            if not cleaned:
                return FormulaRecognitionResult(
                    source_document_id=source_document_id,
                    pdf_page_number=pdf_page_number,
                    bbox=bbox,
                    recognized_latex=None,
                    recognition_method="2d_formula_ocr",
                    provider_name=self.provider_name,
                    model_version=self.model_version,
                    processing_duration_s=elapsed,
                    error_reason="EMPTY_FORMULA_OCR_OUTPUT",
                    verification_status=RegionProcessingStatus.QUARANTINED,
                )
            return FormulaRecognitionResult(
                source_document_id=source_document_id,
                pdf_page_number=pdf_page_number,
                bbox=bbox,
                recognized_latex=cleaned,
                recognition_method="2d_formula_ocr",
                provider_name=self.provider_name,
                model_version=self.model_version,
                processing_duration_s=elapsed,
                confidence=None,  # rapid_latex_ocr does not calibrate calibrated token probs
                verification_status=RegionProcessingStatus.RECOVERED_UNVERIFIED,
            )
        except Exception as exc:
            return FormulaRecognitionResult(
                source_document_id=source_document_id,
                pdf_page_number=pdf_page_number,
                bbox=bbox,
                recognized_latex=None,
                recognition_method="2d_formula_ocr",
                provider_name=self.provider_name,
                model_version=self.model_version,
                processing_duration_s=round(time.time() - t0, 4),
                error_reason=str(exc),
                verification_status=RegionProcessingStatus.FAILED,
            )
