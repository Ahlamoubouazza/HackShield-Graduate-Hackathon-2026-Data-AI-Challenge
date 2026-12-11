"""Specialist agents. Each one reads the raw pieces that match its role and writes Evidence.

Deliberately deterministic (regex / rules): reproducible without any cloud service.
An LLM or a VehiDE-trained detector can be dropped in behind the same function signature.
"""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Optional

from .schemas import Claim, Evidence, EvidenceStore, Policy
from .validation import IMAGE_EXTENSIONS, TEXT_DOC_EXTENSIONS

_AMOUNT_RE = re.compile(r"(\d[\d\s.,]*)\s*(?:EUR|€)", re.IGNORECASE)
_TOTAL_LINE_RE = re.compile(r"^.*\b(total|montant|amount)\b.*$", re.IGNORECASE | re.MULTILINE)
_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")


# ---------------------------------------------------------------- form / policy
def form_agent(claim: Claim, policy: Optional[Policy], store: EvidenceStore) -> None:
    """Structure the claim form and the policy record."""
    ref = claim.claim_id
    store.add(Evidence(evidence_id="ev-form-incident-date", source="form", field="incident.date",
                       value=claim.incident.date, raw_ref=ref))
    store.add(Evidence(evidence_id="ev-form-incident-type", source="form", field="incident.type",
                       value=claim.incident.type, raw_ref=ref))
    store.add(Evidence(evidence_id="ev-form-description", source="form", field="incident.description",
                       value=claim.incident.description, raw_ref=ref))
    store.add(Evidence(evidence_id="ev-form-declared-amount", source="form", field="estimated_amount_eur",
                       value=claim.estimated_amount_eur, raw_ref=ref))
    if policy is not None:
        pref = policy.policy_id
        store.add(Evidence(evidence_id="ev-policy-effective-from", source="policy", field="effective_from",
                           value=policy.effective_from, raw_ref=pref))
        store.add(Evidence(evidence_id="ev-policy-effective-to", source="policy", field="effective_to",
                           value=policy.effective_to, raw_ref=pref))
        store.add(Evidence(evidence_id="ev-policy-coverage", source="policy", field="coverage",
                           value=list(policy.coverage), raw_ref=pref))
        store.add(Evidence(evidence_id="ev-policy-deductible", source="policy", field="deductible_eur",
                           value=policy.deductible_eur, raw_ref=pref))


# --------------------------------------------------------------------- estimate
def _to_float(txt: str) -> Optional[float]:
    s = txt.strip().replace(" ", "")
    if "," in s and "." in s:  # 1.850,50 or 1,850.50 -> keep the last separator as decimal
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        s = s.replace("." if dec == "," else ",", "").replace(dec, ".")
    elif "," in s:
        s = s.replace(",", ".") if len(s.split(",")[-1]) <= 2 else s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def parse_estimate_text(text: str) -> tuple[Optional[float], Optional[str]]:
    """Return (total_amount_eur, iso_date). Prefers an amount on a 'total' line, else the largest."""
    amount: Optional[float] = None
    # 1) an amount on a "total" line
    for line in _TOTAL_LINE_RE.finditer(text):
        m = _AMOUNT_RE.search(line.group(0)) or re.search(r"(\d[\d\s.,]*\d)", line.group(0))
        if m:
            amount = _to_float(m.group(1))
            if amount is not None:
                break
    # 2) otherwise the largest amount followed by EUR / €
    if amount is None:
        found = [_to_float(m.group(1)) for m in _AMOUNT_RE.finditer(text)]
        found = [v for v in found if v is not None]
        amount = max(found) if found else None
    dm = _DATE_RE.search(text)
    return amount, (dm.group(1) if dm else None)


_FOREIGN_CCY_RE = re.compile(r"\b(USD|GBP|CHF|MAD|DHS?)\b|[$£]", re.IGNORECASE)


def detect_foreign_currency(text: str) -> Optional[str]:
    """Return the foreign currency marker if the document uses one and never mentions EUR."""
    if re.search(r"EUR|€", text, re.IGNORECASE):
        return None
    m = _FOREIGN_CCY_RE.search(text)
    return m.group(0).upper() if m else None


def estimate_agent(paths: list[Path], store: EvidenceStore) -> None:
    docs = [p for p in paths if p.suffix.lower() in TEXT_DOC_EXTENSIONS]
    for p in docs:
        if p.suffix.lower() == ".pdf":
            text = _read_pdf_text(p)
        else:
            text = p.read_text(encoding="utf-8", errors="replace")
        foreign = detect_foreign_currency(text)
        if foreign:  # never read a non-EUR amount as EUR
            store.error("extraction_failed", f"estimate in unsupported currency {foreign}: {p.name}", "estimate_agent")
            continue
        amount, doc_date = parse_estimate_text(text)
        if amount is None:
            store.error("extraction_failed", f"no amount found in {p.name}", "estimate_agent")
            continue
        store.add(Evidence(evidence_id="ev-estimate-amount", source="estimate", field="total_amount_eur",
                           value=amount, confidence=0.9, raw_ref=p.name))
        if doc_date:
            store.add(Evidence(evidence_id="ev-estimate-date", source="estimate", field="document_date",
                               value=doc_date, confidence=0.8, raw_ref=p.name))
        return  # one estimate per claim


def _read_pdf_text(path: Path) -> str:
    try:
        from pypdf import PdfReader  # optional dependency
        return "\n".join((pg.extract_text() or "") for pg in PdfReader(str(path)).pages)
    except Exception:
        return ""


# ------------------------------------------------------------------------ image
_ZONES = {"left": "side", "right": "side", "side": "side", "front": "front", "rear": "rear", "back": "rear"}
_DESC_ZONES = {"lateral": "side", "side": "side", "left": "side", "right": "side",
               "front": "front", "rear": "rear", "back": "rear",
               # French
               "avant": "front", "arriere": "rear", "cote": "side", "gauche": "side", "droite": "side"}


def _norm_tokens(text: str) -> list[str]:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.split(r"[^a-z]+", text)


def zone_from_name(name: str) -> Optional[str]:
    for token in _norm_tokens(name):
        if token in _ZONES:
            return _ZONES[token]
    return None


def zone_from_description(text: str) -> Optional[str]:
    for token in _norm_tokens(text):
        if token in _DESC_ZONES:
            return _DESC_ZONES[token]
    return None


def image_agent(paths: list[Path], store: EvidenceStore) -> None:
    """Minimal image analysis: presence, readability and damage zone from the file label.

    Placeholder for a VehiDE-based detector (same output evidence ids).
    """
    images = [p for p in paths if p.suffix.lower() in IMAGE_EXTENSIONS]
    if not images:
        return
    img = images[0]
    store.add(Evidence(evidence_id="ev-image-present", source="image", field="damage_photo_present",
                       value=True, confidence=0.95, raw_ref=img.name))
    zone = zone_from_name(img.name)
    if zone:
        store.add(Evidence(evidence_id="ev-image-damage-zone", source="image", field="damage_zone",
                           value=zone, confidence=0.6, raw_ref=img.name))
