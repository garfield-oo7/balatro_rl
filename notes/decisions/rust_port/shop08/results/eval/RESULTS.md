# shop08 evaluation: results (run thread; for the build thread's write-up, plan steps 10-11)

Panel `runs/shop08_panels/panel_20261112T0809Z` on the Mac (`~/jru/wt_launch` at b30a44a, frozen code; evaluation
interpreter `~/jru/venvs/py-rust023`, official 0.2.3 wheel; W = 11 from `machine.py` at driver start; `--worker-threads 1`,
`--chunks 4`). Driver `run_eval.sh` (this folder) ran the prereg "The runs" steps 2-5 and the "Verdict tools" in order,
08:10:02-08:32:34Z (16:10-16:32 SGT); every step exited 0 (`driver.txt`). AGENTS = all six finals (T passed for every copy), STOPPED empty.

## Order T -> V -> E -> P

- **T** (training validity): PASS for all six copies (`../training/`, Sol control r1 and treatment r1 AGREE).
- **V** (validity, on `results.validated.json`, sha256 0adea02c..., read-only snapshot taken before V/E): **PASS**
  (`validity.txt`, `V.json`). Every cell: 300 games (deals 100000-100299), masked_taken 0, dead ends 0, truncations 0;
  control agent swaps 0; treatment agent swaps A/AO: s1 1132/1143, s2 464/495, s3 179/178.
- **E** (exposure, AO-on treatment games with >= 1 agent swap, bar 30 of 300): **MET** on every copy: s1 169, s2 122,
  s3 45 (`exposure.txt`, `E.json`).
- **Record** (`record.txt`): `--entry "entry 48"`, arm A check identical for all six (0 seeds differ); zero replay proven
  (48 cache files byte-identical before and after, `cache_before.txt` = `cache_after.txt`). Rows added to
  `data/jackdaw_0.2.3/`: per_seed +3600 (`shop08{c,r}_sK` plain, `shop08{c,r}_sK+shopAO`), eval_summary +12,
  eval_histogram +279; folders `shop_baseline/shop08{c,r}_sK+shopAO` and `+ownshop` (132 files, sha256 = the Mac's).
  Linux base was byte-identical to the Mac before evaluation; the new rows are a pure suffix (0 rows changed or deleted).
- **P** (`verdict.txt`, interval over the valid pairs only; all three pairs valid):

| Copy | shop08r+AO | shop08c+AO | d (r - c) | 95% CI | better / worse / same |
|---|---|---|---|---|---|
| 1 | 14.99 | 14.58 | +0.410 | -0.109 to +0.929 | 117 / 91 / 92 |
| 2 | 14.04 | 14.40 | -0.353 | -0.913 to +0.207 | 90 / 112 / 98 |
| 3 | 14.74 | 14.92 | -0.177 | -0.724 to +0.371 | 105 / 108 / 87 |
| **mean of copies** | | | **-0.040** | **-0.345 to +0.265** | |

**VERDICT (shop08r vs shop08c, AO on): NO MEASURED READING.** The CI spans 0; three valid pairs. V4 truncations: none.

## Secondary readouts (descriptive, never decide; `readouts.txt`, `secondary_*_vs_shop04c.txt`, `primary_ungated.txt`)

Copies-mean, 95% CI:

| Contrast | Mean | CI |
|---|---|---|
| r_on - c_on (ungated, = verdict pairs) | -0.040 | -0.345 to +0.265 |
| r_off - c_off (full recipe without AO) | -0.029 | -0.317 to +0.259 |
| r_on - r_off (AO effect, treatment) | +0.302 | +0.194 to +0.411 |
| c_on - c_off (AO effect, control) | +0.313 | +0.220 to +0.406 |
| interaction (r_on - r_off) - (c_on - c_off) | -0.011 | -0.128 to +0.105 |
| r_on - shop04c_on ("better than today's system", mixes recipe and +1M steps) | +0.126 | -0.175 to +0.427 |
| c_on - shop04c_on ("more training") | +0.166 | -0.159 to +0.490 |

Means per cell (blinds beaten; wins of 300): shop08c_s1 A 14.26 (3) / AO 14.58 (3); s2 14.16 (2) / 14.40 (4); s3
14.53 (4) / 14.92 (5). shop08r_s1 A 14.60 (3) / AO 14.99 (7); s2 13.80 (4) / 14.04 (4); s3 14.46 (5) / 14.74 (5).
Wins in the AO-on cells: treatment 16 of 900, control 12 of 900.

Swap readouts, treatment AO-on cell (s1 / s2 / s3): agent swaps 1143 / 495 / 178; visits with swaps 313 / 181 / 55; visits at
the cap 67 / 22 / 9; undos 470 / 163 / 60 (41% / 33% / 34% of swaps; training buffers read 20% / 13% / 7%);
net reordering exits 213 / 142 / 40 (in 136 / 104 / 34 games); AO-firing exits after agent swaps kept 262 / 152 / 47, changed 44 / 27 / 7 (not all swap visits; "kept" is not proof of useful learned order). Swaps per game
reaching each ante (AO-on): s1 rises (0.10 at ante 2 of 296 games, 0.52 at ante 3, 1.24 at ante 5, 3.33 at ante 8 of only 21 games); s2 peaks at 0.72 (ante 6) and falls to 0.08 (ante 8, 12 games); s3 is not monotonic (0.11 to 0.35). The undo shares are greedy panel play; the training shares are sampled play on other deals, not a matched comparison. Cap-hit visits are 21.4% / 12.2% / 16.4% of visits with swaps and hold 58.6% / 44.4% / 50.6% of all swaps (Sol eval r1 finding 7): churn is bounded by the cap and worth inspecting (cap and undo traces, nearby buys and sales) before any later pass; not a reason for an automatic cap increase.

Review items listed by the prereg for HELPS (truncations, cap-hit visits, undos, joker sales next to swaps, dead ends)
do not gate this verdict (no HELPS); truncations 0 and dead ends 0 everywhere; cap-hit visits and undos are above.
