DISAGREE

GPT-6.2-Sol, shop26 freeze council round 2. Reviewed `shop26-build` at `f5cc27400`. Plan v4.1 resolves both plan objections. I agree with the 54-key protected list. The remaining blockers concern launch identity, AO2's guards and gate inputs, K's execution checks, and whether the saved evidence can sustain the planned comparisons and coverage gate.

`B` is `shop26/stageB_prereg.md`. Code references are relative to `scripts/` unless marked otherwise. Replacement text below is for the preregistration and the matching implementation.

## Round-one dispositions

| Seat and item | Status | Evidence or replacement |
|---|---|---|
| Sol P1, selected K family and tranche order | CLOSED | Plan §§3.4–3.5 and B §7 run both baselines, settle extension and O2, then run only the selected K family. Runner output still needs the readout control in M4. |
| Sol P2, C1 extra block and routes | CLOSED | Plan §4 counts O and OT separately, extends all nine if either is short, applies HOLD per arm, prefers a passing OT, and adds Blueprint exposure and next-blind tracing. |
| Sol B1, expected identity and resume | OPEN | The model and wheel hashes match the cited pins. The generator takes current flags/configs on trust, omits thresholds and code/dependency pins from the expected comparison, and `--expect` is bypassed without `--out`. Lists and side files are only partially checked. M1. |
| Sol B2, AO2 guard, protection and grouping | OPEN | Terminal live fallback, protected sort ids, grouping order and margin are implemented. I withdraw the 76-key objection. Guards and common-board evidence still need M2. |
| Sol B3, K materialization and execution | OPEN | Direct and sale-funded clones, shared eligibility, partial-scoring skip, stable ranking, cap and counter assertions are present. Fault handling and the live trade boundary need M3. |
| Sol B4, samples, order and estimators | OPEN | B §7 fixes initial/extension samples, O2 scope, control ordering, CR1 and tranche power. The checker can pass with zero requested controls played and the runner prints outcomes during counts and sizing. M4. |
| Sol B5, replay evidence, prefix and validity | OPEN | Observations, masks, tables, snapshots and wrapper state are saved for Kk labels. The prefix chain is an acceptable compact commitment to the ordered agent trace. Checks still accept missing evidence, the chosen-sale transition fixture is missing, and planned coverage fields need M5–M6. |
| Opus FM1, 54 protected keys | CLOSED | Agreed. Engine evidence below. |
| Opus FM2, terminal live fallback | CLOSED | `decide_v2` returns at lines 611–618 before scoring or enumerating candidates. |
| Opus FM3, extension / O2 deal scope | CLOSED | B §7 steps 4–5 specify initial-only counts and include the extension, when taken, in O2, idle counts and later comparisons. Enforcing the readout order remains M4. |
| Opus FM4, partial failure and direct assertions | CLOSED | `copier_trade_rule.py:141–190,216–249,312–319` materializes both paths, skips unscorable candidates and uses the clone for post-trade checks. M3 concerns additional live-boundary checks. |
| Opus SF1, C2 precision method | CLOSED | Plan §6 and B §13 assign formula, copy variability, deal variability and overlap counting to the freeze before any C1 readout. |
| Opus SF2, probe wording | CLOSED | Plan §3.6 distinguishes held-out gate data from fitting/tuning and names each lineage's parent-selected subset. |
| Opus SF3, no tranche mean | OPEN | B §7 specifies the intended output. The runner prints per-arm means. M4. |
| Opus SF4, growth rationale | CLOSED | B §3 explains the copied current main effect and how it can grow during the blind. |
| Opus SF5, label and resolver tests | OPEN (should-fix) | Real direct/sale label fixtures and structural chain/loop tests are present. The label determinism assertion compares the same object, and the chain/loop test lacks an engine-scored comparison. S1. The separate chosen-sale transition is M6. |
| Opus SF6, same trade, rank order, blinds, map | OPEN | B §§4, 9, 13 and the checker implement the intended checks in part. The early AO rank check bypasses comparison and matching cells/streams need M5. The two freeze-map additions are present. |
| Opus SF7, Linux test exception | OPEN (should-fix) | B §10 specifies `nice taskset -c 0,1` and a deviation row. Record the actual command and two-core exception against the Mac minimum. S3. |
| Opus SF8, seed round field | CLOSED | Exit rows save `round` and `blinds_done`. Validity prints discrepancy counts without invalidating solely on that basis. |
| Opus SF9, face-down and protected baseline | OPEN | The protection ordering is fixed. The hidden check still follows classification and baseline computation, with earlier returns. M2. |
| Opus SF10, copier ablation | CLOSED | `joker_order_rule.py:677–688` debuffs in place. B §3 describes it as approximate and logging-only. S2 clarifies per-copier failures. |

The Sol round-one should-fixes on the seed facts, estimator specification, selection-tilt wording, probe subset, smoke budget and freeze map are applied in substance. The support/refusal output and fixture details still need M2 and S1. Stage C items remain assigned to its freeze.

## Protected-list ruling

