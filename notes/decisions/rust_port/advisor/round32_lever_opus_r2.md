# Round 32 choice of lever, Opus seat, round 2

Written 24 Nov 2026 by the Opus seat (claude-opus-5-5, high) against `round32/lever_brief_r2.md` (branch `round31`,
commit 84568afd3). I read both round 1 notes. Read-only work: no code edits, commits, games or Mac access. Scratch is
in `/tmp/round32_lever_opus/` (`r2_sample.py`, `r2_ceil.py`, plus the round 1 `load.py` extract of the 3,000 Round 29
world games). "Recomputed" means I computed the number from raw records with the named script.

## Summary

The synthesis meets my three round 1 objections: O1 through item 7, O2 through item 4, and O3 through item 5(b). The
sample reproduces exactly. One defect remains and I mark it blocking. Items 8, 9 and 11 use one gate that is never
defined for Phase 1. Read narrowly, that gate fails the early deck-building classes by construction, which would quietly
undo O1. Replacement text for item 9 is below, and the scratch files include `r2_reach.py`. If the coordinator adopts it as written, I agree with every item. The
other replacements are not blocking.

## Recomputed numbers

- **Sample (item 2).** The 500 deals with the smallest SHA-256 of `round32-shop-records-v1:<deal>` give 1,500 games.
  All 341 copy-deals that reached the Ante 8 Boss in the world (236 losses, 105 wins) add 155 games outside the
  sample, for **1,655 games on 599 deals, 544 / 542 / 569 by copy** (`r2_sample.py`). The sampled 500 deals hold 186
  of the 341 Ante 8 arrivals. Losses in the 1,655 by cell: Ante 5 Boss 239, Ante 6 Big 135, Ante 6 Boss 300, Ante 7 Big
  120, Ante 7 Boss 155, Ante 8 Boss 236.
- **Phase 1 cost (item 10).** Round 29 Stage B ran every chunk on the Mac (`round29/trail_audit.md`, row 1007,
  Amendment A1) at W=12 (`round29/stageB/stageB_mac.sh:33`). So the archived `seconds` are Mac worker-seconds. For these 1,655 games they average **104.0 s**
  (the whole world averages 103.0 s). Replay alone:

  | Rate per game | Mac, W=12, wall x 1.08 | Linux, W=8, x 2.70, wall x 1.09 |
  |---|---:|---:|
  | Archived, 104.0 s | 4.3 h | 17.6 h |
  | Round 31 pilot, 136.6 s | 5.65 h | 23.1 h |

  At the archived rate the 6-hour Mac cap leaves about 1.7 h for the identity batch (about 0.2 h) and the logger's
  overhead. At Round 31's rate it leaves 0.35 h, and Linux exceeds its 22-hour cap. Round 31's rate came from trigger
  games, which run longer than average, so the archived rate is the better forecast. The logger's overhead is
  unmeasured either way. The extension (item 2) adds 1,345 games, about **3.4 Mac hours** at the archived rate, and
  item 10 gives it no cap.
- **The floor (item 9).** `round30/facts/trackS.md:180`: E >= max(0.3, 100 x 2.8 x 0.041 / sqrt(1000)) = 0.363
  points. 280 x 0.041 / 31.62 = 0.363, which is 10.9 wins of 3,000.
