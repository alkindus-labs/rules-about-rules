# Reader 1 Count — All 1,516 Reported Logic Faults

Independent blind reading of all 1,516 items in `full/packets/packet_01.md`–`packet_76.md` under `full/READING_RULES.md`, with no access to earlier verdicts, audit outputs, or the repository.

- **Packets 01–05 (100 items):** Gemini 4 Neon (XHigh), 4 concurrent calls, 34m 24s (`2,064s`).
- **Packets 06–76 (1,416 items):** Gemini 4 Neon (High), 8 concurrent calls, 76m 37s (`4,597s`).
- **Verification:** `full/check_reader1.py` passed — 1,516 / 1,516 unique IDs matching `out/part2_merged.parquet`, 0 missing, 0 repeated, 0 blank, 0 schema errors, and **1,516 / 1,516 literal character-for-character exact quote matches** to the official law text.

## Headline count

| Answer | Count | Share | Active (`spent: false`) | Spent (`spent: true`) |
|---|---:|---:|---:|---:|
| **`stands`** | **1,359** | **89.6%** | 1,206 | 153 |
| — `material` | 973 | 64.2% | 866 | 107 |
| — `cosmetic` | 386 | 25.5% | 340 | 46 |
| **`falls`** | **157** | **10.4%** | 137 | 20 |
| **Total** | **1,516** | **100.0%** | **1,343** | **173** |

## Breakdown of `falls` (157 items)

| Reason code | Count | Share of all 1,516 | Share of `falls` |
|---|---:|---:|---:|
| `SATISFIABLE` | 69 | 4.6% | 43.9% |
| `RESOLVED_BY_RULE` | 45 | 3.0% | 28.7% |
| `MISREAD` | 26 | 1.7% | 16.6% |
| `NO_OVERLAP` | 9 | 0.6% | 5.7% |
| `TEXT_MISMATCH` | 5 | 0.3% | 3.2% |
| `OPEN_TERM` | 3 | 0.2% | 1.9% |

### `RESOLVED_BY_RULE` by rule code (45 items)

| Rule code | Rule | Count |
|---|---|---:|
| `R2` | Specific over general (with carve-out words quoted) | 19 |
| `R1` | Express priority words | 12 |
| `R6` | Effective dates | 7 |
| `R3` | Later over earlier | 3 |
| `R9` | Official editorial move | 2 |
| `R4` | Higher over lower | 1 |
| `R10` | Other controlling rule | 1 |

## Breakdown by Lexifina kind and corpus

| Kind | `stands` | `falls` | Total | | Corpus | `stands` | `falls` | Total |
|---|---:|---:|---:|---|---|---:|---:|---:|
| `contradiction` | 835 | 132 | 967 | | eCFR (`/us/cfr/`) | 1,032 | 121 | 1,153 |
| `impossibleRule` | 216 | 17 | 233 | | US Code (`/us/usc/`) | 261 | 30 | 291 |
| `invertedRule` | 109 | 0 | 109 | | Public Laws (`/us/pl/`) | 45 | 5 | 50 |
| `circular` | 86 | 2 | 88 | | Federal Register (`/us/fr/`) | 16 | 1 | 17 |
| `conflictingDefinition` | 59 | 5 | 64 | | Presidential (`/us/pres/`) | 5 | 0 | 5 |
| `gap` | 54 | 1 | 55 | | **Total** | **1,359** | **157** | **1,516** |

## Items whose quoted text is reserved/removed in the pinned sources (3 items)

All 1,516 packets contain verbatim text from the pinned official sources (OLRC US Code release point 119-154, eCFR as of 11 December 2026, govinfo enrolled Public Laws, and Federal Register full texts). Three items have been reserved in the pinned 2026-12-11 eCFR (their official `[Reserved]` headings appear in their packets):

1. `add51cd89de0` — `15 CFR 742.9(a)(3)(i)` (`§§ 742.9-742.10 [Reserved]`)
2. `f6e7396509e7` — `15 CFR part 742, Supplement No 1 to Part 742, paragraph (4)` (`Supplement No. 1 to Part 742—[Reserved]`)
3. `509012608351` — `45 CFR 1304.3(c)` (`PARTS 1302-1306 [RESERVED]`)
