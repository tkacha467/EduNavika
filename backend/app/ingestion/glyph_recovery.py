"""
Controlled Multi-Strategy Glyph Recovery & Mathematical Preservation Module (Stage 1.7.25).

Design principles:
- Never overwrites original extracted textbook text.
- Never guesses ambiguous non-ASCII /cNN glyphs or mathematical expressions.
- Never uses an LLM to fabricate missing equations or prose.
- Always keeps recovered candidates fail-closed (never auto-promotes to VERIFIED).
- Preserves mathematical and chemical semantic distinctions (e.g. x² vs x³,
  +2 vs -2, a=b vs a≠b, 0.5 vs 5, Fe²⁺ vs Fe³⁺).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
import hashlib
import json
import re
from typing import Any, Dict, List, Mapping, Optional, Tuple


RECOVERY_ALGORITHM_VERSION = "stage1725-glyph-v1.0"

_RE_CNN = re.compile(r"/c(\d{1,3})")
_RE_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_RE_PUA = re.compile(r"[\ue000-\uf8ff]")
_RE_LIG = re.compile(r"[\ufb00-\ufb06]")
_RE_BROKEN_FONT = re.compile(r"[\u0275\u02c6\u00a8\u00b8\u00a7\u00b7\ufffd]")
_RE_GREEK = re.compile(r"[\u0370-\u03ff]")
_RE_MATH_OPS = re.compile(r"[\u2200-\u22ff±×÷≠≤≥≈∞∫∑√∂∆=+\-*/]")
_RE_SUP_SUB = re.compile(r"[\u00b2\u00b3\u00b9\u2070-\u209f]")
_RE_DECIMAL = re.compile(r"\b\d+\.\d+\b")
_RE_CHEM_CHARGE = re.compile(r"[A-Z][a-z]?(?:\d*)[\u2070-\u209f\u00b2\u00b3\u00b9]*[⁺⁻+\-]")

_LIGATURE_MAP = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\ufb05": "st",
    "\ufb06": "st",
}


class RecoveryStrategy(str, Enum):
    DIRECT_UNICODE = "DIRECT_UNICODE"
    VERIFIED_ASCII_CNN = "VERIFIED_ASCII_CNN"
    FONT_SPECIFIC_MAPPING = "FONT_SPECIFIC_MAPPING"
    ALTERNATIVE_PDF_EXTRACTION = "ALTERNATIVE_PDF_EXTRACTION"
    HUMAN_REVIEW_REQUIRED = "HUMAN_REVIEW_REQUIRED"


class RecoveryDisposition(str, Enum):
    RECOVERED_PENDING_REVIEW = "RECOVERED_PENDING_REVIEW"
    PARTIALLY_RECOVERED = "PARTIALLY_RECOVERED"
    UNRECOVERABLE_WITH_CURRENT_TOOLS = "UNRECOVERABLE_WITH_CURRENT_TOOLS"
    CONFLICTING_RECOVERY = "CONFLICTING_RECOVERY"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    VERIFIED_RECOVERY = "VERIFIED_RECOVERY"


@dataclass
class CorruptionMetrics:
    cnn_total: int = 0
    cnn_ascii_32_126: int = 0
    cnn_low_lt32: int = 0
    cnn_high_gt126: int = 0
    control_chars: int = 0
    pua_chars: int = 0
    broken_ligatures: int = 0
    broken_font_symbols: int = 0
    greek_chars: int = 0
    math_ops: int = 0
    sup_sub_chars: int = 0

    def has_unresolved_corruption(self) -> bool:
        return (
            self.cnn_total > 0
            or self.control_chars > 0
            or self.pua_chars > 0
            or self.broken_font_symbols > 0
        )

    def to_dict(self) -> Dict[str, int]:
        return asdict(self)


@dataclass
class RecoveryResult:
    original_text_digest: str
    recovered_text: str
    recovered_text_digest: str
    strategy: str
    algorithm_version: str
    disposition: str
    tokens_decoded: int
    tokens_unresolved: int
    original_metrics: Dict[str, int]
    residual_metrics: Dict[str, int]
    math_semantic_preserved: bool
    math_preservation_notes: List[str] = field(default_factory=list)
    font_mapping_used: Optional[str] = None
    retrieval_eligible: bool = False
    rejection_reasons: List[str] = field(default_factory=list)

    def to_lineage_dict(self) -> Dict[str, Any]:
        """Return compact metadata dictionary suitable for JSON lineage (no full text payload)."""
        return {
            "original_text_digest": self.original_text_digest,
            "recovered_text_digest": self.recovered_text_digest,
            "recovery_strategy": self.strategy,
            "recovery_algorithm_version": self.algorithm_version,
            "recovery_disposition": self.disposition,
            "tokens_decoded": self.tokens_decoded,
            "tokens_unresolved": self.tokens_unresolved,
            "original_corruption_indicators": self.original_metrics,
            "residual_corruption_indicators": self.residual_metrics,
            "math_semantic_preserved": self.math_semantic_preserved,
            "math_preservation_notes": self.math_preservation_notes,
            "font_mapping_used": self.font_mapping_used,
            "retrieval_eligible": self.retrieval_eligible,
            "rejection_reasons": self.rejection_reasons,
        }


def text_sha256(text: Optional[str]) -> str:
    return hashlib.sha256((text or "").encode("utf-8", errors="replace")).hexdigest()


def assess_corruption(text: Optional[str]) -> CorruptionMetrics:
    s = text or ""
    cnn_vals = [int(m) for m in _RE_CNN.findall(s)]
    low = sum(1 for v in cnn_vals if v < 32)
    high = sum(1 for v in cnn_vals if v > 126)
    ascii_ok = len(cnn_vals) - low - high
    return CorruptionMetrics(
        cnn_total=len(cnn_vals),
        cnn_ascii_32_126=ascii_ok,
        cnn_low_lt32=low,
        cnn_high_gt126=high,
        control_chars=len(_RE_CTRL.findall(s)),
        pua_chars=len(_RE_PUA.findall(s)),
        broken_ligatures=len(_RE_LIG.findall(s)),
        broken_font_symbols=len(_RE_BROKEN_FONT.findall(s)),
        greek_chars=len(_RE_GREEK.findall(s)),
        math_ops=len(_RE_MATH_OPS.findall(s)),
        sup_sub_chars=len(_RE_SUP_SUB.findall(s)),
    )


def normalize_ligatures(text: str) -> str:
    out = text
    for lig, repl in _LIGATURE_MAP.items():
        if lig in out:
            out = out.replace(lig, repl)
    return out


def decode_verified_ascii_cnn(text: str) -> Tuple[str, int, int]:
    """
    Deterministically decode ONLY printable ASCII /c32..c126 sequences.
    Any /cNN with NN < 32 or NN > 126 is preserved verbatim as unresolved.

    Returns (decoded_text, tokens_decoded, tokens_unresolved).
    """
    decoded_count = 0
    unresolved_count = 0

    def _repl(match: re.Match[str]) -> str:
        nonlocal decoded_count, unresolved_count
        code = int(match.group(1))
        if 32 <= code <= 126:
            decoded_count += 1
            return chr(code)
        unresolved_count += 1
        return match.group(0)

    out = _RE_CNN.sub(_repl, text)
    return out, decoded_count, unresolved_count


def decode_with_font_map(
    text: str,
    *,
    font_name: str,
    font_maps: Mapping[str, Mapping[int, str]],
) -> Tuple[str, int, int]:
    """
    Apply a font-specific glyph ID mapping for /cNN tokens.
    Only codes explicitly registered for `font_name` are replaced;
    all unknown glyph IDs remain untouched.
    """
    fmap = font_maps.get(font_name)
    if not fmap:
        cnn_total = len(_RE_CNN.findall(text))
        return text, 0, cnn_total

    decoded_count = 0
    unresolved_count = 0

    def _repl(match: re.Match[str]) -> str:
        nonlocal decoded_count, unresolved_count
        code = int(match.group(1))
        if code in fmap:
            decoded_count += 1
            return fmap[code]
        unresolved_count += 1
        return match.group(0)

    out = _RE_CNN.sub(_repl, text)
    return out, decoded_count, unresolved_count


def check_math_semantic_preservation(
    original: str,
    recovered: str,
) -> Tuple[bool, List[str]]:
    """
    Conservative check verifying that mathematical operators, Greek letters,
    superscripts/subscripts, decimals, and chemical charges present in the
    original text were not dropped during recovery.

    Strips raw `/cNN` escape token wrappers before counting `/` operators so
    successfully decoded escape sequences do not trigger false-positive
    `MATH_OPS_DROPPED` findings.
    """
    notes: List[str] = []
    orig_sans_escapes = _RE_CNN.sub("", original)
    rec_sans_escapes = _RE_CNN.sub("", recovered)
    orig_m = assess_corruption(orig_sans_escapes)
    rec_m = assess_corruption(rec_sans_escapes)

    if rec_m.greek_chars < orig_m.greek_chars:
        notes.append(f"GREEK_DROPPED:{orig_m.greek_chars}->{rec_m.greek_chars}")
    if rec_m.sup_sub_chars < orig_m.sup_sub_chars:
        notes.append(f"SUP_SUB_DROPPED:{orig_m.sup_sub_chars}->{rec_m.sup_sub_chars}")
    if rec_m.math_ops < orig_m.math_ops:
        notes.append(f"MATH_OPS_DROPPED:{orig_m.math_ops}->{rec_m.math_ops}")

    orig_dec = set(_RE_DECIMAL.findall(orig_sans_escapes))
    rec_dec = set(_RE_DECIMAL.findall(rec_sans_escapes))
    missing_dec = orig_dec - rec_dec
    if missing_dec:
        notes.append(f"DECIMALS_MISSING:{len(missing_dec)}")

    orig_chg = set(_RE_CHEM_CHARGE.findall(orig_sans_escapes))
    rec_chg = set(_RE_CHEM_CHARGE.findall(rec_sans_escapes))
    missing_chg = orig_chg - rec_chg
    if missing_chg:
        notes.append(f"CHEM_CHARGES_MISSING:{len(missing_chg)}")

    return len(notes) == 0, notes


def recover_text_candidate(
    original_text: str,
    *,
    font_name: Optional[str] = None,
    font_maps: Optional[Mapping[str, Mapping[int, str]]] = None,
    alt_extracted_text: Optional[str] = None,
) -> RecoveryResult:
    """
    Execute deterministic recovery on a single textbook passage without altering
    original evidence or auto-promoting uncertain output to VERIFIED.
    """
    orig = original_text or ""
    orig_digest = text_sha256(orig)
    orig_metrics = assess_corruption(orig)

    strategy = RecoveryStrategy.DIRECT_UNICODE
    font_used: Optional[str] = None
    decoded_text = orig
    tokens_decoded = 0
    tokens_unresolved = 0

    if not orig_metrics.has_unresolved_corruption():
        decoded_text = normalize_ligatures(orig)
        strategy = RecoveryStrategy.DIRECT_UNICODE
    elif font_name and font_maps and font_name in font_maps:
        decoded_text, tokens_decoded, tokens_unresolved = decode_with_font_map(
            orig,
            font_name=font_name,
            font_maps=font_maps,
        )
        decoded_text = normalize_ligatures(decoded_text)
        strategy = RecoveryStrategy.FONT_SPECIFIC_MAPPING
        font_used = font_name
    elif orig_metrics.cnn_ascii_32_126 > 0:
        decoded_text, tokens_decoded, tokens_unresolved = decode_verified_ascii_cnn(orig)
        decoded_text = normalize_ligatures(decoded_text)
        strategy = RecoveryStrategy.VERIFIED_ASCII_CNN
    elif alt_extracted_text and alt_extracted_text.strip():
        alt_metrics = assess_corruption(alt_extracted_text)
        if not alt_metrics.has_unresolved_corruption():
            decoded_text = normalize_ligatures(alt_extracted_text)
            strategy = RecoveryStrategy.ALTERNATIVE_PDF_EXTRACTION
        else:
            decoded_text = orig
            strategy = RecoveryStrategy.HUMAN_REVIEW_REQUIRED
    else:
        decoded_text = orig
        strategy = RecoveryStrategy.HUMAN_REVIEW_REQUIRED

    residual = assess_corruption(decoded_text)
    math_ok, math_notes = check_math_semantic_preservation(orig, decoded_text)
    rejection_reasons: List[str] = []

    if residual.cnn_total > 0:
        rejection_reasons.append(f"RESIDUAL_CNN_TOKENS:{residual.cnn_total}")
    if residual.control_chars > 0:
        rejection_reasons.append(f"RESIDUAL_CONTROL_CHARS:{residual.control_chars}")
    if residual.pua_chars > 0:
        rejection_reasons.append(f"RESIDUAL_PUA_CHARS:{residual.pua_chars}")
    if residual.broken_font_symbols > 0:
        rejection_reasons.append(f"RESIDUAL_BROKEN_FONT_SYMBOLS:{residual.broken_font_symbols}")
    if not math_ok:
        rejection_reasons.append("MATH_SEMANTIC_PRESERVATION_FAILED")

    # Fail-closed disposition assignment (never auto-assigns VERIFIED_RECOVERY)
    if strategy == RecoveryStrategy.HUMAN_REVIEW_REQUIRED:
        disposition = RecoveryDisposition.UNRECOVERABLE_WITH_CURRENT_TOOLS
    elif not residual.has_unresolved_corruption() and math_ok:
        disposition = RecoveryDisposition.RECOVERED_PENDING_REVIEW
        rejection_reasons.append("PENDING_SOURCE_AND_HUMAN_VERIFICATION")
    elif tokens_decoded > 0:
        disposition = RecoveryDisposition.PARTIALLY_RECOVERED
    else:
        disposition = RecoveryDisposition.REVIEW_REQUIRED

    return RecoveryResult(
        original_text_digest=orig_digest,
        recovered_text=decoded_text,
        recovered_text_digest=text_sha256(decoded_text),
        strategy=strategy.value,
        algorithm_version=RECOVERY_ALGORITHM_VERSION,
        disposition=disposition.value,
        tokens_decoded=tokens_decoded,
        tokens_unresolved=tokens_unresolved,
        original_metrics=orig_metrics.to_dict(),
        residual_metrics=residual.to_dict(),
        math_semantic_preserved=math_ok,
        math_preservation_notes=math_notes,
        font_mapping_used=font_used,
        retrieval_eligible=False,
        rejection_reasons=rejection_reasons,
    )


def merge_recovery_metadata(
    existing_metadata_raw: Any,
    result: RecoveryResult,
) -> Tuple[str, bool]:
    """
    Merge recovery lineage into `content_metadata` JSON without overwriting:
    - original `section_role`
    - original `classification_status` (never auto-promotes to VERIFIED)
    - any unrelated existing metadata keys.
    """
    if isinstance(existing_metadata_raw, dict):
        existing = dict(existing_metadata_raw)
    elif isinstance(existing_metadata_raw, str) and existing_metadata_raw.strip():
        try:
            existing = json.loads(existing_metadata_raw)
            if not isinstance(existing, dict):
                return existing_metadata_raw, False
        except (ValueError, TypeError):
            return existing_metadata_raw, False
    else:
        existing = {}

    updated = dict(existing)
    updated["stage1725_recovery"] = result.to_lineage_dict()
    changed = updated != existing
    return json.dumps(updated, ensure_ascii=False, sort_keys=True), changed
