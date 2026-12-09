"""Import many PDF manuals in one operation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from fault_desk.manuals.extract import ManualExtractError
from fault_desk.manuals.store import ManualStore


@dataclass(frozen=True)
class ImportRow:
    source_name: str
    ok: bool
    title: str | None = None
    manual_id: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class BulkImportReport:
    rows: tuple[ImportRow, ...]

    @property
    def ok_count(self) -> int:
        return sum(1 for row in self.rows if row.ok)

    @property
    def fail_count(self) -> int:
        return sum(1 for row in self.rows if not row.ok)


def collect_pdf_paths(directory: Path, *, recursive: bool) -> list[Path]:
    if not directory.is_dir():
        raise FileNotFoundError(f"Not a directory: {directory}")
    paths: list[Path] = []
    if recursive:
        for path in directory.rglob("*"):
            if path.is_file() and path.suffix.lower() == ".pdf":
                paths.append(path)
    else:
        for path in directory.iterdir():
            if path.is_file() and path.suffix.lower() == ".pdf":
                paths.append(path)
    return sorted(paths)


def import_pdf_paths(
    store: ManualStore,
    paths: list[Path],
    *,
    product_tag: str | None,
    title: str | None = None,
) -> BulkImportReport:
    rows: list[ImportRow] = []
    for path in paths:
        rows.append(_import_one(store, path, product_tag=product_tag, title=title))
    return BulkImportReport(rows=tuple(rows))


def import_uploaded_bytes(
    store: ManualStore,
    uploads: list[tuple[str, bytes]],
    *,
    product_tag: str | None,
) -> BulkImportReport:
    import tempfile

    rows: list[ImportRow] = []
    for filename, data in uploads:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / Path(filename).name
            path.write_bytes(data)
            rows.append(_import_one(store, path, product_tag=product_tag, title=None))
    return BulkImportReport(rows=tuple(rows))


def _import_one(
    store: ManualStore,
    path: Path,
    *,
    product_tag: str | None,
    title: str | None,
) -> ImportRow:
    name = path.name
    try:
        doc = store.import_pdf(path, product_tag=product_tag, title=title)
    except (FileNotFoundError, ManualExtractError, OSError) as exc:
        return ImportRow(source_name=name, ok=False, error=str(exc))
    return ImportRow(
        source_name=name,
        ok=True,
        title=doc.title,
        manual_id=doc.id,
    )


def format_bulk_report(report: BulkImportReport) -> str:
    lines = [f"imported\t{report.ok_count}\tfailed\t{report.fail_count}"]
    for row in report.rows:
        if row.ok:
            lines.append(f"ok\t{row.source_name}\t{row.title}\t{row.manual_id}")
        else:
            lines.append(f"fail\t{row.source_name}\t{row.error}")
    return "\n".join(lines)


def format_bulk_summary(report: BulkImportReport, *, max_detail: int = 8) -> str:
    if not report.rows:
        return "No PDF files found."
    parts = [f"Imported {report.ok_count} manual(s), {report.fail_count} failed."]
    shown = 0
    for row in report.rows:
        if not row.ok and shown < max_detail:
            parts.append(f"  ✗ {row.source_name}: {row.error}")
            shown += 1
        elif row.ok and shown < max_detail:
            parts.append(f"  ✓ {row.title}")
            shown += 1
    if len(report.rows) > max_detail:
        parts.append(f"  … ({len(report.rows)} files total)")
    return "\n".join(parts)