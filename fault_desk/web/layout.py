"""Shared HTML layout — server-rendered desk UI."""

from __future__ import annotations

import html

from fault_desk import __version__ as APP_VERSION


def page(
    title: str,
    body: str,
    *,
    nav: str = "support",
    message: str | None = None,
) -> str:
    support_active = "active" if nav == "support" else ""
    manuals_active = "active" if nav == "manuals" else ""
    admin_active = "active" if nav == "admin" else ""
    flash = ""
    if message:
        flash = f'<div class="flash" role="status">{html.escape(message)}</div>'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)} — Fault Desk</title>
  <style>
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