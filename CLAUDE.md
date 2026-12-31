# CLAUDE.md — The Sunday Magazine (`podcast-digest`)

Weekly 15 minute cross-linked synthesis magazine & concept library for Martin.

## Authoritative Specs
If the scheduled prompt disagrees with the files below, **the files win**. `issues/2026-W52.md` is the approved model for voice and format: read it in full before writing, and copy its structure exactly.
- **Shows & feeds:** `config/shows.json`
- **Look, cover fields & pictures:** `docs/design.md` *(read before writing any issue)*
- **Voice, structure & pillars:** `docs/style-brief.md` *(read before writing any issue)*
- **Progressive wine lessons:** `topics/wine-curriculum.md` *(take the next `[ ]` item and mark `[x]` with the week code)*

## Weekly Workflow (Runs Every Sunday 08:00 Europe/Vienna)
1. Pull latest: `git pull --rebase origin main`.
2. Fetch new RSS episodes + free public transcripts (it reaches back to the last issue by itself; skip episodes that already have a card):
   ```bash
   python3 scripts/fetch_week.py --days 7
   ```
   **No sources, no issue.** If the feeds cannot be reached, or fewer than half of the episodes have a transcript, stop: publish nothing and tell Martin what failed. Never write from memory, from titles or from general knowledge about a show.
3. Inspect `data/raw/<YYYY-Www>/manifest.json` and read the fetched `.txt` transcripts.
4. Search the past 7 days of sports news for **The Sporting Brief** (Football/Champions League, F1, Tennis, Chess, NBA, UFC + 1 global highlight one-liner if warranted).
5. Check `topics/wine-curriculum.md` for the next unchecked **Cellar Note** lesson and mark it `[x] (<YYYY-Www>)`.
6. Write the complete ~15 minute issue in `issues/<YYYY-Www>.md` strictly following `docs/style-brief.md` + compact episode reference cards in `episodes/<slug>.md`.
7. Rebuild concept hubs, `README.md`, and the multi-week HTML magazine (`site/`):
   ```bash
   python3 scripts/build_index.py
   python3 scripts/build_site.py
   ```
8. **Quality gate (`docs/quality-gate.md`), never skipped:** run `python3 scripts/check_sources.py` and `python3 scripts/quality_gate.py` and fix everything. Then have one independent reviewer (a separate agent, not the writer) score the issue. It needs 90 out of 100 and no blockers. Fix and review again until it passes.
9. Commit with a clear message (`Publish Issue NN (YYYY-Www)`) and push to `main`.

## Non-Negotiable Rules
- **No lab-number clutter:** Keep numbers visual and intuitive (like % or timeframes), not clinical sample sizes (`n=44`) or raw milligram splits.
- **Health evidence discipline:** Every health protocol gets a plain-English strength rating and an **ADOPT / SKIP / WATCH / CLINICAL** verdict.
- **Say when a finding is from animals.** Name it in the sentence itself ("in mice"), not only in the scorecard. Write "suggests", not "proves", for a single study.
- **Check for newer evidence** (PubMed or web search) before a health verdict, above all when the episode is a rebroadcast.
- **Failed feeds:** if `fetch_week.py` exits with an error, retry it. If one feed still fails, leave that show out and say so in the issue. If most fail, stop (see step 2).
- **Every detail comes from a source you opened.** Quotations are copied word for word from the transcript. Anything from outside the episode is said to be so, and its sentence links to the source.
- **Never fabricate facts or scores:** If a show has `show_notes_only`, note it transparently; verify every sports result via web search.
- **Standard relative Markdown links** (`../episodes/...`, `../topics/...`) so everything works natively on GitHub web/mobile without Obsidian.
