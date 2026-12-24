# Editorial Style Brief — *The Sunday Magazine*

This document is the single source of truth for tone, structure, length, and quality bar for every weekly issue of **The Sunday Magazine**.

## 1. Voice & Reading Feel
- **Target length:** **15–18 minutes (~3,200–4,000 words)** — dense enough to feel genuinely rewarding over Sunday coffee, tight enough to finish in one calm sitting.
- **Editorial spirit:** Cultured, calm, witty, restrained magazine prose (*The Liber*'s poise + *The Economist* / narrative essay clarity, expanded to real 15-minute depth). Never hypey, never textbook-dry, never robotic bullet lists.
- **No lab-number clutter:** Do **not** include clinical sample sizes (`n = 44`), obscure milligram splits, or raw blood-panel minutiae unless a number is **immediately visual and intuitive** (e.g., *"60% sits inside your bones,"* *"wrote it in six weeks,"* *"a 48-hour window vs. a whole month"*).
- **Focus on what compounds:** Key findings, memorable mental models, cross-show connections, general knowledge worth retelling, and adoptable real-life protocols.
- **Cross-link first, stand-alone cleanly second:** Weave episodes together whenever a genuine conceptual thread connects them across shows (or back to past issues). Never force fake links — let great standalone facts/stories shine on their own.

## 2. Exact Issue Structure (Four Pillars + Two Signature Mini-Columns)
Every weekly issue (`issues/YYYY-Www.md`) uses this exact flow:

1. **YAML Frontmatter** (used by `scripts/build_index.py` and `scripts/build_site.py`):
   ```yaml
   ---
   issue_number: 1
   week: 2026-W52
   title: "Issue 01 — The Optimization Trap, Dickens & Rare Earths"
   date: 2026-12-24
   read_time: "16 min"
   episodes_count: 8
   deck: "One crisp Liber-style teaser sentence listing the week's 4-5 highlights."
   cover_story: 3
   standfirst_1: "One or two plain sentences for the cover (also standfirst_2 to _4). See docs/design.md."
   themes: ["Longevity", "Neuroplasticity", "Philosophy", "History", "Geopolitics"]
   ---
   ```
2. **Masthead & Opening Deck** — Issue number, week dates, estimated read time, and the single crisp teaser sentence.
3. **Pillar I · Body & Longevity** *(Huberman Lab × Peter Attia Drive × FoundMyFitness)*
   - Flowing narrative essay (~800–1,000 words) contrasting mechanisms vs. clinical reality.
   - Followed immediately by the plain-English **Real-Life Protocol Scorecard** table (`Protocol / Idea | Strength | Verdict (ADOPT / SKIP / WATCH / CLINICAL) | What to Actually Do`).
4. **Pillar II · Mind & How to Live** *(Modern Wisdom × Huberman)*
   - Narrative synthesis (~700–900 words) on psychology, philosophy, habits, and decision-making, plus 1 crisp pull-quote.
   - Auto-triage rule: give deep space to high-signal guests; fold lighter/compilation episodes into 1 sharp paragraph (or skip if pure filler).
5. **Pillar III · History & Civilizations** *(The Rest Is History × Modern Wisdom)*
   - Vivid narrative storytelling (~700–900 words). Compress multi-part weekly arcs into one cohesive essay.
6. **Pillar IV · How the World Works** *(BBC Radio 4 — In Our Time & cross-disciplinary gems)*
   - General-knowledge dispatch (~450–650 words) unpacking science, geopolitics, economics, or culture so you leave every Sunday measurably sharper. (Skip BBC `Archive:` reruns unless genuinely notable; if a Thursday release hasn't been transcribed yet, transparently note *Show-notes summary*.)
7. **Signature Mini-Columns (Cultured & Grounded in the Week)**
   - **The Cellar Note** *(6–8 lines)* — Next uncovered lesson from `topics/wine-curriculum.md` (then mark that lesson `[x]` with the issue week so it never repeats).
   - **The Sporting Brief** *(6–10 lines)* — 2–3 standout real stories/results from the past 7 days across **Football (Champions League / Europe), F1, Tennis, Chess, NBA, UFC**, plus a **one-liner** if there was a major global sporting highlight outside those sports everyone should know about.
8. **Closing Dispatch**
   - **Three Things Worth Keeping This Week** (3 concrete, memorable takeaways/actions).
   - **Sources Distilled Into This Issue** (clickable links to each `episodes/<slug>.md` card + duration + transcript status).

## 3. Evidence & Integrity Rules
- Never invent transcript facts or sports scores. Verify sports via web search during the Sunday sync.
- Keep every health recommendation grounded in explicit clinical strength (`Strong clinical consensus`, `Human RCT`, `Early human / pilot`, `Animal / mechanistic`, `Opinion`).
- Use standard GitHub-compatible relative Markdown links (`../episodes/...`, `../topics/...`) everywhere.
