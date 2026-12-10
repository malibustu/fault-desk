"""Shared HTML layout — server-rendered desk UI."""

from __future__ import annotations

import html

# Bumped when the desk chrome changes; printed at server start for support checks.
UI_THEME_LABEL = "evs-dark-v2"


def _expand_css(raw: str) -> str:
    # _BASE_CSS / _FONT_CSS use doubled braces in source; valid CSS needs single braces.
    return raw.replace("{{", "{").replace("}}", "}")


_FONT_CSS = """
@font-face {{
  font-family: "Gordita";
  src: url("/static/fonts/Gordita-Regular.woff2") format("woff2");
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}}
@font-face {{
  font-family: "Gordita";
  src: url("/static/fonts/Gordita-Medium.woff2") format("woff2");
  font-weight: 500;
  font-style: normal;
  font-display: swap;
}}
@font-face {{
  font-family: "Gordita";
  src: url("/static/fonts/Gordita-Bold.woff2") format("woff2");
  font-weight: 700;
  font-style: normal;
  font-display: swap;
}}
"""

_BASE_CSS = """
    :root {{
      --bg: #0a1628;
      --surface: #0f2139;
      --surface-raised: #132c4d;
      --text: #eef3fb;
      --muted: #8fa8c9;
      --border: #1e3a5f;
      --accent: #5eb0ff;
      --accent-hover: #3d9bef;
      --header: #071018;
      --sidebar-accent: #5eb0ff;
      --radius: 10px;
      --shadow: 0 4px 24px rgba(0, 0, 0, 0.25);
      --shadow-sm: 0 2px 12px rgba(0, 0, 0, 0.2);
      font-family: "Gordita", "Skydance Gordita", system-ui, -apple-system, sans-serif;
      line-height: 1.55;
      color: var(--text);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      background: var(--bg);
    }}
  .site-header {{
      background: var(--header);
      color: #f8fafc;
      padding: 0 1.5rem;
      box-shadow: var(--shadow);
    }}
  .site-header-inner {{
      max-width: 56rem;
      margin: 0 auto;
      display: flex;
      align-items: center;
      justify-content: space-between;
      min-height: 3.25rem;
      gap: 1rem;
    }}
  .brand {{
      font-weight: 600;
      font-size: 1.05rem;
      letter-spacing: 0.02em;
      color: #f8fafc;
      text-decoration: none;
    }}
  .site-nav {{
      display: flex;
      gap: 0.25rem;
    }}
  .site-nav a {{
      color: #cbd5e1;
      text-decoration: none;
      padding: 0.4rem 0.75rem;
      border-radius: 6px;
      font-size: 0.9rem;
    }}
  .site-nav a:hover {{ background: rgba(255,255,255,0.08); color: #fff; }}
  .site-nav a.active {{
      background: rgba(255,255,255,0.12);
      color: #fff;
      font-weight: 600;
    }}
  .shell {{
      max-width: 56rem;
      margin: 0 auto;
      padding: 1.5rem 1.25rem 2.5rem;
  }}
  .page-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      box-shadow: var(--shadow-sm);
      padding: 1.5rem 1.75rem;
  }}
  h1 {{
      font-size: 1.5rem;
      font-weight: 600;
      margin: 0 0 0.5rem;
      letter-spacing: -0.02em;
  }}
  h2 {{
      font-size: 1.05rem;
      font-weight: 600;
      margin: 1.5rem 0 0.65rem;
      color: var(--text);
  }}
  h2:first-of-type {{ margin-top: 0; }}
  p {{ margin: 0.5rem 0; }}
  .meta {{ color: var(--muted); font-size: 0.875rem; }}
  .flash {{
      background: rgba(94, 176, 255, 0.12);
      border: 1px solid rgba(94, 176, 255, 0.35);
      color: #c7e4ff;
      padding: 0.65rem 1rem;
      border-radius: var(--radius);
      margin-bottom: 1rem;
      font-size: 0.9rem;
  }}
  table.data {{
      width: 100%;
      border-collapse: collapse;
      font-size: 0.9rem;
      margin: 0.75rem 0;
  }}
  table.data th {{
      text-align: left;
      padding: 0.6rem 0.75rem;
      background: var(--surface-raised);
      border-bottom: 1px solid var(--border);
      font-weight: 600;
      color: var(--muted);
    font-size: 0.75rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }}
  table.data td {{
      padding: 0.65rem 0.75rem;
      border-bottom: 1px solid var(--border);
  }}
  table.data tr:hover td {{ background: rgba(255, 255, 255, 0.04); }}
  table.data a {{ color: var(--accent); text-decoration: none; font-weight: 500; }}
  table.data a:hover {{ text-decoration: underline; }}
  .form-panel {{
      background: var(--surface-raised);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 1rem 1.15rem;
      margin: 1rem 0;
    max-width: 32rem;
  }}
  section.evidence-preview {{
      margin: 1.25rem 0;
      padding: 1rem 1.15rem;
      background: var(--surface-raised);
      border: 1px solid var(--border);
      border-radius: var(--radius);
  }}
  section.evidence-preview h2 {{ margin-top: 0; font-size: 1.05rem; }}
  ol.evidence-preview-list {{ margin: 0.5rem 0 0; padding-left: 1.25rem; }}
  ol.evidence-preview-list li {{ margin: 0.45rem 0; }}
  label {{
      display: block;
      margin: 0.75rem 0 0.35rem;
      font-size: 0.8rem;
      font-weight: 600;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.03em;
  }}
  label:first-child {{ margin-top: 0; }}
  input[type=text], input[type=file], input[type=password], select, textarea {{
      width: 100%;
      padding: 0.5rem 0.65rem;
      border: 1px solid var(--border);
      border-radius: 6px;
      font: inherit;
      background: var(--bg);
      color: var(--text);
  }}
  input:focus, select:focus, textarea:focus {{
      outline: 2px solid rgba(94, 176, 255, 0.45);
      border-color: var(--accent);
  }}
  textarea {{ min-height: 5.5rem; resize: vertical; }}
  .btn {{
      display: inline-block;
      margin-top: 0.85rem;
      padding: 0.5rem 1.1rem;
      border-radius: 6px;
      font: inherit;
      font-weight: 600;
      font-size: 0.9rem;
      cursor: pointer;
      border: none;
      text-decoration: none;
  }}
  .btn-primary {{ background: var(--accent); color: #fff; }}
  .btn-primary:hover {{ background: var(--accent-hover); }}
  .btn-secondary {{
      background: transparent;
      color: var(--text);
      border: 1px solid var(--border);
  }}
  .btn-secondary:hover {{ background: rgba(255, 255, 255, 0.06); }}
  .toolbar {{ margin: 1rem 0; display: flex; gap: 0.5rem; flex-wrap: wrap; align-items: center; }}
  pre, .mono {{ font-family: ui-monospace, "Cascadia Code", monospace; font-size: 0.85rem; white-space: pre-wrap; }}
  .chat-turn {{
      margin: 1rem 0;
      padding: 1rem;
      background: var(--surface-raised);
      border: 1px solid var(--border);
      border-radius: var(--radius);
  }}
  .chat-q {{ margin: 0 0 0.65rem; }}
  .chat-a {{ margin: 0; }}
  .hyp-list {{ margin: 0.35rem 0 0; padding-left: 1.2rem; }}
  .cite {{ color: var(--muted); font-size: 0.8rem; margin-top: 0.25rem; }}
  .product-group {{
      margin: 1.25rem 0;
      padding-bottom: 0.75rem;
      border-bottom: 1px solid var(--border);
  }}
  .product-group:last-child {{ border-bottom: none; }}
  .manual-row {{ margin: 0.35rem 0; }}
  .manual-row a {{ color: var(--accent); font-weight: 500; text-decoration: none; }}
  .manual-row a:hover {{ text-decoration: underline; }}
  .reader {{
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 1.25rem 1.35rem;
      max-height: 36rem;
      overflow: auto;
      background: var(--bg);
      margin: 0.75rem 0;
      font-size: 0.95rem;
      line-height: 1.55;
  }}
  .reader p {{ margin: 0 0 0.85rem; }}
  .reader-heading {{
      margin: 1.1rem 0 0.45rem;
      font-size: 1rem;
      font-weight: 600;
      color: var(--text);
  }}
  .reader h2.reader-heading {{ font-size: 1.15rem; margin-top: 0; }}
  .reader-list {{
      margin: 0 0 0.85rem 1.1rem;
      padding: 0;
  }}
  .reader-list li {{ margin: 0.25rem 0; }}
  details.tag-accordion {{
      border: 1px solid var(--border);
      border-radius: var(--radius);
      margin: 0.5rem 0;
      background: var(--surface);
  }}
  details.tag-accordion summary {{
      cursor: pointer;
      padding: 0.75rem 1rem;
      font-weight: 600;
      list-style: disclosure closed;
  }}
  details.tag-accordion[open] summary {{
      border-bottom: 1px solid var(--border);
      background: var(--surface-raised);
  }}
  .tag-label {{ margin-right: 0.35rem; }}
  .tag-manual-list {{
      margin: 0;
      padding: 0.65rem 1rem 0.85rem 2rem;
      list-style: none;
  }}
  .reader mark {{
      background: #fef08a;
      padding: 0 0.15rem;
      border-radius: 2px;
  }}
  .in-doc-hits {{
      background: var(--surface-raised);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 0.75rem 1rem;
      margin: 0.75rem 0;
      font-size: 0.9rem;
  }}
  .tag-form {{ display: flex; gap: 0.35rem; align-items: center; flex-wrap: wrap; }}
  .tag-form select {{ max-width: 9rem; margin: 0; }}
  .tag-form button {{ margin-top: 0; padding: 0.35rem 0.6rem; font-size: 0.8rem; }}
  .page-nav {{ margin: 0.75rem 0; display: flex; gap: 1rem; }}
  .page-nav a {{ color: var(--accent); font-weight: 500; }}
  .site-footer {{
      max-width: 56rem;
      margin: 0 auto;
      padding: 0 1.25rem 1.5rem;
      font-size: 0.8rem;
      color: var(--muted);
    }}
  """

