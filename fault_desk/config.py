"""Paths and settings for Mac pilot and later VM migration."""

from __future__ import annotations

import json
import platform
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from fault_desk.products import DEFAULT_PRODUCT_TAGS, parse_product_tags


class ConfigError(Exception):
    """Config is missing or invalid."""


@dataclass(frozen=True)
class DeskConfig:
    """On-disk layout under one data root."""

    data_root: Path
    ollama_host: str = "http://127.0.0.1:11434"
    sqlite_path: Path | None = None
    postgres_dsn: str | None = None
    offline: bool = False
    servicenow_inc_url_template: str | None = None
    ollama_model: str = "llama3.1:8b"
    llm_provider: str = "ollama"
    gemini_model: str = "gemini-2.0-flash"
    desk_ref_prefix: str = "FD"
    admin_secret: str | None = None
    product_tags: tuple[str, ...] = DEFAULT_PRODUCT_TAGS
    config_file: Path | None = None

    @property
    def archives_dir(self) -> Path:
        return self.data_root / "archives"

    @property
    def manuals_dir(self) -> Path:
        return self.data_root / "manuals"

    @property
    def db_path(self) -> Path:
        if self.sqlite_path is not None:
            return self.sqlite_path
        return self.data_root / "desk.sqlite3"


def default_config_path() -> Path:
    return Path.cwd() / "fault-desk.json"


def absolute_path(raw: str | Path) -> Path:
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    return path.resolve()


def platform_summary() -> str:
    mem_gb = _memory_gb_hint()
    return f"{platform.system()} {platform.machine()} Python {sys.version_info.major}.{sys.version_info.minor}; ~{mem_gb} GB RAM (hint)"


def _memory_gb_hint() -> int:
    try:
        if platform.system() == "Darwin":
            pages = int(
                subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip()
            )
            return max(1, round(pages / (1024**3)))
        with Path("/proc/meminfo").open(encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("MemTotal:"):
                    kb = int(line.split()[1])
                    return max(1, round(kb / (1024**2)))
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return 0


@dataclass
class _ConfigFile:
    data_root: str = "data"
    ollama_host: str = "http://127.0.0.1:11434"
    postgres_dsn: str | None = None
    offline: bool = False
    servicenow_inc_url_template: str | None = None
    ollama_model: str = "llama3.1:8b"
    llm_provider: str = "ollama"
    gemini_model: str = "gemini-2.0-flash"
    desk_ref_prefix: str = "FD"
    admin_secret: str | None = None


def load_config(path: Path | None = None) -> DeskConfig:
    cfg_path = absolute_path(path or default_config_path())
    if not cfg_path.is_file():
        raise ConfigError(f"Missing {cfg_path}. Run: python3 -m fault_desk init")
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"{cfg_path} is not valid JSON.") from exc
    extra_admin = raw.get("admin_secret")
    parsed = _ConfigFile(**{k: v for k, v in raw.items() if k in _ConfigFile.__dataclass_fields__})
    data_root = absolute_path(parsed.data_root)
    admin_secret = extra_admin.strip() if isinstance(extra_admin, str) and extra_admin.strip() else None
    return DeskConfig(
        data_root=data_root,
        ollama_host=parsed.ollama_host.rstrip("/"),
        postgres_dsn=parsed.postgres_dsn,
        offline=bool(parsed.offline),
        servicenow_inc_url_template=parsed.servicenow_inc_url_template,
        ollama_model=parsed.ollama_model,
        llm_provider=(raw.get("llm_provider") or parsed.llm_provider or "ollama").strip().lower(),
        gemini_model=(raw.get("gemini_model") or parsed.gemini_model or "gemini-2.0-flash").strip(),
        desk_ref_prefix=(parsed.desk_ref_prefix or "FD").strip().upper() or "FD",
        admin_secret=admin_secret,
        product_tags=parse_product_tags(raw.get("product_tags")),
        config_file=cfg_path,
    )


def init_workspace(path: Path | None = None) -> DeskConfig:
    cfg_path = absolute_path(path or default_config_path())
    data_root = absolute_path("data")
    if cfg_path.is_file():
        return load_config(cfg_path)
    payload = {
        "data_root": str(data_root),
        "ollama_host": "http://127.0.0.1:11434",
        "postgres_dsn": None,
        "offline": False,
        "servicenow_inc_url_template": "https://example.service-now.com/nav_to.do?uri=incident.do?sys_id={sys_id}",
        "ollama_model": "llama3.1:8b",
        "llm_provider": "ollama",
        "gemini_model": "gemini-2.0-flash",
        "desk_ref_prefix": "FD",
        "admin_secret": None,
        "product_tags": list(parse_product_tags(None)),
    }
    cfg_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    cfg = load_config(cfg_path)
    ensure_data_dirs(cfg)
    return cfg


def ensure_data_dirs(cfg: DeskConfig) -> None:
    for folder in (cfg.data_root, cfg.archives_dir, cfg.manuals_dir):
        folder.mkdir(parents=True, exist_ok=True)