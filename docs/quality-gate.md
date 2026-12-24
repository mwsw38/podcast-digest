# Quality gate

No issue is published until it passes both parts. GitHub enforces this: `.github/workflows/deploy-pages.yml` refuses to deploy without a passing review of the exact text.

## Part 1: automatic checks
`python3 scripts/quality_gate.py` must end with `GATE PASSED`. It checks style, links, completeness, that `site/` is up to date, and (where a browser is available) the layout on six screen sizes in light and dark mode.

## Part 2: one independent reviewer, at least 90 out of 100
The reviewer must be a **separate agent with a fresh context** that did not write or edit the issue. Give it only this file, the repository and the week code. Do not tell it what score you expect or defend the text. The writer never fills in or changes the scores.

If you cannot start a separate agent, stop. Do not review your own work. Leave the issue on a branch and tell Martin it needs a review.

| Key | Points | What earns them |
|---|---|---|
| `works` | 25 | Every link, picture, button and page does what it should. The reviewer runs the automatic checks. |
| `layout` | 15 | Looks like `docs/design.md` on phone and desktop. Nothing cut off, cramped or misplaced. |
| `pictures` | 10 | Each one shows something the text beside it talks about, is credited, and is public domain. An issue without pictures can score 7 at most. |
| `facts` | 25 | Claims match the episode transcripts in `data/raw/` and the cards. Sports results and health claims are checked by web search. Animal findings say so. |
| `writing` | 20 | Reads like a good human magazine writer, as in `issues/2026-W52.md` and `docs/style-brief.md`. |
| `complete` | 5 | Every section is there. Sources, dates, issue number and reading time are right. |

**Blockers fail the issue whatever the score:** an invented fact, quote or result; health advice that could hurt someone; a broken page; raw transcripts or private information in the repository.

### How to review
1. Read the issue twice: once as a reader, once checking every claim.
2. Check at least ten factual claims, including every sports result and every row of the "Worth doing?" table. Say how each was checked. A claim that cannot be checked costs points; it is never assumed right.
3. Look at the pages at 390 and 1280 pixels wide if a browser is available.
4. Take points off for each problem and name it. Do not round up to reach 90.
5. Save `reviews/<YYYY-Www>.json`:

```json
{
  "week": "2026-W52",
  "reviewer": "separate agent, round N (no model names)",
  "independent": true,
  "date": "2026-12-24",
  "fingerprint": "output of: python3 scripts/quality_gate.py --hash",
  "scores": {"works": 0, "layout": 0, "pictures": 0, "facts": 0, "writing": 0, "complete": 0},
  "blockers": [],
  "claims_checked": ["claim: how it was checked"],
  "findings": ["what cost points, and how to fix it"]
}
```

## After the review
- **90 or more, no blockers:** run `python3 scripts/quality_gate.py --require-review`, then publish.
- **Below 90:** fix every finding, rebuild, and get a new review. Any change to the issue, its cards or its pictures makes the old review invalid.
- **Still below 90 after three rounds:** stop, leave it on a branch, and tell Martin what is wrong. A late issue is better than a bad one.
