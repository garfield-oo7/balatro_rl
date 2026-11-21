# Round 29 build report (LHF and its run routes)

21 Nov 2026. Builder: Claude Opus 5.5 implementation sub-agent, branch `round29` (base 13d428923). Plan:
`round29_plan.md` (FROZEN, sha256 e7e6a836..., not edited). Work in progress; sections fill in as each unit lands.

## Commits

(filled at the end)

## Choices and ambiguities (closest reading to the text; no rule changed)

1. **Stand-in factory.** A stand-in for public key K is an engine-built card dict for (front, enhancement, edition,
   seal) from `apply_setup {"op": "add"}` on a fresh scratch game (seed string `LHF29_TEMPLATE`, no deal played),
   scrubbed, then `debuff` and the chip bonus (`perma_bonus` = key bonus - template bonus) from K, face up, with the
   synthetic id and the slot's forced flag. A pure function of K (`scripts/lhf_rule.py` `stand_in`, `_template`).
2. **Identity block.** The treatment's identity is the control's plus one top-level `lhf` block (3.7's reading); the
   `lh` block equals the control's (section 11 says "`lh_config` branch adding the `lhf` block"; read as the identity
   gaining the block, so the recorded `lh` block stays byte-equal).
3. **Node counters.** Hidden-path boards keep the root snapshot's `current_round` counters (as LH v2's nodes do);
   only the areas follow the node (3.6 speaks of areas).
4. **Projection base.** The public inputs carry the decision snapshot's non-playing sections with `rng` replaced by a
   constant fresh RNG and `run.seed` by a constant (the Scorer replaces both per board anyway); `sim.pending_deck_bottom`
   must be empty (the engine never fills it outside snapshot import).

## Measured cost of single F decisions (fixtures, Linux, nice 10, one process; for repricing only)

Fixture route (`tests/shop09_support.PyRoute`, S9H deals 909450/909451, forced boss at Ante 4, full counters 4 hands /
4 discards, LH v2 config 8 draws, depth 2). Seconds are wall clock of one `LHFHand.choose`; builds are NOPEEK seeds
(one per Scorer build).

| Fixture | Path | Candidates | Scorer builds | Seconds |
|---|---|---|---|---|
| House, all 8 face down, target 10,000 (909450) | hidden | 22 | 4,268 | 9.08 |
| House, all 8 face down, target 400 (909451) | hidden | 22 | 3,550 | 7.44 |
| Mark, 2 face down, target 400 | hidden | 11 | 1,700 | 3.62 |
| Wheel, 2 face down, target 400 | hidden | 6 | 881 | 2.06 |
| Fish before its first play (no face down), target 400 | plain | 4 options | 4,080 | 9.25 |

About 2.1-2.3 ms per build here (Linux), against 1.48 ms on the Mac for LH v2 (code facts Q3).

## Log formats (3.7)

- F decision row (`lh_log`, LHF arm only): LH v2's `DECISION_COLUMNS` + `best_value`, `best_score` (as every
  LH2RR78AOa4 row) + `lhf` 1, `path` (`hidden` / `plain`), `pool_size`, `m_size`, `n_cand`, `guard_mark`,
  `guard_order`, `mark` (The Mark constraint active), `v_gap` (best minus second-best mean value, -1 without a search),
  `shortcut` (`clear`, `no_discard` or empty). `n_face_down` and `seeds` are the existing columns. Non-F rows carry
  no `lhf` key.
- Step-aside row (`lh_log`): `row` `lhf_aside`, `seed`, `step`, `k`, `ante`, `blind_key`, `reason` (`gate_j` /
  `suppressed`), `n_face_down`, `n_hand`.
- Per-game fields (LHF arm only): `lhf_decisions`, `lhf_hidden`, `lhf_plain`, `lhf_asides`, `lhf_live_checks`. LH v2's
  `lh_*` fields keep their keys; F decisions move counts from `lh_stepped_aside` to `lh_decisions` / `lh_replaced`
  (and `lh_face_down`), as section 5 expects.
