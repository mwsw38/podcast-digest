#!/usr/bin/env python3
"""
Build the self-contained, zero-dependency multi-week HTML edition of
The Sunday Magazine from issues/*.md and episodes/*.md.

Outputs (under site/):
  - site/index.html                (latest issue: cover page, then the stories)
  - site/issues/<YYYY-Www>.html    (permanent archived HTML page for every past week)
  - site/episodes/<slug>.html      (clean reference card pages so internal links work offline)
  - site/archive.html              (all past issues)
  - site/assets/, site/images/     (copied from assets/ and images/)

Look and feel lives in assets/style.css. Layout rules: docs/design.md.

Usage:
    python3 scripts/build_site.py
"""

from __future__ import annotations

import hashlib
import html
import re
import shutil
from datetime import date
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


def curly(s: str) -> str:
    """Typographic quotes on already-escaped text."""
    s = re.sub(r"(^|[\s(\[—–*/])&quot;", r"\1“", s).replace("&quot;", "”")
    return re.sub(r"(^|[\s(\[—–*“])&#x27;(?!\d)", r"\1‘", s).replace("&#x27;", "’")


def render_inline(text: str, link_prefix: str = "") -> str:
    """Convert inline Markdown (bold, italic, code, links) to clean HTML."""
    # Escape HTML first
    s = curly(html.escape(text))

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
    s = re.sub(r"\b(L-[Tt]hreonate)\b", r'<span class="nw">\1</span>', s)  # never split after "L-"
    # Inline code
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    # Bold + italic
    s = re.sub(r"\*\*\*([^*]+)\*\*\*", r"<strong><em>\1</em></strong>", s)
    # Bold
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    # Italic
    s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", s)
    # Verdicts in the scorecard: plain words, red for "don't"
    for word in ("ADOPT", "KEEP", "SKIP", "WATCH", "CLINICAL"):
        cls = "verdict no" if word == "SKIP" else "verdict"
        s = s.replace(f"<strong>{word}</strong>", f'<span class="{cls}">{word.capitalize()}</span>')
    return s


def slug_id(text: str) -> str:
    # Same rule as GitHub, so one #anchor works in both the Markdown and the site.
    return re.sub(r"[^\w\- ]", "", text.lower()).replace(" ", "-")


def figure(name: str, caption: str, prefix: str, show_caption: bool = True) -> str:
    kind = "colour" if "colour" in name else "mono"
    cap = f"<figcaption>{render_inline(caption)}</figcaption>" if show_caption else ""
    alt = html.escape(re.split(r"(?<!Mr)(?<!Mrs)(?<!Dr)(?<!St)\. ", caption)[0].rstrip("."))
    return f'<figure><img class="{kind}" src="{prefix}images/{name}" alt="{alt}" />{cap}</figure>'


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
            out.append(f'<h{lvl} id="{hid}">{render_inline(txt, link_prefix)}</h{lvl}>')
            i += 1
            continue

        # Picture: ![caption](../images/file.jpg)
        m_img = re.match(r"^!\[(.*)\]\((?:\.\./)?images/([^)]+)\)$", stripped)
        if m_img:
            out.append(figure(m_img.group(2), m_img.group(1), link_prefix))
            i += 1
            continue

        # Blockquote
        if stripped.startswith(">"):
            q_lines = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            quote, by = q_lines[0].strip('*" '), " ".join(q_lines[1:]).lstrip("—– ")
            q_html = f'<span class="q">“{render_inline(quote, link_prefix)}”</span>'
            if by:
                q_html += f'<span class="by">{render_inline(by, link_prefix)}</span>'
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
                tbl.append("<tr>" + "".join(
                    f'<td data-h="{html.escape(h)}">{render_inline(c, link_prefix)}</td>' for h, c in zip(headers, r)
                ) + "</tr>")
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


THEME_JS = """<script>
(function(){
  var d=document.documentElement,s=null;
  try{s=localStorage.getItem('tsm-theme')}catch(e){}
  d.dataset.theme=s||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');
  window.toggleTheme=function(){
    d.dataset.theme=d.dataset.theme==='dark'?'light':'dark';
    try{localStorage.setItem('tsm-theme',d.dataset.theme)}catch(e){}
  };
})();
</script>"""


def nice_date(raw: str) -> str:
    try:
        d = date.fromisoformat(raw)
    except ValueError:
        return raw
    return f"{d.day} {d:%B %Y}"


def plain_title(title: str) -> str:
    return re.sub(r"^Issue \d+\s*[—–-]\s*", "", title)


def css_version() -> str:
    return hashlib.sha1((ROOT / "assets" / "style.css").read_bytes()).hexdigest()[:8]


