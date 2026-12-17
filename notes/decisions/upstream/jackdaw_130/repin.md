# Re-pins for jackdaw 1.3.0 (G2 and G4 of `plan.md`)

17 Dec 2026. Each pin that moves with the upgrade, and why.

## Golden record (G2, then G4)

- 0.2.3, this branch at da28e623 with `py-v3co`: 2,361 records, sha256 `2246e65b`, identical to the base
  (`g1/golden_023.jsonl`).
- 1.3.0, at ab384f1d plus the `view` rename, with `py-j130` (module sha256 `c30b17b9`, `JACKDAW_SHA` 8a26e59a):
  2,361 records, sha256 `6a502b05` (`g2/golden_130.jsonl`). **This is the new flag-off base for the card-order
  versions.**
- Both runs used `BALATRO_SCORE_ROUTE=dict`.

`g2/compare_golden.py` compares them record by record and decodes each difference from the lossless dumps
(`archive/upstream_jackdaw/g1/lossless_{023,130}.jsonl.gz`, sha256 `236e874e` and `2975ca72`). Report:
`g2/compare_report.txt`.

| Records | Differ | Cause |
|---|---|---|
| native v2, v3; Python v2, v3 | 0 of 1,173 | none |
| native v1 | 133 of 448 | `hand_card` column 11 ("times played"), every row |
| Python v1 | 43 of 149 | the same column |
| unseeded native (v1) | 19 of 141 | the same column |
| vector env (v1 only) | 75 of 450 | the same column, also inside `infos[*].terminal_observation` (11 records); one Standard-pack Stone card whose `pack_card` rank, suit and value columns (0 to 2) and column 8 are now blank |

All of it is the v1 encoder, as `facts.md:64` measured (hand column 11; Stone-card columns). No reward, mask, state
hash, RNG state, action table or info key other than the v1 terminal observation changed. The v3 boss-round inputs
(Wheel, House, Mark, Fish) did not occur in these short games, so G2 neither shows nor rules them out; the boss probe
covers them (`evidence/`).

v1 covers every model before shop09. Those models are never scored on 1.3.0 (plan section 5).

## `base_fixtures` and `O_fixtures`

`cargo test --release` on 1.3.0 (`g2/cargo_all_130.log`): 16 of 18 test binaries pass. The two that fail are these,
with exactly the counts `facts.md:64` predicted:
- `base_fixtures`: 7,932 differences outside the excluded columns (0 on 0.2.3);
- `O_fixtures`: 1,624 differences (0 on 0.2.3).

Both replay v1-observation fixtures. Not yet re-pinned (unit 5): exclude the changed v1 columns with a written reason,
or record new fixtures into a new folder. The archived fixture files are never overwritten.
