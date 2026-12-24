# CLAUDE.md — Podcast Digest

Weekly cross-linked podcast synthesis newsletter & concept library for Martin.

## Tracked Shows
Defined in `config/shows.json` (single source of truth):
- **Huberman Lab** (2/wk)
- **Modern Wisdom** (3/wk — auto-triage banter/recaps vs. high-signal guests)
- **The Peter Attia Drive** (1/wk — clinical longevity counterweight to Huberman)
- **The Rest Is History** (2+/wk — compress multi-part weekly arcs into one narrative)
- **BBC Radio 4 — In Our Time** (1/wk — ignore `Archive:` reruns unless notable)
- **FoundMyFitness** (bonus monthly feed when new episodes drop)

## Weekly Workflow
1. Pull latest: `git pull --rebase origin main`.
2. Fetch last 7 days of RSS episodes + free public transcripts:
   ```bash
   python3 scripts/fetch_week.py --days 7
   ```
3. Read `data/raw/<YYYY-Www>/manifest.json` and the fetched `.txt` transcripts.
4. Synthesize one **15–20 minute (~3,500–4,500 word)** weekly newsletter in `issues/<YYYY-Www>.md` following `docs/style-brief.md` (once finalized) + compact episode reference cards in `episodes/<slug>.md`.
5. Rebuild concept hubs and `README.md`:
   ```bash
   python3 scripts/build_index.py
   ```
6. Commit and push to `main`.

## Evidence & Accuracy Rules
- **Health & longevity claims** must carry an explicit evidence tag:
  - `[Human RCT / Consensus]`
  - `[Observational / Early Human]`
  - `[Mechanistic / Animal Only]`
  - `[Opinion / Anecdote]`
- When Huberman and Attia (or guests) diverge on strength of evidence, **flag the contrast explicitly**.
- Never invent episode details. If a transcript wasn't indexed yet (`show_notes_only`), mark that episode clearly as `[Show-notes summary]` rather than pretending you read the full audio.
- Use **standard GitHub-compatible relative Markdown links** (`[Topic](../topics/sleep.md)`) so everything works natively on GitHub web/mobile without requiring Obsidian.