def render_shell(title: str, inner_html: str, prefix: str = "", folio: str = "", cover: bool = False) -> str:
    folio_html = f'<div class="folio">{folio}</div>' if folio else '<div class="folio" aria-hidden="true"></div>'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="robots" content="noindex, nofollow" />
  <title>{html.escape(title)} | The Sunday Magazine</title>
  {THEME_JS}
  <link rel="stylesheet" href="{prefix}assets/style.css?v={css_version()}" />
</head>
<body class="{'cover' if cover else 'inner'}">
  <div class="wrap">
    <div class="bar"><a href="{prefix}archive.html">All issues</a><button type="button" onclick="toggleTheme()">Light or dark</button></div>
    <a class="nameplate" href="{prefix}index.html">The Sunday Magazine</a>
    {folio_html}
    <main>
{inner_html}
    </main>
    <footer class="foot"><a href="{prefix}index.html">Latest issue</a><a href="{prefix}archive.html">All issues</a></footer>
  </div>
</body>
</html>
"""


def headline(text: str) -> str:
    """Headline text that never breaks inside a hyphenated word."""
    s = re.sub(r"(\w+(?:-\w+)+)", r'<span class="nw">\1</span>', render_inline(text))
    return re.sub(r"W(?=[a-z])", '<span class="w">W</span>', s)  # Bodoni leaves a gap after W


def split_sections(body: str) -> list[dict]:
    """Split an issue into its '## ' sections, each with headline, source line and text."""
    out = []
    for chunk in re.split(r"^## ", body, flags=re.M)[1:]:
        raw, _, rest = chunk.partition("\n")
        rest = re.sub(r"^---\s*$", "", rest, flags=re.M).strip()
        sec = {"id": slug_id(raw.strip()), "label": re.sub(r"^Pillar \w+ · ", "", raw.strip()), "headline": "", "sub": "", "source": ""}
        sec["kind"] = (
            "essay" if raw.startswith("Pillar") else "brief" if re.match(r"The (Cellar|Sporting)", raw)
            else "sources" if raw.startswith("Sources") else "keep"
        )
        m = re.match(r"### (.+)\n+", rest)
        if m:
            sec["headline"], _, sec["sub"] = m.group(1).strip().partition(" — ")
            rest = rest[m.end():]
        m = re.match(r"\*(?!\*)(.+)\*\s*\n+", rest)
        if m:
            sec["source"] = re.sub(r"^(Linking|From) ", "", m.group(1))
            rest = rest[m.end():]
        m = re.search(r"^!\[(.*)\]\((?:\.\./)?images/([^)]+)\)$", rest, re.M)
        sec["image"] = (m.group(2), m.group(1)) if m else None
        sec["body"] = rest
        out.append(sec)
    return out


def render_cover(iss: dict, secs: list[dict], prefix: str) -> str:
    essays = [s for s in secs if s["kind"] == "essay"]
    if not essays:
        return ""
    n = int(iss["meta"].get("cover_story", 1)) - 1
    lead = essays[n] if 0 <= n < len(essays) else essays[0]
    stand = lambda s: render_inline(iss["meta"].get(f"standfirst_{essays.index(s) + 1}", ""))
    cover = iss["meta"].get("cover_image", "").split("/")[-1]
    if cover:
        pic = figure(cover, iss["meta"].get("cover_caption", ""), prefix)
    else:
        pic = figure(*lead["image"], prefix, show_caption=False) if lead["image"] else ""
    parts = [
        f'<a class="lead" href="#{lead["id"]}"><div><p class="label">{render_inline(lead["label"])}</p>'
        f'<h2>{headline(lead["headline"])}</h2><p>{stand(lead)}</p></div>{pic}</a>',
        '<div class="trio">'
        + "".join(
            f'<a href="#{s["id"]}"><p class="label">{render_inline(s["label"])}</p><h3>{headline(s["headline"])}</h3><p>{stand(s)}</p></a>'
            for s in essays if s is not lead
        )
        + "</div>",
    ]
    also = [
        f'<a href="#{s["id"]}"><b>{"Three things worth keeping" if s["kind"] == "keep" else render_inline(s["label"].split(" · ")[0])}</b>{(" " + render_inline(s["headline"].split(":")[0])) if s["headline"] else ""}</a>'
        for s in secs if s["kind"] in ("brief", "keep")
    ]
    if also:
        parts.append(f'<nav class="also">{"".join(also)}</nav>')
    return "\n".join(parts)


def render_story(s: dict, prefix: str) -> str:
    body = markdown_to_html(s["body"], prefix)
    label = render_inline(s["label"])
    sub = f'<p class="sub">{render_inline(s["sub"][:1].upper() + s["sub"][1:])}</p>' if s["sub"] else ""
    if s["kind"] == "essay":
        return (
            f'<article class="story" id="{s["id"]}"><header><p class="label">{label}</p><h2>{headline(s["headline"])}</h2>{sub}</header>'
            f'<div class="cols"><p class="side">Drawn from {render_inline(s["source"], prefix)}</p><div class="prose opens">{body}</div></div></article>'
        )
    if s["kind"] == "brief":
        head = s["headline"] or s["label"].split(" · ")[0]
        tag = label if s["headline"] else render_inline(s["label"].split(" · ")[-1])
        return (
            f'<article class="story" id="{s["id"]}"><header><p class="label">{tag}</p><h2>{render_inline(head)}</h2></header>'
            f'<div class="prose">{body}</div></article>'
        )
    label = {"sources": "Sources", "keep": "Three things worth keeping"}[s["kind"]]
    return f'<section class="story {s["kind"]}" id="{s["id"]}"><header><h2>{label}</h2></header><div class="prose plain">{body}</div></section>'


def render_issue(iss: dict, prefix: str) -> str:
    secs = split_sections(iss["body"])
    briefs = "".join(render_story(s, prefix) for s in secs if s["kind"] == "brief")
    html_out = [render_cover(iss, secs, prefix)]
    html_out += [render_story(s, prefix) for s in secs if s["kind"] == "essay"]
    if briefs:
        html_out.append(f'<div class="back pair">{briefs}</div>')
    html_out += [render_story(s, prefix) for s in secs if s["kind"] in ("keep", "sources")]
    folio = f'<span>No. {html.escape(str(iss["issue_number"]))}</span><span>{nice_date(iss["date"])}</span><span>{html.escape(str(iss["read_time"]))} read</span>'
    return render_shell(plain_title(iss["title"]), "\n".join(html_out), prefix, folio, cover=True)


def main() -> int:
    for sub in ("issues", "episodes"):
        (SITE_DIR / sub).mkdir(parents=True, exist_ok=True)
    for sub in ("assets", "images"):
        if (ROOT / sub).exists():
            shutil.copytree(ROOT / sub, SITE_DIR / sub, dirs_exist_ok=True)

    issues: list[dict] = []
    for md_path in sorted(ISSUES_DIR.glob("*.md"), reverse=True):
        meta, body = parse_frontmatter(md_path.read_text(encoding="utf-8"))
        issues.append(
            {
                "week": meta.get("week", md_path.stem),
                "issue_number": meta.get("issue_number", "?"),
                "title": meta.get("title", md_path.stem),
                "date": meta.get("date", ""),
                "read_time": meta.get("read_time", "15 min"),
                "deck": meta.get("deck", ""),
                "meta": meta,
                "body": body,
            }
        )

    for idx, iss in enumerate(issues):
        (SITE_DIR / "issues" / f"{iss['week']}.html").write_text(render_issue(iss, "../"), encoding="utf-8")
        if idx == 0:
            (SITE_DIR / "index.html").write_text(render_issue(iss, ""), encoding="utf-8")

    for ep_path in sorted(EPISODES_DIR.glob("*.md")):
        meta, body = parse_frontmatter(ep_path.read_text(encoding="utf-8"))
        title = meta.get("title", ep_path.stem)
        body = re.sub(r"^#\s+.*\n+", "", body)
        body = re.sub(r"^- \*\*Show:\*\*.*\n", "", body, flags=re.M)  # already in the header
        inner = (
            f'<article class="story" style="border:0;margin-top:0"><header><p class="label">{render_inline(meta.get("show", ""))}</p>'
            f'<h2 style="font-size:clamp(32px,4.6vw,56px)">{render_inline(title)}</h2><p class="sub">{render_inline(meta.get("one_liner", ""))}</p></header>'
            f'<div class="cols"><p class="side">{nice_date(meta.get("date", ""))}<br />{html.escape(meta.get("duration", ""))}</p>'
            f'<div class="prose">{markdown_to_html(body, "../")}</div></div></article>'
        )
        (SITE_DIR / "episodes" / f"{ep_path.stem}.html").write_text(render_shell(title, inner, "../"), encoding="utf-8")

    rows = "".join(
        f'<a class="issue" href="issues/{i["week"]}.html"><div class="n">No. {html.escape(str(i["issue_number"]))}<br />{nice_date(i["date"])}</div>'
        f'<div><h2>{render_inline(plain_title(i["title"]))}</h2><p>{render_inline(i["deck"])}</p></div></a>'
        for i in issues
    )
    (SITE_DIR / "archive.html").write_text(
        render_shell("All issues", f'<h1 class="pagehead">All issues</h1>{rows}'), encoding="utf-8"
    )

    print(f"Built HTML site: {len(issues)} issue(s) -> site/index.html, site/issues/, site/archive.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
