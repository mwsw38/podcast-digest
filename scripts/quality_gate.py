#!/usr/bin/env python3
"""Quality gate for the latest issue. Rules and scoring: docs/quality-gate.md.

  python3 scripts/quality_gate.py                    automatic checks only
  python3 scripts/quality_gate.py --hash             print the fingerprint the reviewer must record
  python3 scripts/quality_gate.py --require-review   also demand a passing independent review
  add --browser to fail (not skip) when no browser is available for the layout check
"""

import argparse
import filecmp
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PASS_MARK = 90
WEIGHTS = {"works": 25, "layout": 15, "pictures": 10, "facts": 25, "writing": 20, "complete": 5}


def fingerprint(week: str) -> str:
    """Covers the issue, its episode cards and its pictures: change any of them and it needs a new review."""
    text = (ROOT / "issues" / f"{week}.md").read_text(encoding="utf-8")
    files = {f"issues/{week}.md"} | {m for m in re.findall(r"\.\./((?:episodes|images)/[\w.-]+)", text)}
    h = hashlib.sha256()
    for f in sorted(files):
        h.update(f.encode() + b"\0" + ((ROOT / f).read_bytes() if (ROOT / f).exists() else b"missing"))
    return h.hexdigest()[:16]


def check_site_is_current() -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "repo"
        shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".git", "data", "__pycache__"))
        run = subprocess.run([sys.executable, "scripts/build_site.py"], cwd=copy, capture_output=True, text=True)
        if run.returncode:
            return [f"build_site.py fails: {run.stderr.strip()[-200:]}"]
        stale = [
            str(f.relative_to(copy / "site")) for f in (copy / "site").rglob("*")
            if f.is_file() and not (
                (SITE / f.relative_to(copy / "site")).exists()
                and filecmp.cmp(f, SITE / f.relative_to(copy / "site"), shallow=False)
            )
        ]
    return [f"site/ is out of date, run build_site.py: {', '.join(stale[:4])}"] if stale else []


def check_links() -> list[str]:
    pages = {p.resolve(): p.read_text(encoding="utf-8") for p in SITE.rglob("*.html")}
    ids = {p: set(re.findall(r'\bid="([^"]+)"', t)) for p, t in pages.items()}
    out = []
    for page, text in pages.items():
        for url in re.findall(r'\b(?:href|src)="([^"]*)"', text):
            if re.match(r"(https?:|mailto:|data:)", url):
                continue
            path, _, anchor = url.partition("#")
            target = (page.parent / path.split("?")[0]).resolve() if path else page
            if not target.exists():
                out.append(f"Broken link in {page.name}: {url}")
            elif anchor and anchor not in ids.get(target, set()):
                out.append(f"Link to a missing section in {page.name}: {url}")
        if "noindex" not in text:
            out.append(f"{page.name} lost its noindex tag")
        if re.search(r"\*\*|\]\(", re.sub(r"<(script|style).*?</\1>", "", text, flags=re.S)):
            out.append(f"Raw Markdown shows on {page.name}")
    return out


def check_issue(week: str) -> list[str]:
    text = (ROOT / "issues" / f"{week}.md").read_text(encoding="utf-8")
    out = []
    count = re.search(r"^episodes_count: *(\d+)", text, re.M)
    rows = re.findall(r"^\| \*\*.*\]\(\.\./episodes/", text.split("## Sources Distilled")[-1], re.M)
    if not count or int(count.group(1)) != len(rows):
        out.append(f"episodes_count does not match the {len(rows)} rows in the sources table")
    if week not in (ROOT / "topics" / "wine-curriculum.md").read_text(encoding="utf-8"):
        out.append("The wine lesson is not ticked off in topics/wine-curriculum.md")
    if f'issues/{week}.html' not in (SITE / "archive.html").read_text(encoding="utf-8"):
        out.append("The issue is missing from the All issues page")
    if (SITE / "index.html").read_text(encoding="utf-8").count('class="story') < 8:
        out.append("The front page is missing sections")
    return out


