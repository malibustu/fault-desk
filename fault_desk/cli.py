"""CLI for init, doctor, and ticket stubs."""

from __future__ import annotations

import argparse
import sys

from fault_desk.archives.store import ArchiveStore
from fault_desk.parsers.index_store import LogEventStore
from fault_desk.config import ConfigError, absolute_path, init_workspace, load_config
from fault_desk.doctor import format_json, format_report, overall_exit_code, run_checks
from fault_desk.tickets.display import format_ticket_list_row, format_ticket_show
from fault_desk.tickets.models import TicketId
from fault_desk.tickets.resolve import resolve_ticket_id
from fault_desk.manuals.display import format_manual_row, format_search_hit
from fault_desk.manuals.extract import ManualExtractError
from fault_desk.manuals.bulk_import import collect_pdf_paths, format_bulk_report, import_pdf_paths
from fault_desk.manuals.embed_index import (
    embedding_stats,
    ensure_embedding_schema,
    index_all_manuals,
    index_manual,
    try_index_manual,
)
from fault_desk.llm.ollama_embed import OllamaEmbedError
from fault_desk.products import normalize_product_tag
from fault_desk.manuals.store import ManualStore
from fault_desk.asks.store import AskStore
from fault_desk.rag.ask import AskError, answer_to_json, ask_manual_library, ask_ticket, format_answer_human
from fault_desk.servicenow_work_note import format_work_note
from fault_desk.tickets.store import TicketStore
from fault_desk.vendor.http import serve_vendor
from fault_desk.web.server import serve_desk


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m fault_desk",
        description="Offline fault desk — tickets, manuals, evidence (local).",
    )
    parser.add_argument("--config", default="fault-desk.json", help="Path to fault-desk.json")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="Create data dirs and default config")
    doc = sub.add_parser("doctor", help="Check Mac/VM readiness (Ollama optional)")
    doc.add_argument("--json", action="store_true", help="Machine-readable output")

    ticket = sub.add_parser("ticket", help="Ticket helpers (stub)")
    ticket_sub = ticket.add_subparsers(dest="ticket_cmd", required=True)
    create = ticket_sub.add_parser("create", help="Create a ticket")
    create.add_argument("title")
    create.add_argument("--inc", dest="servicenow_inc", help="ServiceNow INC number")
    create.add_argument("--sys-id", dest="servicenow_sys_id", help="ServiceNow sys_id")

    attach = ticket_sub.add_parser("attach", help="Attach a file to a ticket")
    attach.add_argument("ticket_id")
    attach.add_argument("file")
    attach.add_argument("--product", dest="product_tag", help="e.g. xt_via, live_production")

    ticket_sub.add_parser("list", help="List tickets (newest first)")
    show = ticket_sub.add_parser("show", help="Show one ticket and its archives")
    show.add_argument("ticket_id")
    ask = ticket_sub.add_parser("ask", help="Ask using ticket logs + manual library (Ollama)")
    ask.add_argument("ticket_id")
    ask.add_argument("question")
    ask.add_argument("--json", action="store_true", help="Print validated JSON only")
    ask.add_argument(
        "--work-note",
        action="store_true",
        help="After the answer, print ServiceNow paste block",
    )
    note = ticket_sub.add_parser("work-note", help="Print ServiceNow work note from saved ask")
    note.add_argument("ticket_id")
    note.add_argument("--ask-id", dest="ask_id", help="Specific saved ask (default: latest)")
    note.add_argument("--list", action="store_true", help="List saved asks for this ticket")
    reindex = ticket_sub.add_parser(
        "reindex",
        help="Rebuild log parser index for all archives on a ticket",
    )
    reindex.add_argument("ticket_id")
    share = ticket_sub.add_parser("share", help="Create vendor read-only link token")
    share.add_argument("ticket_id")
    share.add_argument("--port", type=int, default=8765, help="Port for suggested URL")

    desk_srv = sub.add_parser("desk", help="Engineering web UI (local browser)")
    desk_srv.add_argument("--host", default="127.0.0.1", help="Bind address (127.0.0.1 only by default)")
    desk_srv.add_argument("--port", type=int, default=8780)
    desk_srv.add_argument(
        "--print-ui-build",
        action="store_true",
        help="Show which layout.py is loaded, then exit (use before make run if UI looks wrong)",
    )

    srv = sub.add_parser("serve", help="Vendor read-only HTTP server")
    srv.add_argument("--host", default="127.0.0.1", help="Bind address (127.0.0.1 only by default)")
    srv.add_argument("--port", type=int, default=8765)

    manual = sub.add_parser("manual", help="PDF manual library")
    manual_sub = manual.add_subparsers(dest="manual_cmd", required=True)
    imp = manual_sub.add_parser("import", help="Import one PDF into the library")
    imp.add_argument("pdf")
    imp.add_argument("--product", dest="product_tag", help="e.g. xt_via, live_production")
    imp.add_argument("--title", help="Override title (default: PDF metadata or file name)")
    imp_dir = manual_sub.add_parser("import-dir", help="Bulk-import PDFs from a folder")
    imp_dir.add_argument("directory", help="Folder containing .pdf files")
    imp_dir.add_argument("--product", dest="product_tag", required=True, help="Product tag for all")
    imp_dir.add_argument(
        "--recursive",
        action="store_true",
        help="Include PDFs in subfolders",
    )
    tag = manual_sub.add_parser("set-product", help="Change a manual's product tag")
    tag.add_argument("manual_id")
    tag.add_argument("--product", dest="product_tag", required=True)
    manual_sub.add_parser("list", help="List imported manuals")
    srch = manual_sub.add_parser("search", help="Full-text search manuals (FTS5)")
    srch.add_argument("query")
    srch.add_argument("--product", dest="product_tag", help="Filter by product tag")
    srch.add_argument("--limit", type=int, default=20)
    lib_ask = manual_sub.add_parser("ask", help="Ask across the manual library (no ticket)")
    lib_ask.add_argument("question")
    lib_ask.add_argument("--product", dest="product_tag", help="Limit search to one product tag")
    lib_ask.add_argument("--json", action="store_true", help="Print validated JSON only")
    manual_sub.add_parser("embed-all", help="Build semantic embeddings for all manuals (Ollama)")
    emb_one = manual_sub.add_parser("embed", help="Embed one manual by id")
    emb_one.add_argument("manual_id")
    manual_sub.add_parser("embed-status", help="Show embedding index counts")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config_path = absolute_path(args.config)

    if args.command == "init":
        cfg = init_workspace(config_path)
        print(f"Initialized {config_path} → data root {cfg.data_root}")
        return 0

    try:
        cfg = load_config(config_path)
    except ConfigError as exc:
        print(f"fault_desk: {exc}", file=sys.stderr)
        return 1

    if args.command == "doctor":
        results = run_checks(cfg)
        print(format_json(results) if args.json else format_report(results))
        return overall_exit_code(results)

    if args.command == "ticket":
        return _ticket_command(cfg, args)
    if args.command == "manual":
        return _manual_command(cfg, args)
    if args.command == "desk":
        if getattr(args, "print_ui_build", False):
            from fault_desk.web.ui_build import print_ui_build_info

            print_ui_build_info()
            return 0
        if args.port < 1 or args.port > 65535:
            print("fault_desk: --port must be from 1 to 65535.", file=sys.stderr)
            return 1
        serve_desk(cfg, host=args.host, port=args.port)
        return 0
    if args.command == "serve":
        if args.port < 1 or args.port > 65535:
            print("fault_desk: --port must be from 1 to 65535.", file=sys.stderr)
            return 1
        serve_vendor(cfg, host=args.host, port=args.port)
        return 0
    return 1


