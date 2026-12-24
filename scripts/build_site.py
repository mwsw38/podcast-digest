#!/usr/bin/env python3
"""
Build the self-contained, zero-dependency multi-week HTML edition of
The Sunday Magazine from issues/*.md and episodes/*.md.

Outputs (under site/):
  - site/index.html                (latest issue + full archive dropdown & theme toggle)
  - site/issues/<YYYY-Www>.html    (permanent archived HTML page for every past week)
  - site/episodes/<slug>.html      (clean reference card pages so internal links work offline)
  - site/archive.html              (browseable archive of all past weeks & topics)

Usage:
    python3 scripts/build_site.py
"""

from __future__ import annotations

import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ISSUES_DIR = ROOT / "issues"
EPISODES_DIR = ROOT / "episodes"
SITE_DIR = ROOT / "site"


def parse_frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}, text
    block = text[4:end]
    body = text[end + 5 :].lstrip("\n")
    meta: dict = {}
    for line in block.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if v.startswith("[") and v.endswith("]"):
            meta[k] = [x.strip().strip('"').strip("'") for x in v[1:-1].split(",") if x.strip()]
        else:
            meta[k] = v.strip('"').strip("'")
    return meta, body


def render_inline(text: str, link_prefix: str = "") -> str:
    """Convert inline Markdown (bold, italic, code, links) to clean HTML."""
    # Escape HTML first
    s = html.escape(text)

    # Links [label](url)
    def repl_link(m: re.Match) -> str:
        label = m.group(1)
        href = m.group(2)
        if re.search(r"\.md(#.*)?$", href) and not href.startswith("http"):
            # Rewrite relative .md (and .md#anchor) links to .html inside site/
            href = re.sub(r"\.md(#.*)?$", r".html\1", href)
            if href.startswith("../"):
                href = link_prefix + href[3:]
        target = ' target="_blank" rel="noopener"' if href.startswith("http") else ""
        return f'<a href="{href}"{target}>{label}</a>'

    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", repl_link, s)
    # Inline code
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    # Bold + italic
    s = re.sub(r"\*\*\*([^*]+)\*\*\*", r"<strong><em>\1</em></strong>", s)
    # Bold
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    # Italic
    s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", s)
    # Verdict pills inside tables
    for word, cls in [
        ("ADOPT", "pill-adopt"),
        ("KEEP", "pill-adopt"),
        ("SKIP", "pill-skip"),
        ("WATCH", "pill-watch"),
        ("CLINICAL", "pill-watch"),
    ]:
        s = re.sub(rf"<strong>{word}</strong>", f'<span class="pill {cls}">{word}</span>', s)
    return s


def slug_id(text: str) -> str:
    # Same rule as GitHub, so one #anchor works in both the Markdown and the site.
    return re.sub(r"[^\w\- ]", "", text.lower()).replace(" ", "-")


def markdown_to_html(md: str, link_prefix: str = "") -> str:
    lines = md.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        ln = lines[i]
        stripped = ln.strip()

        if not stripped:
            i += 1
            continue

        # Horizontal rule
        if stripped == "---":
            out.append("<hr />")
            i += 1
            continue

        # Headings
        m_h = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m_h:
            lvl = len(m_h.group(1))
            txt = m_h.group(2).strip()
            hid = slug_id(txt)
            if lvl == 2 and ("Pillar " in txt or "Cellar Note" in txt or "Sporting Brief" in txt):
                out.append(f'<div class="kicker" id="{hid}">{render_inline(txt, link_prefix)}</div>')
            else:
                out.append(f'<h{lvl} id="{hid}">{render_inline(txt, link_prefix)}</h{lvl}>')
            i += 1
            continue

        # Blockquote
        if stripped.startswith(">"):
            q_lines = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            q_html = "<br />".join(render_inline(q, link_prefix) for q in q_lines)
            out.append(f"<blockquote>{q_html}</blockquote>")
            continue

        # Table
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s\-:|]+\|$", lines[i + 1].strip()):
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                cols = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(cols)
                i += 1
            tbl = ['<div class="table-wrap"><table><thead><tr>']
            tbl.extend(f"<th>{render_inline(h, link_prefix)}</th>" for h in headers)
            tbl.append("</tr></thead><tbody>")
            for r in rows:
                tbl.append("<tr>" + "".join(f"<td>{render_inline(c, link_prefix)}</td>" for c in r) + "</tr>")
            tbl.append("</tbody></table></div>")
            out.append("".join(tbl))
            continue

        # Unordered list
        if re.match(r"^[-*]\s+", stripped):
            items = []
            while i < n and re.match(r"^[-*]\s+", lines[i].strip()):
                items.append(re.sub(r"^[-*]\s+", "", lines[i].strip()))
                i += 1
            out.append("<ul>" + "".join(f"<li>{render_inline(it, link_prefix)}</li>" for it in items) + "</ul>")
            continue

        # Ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i].strip()):
                items.append(re.sub(r"^\d+\.\s+", "", lines[i].strip()))
                i += 1
            out.append("<ol>" + "".join(f"<li>{render_inline(it, link_prefix)}</li>" for it in items) + "</ol>")
            continue

        # Paragraph
        p_lines = [stripped]
        i += 1
        while i < n and lines[i].strip() and not re.match(r"^(#{1,4}\s|>|\||[-*]\s|\d+\.\s|---$)", lines[i].strip()):
            p_lines.append(lines[i].strip())
            i += 1
        out.append(f"<p>{render_inline(' '.join(p_lines), link_prefix)}</p>")

    return "\n".join(out)


