#!/usr/bin/env python3
"""Check an issue against its real sources. Runs on GitHub before every publication.

It downloads the podcast feeds and transcripts itself, so it does not trust what the writer says:
  1. every episode in the sources table exists in the show's feed, with the right length
  2. every "Full transcript" can really be downloaded from the link on its card
  3. every quotation of four words or more is in the transcripts
  4. names in each essay are in that essay's transcripts, apart from a few

Usage: python3 scripts/check_sources.py [issues/YYYY-Www.md]   (default: the latest issue)
"""

import difflib
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_week as fw  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MAX_UNKNOWN_NAMES = 4  # per essay; names in a sentence that links to its own source do not count
QUOTE_MATCH = 0.80


def words(text: str) -> list[str]:
    text = text.lower().replace("’", "'").replace("‘", "'")
    return re.findall(r"[a-z0-9£$]+(?:'[a-z]+)?", text)


def retry(fn, *args, tries: int = 3):
    for n in range(tries):
        try:
            return fn(*args)
        except Exception as exc:
            if n == tries - 1:
                raise
            print(f"  retrying after: {exc}")
            time.sleep(5 * (n + 1))


def get_transcript(url: str) -> str:
    return fw.parse_podscripts_transcript(url) if "podscripts.co" in url else fw.parse_happyscribe_transcript(url)


def feeds(since: datetime) -> list[dict]:
    import json

    out = []
    for show in json.loads(fw.CONFIG_PATH.read_text(encoding="utf-8"))["shows"]:
        out += retry(fw.fetch_rss_episodes, show, since)
    return out


def match_episode(card: dict, episodes: list[dict]) -> list[dict]:
    """Feed episodes a card stands for: same show, close date, similar title or same number."""
    nums = set(re.findall(r"#(\d{2,5})", card["title"]))
    found = []
    for e in episodes:
        if words(e["show_name"])[-2:] != words(card["show"].split("(")[0])[-2:]:
            continue
        num = fw.extract_ep_number(e["title"])
        a, b = set(words(card["title"])), set(words(e["title"]))
        a, b = a - fw.STOPWORDS, b - fw.STOPWORDS
        same = len(a & b) / max(1, min(len(a), len(b)))
        if (num and num in nums) or (not nums and same >= 0.6) or (same >= 0.8 and e["published_date"] == card["date"]):
            found.append(e)
    return found


