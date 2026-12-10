"""Environment checks for Mac pilot and later VM (no cloud tokens)."""

from __future__ import annotations

import json
import shutil
import sys
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from enum import Enum
from pathlib import Path

from fault_desk.config import DeskConfig, _memory_gb_hint, platform_summary
from fault_desk.llm.ollama import OllamaError, list_model_names
from fault_desk.parsers.registry import list_parsers


class CheckLevel(str, Enum):
    OK = "ok"
    WARN = "warn"
    FAIL = "fail"


@dataclass(frozen=True)
class CheckResult:
    name: str
    level: CheckLevel
    detail: str


def recommended_llm_tier(ram_gb: int) -> str:
    if ram_gb >= 64:
        return "14B–32B quantised (Ollama); 70B only if idle"
    if ram_gb >= 36:
        return "14B Q4 primary; 8B fallback"
    if ram_gb >= 24:
        return "8B–14B Q4; avoid large log ingest while chatting"
    if ram_gb >= 16:
        return "7B–8B Q4; keep ticket log uploads modest"
    return "8B or smaller; prefer manual-only RAG until more RAM or server GPU"


def run_checks(cfg: DeskConfig) -> list[CheckResult]:
    results: list[CheckResult] = []
    py = sys.version_info
    if py < (3, 11):
        results.append(
            CheckResult("python", CheckLevel.FAIL, f"Need Python 3.11+; got {py.major}.{py.minor}")
        )
    else:
        results.append(CheckResult("python", CheckLevel.OK, platform_summary()))

    ram_gb = _memory_gb_hint()
    tier = recommended_llm_tier(ram_gb)
    level = CheckLevel.OK if ram_gb >= 16 else CheckLevel.WARN
    results.append(
        CheckResult(
            "memory",
            level,
            f"~{ram_gb} GB unified/RAM — suggested LLM: {tier}",
        )
    )

    for name, path in (
        ("data_root", cfg.data_root),
        ("archives_dir", cfg.archives_dir),
        ("manuals_dir", cfg.manuals_dir),
    ):
        results.append(_writable_check(name, path))

    results.append(_sqlite_check(cfg.db_path))
    results.append(
        CheckResult(
            "log_parsers",
            CheckLevel.OK,
            "Registered: " + ", ".join(list_parsers()),
        )
    )

    if cfg.postgres_dsn:
        results.append(
            CheckResult(
                "postgres",
                CheckLevel.WARN,
                "postgres_dsn set — connection test arrives in a later block",
            )
        )
    else:
        results.append(
            CheckResult(
                "postgres",
                CheckLevel.OK,
                "Using SQLite at db_path; set postgres_dsn on the server when ready",
            )
        )

    if cfg.offline:
        results.append(
            CheckResult("ollama", CheckLevel.OK, "OFFLINE: skipped Ollama HTTP check")
        )
    else:
        results.extend(_ollama_checks(cfg))

    return results


def _writable_check(name: str, path: Path) -> CheckResult:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".doctor_write"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        return CheckResult(name, CheckLevel.FAIL, str(exc))
    return CheckResult(name, CheckLevel.OK, str(path))


def _sqlite_check(db_path: Path) -> CheckResult:
    try:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        db_path.touch(exist_ok=True)
    except OSError as exc:
        return CheckResult("sqlite", CheckLevel.FAIL, str(exc))
    return CheckResult("sqlite", CheckLevel.OK, str(db_path))


def _ollama_checks(cfg: DeskConfig) -> list[CheckResult]:
    host = cfg.ollama_host
    try:
        names = list_model_names(host, timeout_s=3.0)
    except OllamaError as exc:
        return [
            CheckResult(
                "ollama",
                CheckLevel.WARN,
                str(exc),
            )
        ]
    results = [
        CheckResult("ollama", CheckLevel.OK, f"Reachable at {host} ({len(names)} model(s))"),
    ]
    if cfg.ollama_model in names:
        results.append(
            CheckResult(
                "ollama_model",
                CheckLevel.OK,
                f"Configured model {cfg.ollama_model!r} is available",
            )
        )
    else:
        sample = ", ".join(names[:6]) if names else "(no models — run ollama pull)"
        results.append(
            CheckResult(
                "ollama_model",
                CheckLevel.WARN,
                f"fault-desk.json ollama_model={cfg.ollama_model!r} not in ollama list. "
                f"Pick one of: {sample}",
            )
        )
    embed_model = cfg.ollama_embed_model
    if embed_model in names:
        results.append(
            CheckResult(
                "ollama_embed_model",
                CheckLevel.OK,
                f"Embedding model {embed_model!r} is available for manual semantic search",
            )
        )
    else:
        results.append(
            CheckResult(
                "ollama_embed_model",
                CheckLevel.WARN,
                f"fault-desk.json ollama_embed_model={embed_model!r} not in ollama list "
                f"(run: ollama pull {embed_model})",
            )
        )
    return results


def overall_exit_code(results: list[CheckResult]) -> int:
    if any(r.level == CheckLevel.FAIL for r in results):
        return 1
    if any(r.level == CheckLevel.WARN for r in results):
        return 0
    return 0


def format_report(results: list[CheckResult]) -> str:
    lines = ["fault_desk doctor", ""]
    for item in results:
        lines.append(f"  [{item.level.value.upper():4}] {item.name}: {item.detail}")
    fails = sum(1 for r in results if r.level == CheckLevel.FAIL)
    warns = sum(1 for r in results if r.level == CheckLevel.WARN)
    lines.append("")
    lines.append(f"Summary: {fails} fail, {warns} warn, token-free local inference path assumed.")
    return "\n".join(lines)


def format_json(results: list[CheckResult]) -> str:
    return json.dumps([asdict(r) for r in results], indent=2)