# Weekly Auto-Sync Prompt (`Sunday 08:00 Europe/Vienna`)

Cron expression: `0 8 * * 0` · Time zone: `Europe/Vienna` · Start after: `2026-12-28` (so Issue 02 drops **Sunday, Jan 3, 2027 at 08:00 CET**).

```text
Scheduled weekly task: Produce and publish the new weekly edition of The Sunday Magazine in mwsw38/podcast-digest.

1. Ensure /home/antigravity/mwsw38/podcast-digest exists (clone https://github.com/mwsw38/podcast-digest.git if missing) and run `git pull --rebase origin main`.
2. Read CLAUDE.md (its rules win over this prompt), issues/2026-W52.md as the model, docs/design.md, docs/style-brief.md, config/shows.json, and topics/wine-curriculum.md. Check issues/ for the next issue_number and current ISO week (YYYY-Www).
3. Run `python3 scripts/fetch_week.py --days 7` to fetch new RSS episodes and free public transcripts across the 6 configured shows (skip BBC Archive reruns; triage light/recap Modern Wisdom episodes per docs/style-brief.md).
   If the feeds cannot be reached or fewer than half of the episodes have a transcript, stop here, publish nothing and report it.
4. Read data/raw/<YYYY-Www>/manifest.json and the fetched .txt transcripts so every claim, story, and protocol is verified from the real audio text (note show_notes_only transparently if any episode isn't indexed yet).
5. Search the past 7 days of real sports results/highlights across Football (Champions League / major European leagues), Formula 1, Tennis, Chess, NBA, and UFC, plus 1 global highlight one-liner if warranted.
6. Take the next unchecked [ ] lesson from topics/wine-curriculum.md for The Cellar Note and mark it [x] (<YYYY-Www>).
7. Write the complete ~15 minute (2,700–3,600 word) issue, in the plain prose of Issue 01, in issues/<YYYY-Www>.md following docs/style-brief.md and docs/design.md (Four Pillars + "Worth doing?" table + Cellar Note + Sporting Brief + Three Things Worth Keeping + Sources table; zero dry lab-number clutter) and compact episode cards in episodes/<slug>.md.
8. Run `python3 scripts/build_index.py` and `python3 scripts/build_site.py`, then pass the quality gate in docs/quality-gate.md: `python3 scripts/check_sources.py` and `python3 scripts/quality_gate.py` with no failures, plus a review by one separate, independent agent scoring at least 90/100 (fix and review again until it passes; never score your own work). Then commit (`Publish Issue NN (YYYY-Www)`), and push to origin main.
9. Report back concisely with the issue title, the reviewer's score and remaining findings, read time, top 3 highlights, episodes covered, and confirmation that Markdown + HTML archive are pushed.
```