_DRAG_DROP_SCRIPT = """
<script>
(function () {
  let dragManualId = null;
  document.querySelectorAll(".sidebar-manual[draggable]").forEach(function (el) {
    el.addEventListener("dragstart", function (e) {
      dragManualId = el.getAttribute("data-manual-id");
      if (e.dataTransfer) {
        e.dataTransfer.setData("text/plain", dragManualId || "");
      }
    });
  });
  function submitMove(manualId, tagSlug) {
    if (!manualId || !tagSlug) return;
    var form = document.createElement("form");
    form.method = "POST";
    form.action = "/manuals/" + manualId + "/tag";
    var ret = document.createElement("input");
    ret.type = "hidden";
    ret.name = "return_to";
    ret.value = window.location.pathname + window.location.search;
    form.appendChild(ret);
    var tag = document.createElement("input");
    tag.type = "hidden";
    tag.name = "product_tag";
    tag.value = tagSlug === "uncategorised" ? "" : decodeURIComponent(tagSlug);
    form.appendChild(tag);
    document.body.appendChild(form);
    form.submit();
  }
  document.querySelectorAll(".tag-drop-zone").forEach(function (zone) {
    zone.addEventListener("dragover", function (e) {
      e.preventDefault();
      zone.classList.add("drag-over");
    });
    zone.addEventListener("dragleave", function () {
      zone.classList.remove("drag-over");
    });
    zone.addEventListener("drop", function (e) {
      e.preventDefault();
      zone.classList.remove("drag-over");
      var id = dragManualId || (e.dataTransfer && e.dataTransfer.getData("text/plain"));
      var slug = zone.getAttribute("data-tag-slug");
      submitMove(id, slug);
    });
  });
})();
</script>
"""


