# Readers kit

**This kit tests first-pass verdicts.** The full check in `full/` has since answered every citation and every logic fault,
and it replaces the first pass where they differ. Compare with `full/citations.csv` and `full/contradictions.csv`.

This kit asks a different question from the audit. The audit asked whether Lexifina's reported faults stand. This kit
asks how well another reader, a person or a model, reproduces our settled verdicts when given the same texts.

**What it contains:**
- `items.jsonl`: 200 items. Each has:
  - an `id`;
  - the reported problem;
  - the official texts, quoted from the US Code (release point 119-154) or the eCFR (11 December 2026);
  - links.

  It contains no verdict and no reason, and nothing about who decided.
- `answers.csv`: the settled verdict for each id, with the rule code, defect subtype and materiality.
- `prompt.md`: the neutral prompt. Use it unchanged.
- `score.py`: compares a reader's answers with `answers.csv`. It reports, with Wilson intervals:
  - agreement overall;
  - agreement by verdict;
  - agreement on whether the problem stands, with Cohen's kappa;
  - agreement on the rule code;
  - agreement on materiality;
  - a confusion table.

**How the items were chosen.** `scripts/merge/readers_build.py` draws by stable hash only from verdicts settled by
reading. It never uses verdicts that rest on one audit alone without a reading. It also leaves out the 60 spot-check
items.

The draw aims for balance across verdicts. Three verdicts have few read-confirmed items: OPEN_TERM, material
defects and NO_OVERLAP. The shortfall was filled from the largest classes, also by hash. The final mix:

| Settled verdict | Items |
|---|---:|
| RESOLVED_BY_RULE | 52 |
| GENUINE_DEFECT, cosmetic | 45 |
| SATISFIABLE | 35 |
| MISREAD | 30 |
| TEXT_MISMATCH | 17 |
| OPEN_TERM | 8 |
| GENUINE_DEFECT, material | 7 |
| NO_OVERLAP | 6 |

By part: 117 reference faults (Part 1), 79 logic faults (Part 2), 3 priority cycles, 1 number drift.

**How to run** (not run here):

1. For each line of `items.jsonl`, fill `prompt.md` with the item's fields and collect the answer. Save one JSON
   object per line: `{"id": "R001", "text": "<the five-line answer>"}`.
2. Score the answers:

   ```bash
   python readers/score.py responses.jsonl
   ```

**Limits.** The settled verdicts are our reading, checked by a blind re-reading where they came from one audit. They
are not ground truth. Agreement measures how closely a reader matches us, not whether either is right. The
`spotcheck/` kit is the check on us.
