"""Shared HTML layout — server-rendered desk UI."""

from __future__ import annotations

import html

_BASE_CSS = """
    :root {{
      --bg: #eef1f6;
      --surface: #ffffff;
      --text: #1c2434;
      --muted: #5c6578;
      --border: #d8dee9;
      --accent: #1d4ed8;
      --accent-hover: #1e40af;
      --header: #0f172a;
      --radius: 8px;
      --shadow: 0 1px 3px rgba(15, 23, 42, 0.08), 0 4px 14px rgba(15, 23, 42, 0.06);
      font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
      line-height: 1.5;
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
      box-shadow: var(--shadow);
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
      background: #eff6ff;
      border: 1px solid #bfdbfe;
      color: #1e3a8a;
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
      background: #f1f5f9;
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
  table.data tr:hover td {{ background: #f8fafc; }}
  table.data a {{ color: var(--accent); text-decoration: none; font-weight: 500; }}
  table.data a:hover {{ text-decoration: underline; }}
  .form-panel {{
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 1rem 1.15rem;
      margin: 1rem 0;
    max-width: 32rem;
  }}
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
      background: #fff;
  }}
  input:focus, select:focus, textarea:focus {{
      outline: 2px solid #93c5fd;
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
      background: #fff;
      color: var(--text);
      border: 1px solid var(--border);
  }}
  .toolbar {{ margin: 1rem 0; display: flex; gap: 0.5rem; flex-wrap: wrap; align-items: center; }}
  pre, .mono {{ font-family: ui-monospace, "Cascadia Code", monospace; font-size: 0.85rem; white-space: pre-wrap; }}
  .chat-turn {{
      margin: 1rem 0;
      padding: 1rem;
      background: #f8fafc;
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
      background: #fff;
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
      background: #fff;
  }}
  details.tag-accordion summary {{
      cursor: pointer;
      padding: 0.75rem 1rem;
      font-weight: 600;
      list-style: disclosure closed;
  }}
  details.tag-accordion[open] summary {{
      border-bottom: 1px solid var(--border);
      background: #f8fafc;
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
      background: #f8fafc;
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
  {_BASE_CSS}
  .app-layout {{ display: flex; min-height: 100vh; }}
  .app-sidebar {{
      width: 17rem;
      flex-shrink: 0;
      background: var(--header);
      color: #e2e8f0;
      padding: 1rem 0.75rem 2rem;
      overflow-y: auto;
      border-right: 1px solid #1e293b;
  }}
  .app-main {{ flex: 1; min-width: 0; padding: 1.25rem 1.5rem 2rem; }}
  .sidebar-brand {{
      display: block;
      color: #f8fafc;
      font-weight: 700;
      text-decoration: none;
      padding: 0.35rem 0.65rem 1rem;
      font-size: 1.05rem;
  }}
  .sidebar-item {{
      display: block;
      color: #cbd5e1;
      text-decoration: none;
      padding: 0.45rem 0.65rem;
      border-radius: 6px;
      font-size: 0.9rem;
      font-weight: 500;
  }}
  .sidebar-item:hover {{ background: rgba(255,255,255,0.08); color: #fff; }}
  .sidebar-item.active {{ background: rgba(255,255,255,0.14); color: #fff; }}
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
      background: #fff;
  }}
  .reader-page {{ margin-bottom: 2rem; padding-bottom: 1.5rem; border-bottom: 1px dashed var(--border); }}
  .reader-page-label {{ font-size: 0.75rem; text-transform: uppercase; color: var(--muted); margin: 0 0 0.75rem; }}
  .tag-form-prominent {{ max-width: none; background: #f8fafc; padding: 1rem; border-radius: var(--radius); border: 1px solid var(--border); }}
  .tag-form-inline {{ margin: 0.35rem 0; }}
  .tag-form-inline select {{ max-width: 8rem; width: auto; }}
  .manual-tag-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: 0.75rem; margin: 0.65rem 0 1rem; padding-bottom: 0.75rem; border-bottom: 1px solid var(--border); }}
  </style>
</head>
<body>
  <div class="app-layout">
    <aside class="app-sidebar">{sidebar}</aside>
    <div class="app-main">
      {flash}
      <div class="page-card">{body}</div>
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
  {_BASE_CSS}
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