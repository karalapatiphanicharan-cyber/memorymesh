"""Build citations from the Phase 6 evidence package only.

A citation is created from a retrieved, stored memory result; no citation is
ever synthesised, and a general conversation turn produces none.
"""

from __future__ import annotations

from typing import Any


def _snippet(item: dict[str, Any]) -> str:
    attribute = item.get("attribute") or ""
    value = item.get("value") or ""
    category = item.get("category") or ""
    parts = [part for part in (category, attribute) if part]
    prefix = " · ".join(parts)
    return f"{prefix}: {value}" if prefix else str(value)


def build_citations(evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    citations: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in evidence:
        memory_id = item.get("memory_id")
        if not memory_id or memory_id in seen:
            continue
        seen.add(memory_id)
        source = item.get("source") or {}
        citations.append(
            {
                "memory_id": memory_id,
                "subject": item.get("subject"),
                "category": item.get("category"),
                "attribute": item.get("attribute"),
                "value": item.get("value"),
                "status": item.get("status"),
                "validity": item.get("validity") or {},
                "source_text": source.get("source_text") if isinstance(source, dict) else None,
                "snippet": _snippet(item),
            }
        )
    return citations