- **Per-cell ceilings (item 9).** E for a class that qualifies in every losing game at one cell, with f_save = 1,
  half conversion, and conversion 1 at the Ante 8 Boss (`r2_ceil.py`, losses and survivors-to-win fractions from my
  round 1 note, section 2):

  | Losing cell | Ceiling (points) |
  |---|---:|
  | Ante 8 Boss | 7.87 |
  | Ante 7 Boss | 1.48 |
  | Ante 6 Boss | 1.08 |
  | Ante 7 Big | 0.60 |
  | Ante 5 Boss | 0.44 |
  | Ante 6 Big | 0.30 |

  E sums over cells, so the test that matters is the sum over every cell a shop can reach. For a shop before Ante A's
  blinds, horizon 1 reaches Ante A's Small, Big and Boss, and horizon 2 adds Ante A+1's three blinds. Summed ceilings
  over all 24 cells, with survivors-to-win fractions recomputed per cell from the 3,000 games (`r2_reach.py`):

  | Shop before Ante | Ceiling, horizon 1 | Ceiling, horizon 2 | Ceiling, any later cell | f_save needed at full exposure (horizon 2) |
  |---|---:|---:|---:|---:|
  | 2 | 0.06 | 0.14 | 12.44 | cannot pass |
  | 3 | 0.08 | 0.23 | 12.38 | cannot pass |
  | 4 | 0.15 | 0.68 | 12.30 | 0.53 |
  | 5 | 0.54 | 1.94 | 12.15 | 0.19 |
  | 6 | 1.40 | 3.54 | 11.62 | 0.10 |
  | 7 | 2.14 | 10.22 | 10.22 | 0.04 |

  If credit is limited to the estimator's reach, a class offered in the Ante 2-3 shops cannot pass the 0.363 floor
  even at f_save = 1. An Ante 4 class needs a mean rise of 0.53 in clear chance across every losing game it reaches.
  Round 24 found a 0.10 rise at only 6.3% of fights. These are the shops where deck building starts.

## Items

**1. The lever. AGREE.**

**2. Sample. AGREE**, with exact weights (not blocking). Replace the weighting sentence with: "Ante 8 Boss arrivals
(all 341) carry weight 1. Every other sampled game carries weight (3,000 − 341) / 1,314 = 2.0236, so the weights sum to
3,000. Every readout that is not specific to the Ante 8 Boss cell uses these weights, including the selection of
Phase 2's matched clears, because the extras were chosen on outcome. The 1,500 sampled games alone are reported as a
check." The extension trigger reads Phase 1's E_max under item 9's Phase 1 gate, since Phase 1 has no f_save.

**3. Antes. AGREE**, with one addition (not blocking). The list of loss cells leaves out the Ante 6 Big (273 losses
in the world, 135 in the sample) and the Ante 5 Big. Read out every Boss and Big cell from Ante 5 to Ante 8 that has
losses.

