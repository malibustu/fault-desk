"""Shared HTML layout — server-rendered, no build step."""

from __future__ import annotations

import html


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
        flash = f'<p class="flash">{html.escape(message)}</p>'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)} — fault_desk</title>
  <style>
    :root {{ font-family: system-ui, sans-serif; line-height: 1.45; color: #1a1a1a; }}
    body {{ margin: 0; max-width: 52rem; padding: 1rem 1.25rem 2rem; }}
    nav {{ display: flex; gap: 1rem; margin-bottom: 1.25rem; border-bottom: 1px solid #ddd; padding-bottom: 0.5rem; }}
    nav a {{ text-decoration: none; color: #333; }}
    nav a.active {{ font-weight: 600; border-bottom: 2px solid #333; }}
    h1 {{ font-size: 1.35rem; margin: 0 0 0.75rem; }}
    h2 {{ font-size: 1.05rem; margin: 1.25rem 0 0.5rem; }}
    table {{ border-collapse: collapse; width: 100%; font-size: 0.95rem; }}
    th, td {{ text-align: left; padding: 0.35rem 0.5rem; border-bottom: 1px solid #eee; }}
    label {{ display: block; margin: 0.5rem 0 0.25rem; font-size: 0.9rem; }}
    input[type=text], input[type=file], select, textarea {{
      width: 100%; max-width: 28rem; padding: 0.35rem 0.5rem;
    }}
    textarea {{ min-height: 5rem; }}
    button {{ margin-top: 0.75rem; padding: 0.4rem 0.9rem; cursor: pointer; }}
    .meta {{ color: #555; font-size: 0.9rem; }}
    .flash {{ background: #f0f7ff; border: 1px solid #cce; padding: 0.5rem 0.75rem; }}
    .card {{ border: 1px solid #e0e0e0; padding: 0.75rem 1rem; margin: 0.75rem 0; border-radius: 4px; }}
    pre, .mono {{ font-family: ui-monospace, monospace; font-size: 0.85rem; white-space: pre-wrap; }}
    .hypothesis {{ margin: 0.5rem 0; }}
    .cite {{ color: #444; font-size: 0.85rem; }}
    .chat-turn {{ margin: 1rem 0; padding: 0.75rem; background: #fafafa; border-radius: 6px; }}
    .chat-q {{ margin: 0 0 0.5rem; }}
    .chat-a {{ margin: 0; }}
    .product-group {{ margin: 1rem 0; }}
    .manual-row {{ margin: 0.25rem 0; }}
    .reader {{ border: 1px solid #ddd; padding: 1rem; max-height: 28rem; overflow: auto; background: #fff; }}
    .page-nav {{ margin: 0.75rem 0; }}
  </style>
</head>
<body>
  <nav>
    <a class="{support_active}" href="/">Tickets</a>
    <a class="{manuals_active}" href="/manuals">Manuals</a>
    <a class="{admin_active}" href="/admin">Admin</a>
  </nav>
  {flash}
  {body}
</body>
</html>"""