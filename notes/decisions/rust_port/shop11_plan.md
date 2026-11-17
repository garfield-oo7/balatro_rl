# shop11 plan: LH v2 + AO, a 2x2 on the shop10v finals (obs v2)

Status: Sol plan r1 AGREE (advisor/shop11_plan_sol_r1.md); its five should-fixes go into the build (14 Nov 2026). Decided under the owner's standing instruction (decide on the
recommendation, keep the owner updated); the decisions are in `notes/decisions/owner_questions.md`, "Round 12
(shop11), decided by recommendation".

## 1. Facts (checked 14 Nov 2026)

| Fact | Evidence |
|---|---|
| Base: `shop10v_s1-s3` finals on the Mac, `~/jru/shop10_run/runs/jackdaw_0.2.3+scoreapi.597d581/shop10v_sK/final.zip`; sha256 a568042c / 1f1ed510 / 4c58d518, equal to the pins | `shasum` on the Mac, 14 Nov 03:11 SGT; `shop10/results/training/finals_shop10v.sha256` |
| Cells A (`shop10v_sK+ov2`) and AO (`+shopAO`) recorded by shop10: validity PASS, Sol post-evaluation r1 AGREE. The validated file `~/jru/shop10_run/out/panel/results.json` (sha256 in `shop10/results/results.sha256`) holds per-game rows and the per-blind stream (`blinds`: seed, ante, blind_no, outcome, ...) | `shop10/results/validity.txt`, `readout.txt`; `advisor/shop10_eval_sol_r1.md` |
| LH v2 exists and is tested (shop09 H5, `tests/test_shop09_lh.py`) but has never played a panel: arm `LH2` in `rust_scripted_shop.ARMS` (`lh=2`), obs v2 only. LH replaces the network's PlayHand / Discard from Ante 5, steps aside under gates F, J and the Stone preview suppression. AO (`ao=True`) reorders jokers at shop exit, Antes 3-8 | `scripts/rust_scripted_shop.py:66-72,1113-1150`; `scripts/lookahead_hand_rule.py:215-392`; `shop09/preregistration.md` section 3 |
| No combined arm exists. LH and AO act at different decisions (hand play vs shop exit), and the controller reads each flag separately, so one arm with both flags needs only an `ARMS` entry and the arm-name keyed lines in `rust_shop_panel.py` (the LH2 v2 refusal at line 236, `summarize` lines 371-378) | code |
| The identity: `identity()` adds `ao` and `lh` blocks by flag; the v2 digest covers `public_view.V2_SOURCES` and the native crate, not `rust_scripted_shop.py` or `rust_shop_panel.py`. The planned edits leave the A and AO identities unchanged | `scripts/rust_shop_panel.py:176-221`; `scripts/public_view.py:438-460` |
| Cost: shop07's three LH v1 cells took about 3.5 h on the Mac at W=10 (14:30Z-18:00Z, 11 Nov); v2 speed is unmeasured. Six cells: about 7-8 h (estimate; the smoke gives the projection). The panel driver runs one job per (agent, arm) unless `--chunks` splits it | campaign rows 2026-11-11T12:18:46Z, 14:29:55Z, 18:04:51Z; `rust_shop_panel.py:307-320` |
| The shop07 LH numbers (LH-A +0.346 on v1) are not honesty-certified (correction row 2026-11-13T12:20:03Z); they are not a comparator here | campaign log |
| shop10 diagnostics to carry (Sol shop10 note 7): shop10v ends in Antes 5-6 in 533/900 A and 517/900 AO games; AO lifts the 18+ tail 140 -> 165 games, wins 7 -> 9; copy s2 uses shop consumables much less | `advisor/shop10_eval_sol_r1.md` |

## 2. Design

Four cells per copy, all played on obs v2 by the same `shop10v_sK` model on the panel deals 100000-100299, greedy:

| | no LH | LH v2 |
|---|---|---|
| no AO | A (recorded, shop10) | **LH2** (new) |
| AO | AO (recorded, shop10) | **LH2AO** (new) |

New: 2 arms x 3 copies = 6 cells x 300 deals. No training, no reward terms, no new deals.

## 3. Readouts

All differences are in blinds beaten, deal-paired copies-mean (per deal, the mean over the three copies of the arm difference), with
the usual paired normal-approximation 95% interval (1.96 x sample sd / sqrt(300)) as in `logs/shop01c_primary.py`; per-copy differences beside them. The CIs
are deal uncertainty, conditional on these three copies.

