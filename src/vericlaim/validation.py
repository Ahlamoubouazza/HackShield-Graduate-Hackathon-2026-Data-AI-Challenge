"""Incoming-file validation. Never raises: failures become `invalid_input` errors."""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Optional

from pydantic import ValidationError

from .schemas import Claim, EvidenceStore, Policy

SUPPORTED_EXTENSIONS = {".svg", ".png", ".jpg", ".jpeg", ".txt", ".pdf"}
IMAGE_EXTENSIONS = {".svg", ".png", ".jpg", ".jpeg"}
TEXT_DOC_EXTENSIONS = {".txt", ".pdf"}


def parse_iso(value: str) -> Optional[date]:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def validate_claim(
    raw: dict[str, Any],
    policies: dict[str, Policy],
    base_dir: Path,
    store: EvidenceStore,
) -> tuple[Optional[Claim], Optional[Policy], list[Path]]:
    """Validate schema, policy link, dates and attachment files.

    Returns (claim, policy, usable_attachment_paths). Problems are recorded in `store.errors`.
    """
    try:
        claim = Claim.model_validate(raw)
    except ValidationError as exc:
        store.error("invalid_input", f"claim schema invalid: {exc.errors()[0]['loc']}", "validation")
        return None, None, []

    policy = policies.get(claim.policy_id)
    if policy is None:
        store.error("invalid_input", f"unknown policy_id {claim.policy_id}", "validation")

    if parse_iso(claim.incident.date) is None:
        store.error("invalid_input", f"incident date not ISO-8601: {claim.incident.date!r}", "validation")

    usable: list[Path] = []
    for ref in claim.attachments:
        path = (base_dir / ref).resolve()
        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            store.error("invalid_input", f"unsupported file type: {path.name}", "validation")
        elif not path.is_file():
            store.error("invalid_input", f"attachment not found: {ref}", "validation")
        elif path.stat().st_size == 0:
            store.error("low_quality", f"empty attachment: {path.name}", "validation")
        else:
            usable.append(path)
    return claim, policy, usable