**4. Records. AGREE**, with one build check (not blocking). Telling an engine-illegal move from a wrapper-masked or
rule-excluded one must come from data already in hand at the decision (the action table, `env.action_masks()` and
the rule's own stop reason). If it needs an extra engine call, that call breaks "reads only" and must pass 5(b) like
any other change. The build report states which source each of the three labels comes from. R's per-pair fields are
already in memory: `replacement_rule.py:533-541` sets `mean_old`, `mean_new`, `r` and `lb` on every scored pair, and
only the best pair is kept in the row (`:545-551`). Logging the list is a read.

**5. Identity. AGREE**, with one wording fix (not blocking). In 5(b), "30 hash-chosen pairs" may not cover every
required feature by chance. Replace it with: "Candidates are ordered by SHA-256 of a fixed label. For each required
feature, take the first candidate that has it in the archive. Fill to 30 in hash order." The list of required
features stays as written.

**6. Phase 0. AGREE.**

**7. Analysis priority. AGREE.** This answers O1.

**8. Phase 2. AGREE**, with two changes that follow from item 9 (the first is part of the blocking item):
- Replace "item 9's exposure gate" with "item 9's Phase 1 gate".
- The second horizon needs a policy for the shop between the two bosses. Name it in the pre-registration (for example,
  the recorded baseline policy with no extra buy). Without it, horizon 2 is not defined.

**9. The floor. BLOCKING. Replace with:**

> **Phase 1 gate** (decides Phase 2 in item 8 and closure in item 11). E_max(class) = sum over losing cells c of
> (weighted losing games at c that had a qualifying offer of the class at a shop within the estimator's reach of c) /
> 3,000 x 1 x conversion(c). "Within reach" means c is a blind the estimator plays from that shop: horizon 1 runs to the
> next boss, horizon 2 to the following ante's boss. The class passes if E_max >= 0.363 points, it recurs in all three
> copies, and it appears on at least 10 distinct deals.
>
> **Plan floor.** E = the same sum with f_save(c) in place of 1. f_save(c) is Phase 2's *mean* rise in the estimated
> chance of clearing c, over the sampled qualifying states whose reach includes c. Horizon 2 counts only after its AUC
> against recorded outcomes reaches 0.70. Conversion(c) is half the archived survivors-to-win fraction, and 1 at the
> Ante 8 Boss. The class must recur in all three copies and on at least 10 distinct deals. Report E undiscounted and at
> a larger discount, with every triggered winner the change could weaken. Decline when plausible losses among winners
> erase the gain, or when missing coverage could explain the signal.
>
> **Beyond reach.** An offer earlier than the reach of the loss earns no credit in E. Every class also gets
> E_max(any), counted with qualifying offers at any shop before c. A class is reported **failed** only when E_max(any)
> is below 0.363 points as well. A class that fails the Phase 1 gate or the plan floor within reach, but whose
> E_max(any) clears 0.363, is reported **unresolved: pays beyond the estimator's horizon**. The report shows its
> exposure by copy and cell, and its within-reach E. The next lever council may send such a class straight to a
> spent-deal paired pilot with an early harm stop. It may not claim a Phase 2 effect beyond reach.

Why blocking. The brief's text credits "qualifying games before the cell" with an f_save measured at a different
blind. Read broadly, it takes a clear-chance rise measured at the Ante 3 or 4 Boss, which the losing game passed
anyway, and applies it to that game's Ante 6 loss. Read narrowly, an Ante 2-3 class cannot pass even at f_save = 1,
and an Ante 4 class needs f_save of 0.53 (table above), so the classes item 7 puts first fail by construction. The two
readings disagree, and the narrow one quietly undoes O1. The gate also decides whether 6 Mac hours of Phase 2 run
and whether the pass closes, so it cannot wait for the freeze. The replacement is Sol's round 1 rule (credit only
losses tied to the affected blind in the numerical screen; earlier persistent effects motivate a follow-up mechanism
check, `round32_lever_sol_r1.md`, "What comes after"), plus the "unresolved" label, which keeps the long-paying
classes from being closed as failures.

**10. Costs and caps. AGREE**, with two additions (not blocking):
- **Run order.** Play the 155 Ante 8 extras first, then the 500 deals in hash order with all copies of a deal
  together. A cap stop then leaves a complete Ante 8 census and a hash-prefix random sample. The weights in item 2 are
  recomputed for the completed prefix.
- **Extension cap.** At most 4 active Mac hours (15 Linux hours), priced from Phase 1's measured rate. Decide on the
  extension before Phase 2 starts.

The forecast for the reprice rule is the archived rate (4.3 Mac h, 17.6 Linux h) plus the identity batch's measured
overhead. If that repriced forecast exceeds the cap, the run order above decides what is kept.

**11. Stop rules. AGREE**, with one change that follows from item 9: "if no class passes item 9's Phase 1 gate, the
pass closes after Phase 1 with the records published. It reports 'nothing to act on' when no class is unresolved.
Otherwise it lists the unresolved classes for the next lever council, with their exposure by copy and cell."

**12. After. AGREE**, with one addition (not blocking). Recheck the deal ledger and shop26 Stage C's live reservations
before reserving 983000-985999. Stage C's pre-registration lists it as released unplayed
(`shop26/stageC_prereg.md:193`).

## Blocking items

- **Item 9** (with the follow-on wording in items 8 and 11): split the gate into a Phase 1 gate (E_max with f_save =
  1, credit limited to the estimator's reach) and a plan floor (E with the mean f_save at the credited cell). Report a
  class as failed only when its E_max over any earlier shop is also below the floor; otherwise it is unresolved. If the coordinator adopts the
  replacement text above as written, this objection is closed and I agree with every item.

VERDICT: DISAGREE (blocking: item 9, with its follow-on wording in items 8 and 11)