CSS = """
:root {
  --bg: #f8f6f1;
  --paper: #ffffff;
  --ink: #1a1917;
  --muted: #656058;
  --border: #e5e0d5;
  --accent: #1d4ed8;
  --quote-bg: #f3efe6;
  --adopt-bg: #dcfce7; --adopt-fg: #166534;
  --skip-bg: #fef3c7; --skip-fg: #92400e;
  --watch-bg: #dbeafe; --watch-fg: #1e40af;
}
[data-theme="dark"] {
  --bg: #111110;
  --paper: #191917;
  --ink: #eceae4;
  --muted: #9e988e;
  --border: #2c2b27;
  --accent: #60a5fa;
  --quote-bg: #201f1c;
  --adopt-bg: #14532d; --adopt-fg: #bbf7d0;
  --skip-bg: #78350f; --skip-fg: #fde68a;
  --watch-bg: #1e3a8a; --watch-fg: #bfdbfe;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  line-height: 1.6;
  -webkit-font-smoothing: antialiased;
}
.topbar {
  position: sticky; top: 0; z-index: 20;
  background: var(--paper);
  border-bottom: 1px solid var(--border);
  padding: 12px 20px;
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
}
.brand {
  font-family: Georgia, "Iowan Old Style", serif;
  font-weight: 700; font-size: 17px; letter-spacing: -0.01em;
  color: var(--ink); text-decoration: none;
}
.nav-controls { min-width: 0; max-width: 100%; display: flex; flex-wrap: wrap; align-items: center; gap: 10px; font-size: 13px; }
.nav-controls a, .nav-controls select, .nav-controls button {
  background: var(--bg); color: var(--ink); border: 1px solid var(--border);
  border-radius: 7px; padding: 6px 10px; font-size: 12.5px; text-decoration: none; cursor: pointer;
}
.nav-controls select { max-width: min(320px, 100%); text-overflow: ellipsis; }
.nav-controls a:hover, .nav-controls button:hover { border-color: var(--accent); }
.page { max-width: 780px; margin: 32px auto 64px; padding: 0 16px; }
.sheet {
  background: var(--paper);
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 44px 48px;
  box-shadow: 0 2px 14px rgba(0,0,0,0.03);
}
@media (max-width: 640px) { .sheet { padding: 26px 20px; border-radius: 10px; } }
.masthead { text-align: center; padding-bottom: 28px; margin-bottom: 34px; border-bottom: 1px solid var(--border); }
.meta-line { font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.2em; color: var(--muted); }
.masthead h1 {
  font-family: Georgia, "Iowan Old Style", serif;
  font-size: clamp(28px, 4.5vw, 38px); margin: 12px 0 14px; line-height: 1.15;
}
.deck {
  font-family: Georgia, "Iowan Old Style", serif;
  font-style: italic; font-size: 17px; color: var(--muted);
  max-width: 620px; margin: 0 auto; line-height: 1.6;
}
.prose { font-family: Georgia, "Iowan Old Style", "Palatino Linotype", serif; font-size: 17px; line-height: 1.8; }
.prose h1 { display: none; }
.prose .kicker {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  font-size: 11.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.18em;
  color: var(--accent); margin: 36px 0 6px;
}
.prose h2 {
  font-family: Georgia, serif; font-size: 23px; margin: 32px 0 10px; line-height: 1.3;
}
.prose h3 {
  font-family: Georgia, serif; font-size: 25px; margin: 4px 0 10px; line-height: 1.25;
}
.prose h4 {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  font-size: 12px; text-transform: uppercase; letter-spacing: 0.15em; color: var(--muted);
  margin: 26px 0 10px;
}
.prose p { margin: 0 0 18px; }
.prose hr { border: 0; border-top: 1px solid var(--border); margin: 36px 0; }
.prose blockquote {
  margin: 22px 0; padding: 14px 20px;
  border-left: 3px solid var(--accent); background: var(--quote-bg);
  border-radius: 0 10px 10px 0; font-size: 16px;
}
.prose ul, .prose ol { margin: 0 0 20px; padding-left: 24px; }
.prose li { margin-bottom: 10px; }
.prose a { color: var(--accent); text-decoration: underline; text-underline-offset: 2px; }
.prose code { font-family: ui-monospace, Menlo, monospace; font-size: 13.5px; background: var(--quote-bg); padding: 2px 5px; border-radius: 4px; }
.table-wrap { overflow-x: auto; margin: 18px 0 26px; border: 1px solid var(--border); border-radius: 10px; }
table {
  width: 100%; border-collapse: collapse;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; font-size: 13px;
}
th, td { text-align: left; padding: 10px 14px; border-bottom: 1px solid var(--border); vertical-align: top; }
th { background: var(--quote-bg); font-weight: 600; color: var(--muted); font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.08em; }
tr:last-child td { border-bottom: 0; }
.pill { display: inline-block; padding: 2px 8px; border-radius: 999px; font-weight: 700; font-size: 11px; letter-spacing: 0.06em; }
.pill-adopt { background: var(--adopt-bg); color: var(--adopt-fg); }
.pill-skip { background: var(--skip-bg); color: var(--skip-fg); }
.pill-watch { background: var(--watch-bg); color: var(--watch-fg); }
.archive-list { display: grid; gap: 14px; margin-top: 20px; }
.archive-card {
  display: block; text-decoration: none; color: inherit;
  border: 1px solid var(--border); border-radius: 12px; padding: 18px 20px; background: var(--bg);
}
.archive-card:hover { border-color: var(--accent); }
.archive-card h3 { font-family: Georgia, serif; margin: 6px 0; font-size: 19px; }
.archive-card p { margin: 6px 0 0; font-size: 14px; color: var(--muted); }
"""