def _ticket_command(cfg, args) -> int:
    tickets = TicketStore(cfg.db_path, desk_ref_prefix=cfg.desk_ref_prefix)
    archives = ArchiveStore(cfg.db_path, cfg.archives_dir)
    try:
        if args.ticket_cmd == "create":
            ticket = tickets.create(
                args.title,
                servicenow_inc=args.servicenow_inc,
                servicenow_sys_id=args.servicenow_sys_id,
            )
            print(
                f"{ticket.desk_ref}\t{ticket.id}\t{ticket.title}\t{ticket.status.value}",
            )
            return 0
        if args.ticket_cmd == "attach":
            tid = _require_ticket(tickets, args.ticket_id, cfg.desk_ref_prefix)
            if tid is None:
                return 1
            record = archives.register_file(
                tid,
                absolute_path(args.file),
                product_tag=args.product_tag,
            )
            print(f"{record.id}\t{record.sha256[:12]}…\t{record.byte_size} bytes")
            log_index = LogEventStore(cfg.db_path)
            try:
                summary = log_index.index_archive(record, product_tags=cfg.product_tags)
            finally:
                log_index.close()
            if summary.event_count:
                print(
                    f"parsed_events\t{summary.event_count}\tparser\t{summary.parser_name}",
                    file=sys.stderr,
                )
            return 0
        if args.ticket_cmd == "list":
            rows = tickets.list_all()
            if rows:
                print("desk_ref\tid\tstatus\tcreated\tinc\ttitle")
            for ticket in rows:
                print(format_ticket_list_row(ticket))
            return 0
        if args.ticket_cmd == "show":
            tid = _require_ticket(tickets, args.ticket_id, cfg.desk_ref_prefix)
            if tid is None:
                return 1
            ticket = tickets.get(tid)
            assert ticket is not None
            attached = archives.list_for_ticket(tid)
            log_index = LogEventStore(cfg.db_path)
            try:
                counts = {str(r.id): log_index.event_count(str(r.id)) for r in attached}
            finally:
                log_index.close()
            print(format_ticket_show(ticket, attached, cfg, parsed_event_counts=counts))
            return 0
        if args.ticket_cmd == "ask":
            tid = _require_ticket(tickets, args.ticket_id, cfg.desk_ref_prefix)
            if tid is None:
                return 1
            manuals = ManualStore(cfg.db_path, cfg.manuals_dir)
            try:
                answer, chunks = ask_ticket(
                    cfg,
                    tid,
                    args.question,
                    manual_store=manuals,
                    archive_store=archives,
                )
            except AskError as exc:
                print(f"fault_desk: {exc}", file=sys.stderr)
                return 1
            finally:
                manuals.close()
            asks = AskStore(cfg.db_path)
            try:
                record = asks.save(tid, answer)
            finally:
                asks.close()
            if args.json:
                print(answer_to_json(answer))
            else:
                print(format_answer_human(answer, chunks))
            if args.work_note:
                ticket = tickets.get(tid)
                assert ticket is not None
                print("")
                print(format_work_note(ticket, answer, cfg))
            print(f"saved_ask_id\t{record.id}", file=sys.stderr)
            return 0
        if args.ticket_cmd == "work-note":
            tid = _require_ticket(tickets, args.ticket_id, cfg.desk_ref_prefix)
            if tid is None:
                return 1
            ticket = tickets.get(tid)
            assert ticket is not None
            store = AskStore(cfg.db_path)
            try:
                if args.list:
                    rows = store.list_for_ticket(tid)
                    if rows:
                        print("ask_id\tcreated\tquestion")
                    for row in rows:
                        created = row.created_at.strftime("%Y-%m-%d %H:%M UTC")
                        q = row.question if len(row.question) <= 60 else row.question[:57] + "..."
                        print(f"{row.id}\t{created}\t{q}")
                    return 0
                if args.ask_id:
                    record = store.get(args.ask_id)
                    if record is None or record.ticket_id != tid:
                        print("fault_desk: unknown ask for this ticket", file=sys.stderr)
                        return 1
                else:
                    records = store.list_for_ticket(tid)
                    if not records:
                        print(
                            "fault_desk: no saved asks; run ticket ask first",
                            file=sys.stderr,
                        )
                        return 1
                    record = records[0]
                print(format_work_note(ticket, record.answer, cfg))
            finally:
                store.close()
            return 0
        if args.ticket_cmd == "reindex":
            tid = _require_ticket(tickets, args.ticket_id, cfg.desk_ref_prefix)
            if tid is None:
                return 1
            attached = archives.list_for_ticket(tid)
            log_index = LogEventStore(cfg.db_path)
            try:
                total_events = 0
                for record in attached:
                    summary = log_index.index_archive(record, product_tags=cfg.product_tags)
                    total_events += summary.event_count
            finally:
                log_index.close()
            print(f"reindexed_archives\t{len(attached)}\tevents\t{total_events}")
            return 0
        if args.ticket_cmd == "share":
            tid = _require_ticket(tickets, args.ticket_id, cfg.desk_ref_prefix)
            if tid is None:
                return 1
            token = tickets.ensure_vendor_token(tid)
            host = "127.0.0.1"
            print(f"vendor_token\t{token}")
            print(f"vendor_url\thttp://{host}:{args.port}/v/{token}/")
            print("Start: python3 -m fault_desk serve  (then open vendor_url)")
            return 0
    finally:
        tickets.close()
        archives.close()
    return 1


