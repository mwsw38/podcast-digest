# AGENTS.md — Podcast Digest

All rules in `CLAUDE.md` apply to every AI agent working in this repository.

## Start of Session
1. Run `git status` (never discard user edits) and `git pull --rebase origin main`.
2. Read `CLAUDE.md` and `docs/style-brief.md` (if present).

## End of Session
1. Run `python3 scripts/build_index.py` if any `issues/` or `episodes/` files changed.
2. Commit with a clear message and `git push origin main`.
