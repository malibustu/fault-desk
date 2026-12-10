"""Dashboard-style HTML fragments (stat cards, panels, hero)."""

from __future__ import annotations

import html


def evs_home_header(*, title: str, subtitle: str) -> str:
    return f"""<header class="evs-home-head">
  <h1 class="evs-home-title">{html.escape(title)}</h1>
  <p class="evs-home-lead">{html.escape(subtitle)}</p>
</header>"""


def dash_rule() -> str:
    return '<hr class="dash-rule" aria-hidden="true" />'


def guide_list(items: list[tuple[str, str]]) -> str:
    rows: list[str] = []
    for label, text in items:
        rows.append(f"<li><strong>{html.escape(label)}</strong> — {text}</li>")
    return f'<ul class="guide-list">{"".join(rows)}</ul>'


def page_hero(*, eyebrow: str, title: str, subtitle: str) -> str:
    return f"""<header class="dash-hero">
  <p class="dash-eyebrow">{html.escape(eyebrow)}</p>
  <h1 class="dash-title">{html.escape(title)}</h1>
  <p class="dash-subtitle">{html.escape(subtitle)}</p>
</header>"""


def stat_card(*, label: str, value: str, detail: str = "", href: str | None = None) -> str:
    detail_line = f'<p class="stat-detail">{html.escape(detail)}</p>' if detail else ""
    inner = f"""<p class="stat-label">{html.escape(label)}</p>
  <p class="stat-value">{html.escape(value)}</p>
  {detail_line}"""
    if href:
        return f'<a class="stat-card stat-card-link" href="{html.escape(href)}">{inner}</a>'
    return f'<div class="stat-card">{inner}</div>'


def dash_panel(*, title: str, body: str, footer: str = "") -> str:
    foot = f'<footer class="panel-foot">{footer}</footer>' if footer else ""
    return f"""<section class="dash-panel">
  <div class="panel-head"><h2 class="panel-title">{html.escape(title)}</h2></div>
  <div class="panel-body">{body}</div>
  {foot}
</section>"""


def action_tile(*, title: str, description: str, href: str, button: str) -> str:
    return f"""<a class="action-tile" href="{html.escape(href)}">
  <h3 class="action-tile-title">{html.escape(title)}</h3>
  <p class="action-tile-desc">{html.escape(description)}</p>
  <span class="action-tile-btn">{html.escape(button)} →</span>
</a>"""


def status_pill(status: str) -> str:
    key = status.lower().replace(" ", "_")
    return f'<span class="status-pill status-{html.escape(key)}">{html.escape(status)}</span>'