**AGREE with 54.** I recomputed the lists from source at jackdaw `a9604a6`. The intersection contains R 6, E 10, U 15 and G 23. Compact JSON SHA-256 is `6171e1b46fa70f30188ef777eb002093dd0996521b9252909813324c176a567f`. I also independently parsed `jackdaw-data/src/generated.rs` and reproduced the 121-key metadata digest.

The copier dispatch in `jackdaw-core/src/joker/mod.rs:293–341` follows its target without consulting `blueprint_compat`. I checked the excluded keys against the dispatch and effect branches. Passive effects and cash-out bonuses are outside the copier's call (`mod.rs:181–224`). Egg, Gift Card, Rocket and Mr. Bones use the non-individual end-of-round path that the copier dispatch suppresses (`batch_d.rs:69,718–756,778–796`). Chicot, Sixth Sense and Trading Card explicitly guard against a copy (`batch_d.rs:269–278,389–403,609–623`), as does Midas Mask (`batch_b.rs:527–540`). Invisible Joker's sale requires an original and its counter runs at end of round (`batch_e.rs:127–161`). I found no copied effect among the 22 exclusions. This supports releasing structurally resolved but inactive targets, including Egg, Credit Card, Sixth Sense, Merry Andy and Golden Joker, from protection.

## Must-fix before freeze

### M1. Make expected identity and resume fail closed (B1)

`shop26_expected_identity.py:26–43` checks model and wheel bytes, then hashes whatever flags/obs/AO config are loaded. It never independently checks the historical AO stack. `rust_shop_panel.py:717–726,767–792` checks `--expect` only in the output-manifest branch, omits the actual thresholds from the compared identity and pins neither code nor dependencies against the expectation. The restart manifest hashes normalized lists, and no shop26 check enforces the chosen block. At lines 299–323 duplicate cache lines overwrite silently and a side file only has to exist.

> Before any Stage B game, require the checked-in expected identity and an output manifest. Independently check model and wheel SHA-256s and the historical lineage AO flags, thresholds, Bell guard, BlindRecorder, obs-v2 digest and AO config against the three `data/shop19_aov970000/shop_baseline/*+shopAO/identity.json` records. Bind the final code and dependency environment and each applicable rule config to the expected identity. Compare on first launch and resume. Launch each cell from its declared ordered list or explicit block. Pin supplied list bytes and reject duplicate, wrong-block or unlisted deals. For resume, require exactly one valid cached row per completed deal, with its required streams and readable, matching side data. Reject ambiguous or corrupted evidence before use.

### M2. Guard before reading and retain the common-board gate inputs (B2, SF9)

`joker_order_rule.py:583–606` classifies and computes AO's target before the face-down guard, and returns before the guard on excluded boards. `shop26_stage_b.py:207–226` classifies before dispatch too. In the AO26 shadow (`shop26_stage_b.py:153–158`), excluded copier boards have no idle counts, hidden early rows leave idle fields blank, and the output lacks the paired margin/refusal status. `ao2_changed` there compares with the live order, so an ordinary AO rearrangement can be counted as an AO2 change even when both decisions agree.

> At an AO2 exit, apply the face-down guard before classifying or computing either order. In Antes 3–8 raise as AO does, including boards it would otherwise exclude. In Antes 1–2 keep live and record `hidden`. On public boards derive the AO comparator and apply the terminal protection rule. Test the Stone guard before building candidates or scoring, and log the chosen fallback and the guard. In the AO26 shadow record, for every public copier board including excluded no-ops, save copier count, both idle counts, decision status and whether AO2 differs from actual AO. Record guarded boards where idle cannot be read and exclude them symmetrically from the idle denominator, printing their count. Report margin refusals from their own status, and label changes relative to AO separately from swaps relative to live.

### M3. Close the K boundary and make preflight faults visible (B3)

`copier_trade_rule.py:148–177` catches any exception as an infeasible path, including snapshot construction or unported engine faults. The wheel exposes distinct illegal-action and unported exceptions (`jackdaw-py/src/lib.rs:84–90,332–337`). Live execution ignores reward, checks phase only on the clone, and raises `HalfSwap` for a missing buy row but can propagate a different error when the actual buy fails after a sale (`copier_trade_rule.py:277–319`). The current removal record is filled only at the next predict and emits phase alone, so it cannot tell a Kf resale from forced removal of the same sort id.

> Drop a preflight path only for an engine-illegal step or a failed declared postcondition, and record the reason. A snapshot, isolation or unexpected engine fault invalidates the game. At the live boundary assert that every scripted step stays in shop, returns zero reward and neither terminates nor truncates. A refused buy or failed buy postcondition after a live sale is a `HalfSwap` and invalidates the run with the deal and both sort ids. After acquisition, trace the first transition that removes the bought sort id and record step, phase and whether it was sold, including a final transition.

### M4. Require actual control identity and keep early outcomes sealed (B4, SF3)