def page(
    title: str,
    body: str,
    *,
    nav: str = "support",
    message: str | None = None,
    sidebar: str | None = None,
) -> str:
    flash = ""
    if message:
        flash = f'<div class="flash" role="status">{html.escape(message)}</div>'
    if sidebar:
        return _sidebar_shell(title, body, flash, sidebar)
    return _legacy_shell(title, body, flash, nav)


def _sidebar_shell(title: str, body: str, flash: str, sidebar: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)} — Fault Desk</title>
  <style>
  {_expand_css(_FONT_CSS)}
  {_expand_css(_BASE_CSS)}
  .app-layout {{ display: flex; min-height: 100vh; background: var(--bg); }}
  .app-sidebar {{
      width: 16rem;
      flex-shrink: 0;
      background: var(--bg);
      color: #cbd5e1;
      padding: 1.25rem 0.85rem 2rem;
      overflow-y: auto;
      border-right: 1px solid var(--border);
  }}
  .app-main {{
      flex: 1;
      min-width: 0;
      display: flex;
      flex-direction: column;
      background: var(--bg);
  }}
  .app-main-inner {{
      flex: 1;
      max-width: 52rem;
      width: 100%;
      margin: 0 auto;
      padding: 1.5rem 2rem 2rem;
  }}
  .app-footer {{
      text-align: center;
      font-size: 0.78rem;
      color: var(--muted);
      padding: 0.75rem 1rem 1.25rem;
  }}
  .page-card.dash-page {{
      background: transparent;
      border: none;
      box-shadow: none;
      padding: 0;
  }}
  .evs-home-title {{
      margin: 0 0 0.65rem;
      font-size: 2.35rem;
      font-weight: 700;
      letter-spacing: -0.03em;
      line-height: 1.15;
  }}
  .evs-home-lead {{
      margin: 0 0 1.75rem;
      color: var(--muted);
      font-size: 0.95rem;
      max-width: 40rem;
      line-height: 1.6;
  }}
  .dash-rule {{
      border: none;
      border-top: 1px solid var(--border);
      margin: 1.75rem 0 1.35rem;
  }}
  .guide-list {{
      margin: 0 0 1.75rem;
      padding-left: 1.2rem;
      color: var(--muted);
      font-size: 0.92rem;
      line-height: 1.65;
  }}
  .guide-list a {{ color: var(--accent); text-decoration: none; }}
  .guide-list a:hover {{ text-decoration: underline; }}
  .guide-list strong {{ color: var(--text); font-weight: 600; }}
  .sidebar-brand {{
      display: block;
      color: #f8fafc;
      font-weight: 700;
      text-decoration: none;
      padding: 0.5rem 0.65rem 0.25rem;
      font-size: 1.1rem;
      letter-spacing: -0.02em;
  }}
  .sidebar-brand-sub {{
      display: none;
  }}
  .dash-hero {{ margin-bottom: 1.75rem; }}
  .dash-eyebrow {{
      margin: 0;
      font-size: 0.72rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--sidebar-accent);
  }}
  .dash-title {{
      margin: 0.35rem 0 0.25rem;
      font-size: 1.75rem;
      font-weight: 700;
      letter-spacing: -0.03em;
  }}
  .dash-subtitle {{ margin: 0; color: var(--muted); font-size: 0.95rem; max-width: 42rem; }}
  .stat-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr));
      gap: 1.5rem;
      margin-bottom: 0.5rem;
  }}
  .evs-stats .stat-card,
  .evs-stats .stat-card-link {{
      background: transparent;
      border: none;
      box-shadow: none;
      padding: 0;
      border-radius: 0;
  }}
  .stat-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 1.1rem 1.2rem;
      box-shadow: var(--shadow-sm);
  }}
  .stat-card-link {{
      text-decoration: none;
      color: inherit;
      transition: opacity 0.15s;
  }}
  .stat-card-link:hover {{ opacity: 0.85; }}
  .stat-label {{
      margin: 0;
      font-size: 0.72rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--muted);
  }}
  .stat-value {{
      margin: 0.35rem 0 0.15rem;
      font-size: 2.15rem;
      font-weight: 700;
      letter-spacing: -0.03em;
      line-height: 1.1;
  }}
  .evs-stats .stat-value {{ font-size: 2.5rem; }}
  .stat-detail {{ margin: 0; font-size: 0.8rem; color: var(--muted); }}
  .dash-columns {{
      display: grid;
      grid-template-columns: 1fr 1.6fr;
      gap: 1.25rem;
      align-items: start;
  }}
  @media (max-width: 900px) {{
    .dash-columns {{ grid-template-columns: 1fr; }}
    .app-sidebar {{ width: 14rem; }}
  }}
  .dash-panel {{
      background: transparent;
      border: none;
      border-radius: 0;
      box-shadow: none;
      overflow: visible;
  }}
  .panel-head {{
      padding: 0 0 0.65rem;
      border-bottom: none;
      background: transparent;
  }}
  .panel-title {{
      margin: 0;
      font-size: 0.95rem;
      font-weight: 600;
  }}
  .panel-body {{ padding: 0; }}
  .panel-foot {{
      padding: 0.75rem 0 0;
      border-top: none;
      background: transparent;
      font-size: 0.85rem;
      color: var(--muted);
  }}
  .action-tiles {{ display: flex; flex-direction: column; gap: 0.65rem; }}
  .action-tile {{
      display: block;
      padding: 1rem 1.1rem;
      border: 1px solid var(--border);
      border-radius: var(--radius);
      text-decoration: none;
      color: inherit;
      background: var(--surface-raised);
      transition: border-color 0.15s, background 0.15s;
  }}
  .action-tile:hover {{
      border-color: var(--accent);
      background: rgba(94, 176, 255, 0.08);
  }}
  .action-tile-title {{ margin: 0 0 0.25rem; font-size: 0.95rem; font-weight: 600; }}
  .action-tile-desc {{ margin: 0 0 0.5rem; font-size: 0.82rem; color: var(--muted); }}
  .action-tile-btn {{ font-size: 0.8rem; font-weight: 600; color: var(--accent); }}
  .status-pill {{
      display: inline-block;
      padding: 0.15rem 0.5rem;
      border-radius: 999px;
      font-size: 0.72rem;
      font-weight: 600;
      text-transform: lowercase;
  }}
  .status-open, .status-investigating {{ background: rgba(94, 176, 255, 0.2); color: #b8dcff; }}
  .status-waiting_vendor {{ background: rgba(251, 191, 36, 0.2); color: #fde68a; }}
  .status-closed {{ background: rgba(148, 163, 184, 0.2); color: #cbd5e1; }}
  .form-panel.dash-form {{ max-width: none; background: var(--surface-raised); }}
  .tag-page-list {{ list-style: none; margin: 0; padding: 0; }}
  .sidebar-item {{
      display: block;
      color: #cbd5e1;
      text-decoration: none;
      padding: 0.45rem 0.65rem;
      border-radius: 6px;
      font-size: 0.9rem;
      font-weight: 500;
  }}
  .sidebar-item:hover {{ background: rgba(255,255,255,0.06); color: #fff; }}
  .sidebar-item.active {{
      background: rgba(255, 255, 255, 0.12);
      color: #fff;
      border-radius: 8px;
  }}
  .sidebar-admin-link {{ margin-top: 1.25rem; font-size: 0.85rem; color: #94a3b8; }}
  .sidebar-manuals-root > summary {{ list-style: none; cursor: pointer; }}
  .sidebar-manuals-root > summary::-webkit-details-marker {{ display: none; }}
  .sidebar-manuals-inner {{ padding-left: 0.5rem; margin-bottom: 0.5rem; }}
  .sidebar-subitem {{
      display: block;
      color: #94a3b8;
      font-size: 0.82rem;
      padding: 0.25rem 0.65rem;
      text-decoration: none;
  }}
  .sidebar-subitem:hover {{ color: #fff; }}
  .sidebar-tag {{ margin: 0.35rem 0 0 0.35rem; }}
  .sidebar-tag summary {{ cursor: pointer; font-size: 0.82rem; color: #cbd5e1; padding: 0.2rem 0.4rem; }}
  .sidebar-tag summary.active .tag-link {{ color: #fff; font-weight: 600; }}
  .tag-link {{ color: #93c5fd; text-decoration: none; }}
  .sidebar-manual-list {{ list-style: none; margin: 0.25rem 0 0; padding: 0 0 0 0.85rem; }}
  .sidebar-manual {{ font-size: 0.8rem; margin: 0.15rem 0; }}
  .sidebar-manual a {{ color: #e2e8f0; text-decoration: none; }}
  .sidebar-manual.active a {{ color: #fef08a; font-weight: 600; }}
  .tag-drop-zone.drag-over {{ outline: 2px dashed #93c5fd; border-radius: 4px; }}
  .reader-layout {{ display: flex; gap: 1rem; align-items: flex-start; }}
  .reader-jump {{
      width: 6.5rem;
      flex-shrink: 0;
      position: sticky;
      top: 1rem;
      font-size: 0.8rem;
      max-height: 80vh;
      overflow-y: auto;
  }}
  .reader-jump a {{ display: block; color: var(--accent); text-decoration: none; padding: 0.15rem 0; }}
  .reader-scroll {{
      flex: 1;
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 1.25rem;
      max-height: 85vh;
      overflow-y: auto;
      background: var(--bg);
  }}
  .reader-page {{ margin-bottom: 2rem; padding-bottom: 1.5rem; border-bottom: 1px dashed var(--border); }}
  .reader-page-label {{ font-size: 0.75rem; text-transform: uppercase; color: var(--muted); margin: 0 0 0.75rem; }}
  .tag-form-prominent {{ max-width: none; background: var(--surface-raised); padding: 1rem; border-radius: var(--radius); border: 1px solid var(--border); }}
  .tag-form-inline {{ margin: 0.35rem 0; }}
  .tag-form-inline select {{ max-width: 8rem; width: auto; }}
  .manual-tag-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: 0.75rem; margin: 0.65rem 0 1rem; padding-bottom: 0.75rem; border-bottom: 1px solid var(--border); }}
  </style>
</head>
<body>
  <div class="app-layout">
    <aside class="app-sidebar">{sidebar}</aside>
    <div class="app-main">
      <div class="app-main-inner">
        {flash}
        <div class="page-card dash-page">{body}</div>
      </div>
      <footer class="app-footer">Local evidence desk · Ollama on your machine · offline-first · UI {UI_THEME_LABEL}</footer>
    </div>
  </div>
  {_DRAG_DROP_SCRIPT}
</body>
</html>"""


def _legacy_shell(title: str, body: str, flash: str, nav: str) -> str:
    support_active = "active" if nav == "support" else ""
    manuals_active = "active" if nav == "manuals" else ""
    admin_active = "active" if nav == "admin" else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)} — Fault Desk</title>
  <style>
  {_expand_css(_FONT_CSS)}
  {_expand_css(_BASE_CSS)}
  </style>
</head>
<body>
  <header class="site-header">
    <div class="site-header-inner">
      <a class="brand" href="/">Fault Desk</a>
      <nav class="site-nav" aria-label="Main">
        <a class="{support_active}" href="/">Tickets</a>
        <a class="{manuals_active}" href="/manuals">Manuals</a>
        <a class="{admin_active}" href="/admin">Admin</a>
      </nav>
    </div>
  </header>
  <div class="shell">
    {flash}
    <div class="page-card">
      {body}
    </div>
  </div>
  <footer class="site-footer">Local evidence desk · hypotheses with citations · Ollama on your machine</footer>
</body>
</html>"""