def check_layout(week: str, required: bool) -> list[str]:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return ["Layout check needs a browser: pip install playwright"] if required else print("  (layout check skipped: no browser here, GitHub runs it)") or []
    out = []
    with sync_playwright() as p:
        path = os.environ.get("CHROME_PATH")
        try:
            b = p.chromium.launch(executable_path=path) if path else p.chromium.launch(channel="chrome")
        except Exception as exc:
            if required:
                return [f"No browser for the layout check: {str(exc)[:120]}"]
            print("  (layout check skipped: no browser here, GitHub runs it)")
            return []
        for width in (320, 390, 768, 1024, 1180, 1440):
            for scheme in ("light", "dark"):
                page = b.new_context(viewport={"width": width, "height": 900}, color_scheme=scheme).new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("requestfailed", lambda r: "ABORTED" in str(r.failure) or errors.append(f"did not load {r.url}"))
                for f in ("index.html", f"issues/{week}.html", "archive.html"):
                    page.goto((SITE / f).as_uri())
                    page.evaluate("document.fonts.ready")
                    wide = page.evaluate("document.documentElement.scrollWidth")
                    if wide > width:
                        out.append(f"{f} scrolls sideways at {width}px ({wide}px wide)")
                    if page.evaluate("[...document.images].some(i => !i.complete || !i.naturalWidth)"):
                        out.append(f"A picture does not load on {f}")
                    hidden = page.evaluate("[...document.querySelectorAll('.story')].filter(s => s.offsetHeight < 60).map(s => s.id)")
                    if hidden:
                        out.append(f"Sections not visible on {f} at {width}px: {hidden}")
                    if page.evaluate("[...document.fonts].some(f => f.status === 'error')"):
                        out.append(f"A font does not load on {f}")
                    if page.evaluate("document.documentElement.dataset.theme") != scheme:
                        out.append(f"{f} ignores {scheme} mode")
                page.goto((SITE / "index.html").as_uri())
                page.click(".bar button")
                if page.evaluate("document.documentElement.dataset.theme") == scheme:
                    out.append("The light/dark button does nothing")
                page.click(".bar a")
                if not page.url.endswith("archive.html"):
                    out.append(f"The All issues link does not work at {width}px")
                page.goto((SITE / "index.html").as_uri())
                for link in page.query_selector_all('main a[href^="#"]'):
                    box = link.bounding_box()
                    if not box or box["height"] < 10:
                        out.append(f"A cover link cannot be tapped at {width}px")
                if errors:
                    out.append(f"Page errors at {width}px: {errors[0][:120]}")
        b.close()
    return sorted(set(out))


def check_review(week: str) -> list[str]:
    path = ROOT / "reviews" / f"{week}.json"
    if not path.exists():
        return [f"No independent review: reviews/{week}.json is missing"]
    try:
        r = json.loads(path.read_text(encoding="utf-8"))
        scores = {k: float(r["scores"][k]) for k in WEIGHTS}
    except (ValueError, KeyError, TypeError) as exc:
        return [f"reviews/{week}.json is not filled in properly: {exc!r}"]
    out = [f"Score for {k} must be between 0 and {WEIGHTS[k]}" for k, v in scores.items() if not 0 <= v <= WEIGHTS[k]]
    total = sum(scores.values())
    if total < PASS_MARK:
        out.append(f"Review score is {total:g}, below {PASS_MARK}")
    if r.get("blockers"):
        out.append(f"Reviewer found blockers: {r['blockers']}")
    if r.get("independent") is not True or not r.get("reviewer"):
        out.append("The review must name an independent reviewer")
    if r.get("fingerprint") != fingerprint(week):
        out.append("The issue changed after the review: it needs a new review")
    if not out:
        print(f"  Independent review: {total:g}/100 by {r['reviewer']}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--require-review", action="store_true")
    ap.add_argument("--browser", action="store_true")
    ap.add_argument("--hash", action="store_true")
    args = ap.parse_args()
    week = max((ROOT / "issues").glob("*.md")).stem
    if args.hash:
        print(fingerprint(week))
        return 0

    style = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_style.py")], capture_output=True, text=True)
    checks = {
        "Style": [l[3:] for l in style.stdout.splitlines() if l.startswith(" - ")] or ([style.stderr[-200:]] if style.returncode else []),
        "Site is current": check_site_is_current(),
        "Links": check_links(),
        "Issue is complete": check_issue(week),
        "Layout": check_layout(week, args.browser),
    }
    if args.require_review:
        checks["Review"] = check_review(week)

    print(f"Quality gate for {week}")
    for name, problems in checks.items():
        print(f"  {'FAIL' if problems else 'ok  '} {name}")
        for p in problems:
            print(f"       - {p}")
    failed = any(checks.values())
    print("GATE FAILED: do not publish." if failed else "GATE PASSED.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
