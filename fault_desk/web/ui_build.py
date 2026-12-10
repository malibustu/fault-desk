"""Print which desk UI sources are loaded (support / debugging)."""

from __future__ import annotations

import sys
from pathlib import Path

import fault_desk
from fault_desk.web import layout


def print_ui_build_info() -> None:
    layout_path = Path(layout.__file__).resolve()
    css = layout_path.read_text(encoding="utf-8")
    evs = "evs-home-title" in css and "#0a1628" in css
    repo_guess = layout_path.parent.parent.parent

    print("=== Fault Desk UI build ===")
    print(f"package __version__: {fault_desk.__version__}")
    print(f"UI_THEME_LABEL:    {layout.UI_THEME_LABEL}")
    print(f"layout.py path:    {layout_path}")
    print(f"repo root (guess): {repo_guess}")
    print(f"evs dark theme:    {evs}")
    print(f"python:            {sys.executable}")
    print("sys.path (first entries):")
    for entry in sys.path[:8]:
        print(f"  {entry}")
    print("=== End ===")