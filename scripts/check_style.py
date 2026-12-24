#!/usr/bin/env python3
"""Check an issue against docs/style-brief.md and docs/design.md. Exits 1 if anything needs fixing.

Usage: python3 scripts/check_style.py [issues/YYYY-Www.md]   (default: the latest issue)
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STOCK = (
    "game-changer|unpack(?:s|ed|ing)?|deep dive|dives? into|landscape|crucially|high-leverage|mental models?|"
    "here is the thing|here's the thing|refreshingly|masterclass|testament to|at its core|the takeaway"
)


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else max((ROOT / "issues").glob("*.md"))
    _, front, body = path.read_text(encoding="utf-8").split("---\n", 2)
    text = body.split("## Sources Distilled")[0]
    problems = []

    essays = re.findall(r"^## Pillar .+\n### (.+)$", text, re.M)
    if len(essays) != 4:
        problems.append(f"Expected 4 essays ('## Pillar ...' then '### headline'), found {len(essays)}.")
    for key in ["cover_story"] + [f"standfirst_{i}" for i in range(1, 5)]:
        if not re.search(rf"^{key}: *\S", front, re.M):
            problems.append(f"Frontmatter is missing {key} (see docs/design.md).")
    for name in ("The Cellar Note", "The Sporting Brief", "Three Things Worth Keeping"):
        if f"## {name}" not in text:
            problems.append(f"Missing section: {name}.")
    for h in essays:
        if len(h.split(" — ")[0].split()) > 9:
            problems.append(f"Headline too long: {h}")

    # The title line and a quotation's source line may use a dash
    prose = "\n".join(l for l in text.splitlines() if not l.startswith(("# ", ">", "!", "*Link", "*From")))
    dashes = prose.count("—") + prose.count(" – ")
    if dashes > 4:
        problems.append(f"{dashes} dashes in the text. Use commas or full stops (limit 4).")
    for line in prose.splitlines():
        if line and not re.match(r"[-*|#] |\||#|\d+\.", line) and "**" in line:
            problems.append(f"Bold inside a paragraph: {line[:70]}...")
    for m in sorted({m.lower() for m in re.findall(rf"\b(?:{STOCK})\b", prose, re.I)}):
        problems.append(f"Stock phrase: {m}")
    words = len(re.sub(r"\]\([^)]*\)", "]", prose).split())
    if not 2600 <= words <= 3800:
        problems.append(f"{words} words. Aim for 2,700 to 3,600.")
    for img in re.findall(r"!\[[^\]]*\]\((?:\.\./)?(images/[^)]+)\)", text):
        if not (ROOT / img).exists():
            problems.append(f"Picture not found: {img}")

    print(f"{path.name}: {words} words, {dashes} dashes")
    for p in problems:
        print(" -", p)
    print("Needs fixing." if problems else "Style check passed.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