def quote_score(quote: str, text: list[str]) -> float:
    q = words(quote)
    if " ".join(q) in " ".join(text):
        return 1.0
    best, common = 0.0, set(q)
    size = len(q)
    for i in range(0, max(1, len(text) - size), max(1, size // 4)):
        window = text[i : i + size + 3]
        if len(common & set(window)) < size * 0.5:
            continue
        best = max(best, difflib.SequenceMatcher(None, q, window, autojunk=False).ratio())
    return best


def names_in(text: str) -> set[str]:
    """Capitalised names that do not merely start a sentence."""
    text = " ".join(s for s in re.split(r"(?<=[.!?])\s+", text) if "](http" not in s)
    text = re.sub(r"\]\([^)]*\)|[*_\[\]]", " ", text)
    found = set()
    for m in re.finditer(r"(?<=[\w,;)])[ ]((?:[A-ZÀ-Þ][\w'’]+)(?:\s(?:[A-ZÀ-Þ][\w'’]+))*)", text):
        for w in re.split(r"\s", m.group(1)):
            w = re.sub(r"['’]s?$", "", w)
            if len(w) > 2 and not w.isupper():
                found.add(w)
    return found


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else max((ROOT / "issues").glob("*.md"))
    issue = path.read_text(encoding="utf-8")
    problems, notes = [], []
    print(f"Source check for {path.stem}")

    # Cards named in the sources table
    table = issue.split("## Sources Distilled")[-1]
    cards: dict[str, dict] = {}
    rows = re.findall(r"^\| \*\*(.+?)\*\* \| (.+?) \| (.+?) \| (.+?) \| .*?\(\.\./episodes/([\w.-]+)\)", table, re.M)
    for show, title, duration, source, name in rows:
        file = ROOT / "episodes" / name
        if not file.exists():
            problems.append(f"Card missing: {name}")
            continue
        text = file.read_text(encoding="utf-8")
        meta = {k: v.strip().strip('"') for k, v in re.findall(r"^(\w+): *(.+)$", text.split("---")[1], re.M)}
        card = cards.setdefault(name, {**meta, "urls": re.findall(r"https://(?:podscripts\.co|podcasts\.happyscribe\.com)/[^\s)]+", text), "rows": [], "text": []})
        card["rows"].append((title, duration, source))

    try:
        first = min(c["date"] for c in cards.values())
        episodes = feeds(datetime.fromisoformat(first).replace(tzinfo=timezone.utc) - timedelta(days=4))
    except Exception as exc:
        print(f" - The podcast feeds could not be read: {exc}\nSOURCE CHECK FAILED: do not publish.")
        return 1

    for name, c in cards.items():
        found = match_episode(c, episodes)
        if not found:
            problems.append(f"{name}: no such episode in the feed ({c['title']})")
        c["text"] += words(" ".join(e["title"] + " " + e["description"] + " " + e["host"] for e in found))
        real = [e["duration_sec"] / 60 for e in found if e["duration_sec"]]
        for title, duration, source in c["rows"]:
            m = re.fullmatch(r"(?:(\d+)h )?(\d+)m", duration)
            mins = int(m.group(1) or 0) * 60 + int(m.group(2)) if m else 0
            if real and not any(abs(mins - r) <= 3 for r in real + [sum(real)]):
                problems.append(f"{name}: length is given as {duration}, the feed says {', '.join(fw.fmt_duration(int(r * 60)) for r in real)}")
            if "full transcript" in source.lower() and not c["urls"]:
                problems.append(f"{name}: says 'Full transcript' but its card has no transcript link")
        for url in c["urls"]:
            try:
                got = words(retry(get_transcript, url))
            except Exception as exc:
                got = []
                notes.append(f"{url}: {exc}")
            if len(got) < 1500:
                problems.append(f"{name}: no transcript at {url}")
            c["text"] += got
        print(f"  {name}: {len(c['text'])} words of source")

    if cards and sum(bool(c["urls"]) for c in cards.values()) < len(cards) / 2:
        problems.append("Fewer than half of the episodes have a transcript. Wait until more are available.")

    body = issue.split("## Sources Distilled")[0]
    for section in re.split(r"^## ", body, flags=re.M)[1:]:
        used = [cards[n] for n in dict.fromkeys(re.findall(r"\.\./episodes/([\w.-]+)", section)) if n in cards]
        if not section.startswith("Pillar") or not used:
            continue
        label = section.split("\n")[0]
        source = [w for c in used for w in c["text"]]
        strict = any(c["urls"] for c in used)
        text = re.sub(r"^(###|\*Link|\*From|!\[|\|).*$", "", section.split("\n", 1)[1], flags=re.M)

        for q in re.findall(r"[\"“]([^\"”]+)[\"”]", text):
            if len(words(q)) < 4:
                continue
            score = quote_score(q, source)
            if score < QUOTE_MATCH:
                (problems if strict else notes).append(f"{label}: quotation not found in the episode: \"{q[:90]}\"")

        have = set(source)
        names = names_in(text)
        unknown = sorted(n for n in names if not any(difflib.get_close_matches(w, have, 1, 0.8) or w in have for w in words(n)))
        if strict and len(unknown) > MAX_UNKNOWN_NAMES:
            problems.append(f"{label}: {len(unknown)} of {len(names)} names are not in the episodes. Remove them, or link the sentence to its source: {', '.join(unknown)}")
        elif unknown:
            notes.append(f"{label}: names from outside the episodes, reviewer please check: {', '.join(unknown)}")

    for n in notes:
        print(f"  note: {n}")
    for p in problems:
        print(f" - {p}")
    print("SOURCE CHECK FAILED: do not publish." if problems else "SOURCE CHECK PASSED.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