- **P (primary, the owner's rule: Round 10 Q1, carried by Round 11 Q5):** LH2AO minus AO.
  - Exposure gate first: in every copy, at least 30 of the 300 LH2AO games in which LH changed the network's choice
    at least once (`lh_changed > 0`). A copy below 30: INADEQUATE EXPOSURE, no verdict. `lh_stepped_aside` and
    `lh_decisions` reported beside it.
  - HELPS: gate met, all three copies present, lower CI end above 0, loophole review clean. The next plan teaches hand
    play from LH (a teacher, never a reward term); it comes to the owner as a decided-by-recommendation plan.
  - HURTS: upper CI end below 0. NO MEASURED READING: the CI includes 0. Either way, hand play from LH is not the next
    training pass; the next round chooses between late-game starts (C) and the other options, with C costed.
- **Descriptive (no rule):**
  - L_A = LH2 minus A (the LH effect without AO);
  - O_LH = LH2AO minus LH2 (the AO effect with LH); O_A = AO minus A is shop10's, restated;
  - I = interaction, per deal the copies-mean of (LH2AO - AO - LH2 + A), with one CI on it (P minus L_A per deal).
- **Diagnostics (counts, no CIs), per copy and cell:** final-ante histogram, games at 18+ blinds, wins and the deals
  won or lost against the paired cell, LH counters (decisions, replaced, changed, stepped aside, face-down), AO
  firings, mean steps, shop actions, shop consumable use.

## 4. Build (small; one sub-agent, Opus 5.5, Linux edits only, tests run on the Mac)

1. `rust_scripted_shop.ARMS["LH2AO"] = dict(scripted=False, money=False, lh=2, ao=True)`.
2. `rust_shop_panel.py`: key the v2 refusal and the `summarize` LH/AO fields on the arm's flags, not its name.
   Arms A and AO produce byte-identical identities and summaries (test).
3. `scripts/shop11_check.py` (imports shop10_check helpers where they fit):
   - `verify-pins`: the three finals' sha256, shop10's `results.json` sha256, the v2 digest equal to shop10's.
   - `expected`: the six new identities from `identity()` at the run commit, written to `out/E11.json`.
   - `validity` on the new results: 6 cells, exactly one job each, deals 100000-100299 once each, masked_taken 0,
     dead ends 0, truncated 0, identities equal to `E11.json`, each copy's two arms played by the same model hash as
     shop10's recorded cells of that copy, and **the Ante 1-4 check**: every LH2 game equals the recorded A game, and
     every LH2AO game the recorded AO game, in the per-blind stream for every blind of Antes 1-4 (and in the game
     row when the game ended before Ante 5). Any mismatch: INVALID RUN.
   - `record`: from the validated file into `data/jackdaw_0.2.3` (`--record-from`), entry "shop11 LH v2 + AO".
   - `readout`: section 3, from the validated new file and shop10's pinned `results.json`.
4. Tests: the arm entry and the flag keying (A/AO unchanged), the Ante 1-4 check (a planted mismatch fails),
   the readout arithmetic on a small synthetic set (interaction = P - L_A per deal), the gate thresholds (29 / 30).
5. `notes/decisions/rust_port/shop11/results/panel.sh`, on the shop10 `panel.sh` pattern: verify-pins, expected,
   panel LH2AO first (the primary), then LH2, `--chunks` so that all workers are busy, validity, sha256, record,
   readout; status file with ALLDONE or STOP.

## 5. Tests and run (minimum list)

1. Unit tests once on the Mac at the final code: the new tests, `test_shop09_lh.py` (first LH v2 panel),
   `test_rs_shop_panel.py`, `test_shop10_check.py`.
2. One smoke at the final code: `shop10v_s1+ov2` on arms LH2 and LH2AO, 10 non-panel deals (900000-900009),
   showing LH decisions and AO firings above zero in the same game, the isolation asserts passing, the provenance
   (model, obs v2, digest) in the identity, and the time per game for the projection.
3. Pins: verify-pins.
4. The panel: a scratch clone `~/jru/shop11_run` from a bundle of the branch at the run commit, the finals and
   shop10's `results.json` read from `~/jru/shop10_run` (read-only; symlinks). nohup, status file, a completion wake.
   W from `scripts/machine.py`. No native/ or observation code changes, so no clean-clone regression.
5. Validity, record, readout; one Sol result review; then the write-up (lab-notebook entry on main, README row,
   results page rebuilt on the Mac, both URLs to the owner) and the handoff.

## 6. Stop rules

- Validity FAIL or a raised isolation / mask assert: nothing recorded; the cell is investigated; the owner is told.
- A result that looks like a loophole (for example LH gains from a stepped-aside path or from masked actions): to the
  owner before any write-up claim.
- The Mac: available until the owner withdraws it; a withdrawal stops the panel at a finished checkpoint (resumable).
