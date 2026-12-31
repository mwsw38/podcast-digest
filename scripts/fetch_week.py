#!/usr/bin/env python3
"""
Fetch recent podcast episodes from official RSS feeds and pull full public
transcripts from Podscripts.co / HappyScribe (zero external dependencies).

Usage:
    python3 scripts/fetch_week.py --days 7
    python3 scripts/fetch_week.py --days 7 --week 2026-W52
"""

from __future__ import annotations

import argparse
import difflib
import html
import json
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "shows.json"
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def http_get(url: str, timeout: int = 25) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def strip_html(text: str) -> str:
    text = re.sub(r"<br\s*/?>|</p>|</li>|</div>", "\n", text or "", flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")


def normalize_for_match(text: str) -> str:
    text = html.unescape(text or "").lower()
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_duration_seconds(raw: str) -> int | None:
    raw = (raw or "").strip()
    if not raw:
        return None
    if raw.isdigit():
        return int(raw)
    parts = raw.split(":")
    try:
        nums = [int(p) for p in parts]
        if len(nums) == 3:
            return nums[0] * 3600 + nums[1] * 60 + nums[2]
        if len(nums) == 2:
            return nums[0] * 60 + nums[1]
    except ValueError:
        return None
    return None


def fmt_duration(seconds: int | None) -> str:
    if not seconds:
        return "?"
    h, rem = divmod(seconds, 3600)
    m, _ = divmod(rem, 60)
    return f"{h}h {m:02d}m" if h else f"{m}m"


def fetch_rss_episodes(show: dict, cutoff: datetime) -> list[dict]:
    xml_text = http_get(show["rss_url"], timeout=25)
    root = ET.fromstring(xml_text)
    results = []
    for item in root.findall(".//item"):
        pub_raw = (item.findtext("pubDate") or "").strip()
        try:
            dt = parsedate_to_datetime(pub_raw)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        except Exception:
            continue
        if dt < cutoff:
            # RSS items are reverse-chronological; stop after passing cutoff by >14 days
            if dt < cutoff - timedelta(days=14):
                break
            continue

        title = html.unescape((item.findtext("title") or "").strip())
        link = (item.findtext("link") or "").strip()
        guid = (item.findtext("guid") or title).strip()
        desc = strip_html(item.findtext("description") or "")
        enc = item.find("enclosure")
        audio_url = enc.attrib.get("url", "") if enc is not None else ""
        dur_raw = ""
        rss_transcript_url = ""
        for child in item:
            if child.tag.endswith("duration") and child.text:
                dur_raw = child.text.strip()
            if child.tag.endswith("transcript") and child.attrib.get("url"):
                rss_transcript_url = child.attrib["url"]

        dur_sec = parse_duration_seconds(dur_raw)
        results.append(
            {
                "show_id": show["id"],
                "show_name": show["name"],
                "host": show["host"],
                "category": show["category"],
                "title": title,
                "slug": f"{show['id']}_{dt.strftime('%Y-%m-%d')}_{slugify(title)[:55]}",
                "published_at": dt.astimezone(timezone.utc).isoformat(),
                "published_date": dt.astimezone(timezone.utc).strftime("%Y-%m-%d"),
                "duration_sec": dur_sec,
                "duration_human": fmt_duration(dur_sec),
                "episode_url": link,
                "audio_url": audio_url,
                "rss_transcript_url": rss_transcript_url,
                "guid": guid,
                "description": desc,
            }
        )
    return results


STOPWORDS = {
    "the", "and", "for", "with", "how", "that", "from", "your", "this", "into",
    "what", "more", "about", "part", "episode", "archive", "essentials", "rebroadcast",
    "story", "made", "why", "who", "when", "where", "our", "his", "her", "their",
}


def extract_ep_number(text: str) -> str | None:
    m_hash = re.search(r"#(\d{2,5})\b", text)
    if m_hash:
        return m_hash.group(1)
    m_lead = re.match(r"^(\d{2,5})(?:[.\s\-–—]|$)", text.strip())
    if m_lead:
        return m_lead.group(1)
    return None


def score_link_match(ep_title: str, href: str, prefix: str) -> float:
    """Return match confidence in [0.0, 1.0] between RSS episode title and URL path."""
    tail = href[len(prefix) :].strip("/")
    if not tail or "/" in tail:
        return 0.0

    ep_num = extract_ep_number(ep_title)
    tail_num = None
    # Hard reject a different part of a series (Part 2 must never get Part 1's transcript)
    part = re.compile(r"\b(?:part|pt)[\s.\-]*(\d+)", re.I)
    ep_part, tail_part = part.search(ep_title), part.search(tail)
    if (ep_part.group(1) if ep_part else None) != (tail_part.group(1) if tail_part else None):
        if ep_part and tail_part or not (ep_num and re.search(rf"\b{ep_num}\b", tail)):
            return 0.0
    # A slug can hold a number at each end ("17-lessons-for-2027-1195"), so look at both
    tail_nums = set(re.findall(r"^(\d{2,5})(?=-|$)|(?<=-)(\d{2,5})$", tail))
    tail_nums = {n for pair in tail_nums for n in pair if n}
    if ep_num in tail_nums:
        tail_num = ep_num
    elif tail_nums:
        tail_num = sorted(tail_nums)[-1]

    # Hard reject conflicting episode numbers (e.g. ep 734 vs URL 723-...)
    if ep_num and tail_num and ep_num != tail_num:
        return 0.0

    # Exact episode number tail (e.g. /the-rest-is-history/734)
    if ep_num and tail == ep_num:
        return 0.99

    norm_title = normalize_for_match(ep_title)
    norm_tail = normalize_for_match(tail.replace("-", " "))
    seq_ratio = difflib.SequenceMatcher(None, norm_title, norm_tail).ratio()

    t_words = {w for w in norm_title.split() if len(w) > 2 and w not in STOPWORDS}
    c_words = {w for w in norm_tail.split() if len(w) > 2 and w not in STOPWORDS}
    overlap = t_words & c_words

    if ep_num and tail_num == ep_num:
        return 0.85 + 0.15 * seq_ratio

    if not t_words or not c_words:
        return seq_ratio if seq_ratio >= 0.85 else 0.0

    jaccard = len(overlap) / len(t_words | c_words)
    recall = len(overlap) / len(t_words)

    # Require substantial overlap on meaningful words (avoid matching on "archive" alone)
    if len(overlap) < min(2, len(t_words)):
        return 0.0
    if jaccard < 0.45 and recall < 0.65 and seq_ratio < 0.72:
        return 0.0

    return max(seq_ratio, jaccard, 0.85 * recall)


def find_best_link(ep_title: str, candidates: list[str], prefix: str) -> tuple[str | None, float]:
    best_url = None
    best_score = 0.0
    for href in candidates:
        sc = score_link_match(ep_title, href, prefix)
        if sc > best_score:
            best_score = sc
            best_url = href
    return (best_url, best_score) if best_score >= 0.60 else (None, 0.0)


def fetch_podscripts_index(slug: str) -> list[str]:
    url = f"https://podscripts.co/podcasts/{slug}"
    body = http_get(url, timeout=20)
    prefix = f"/podcasts/{slug}/"
    links = re.findall(rf'href="({re.escape(prefix)}[^"?#]+)"', body)
    return list(dict.fromkeys(links))


def parse_podscripts_transcript(url: str) -> str:
    body = http_get(url, timeout=25)
    # Extract timestamp + paragraph blocks
    blocks = re.findall(
        r'<div[^>]*class="[^"]*psb-ep__paragraph[^"]*"[^>]*>(.*?)</div>\s*(?=<div[^>]*class="[^"]*psb-ep__paragraph|</section|</div>)',
        body,
        re.S,
    )
    if not blocks:
        # Fallback: extract individual sentences
        sents = re.findall(r'<[^>]*class="[^"]*psb-ep__sentence[^"]*"[^>]*>(.*?)</[^>]+>', body, re.S)
        return " ".join(strip_html(s) for s in sents if s.strip())

    out_lines = []
    for blk in blocks:
        tm = re.search(r'class="[^"]*psb-ep__time[^"]*"[^>]*>(.*?)</', blk, re.S)
        ts = strip_html(tm.group(1)) if tm else ""
        sents = re.findall(r'<[^>]*class="[^"]*psb-ep__sentence[^"]*"[^>]*>(.*?)</[^>]+>', blk, re.S)
        para = " ".join(strip_html(s) for s in sents if s.strip())
        if not para:
            para = strip_html(blk)
        if para:
            out_lines.append(f"[{ts}] {para}" if ts else para)
    return "\n\n".join(out_lines)


def fetch_happyscribe_index(slug: str) -> list[str]:
    url = f"https://podcasts.happyscribe.com/{slug}"
    body = http_get(url, timeout=20)
    prefix = f"/{slug}/"
    links = re.findall(rf'href="({re.escape(prefix)}[^"?#]+)"', body)
    return [l for l in dict.fromkeys(links) if "/episodes" not in l]


def parse_happyscribe_transcript(url: str) -> str:
    body = http_get(url, timeout=25)
    # HappyScribe renders speaker + timestamp + paragraph blocks
    paras = re.findall(r'<p[^>]*class="[^"]*paragraph[^"]*"[^>]*>(.*?)</p>', body, re.S)
    if not paras:
        return ""
    cleaned = [strip_html(p) for p in paras]
    cleaned = [p for p in cleaned if p and len(p) > 2]
    return "\n\n".join(cleaned)


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch weekly podcast episodes & public transcripts.")
    parser.add_argument("--days", type=int, default=7, help="Lookback window in days (default: 7)")
    parser.add_argument("--week", type=str, default=None, help="Output week label, e.g. 2026-W52")
    args = parser.parse_args()

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=args.days)
    # Reach back to the last issue if it is older than --days, so no episode falls in a gap.
    dates = [
        m.group(1)
        for f in (ROOT / "issues").glob("*.md")
        if (m := re.search(r"^date:\s*(\d{4}-\d{2}-\d{2})", f.read_text(encoding="utf-8"), re.M))
    ]
    if dates:
        last = datetime.fromisoformat(max(dates)).replace(tzinfo=timezone.utc)
        if last < cutoff:
            cutoff = last
            print(f"Last issue was {max(dates)}: looking back to then. Skip episodes that already have a card.")
    iso_year, iso_week, _ = now.isocalendar()
    week_label = args.week or f"{iso_year}-W{iso_week:02d}"

    out_dir = ROOT / "data" / "raw" / week_label
    out_dir.mkdir(parents=True, exist_ok=True)

    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    all_episodes: list[dict] = []
    failed_feeds: list[str] = []

    for show in config["shows"]:
        print(f"\n[{show['name']}] Checking RSS (since {cutoff:%Y-%m-%d})...", flush=True)
        try:
            eps = fetch_rss_episodes(show, cutoff)
        except Exception as exc:
            print(f"  RSS ERROR: {exc}", file=sys.stderr)
            failed_feeds.append(show["name"])
            continue

        if not eps:
            print("  No new episodes in window.")
            continue

        ps_links: list[str] = []
        hs_links: list[str] = []
        if show.get("podscripts_slug"):
            try:
                ps_links = fetch_podscripts_index(show["podscripts_slug"])
            except Exception as exc:
                print(f"  Podscripts index warn: {exc}", file=sys.stderr)
        if show.get("happyscribe_slug"):
            try:
                hs_links = fetch_happyscribe_index(show["happyscribe_slug"])
            except Exception as exc:
                print(f"  HappyScribe index warn: {exc}", file=sys.stderr)

        for ep in eps:
            transcript_text = ""
            source = "show_notes_only"
            transcript_url = ""

            # 1. RSS native transcript tag if present
            if ep["rss_transcript_url"]:
                try:
                    transcript_text = strip_html(http_get(ep["rss_transcript_url"], timeout=20))
                    if len(transcript_text) > 1000:
                        source = "rss_transcript"
                        transcript_url = ep["rss_transcript_url"]
                    else:
                        transcript_text = ""  # too short: fall through to the other sources
                except Exception:
                    pass

            # 2. Rank best candidate across Podscripts & HappyScribe
            if not transcript_text:
                candidates: list[tuple[float, str, str]] = []
                if ps_links:
                    p_match, p_score = find_best_link(
                        ep["title"], ps_links, f"/podcasts/{show['podscripts_slug']}/"
                    )
                    if p_match:
                        candidates.append((p_score, "podscripts", "https://podscripts.co" + p_match))
                if hs_links:
                    h_match, h_score = find_best_link(
                        ep["title"], hs_links, f"/{show['happyscribe_slug']}/"
                    )
                    if h_match:
                        candidates.append(
                            (h_score, "happyscribe", "https://podcasts.happyscribe.com" + h_match)
                        )

                for _, prov, full_url in sorted(candidates, key=lambda x: x[0], reverse=True):
                    try:
                        txt = (
                            parse_podscripts_transcript(full_url)
                            if prov == "podscripts"
                            else parse_happyscribe_transcript(full_url)
                        )
                        if len(txt) > 1000:
                            transcript_text = txt
                            source = prov
                            transcript_url = full_url
                            break
                    except Exception as exc:
                        print(f"  {prov} fetch warn ({ep['title'][:40]}): {exc}", file=sys.stderr)

            ep["transcript_source"] = source
            ep["transcript_url"] = transcript_url
            ep["transcript_words"] = len(transcript_text.split()) if transcript_text else 0

            if transcript_text:
                tr_path = out_dir / f"{ep['slug']}.txt"
                tr_path.write_text(transcript_text, encoding="utf-8")
                ep["transcript_file"] = str(tr_path.relative_to(ROOT))
            else:
                ep["transcript_file"] = None

            all_episodes.append(ep)
            print(
                f"  - {ep['published_date']} | {ep['duration_human']:>6} | "
                f"{source:<15} ({ep['transcript_words']:>5} words) | {ep['title']}"
            )

    manifest = {
        "week": week_label,
        "generated_at": now.isoformat(),
        "lookback_days": args.days,
        "episode_count": len(all_episodes),
        "failed_feeds": failed_feeds,
        "episodes": all_episodes,
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved manifest ({len(all_episodes)} episodes) -> {manifest_path.relative_to(ROOT)}")
    if failed_feeds:
        print(f"FAILED FEEDS: {', '.join(failed_feeds)}. Retry, or say so in the issue.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