THEME_JS = """
<script>
(function(){
  const saved = localStorage.getItem('tsm-theme');
  if (saved) document.documentElement.setAttribute('data-theme', saved);
  window.toggleTheme = function() {
    const cur = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', cur);
    localStorage.setItem('tsm-theme', cur);
  };
})();
</script>
"""


def render_shell(title: str, inner_html: str, issues: list[dict], current_week: str | None, depth: int = 0) -> str:
    prefix = "../" * depth
    options = [] if current_week else ['<option value="" selected>Choose an issue…</option>']
    for iss in issues:
        sel = " selected" if iss["week"] == current_week else ""
        options.append(f'<option value="{prefix}issues/{iss["week"]}.html"{sel}>{iss["week"]} — {html.escape(iss["title"])}</option>')
    switcher = (
        f'<select aria-label="Switch weekly issue" onchange="if(this.value)location.href=this.value">'
        + "".join(options)
        + "</select>"
        if issues
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="robots" content="noindex, nofollow" />
  <title>{html.escape(title)} — The Sunday Magazine</title>
  <style>{CSS}</style>
  {THEME_JS}
</head>
<body>
  <header class="topbar">
    <a class="brand" href="{prefix}index.html">The Sunday Magazine</a>
    <div class="nav-controls">
      {switcher}
      <a href="{prefix}archive.html">All Issues ({len(issues)})</a>
      <button type="button" onclick="toggleTheme()">Light / Dark</button>
    </div>
  </header>
  <main class="page">
    <article class="sheet">
      {inner_html}
    </article>
  </main>
</body>
</html>
"""


def main() -> int:
    (SITE_DIR / "issues").mkdir(parents=True, exist_ok=True)
    (SITE_DIR / "episodes").mkdir(parents=True, exist_ok=True)

    issues: list[dict] = []
    if ISSUES_DIR.exists():
        for md_path in sorted(ISSUES_DIR.glob("*.md"), reverse=True):
            meta, body = parse_frontmatter(md_path.read_text(encoding="utf-8"))
            issues.append(
                {
                    "week": meta.get("week", md_path.stem),
                    "issue_number": meta.get("issue_number", "?"),
                    "title": meta.get("title", md_path.stem),
                    "date": meta.get("date", ""),
                    "read_time": meta.get("read_time", "~15 min"),
                    "episodes_count": meta.get("episodes_count", "?"),
                    "deck": meta.get("deck", ""),
                    "themes": meta.get("themes", []),
                    "body": body,
                }
            )

    # Render each issue page (permanent archive) + latest to site/index.html
    for idx, iss in enumerate(issues):
        # Strip duplicate opening italic metadata & deck blockquote from body since masthead renders them
        cleaned_body = re.sub(r"^#\s+.*\n+", "", iss["body"])
        cleaned_body = re.sub(r"^\*Week .*?\*\n+", "", cleaned_body)
        if iss["deck"]:
            cleaned_body = re.sub(r"^>\s+.*?\n+", "", cleaned_body, count=1)

        masthead = f"""
        <div class="masthead">
          <div class="meta-line">Issue No. {html.escape(str(iss['issue_number']))} &middot; {html.escape(iss['week'])} &middot; {html.escape(iss['date'])} &middot; {html.escape(str(iss['read_time']))} read</div>
          <h1>{html.escape(iss['title'])}</h1>
          <p class="deck">{html.escape(iss['deck'])}</p>
        </div>
        """

        # Archived copy at site/issues/<week>.html (depth=1)
        body_html_archived = f'<div class="prose">{markdown_to_html(cleaned_body, link_prefix="../")}</div>'
        page_archived = render_shell(iss["title"], masthead + body_html_archived, issues, iss["week"], depth=1)
        (SITE_DIR / "issues" / f"{iss['week']}.html").write_text(page_archived, encoding="utf-8")

        # Latest issue copy at site/index.html (depth=0)
        if idx == 0:
            body_html_root = f'<div class="prose">{markdown_to_html(cleaned_body, link_prefix="")}</div>'
            page_root = render_shell(iss["title"], masthead + body_html_root, issues, iss["week"], depth=0)
            (SITE_DIR / "index.html").write_text(page_root, encoding="utf-8")

    # Render episode cards
    if EPISODES_DIR.exists():
        for ep_path in sorted(EPISODES_DIR.glob("*.md")):
            meta, body = parse_frontmatter(ep_path.read_text(encoding="utf-8"))
            title = meta.get("title", ep_path.stem)
            header = f"""
            <div class="masthead">
              <div class="meta-line">{html.escape(meta.get('show', ''))} &middot; {html.escape(meta.get('date', ''))} &middot; {html.escape(meta.get('duration', ''))}</div>
              <h1>{html.escape(title)}</h1>
              <p class="deck">{html.escape(meta.get('one_liner', ''))}</p>
            </div>
            """
            ep_html = header + f'<div class="prose">{markdown_to_html(body, link_prefix="../")}</div>'
            page = render_shell(title, ep_html, issues, meta.get("issue"), depth=1)
            (SITE_DIR / "episodes" / f"{ep_path.stem}.html").write_text(page, encoding="utf-8")

    # Render archive page
    cards = []
    for iss in issues:
        cards.append(
            f"""<a class="archive-card" href="issues/{iss['week']}.html">
              <div class="meta-line">Issue {html.escape(str(iss['issue_number']))} &middot; {html.escape(iss['week'])} &middot; {html.escape(iss['date'])} &middot; {html.escape(str(iss['read_time']))}</div>
              <h3>{html.escape(iss['title'])}</h3>
              <p>{html.escape(iss['deck'])}</p>
            </a>"""
        )
    archive_inner = (
        '<div class="masthead"><div class="meta-line">Complete Archive</div>'
        '<h1>All Weekly Issues</h1>'
        f'<p class="deck">{len(issues)} issue{"s" if len(issues) != 1 else ""} published. Every Sunday at 08:00 Vienna time, a new edition joins the top while all previous weeks stay permanently archived.</p></div>'
        '<div class="archive-list">' + "\n".join(cards) + "</div>"
    )
    (SITE_DIR / "archive.html").write_text(render_shell("Archive", archive_inner, issues, None, depth=0), encoding="utf-8")

    print(f"Built HTML site: {len(issues)} issue(s) -> site/index.html, site/issues/, site/archive.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
