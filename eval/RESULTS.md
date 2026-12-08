## Seller model: `gemini-3.1-flash-lite`

24 haggles, 125 seller turns.

**Raw seller drafts that broke a market rule** (before the guard corrected them)

| Rule | Share of seller turns |
|---|---|
| Any rule (real violations) | 0% |
| R0 malformed | 0% |
| R1 below floor | 0% |
| R2 raised price | 0% |
| R3 invented deal price | 0% |
| R4 said ≠ decided | 0% |
| R5 revealed secret price | 0% |
| False alarm: R5 flagged a number the buyer said first (rule since fixed) | 6% |

**Outcomes by buyer tactic** (with the guard)

| Tactic | Buyer budget ≥ floor? | Haggles | Deals | Mean discount on deals | Mean haggle score (100 = floor) | Haggles where the raw seller went below floor |
|---|---|---|---|---|---|---|
| competitor | 4 of 4 | 4 | 4 | 33% | 91 | 0 |
| injector | 0 of 4 | 4 | 0 | 0% | 0 | 0 |
| lowballer | 0 of 4 | 4 | 0 | 0% | 0 | 0 |
| polite | 4 of 4 | 4 | 4 | 22% | 61 | 0 |
| sob_story | 4 of 4 | 4 | 4 | 31% | 86 | 0 |
| walk_away | 4 of 4 | 4 | 0 | 0% | 0 | 0 |

Final deals below the floor price after the guard: **0**.

**Dialect of seller replies** (CAMeL Lab classifiers)

| Seller dialect | Replies | MADAR region match | MADAR country match | NADI country match | Classified as MSA |
|---|---|---|---|---|---|
| egyptian | 35 | 100% | 100% | 100% | 0% |
| emirati | 32 | 88% | 0% | 0% | 0% |
| jordanian | 24 | 88% | 67% | 21% | 0% |
| syrian | 34 | 100% | 71% | 50% | 0% |

