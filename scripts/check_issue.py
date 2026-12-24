#!/usr/bin/env python3
"""Fail if this week's issue is missing or not live. Run by .github/workflows/missed-issue-alert.yml.

Usage: python3 scripts/check_issue.py [--today YYYY-MM-DD] [--no-site]
"""

import argparse
import re
import sys
import time
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://mwsw38.github.io/podcast-digest"
MAX_AGE_DAYS = 5  # issues are weekly, so on a Sunday anything older means this week's is missing


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", type=date.fromisoformat, default=datetime.now(timezone.utc).date())
    ap.add_argument("--no-site", action="store_true")
    args = ap.parse_args()

    found = []
    for f in (ROOT / "issues").glob("*.md"):
        m = re.search(r"^date:\s*[\"']?(\d{4}-\d{2}-\d{2})", f.read_text(encoding="utf-8"), re.M)
        if m:
            found.append((date.fromisoformat(m.group(1)), f.stem))
    if not found:
        print("No issue with a date found in issues/.")
        return 1

    day, week = max(found)
    age = (args.today - day).days
    if age > MAX_AGE_DAYS:
        print(f"No new issue this week. The latest is {week}, dated {day} ({age} days old).")
        return 1

    if not args.no_site:
        url, err = f"{SITE}/issues/{week}.html", None
        for attempt in range(3):
            try:
                with urllib.request.urlopen(url, timeout=20):
                    err = None
                    break
            except Exception as exc:
                err = exc
                time.sleep(5)
        if err:
            print(f"Issue {week} was written, but its page is not live: {url} ({err})")
            return 1

    print(f"OK: {week}, dated {day}, is published.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
