"""CLI formatting for manual list and search."""

from __future__ import annotations

from fault_desk.manuals.models import ManualDocument, ManualSearchHit


def format_manual_row(doc: ManualDocument) -> str:
    tag = doc.product_tag or ""
    imported = doc.imported_at.strftime("%Y-%m-%d")
    return f"{doc.id}\t{tag}\t{doc.page_count}\t{imported}\t{doc.title}"


def format_search_hit(hit: ManualSearchHit) -> str:
    tag = hit.product_tag or ""
    return f"{hit.manual_id}\tp{hit.page_number}\t{tag}\t{hit.title}\t{hit.snippet}"