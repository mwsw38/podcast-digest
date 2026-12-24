#!/usr/bin/env python3
"""
Rebuild concept hubs (topics/*.md) and the top-level README.md archive from
episodes/*.md and issues/*.md using standard GitHub-compatible relative links
(no Obsidian required, though still 100% compatible if opened in Obsidian).

Usage:
    python3 scripts/build_index.py
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EPISODES_DIR = ROOT / "episodes"
ISSUES_DIR = ROOT / "issues"
TOPICS_DIR = ROOT / "topics"


def parse_frontmatter(text: str) -> dict:
    """Parse lightweight YAML-like frontmatter without external dependencies."""
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---\n", 4)
    if end == -1:
        return {}
    block = text[4:end]
    meta: dict = {}
    for line in block.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            items = [x.strip().strip('"').strip("'") for x in v[1:-1].split(",") if x.strip()]
            meta[k] = items
        else:
            meta[k] = v.strip('"').strip("'")
    return meta


def slugify(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")


PROTECTED_TOPIC_FILES = {"wine-curriculum.md"}


def build_topics() -> dict[str, list[dict]]:
    TOPICS_DIR.mkdir(parents=True, exist_ok=True)
    # Remove previously generated topic files (keep hand-maintained curriculum files)
    for old in TOPICS_DIR.glob("*.md"):
        if old.name in PROTECTED_TOPIC_FILES:
            continue
        old.unlink()

    topic_map: dict[str, list[dict]] = defaultdict(list)

    if EPISODES_DIR.exists():
        for md_file in sorted(EPISODES_DIR.glob("*.md"), reverse=True):
            meta = parse_frontmatter(md_file.read_text(encoding="utf-8"))
            if not meta:
                continue
            entry = {
                "file": md_file.name,
                "title": meta.get("title", md_file.stem),
                "show": meta.get("show", "Unknown"),
                "date": meta.get("date", ""),
                "issue": meta.get("issue", ""),
                "one_liner": meta.get("one_liner", ""),
            }
            for topic in meta.get("topics", []):
                topic_map[topic].append(entry)

    for topic, entries in sorted(topic_map.items()):
        slug = slugify(topic)
        lines = [
            f"# {topic}",
            "",
            f"*Auto-generated concept hub ({len(entries)} linked episode{'s' if len(entries) != 1 else ''}). Do not edit by hand — run `python3 scripts/build_index.py`.*",
            "",
            "| Date | Show | Episode | Core Takeaway | Issue |",
            "|---|---|---|---|---|",
        ]
        for e in sorted(entries, key=lambda x: x["date"], reverse=True):
            ep_link = f"[{e['title']}](../episodes/{e['file']})"
            issue_link = f"[{e['issue']}](../issues/{e['issue']}.md)" if e["issue"] else "—"
            lines.append(f"| {e['date']} | {e['show']} | {ep_link} | {e['one_liner']} | {issue_link} |")
        lines.append("")
        (TOPICS_DIR / f"{slug}.md").write_text("\n".join(lines), encoding="utf-8")

    return topic_map


def build_readme(topic_map: dict[str, list[dict]]) -> None:
    issues = []
    if ISSUES_DIR.exists():
        for md_file in sorted(ISSUES_DIR.glob("*.md"), reverse=True):
            meta = parse_frontmatter(md_file.read_text(encoding="utf-8"))
            issues.append(
                {
                    "stem": md_file.stem,
                    "file": md_file.name,
                    "title": meta.get("title", md_file.stem),
                    "date": meta.get("date", ""),
                    "read_time": meta.get("read_time", "~15–18 min"),
                    "episodes_count": meta.get("episodes_count", "?"),
                    "themes": meta.get("themes", []),
                }
            )

    lines = [
        "# The Sunday Magazine",
        "",
        "Weekly 15–18 minute cross-linked synthesis magazine & concept library — auto-synced every **Sunday at 08:00 Vienna time** across:",
        "",
        "- **Huberman Lab** *(neuroscience & biological protocols)*",
        "- **Modern Wisdom** *(psychology, philosophy, strategy & culture)*",
        "- **The Peter Attia Drive** *(clinical health & longevity counterweight)*",
        "- **The Rest Is History** *(narrative history & civilizational patterns)*",
        "- **BBC Radio 4 — In Our Time** *(academic breadth: science, history, philosophy)*",
        "- **FoundMyFitness** *(monthly longevity & biochemistry bonus)*",
        "- Plus weekly **The Cellar Note** ([wine curriculum](topics/wine-curriculum.md)) and **The Sporting Brief**",
        "",
        "---",
        "",
        "## Weekly Issues",
        "",
    ]

    if issues:
        lines.append("| Week | Edition | Episodes | Read Time | Key Themes |")
        lines.append("|---|---|---|---|---|")
        for iss in issues:
            themes = ", ".join(iss["themes"]) if isinstance(iss["themes"], list) else str(iss["themes"])
            lines.append(
                f"| `{iss['stem']}` | [{iss['title']}](issues/{iss['file']}) | {iss['episodes_count']} | {iss['read_time']} | {themes} |"
            )
    else:
        lines.append("*No weekly issues published yet — style review in progress.*")

    lines.extend(["", "## Concept Hubs", ""])
    if topic_map:
        hub_links = [
            f"[{topic}](topics/{slugify(topic)}.md) ({len(eps)})"
            for topic, eps in sorted(topic_map.items(), key=lambda kv: (-len(kv[1]), kv[0].lower()))
        ]
        lines.append(" · ".join(hub_links))
    else:
        lines.append("*Concept hubs populate automatically once the first issue's episode cards are generated.*")

    lines.extend(
        [
            "",
            "---",
            "",
            "## Pipeline Commands",
            "",
            "```bash",
            "# 1. Fetch last 7 days of RSS episodes + free public transcripts",
            "python3 scripts/fetch_week.py --days 7",
            "",
            "# 2. Rebuild topic hubs and README archive after writing an issue",
            "python3 scripts/build_index.py",
            "```",
            "",
        ]
    )
    (ROOT / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    topic_map = build_topics()
    build_readme(topic_map)
    print(f"Rebuilt {len(topic_map)} topic hubs and README.md.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