`shop26_check.py:161–178` checks only blinds, steps, wins and shop events on rows that happen to exist, with no final hash. I passed it an in-memory fixture with the sole requested control missing from the AO2 rows and it returned PASS. `rust_shop_panel.py:733–739` unconditionally prints each arm's mean blinds and other outcome statistics, including before the extension is decided and during the sizing tranche.

> For every requested control key, require one row on each side and compare the common gameplay rows and streams, the full episode action/state commitment and the final engine state hash. Exclude only arm labels, timings and experiment diagnostics. Refuse missing controls and comparisons with the wrong arms. During the initial count phase and the K sizing tranche, keep ordinary outcome summaries out of logs and exports. Publish only baseline eligibility counts until the extension decision, and only N, G, paired SD, clustered SE and the detectable effect during sizing. Center differences internally as required for CR1. Label the power estimate's stable cluster-composition assumption. Open contrasts only in the order in B §7.

### M5. Bind each check to the rows that would enter the comparison (B5, SF6)

`shop26_check.py:52–140` checks cells it finds and makes dictionaries that can hide duplicate records. I passed `prefix` a K deal absent from the baseline rows and it returned PASS with zero paired games. `validity` permits missing end records and uses a classified outcome rather than explicit truncation flags. `rust_scripted_shop.py:1693–1695` reports the driver's `steps` as engine steps without checking the terminal base counter. `rank_order` skips early-AO checks when no reorder row is found.

> Compare exact expected cell/deal sets before reading any contrast. For each selected-family eligible key require one baseline row and one row in each K arm, one unique first-eligible row with the same eligible keys and stratum, matching prefix fields including blind count and remaining budget, and one K firing there even when K declines. Compare both K variants' outcome, sold and bought sort ids and post-trade hash on that complete set. For ranked trades compare the ranked order with the actual last pre-NextRound order, including a no-swap early AO exit. Persist direct terminal/truncation flags, the measured inner and agent step counters, and the final hash per game. Require a unique end row, reconcile beaten-blind rows with the per-game summary, and retain the trace of any engine win below 24 pending diagnosis.

### M6. Make the label/probe transition and coverage auditable (B5)

`shop26_stage_b.py:166–188` derives `pair_valid` from mask inclusion/count and a nonempty kind, without independently checking row kind and sort ids at the saved boundary. The trade log carries pre-trade count/slots but omits the resolved target for the bought copier at shop exit after the reorder. `tests/test_shop26.py:425–445` injects the pre-sale and post-sale snapshots independently. It never advances the rebuilt pre-sale state. `Rebuilt` re-enumerates with the reset seed before putting back the saved post-enumeration RNG, and `Rebuilt.step` raises the base cap while charging an agent step.

> Validate the saved action kind, mask membership and sale/buy sort ids against the saved table and board. A direct buy contributes one valid row. A sale-funded trade contributes both rows or neither. Record pre-trade fullness and the bought copier's resolved sort id/key after the selected reorder, including no-op exits. Restore the exact saved table, mask and observation boundary and the post-enumeration RNG. For the acceptance fixture, step the rebuilt pre-sale state through the chosen scripted sale with the original counter/cap semantics and compare its resulting observation, mask and ordered table with the saved post-sale decision. Count a full-board probe path as evaluable only after that comparison passes for the path. Commit the reproducible bank hash over the validated fitting rows before Stage C uses them. Stage C owns the masked model probability calculation.

## Should-fix

- **S1 (SF5 and fallback fixtures).** Replace the self-comparison at `tests/test_shop26.py:445` with a hash of an independently captured valid sale/direct bank. Compare the chain/loop fixture against real engine scoring. In the terminal-protection test assert zero scorer calls explicitly, since the scorer exception is catchable. Exercise both AO fallback K variants through the same prefix/trade/reorder integration fixture before they are eligible for production.
- **S2 (logging and digest wording).** Record a failed ablation as missing for that copier, preserving other valid ablations. Label idle as a structural metadata measure. Fix B §1's column heading so the 16 and 22 reads are changes off any R/E/U/G structural endpoint, with 5 in each sample landing in the non-copyable exclusion. Use one declared JSON encoding for the protected-list digest, since `config_v2` currently hashes default JSON with spaces and B §3 pins compact JSON. Wording on the resolver should distinguish structural position from engine debuff effects.
- **S3 (test record).** Record the exact final changed-file test command with the Linux and core-count exception. One real smoke after the fixes should include the pinned scorer case and the runner's final identity/side-file path.
- **S4 (runner diagnostics).** Print actual explicit per-lineage deal counts and ranges. The generic `--seeds/--seed-offset` status line is misleading when a list is supplied. Keep explicit-deal exports on the Stage B path, since the legacy `--record-from` loader expects a contiguous range.

## What I did not verify

Source and recorded evidence only. I used one pinned CPU for metadata SHA-256 checks and in-memory checker fixtures. I did not run the unit suite, smoke, models or games. I did not verify installed wheel/model bytes, resume behavior on disk, Stage C tooling or runtime costs. I did not read the other seat's round-two file, access the shop25 job directory or systemd, or commit anything.