def _require_ticket(
    tickets: TicketStore,
    user_input: str,
    desk_ref_prefix: str,
) -> TicketId | None:
    ticket_id = resolve_ticket_id(tickets, user_input)
    if ticket_id is not None:
        return ticket_id
    print(
        "fault_desk: unknown ticket "
        f"{user_input!r} (hex id or desk ref e.g. {desk_ref_prefix}-2026-0001)",
        file=sys.stderr,
    )
    return None


def _manual_command(cfg, args) -> int:
    store = ManualStore(cfg.db_path, cfg.manuals_dir)
    try:
        if args.manual_cmd == "import":
            try:
                doc = store.import_pdf(
                    absolute_path(args.pdf),
                    title=args.title,
                    product_tag=args.product_tag,
                )
            except (FileNotFoundError, ManualExtractError) as exc:
                print(f"fault_desk: {exc}", file=sys.stderr)
                return 1
            print(f"{doc.id}\t{doc.page_count} pages\t{doc.title}")
            embedded = try_index_manual(cfg, store, doc.id)
            if embedded:
                print(f"embedded_pages\t{embedded}")
            return 0
        if args.manual_cmd == "import-dir":
            try:
                paths = collect_pdf_paths(
                    absolute_path(args.directory),
                    recursive=bool(args.recursive),
                )
            except FileNotFoundError as exc:
                print(f"fault_desk: {exc}", file=sys.stderr)
                return 1
            if not paths:
                print("fault_desk: no PDF files found", file=sys.stderr)
                return 1
            report = import_pdf_paths(
                store,
                paths,
                product_tag=args.product_tag,
            )
            print(format_bulk_report(report))
            for row in report.rows:
                if row.ok and row.manual_id:
                    embedded = try_index_manual(cfg, store, row.manual_id)
                    if embedded:
                        print(f"embedded\t{row.manual_id}\t{embedded}")
            return 0 if report.fail_count == 0 else 1
        if args.manual_cmd == "set-product":
            tag_value = normalize_product_tag(args.product_tag)
            updated = store.update_product_tag(args.manual_id, tag_value)
            if updated is None:
                print(f"fault_desk: unknown manual {args.manual_id}", file=sys.stderr)
                return 1
            print(f"{updated.id}\t{updated.product_tag}\t{updated.title}")
            return 0
        if args.manual_cmd == "list":
            docs = store.list_documents()
            if docs:
                print("id\tproduct\tpages\timported\ttitle")
            for doc in docs:
                print(format_manual_row(doc))
            return 0
        if args.manual_cmd == "search":
            hits = store.search(
                args.query,
                product_tag=args.product_tag,
                limit=max(1, args.limit),
            )
            if hits:
                print("manual_id\tpage\tproduct\ttitle\tsnippet")
            for hit in hits:
                print(format_search_hit(hit))
            return 0
        if args.manual_cmd == "embed-status":
            ensure_embedding_schema(store._conn)  # noqa: SLF001
            pages, manuals = embedding_stats(store._conn)  # noqa: SLF001
            print(f"embed_pages\t{pages}")
            print(f"embed_manuals\t{manuals}")
            print(f"embed_model\t{cfg.ollama_embed_model}")
            return 0
        if args.manual_cmd == "embed-all":
            try:
                manual_count, page_count = index_all_manuals(cfg, store)
            except OllamaEmbedError as exc:
                print(f"fault_desk: {exc}", file=sys.stderr)
                return 1
            print(f"embedded_manuals\t{manual_count}")
            print(f"embedded_pages\t{page_count}")
            return 0
        if args.manual_cmd == "embed":
            try:
                pages = index_manual(
                    store,
                    args.manual_id,
                    host=cfg.ollama_host,
                    model=cfg.ollama_embed_model,
                )
            except OllamaEmbedError as exc:
                print(f"fault_desk: {exc}", file=sys.stderr)
                return 1
            if pages == 0:
                print(f"fault_desk: no pages for manual {args.manual_id}", file=sys.stderr)
                return 1
            print(f"embedded_pages\t{pages}")
            return 0
        if args.manual_cmd == "ask":
            try:
                answer, chunks = ask_manual_library(
                    cfg,
                    args.question,
                    manual_store=store,
                    product_tag=args.product_tag,
                )
            except AskError as exc:
                print(f"fault_desk: {exc}", file=sys.stderr)
                return 1
            if args.json:
                print(answer_to_json(answer))
            else:
                print(format_answer_human(answer, chunks))
            return 0
    finally:
        store.close()
    return 1