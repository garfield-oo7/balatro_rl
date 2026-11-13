# shop09 results: obs v2 re-evaluation of the shop04c finals (the 6b A step)

Run thread "shop09 runs", 13 Nov 2026. Pre-registration `notes/decisions/rust_port/shop09/preregistration.md`, frozen
at `70731034` (sha256 `9e22b600…`, `freeze.sha256` OK). This note reports section C, steps 0-5, and the frozen
verdict. It makes no claim beyond the readout.

**Review status.** The fresh Sol post-evaluation review r1 is `notes/decisions/rust_port/advisor/shop09_eval_sol_r1.md`:
AGREE, no blocking objection. It independently recomputed D, the CI, the per-copy lines, the wins, the exposure sums
and the data integrity from the committed files. Its should-fix wording corrections (findings 3, 4, 5 and 8) are
applied here.

**Disclosed deviation (finding 9).** Pre-registration I.4 asks for the Sol round "before any write-up claim". A first
version of this note and campaign-log row were committed (85fb0ba) before the review. This version supersedes them. No
result changed (D, its CI, the decision and the data rows); three displayed figures were corrected (14.465 to 14.464, 1 in 36 to
1 in 42, -0.04 to -0.037).

## Verdict

**DECISION: ESCALATE_TO_OWNER** (verdict exit 2).

D = (obs v2 + AO) minus the recorded obs v1 `shop04c_sK+shopAO`, in blinds beaten per game. The three copy differences
are averaged per deal, then the 95% CI is taken over the 300 panel deals:

**D = -0.107 ± 0.263 blinds (95% CI -0.369 to +0.156), 3 copies x 300 paired deals.**

The frozen rule escalates when the lower CI end is strictly below -0.3. Here it is -0.369, so the rule escalates.

What this does and does not show:

- **A drop is not statistically resolved.** The estimated change is -0.107 blinds. The CI spans zero, so the data do
  not show a drop. They do not show equivalence either: the interval also allows a loss worse than 0.3 blinds, and
  that triggers the frozen escalation rule.
- **The estimate and the width decide together.** At this half-width (0.263), a point estimate below about -0.037
  escalates. A zero estimate with the same width would give a lower end of -0.263 and KEEP_BASE. That is how the rule
  was frozen, and this run applies it as written.
- **D is not a measure of exploitation.** It mixes the information obs v2 removes, the public information the gates
  withhold, a different discard sample (L1), on oversized tables a different subset of offered actions (S9,
  pre-registration G6; added at the close, Sol close-out r2 N1) and inputs the v1-trained weights never saw (plan
  section 6).
- **Scope.** The interval is about these three copies on these 300 deals.

## Per copy (arm AO, the rule's arm)

| Copy | v2 + AO | v1 `+shopAO` | d (95% CI) | better / worse / same deals |
|---|---|---|---|---|
| s1 | 13.967 | 14.260 | -0.293 (-0.710 to +0.123) | 67 / 81 / 152 |
| s2 | 14.553 | 14.447 | +0.107 (-0.366 to +0.580) | 69 / 66 / 165 |
| s3 | 14.553 | 14.687 | -0.133 (-0.623 to +0.356) | 75 / 65 / 160 |
| mean | 14.358 | 14.464 | **-0.107 (-0.369 to +0.156)** | |

Every copy's CI spans zero. The copies do not agree on the sign: s2 is positive, s1 and s3 are negative.

Wins (24 blinds), from `eval_summary.csv` win_rate x 300:

- v2 + AO: 2 + 4 + 3 = 9 of 900.
- v1 `+shopAO`: 5 + 3 + 2 = 10 of 900.

Too few wins to compare.

## Arm A readout (descriptive only, not a rule)

v2 arm A (`shop04c_sK+ov2`) minus the recorded v1 plain greedy `shop04c_sK` (disclosure G5: the A reference is the
plain row), deal-paired:

| Copy | v2 A | v1 | d (95% CI) |
|---|---|---|---|
| s1 | 13.78 | 13.92 | -0.143 (-0.532 to +0.245) |
| s2 | 14.15 | 14.17 | -0.020 (-0.439 to +0.399) |
| s3 | 14.19 | 14.37 | -0.180 (-0.671 to +0.311) |
| mean | | | -0.114 (-0.358 to +0.129) |

Arm A wins:

- v2: 2 + 2 + 1 = 5 of 900.
- v1: 4 + 3 + 1 = 8 of 900.

## Validity (step 3: PASS, exit 0)

`results/validity.json` (sha256 `90f972e7…`) and `results/step3_validity.txt`. Each of the six cells is valid:

- 300 games, deals 100000-100299, each played once;
- masked_taken 0, dead ends 0, truncated 0;
- obs v2 evaluated, v1 trained;
- identity equal to the frozen `expected_identities.json` (`aa597138…`).

The panel summaries (`results/panel_log.txt`) also show:

- `score_mismatch_unexplained` 0 in every cell;
- on AO, `ao_unreadable` 0;
- 285, 340 and 346 AO swaps, which changed 91, 96 and 95 games (s1, s2, s3).

Mean steps per game (104-110) match the v1 references (104-110). Games were played to their end, not stalled.

## Exposure (descriptive; summed over each cell's 300 games)

"Decisions" means the non-terminal observations the stack returned; on AO this includes the rule's swap steps
(disclosure G8). Conditions are decisions with gate F, gate J or a score suppression active. `diff_any` counts
decisions whose v2 input differs from a shadow v1 in any key. `diff_core` ignores the discard channels (L1 differs by
construction) and the times-played column (L6).

| Cell | decisions | conditions | diff_core | diff_any |
|---|---|---|---|---|
| s1 A | 31,174 | 854 (2.7%) | 1,028 (3.3%) | 11,715 (37.6%) |
| s1 AO | 31,814 | 872 (2.7%) | 1,046 (3.3%) | 11,849 (37.2%) |
| s2 A | 31,745 | 699 (2.2%) | 756 (2.4%) | 11,161 (35.2%) |
| s2 AO | 33,010 | 718 (2.2%) | 775 (2.3%) | 11,500 (34.8%) |
| s3 A | 31,899 | 731 (2.3%) | 910 (2.9%) | 11,644 (36.5%) |
| s3 AO | 32,941 | 734 (2.2%) | 912 (2.8%) | 11,855 (36.0%) |
| all A | 94,818 | 2,284 (2.4%) | 2,694 (2.8%) | 34,520 (36.4%) |
| all AO | 97,765 | 2,324 (2.4%) | 2,733 (2.8%) | 35,204 (36.0%) |

What the table shows:

- **About 1 decision in 42 has a hidden-information condition present,** and about 1 in 35 has a different input
  outside the discard and times-played channels.
- **About a third of the inputs differ in some key.** Most of these differ only in the excluded discard and/or
  times-played fields. The counters do not separate the two.
- **A different input is not a different action.** The causes overlap, and no attribution to individual leaks is
  claimed.

## Recorded data (step 4)

The record ran from the validated file itself (`--record-from`), and `shasum -c` confirmed `results.json` unchanged
afterwards.

**Rows.** In `data/jackdaw_0.2.3/`, rows were added for six agents only: `shop04c_sK+ov2` and `shop04c_sK+ov2+shopAO`,
K = 1, 2, 3.

| File | Lines added | Lines removed |
|---|---|---|
| `per_seed.csv` | 1,800 | 0 |
| `eval_summary.csv` | 6 | 0 |
| `eval_histogram.csv` | 138 | 0 |

**Folders.** The new `shop_baseline` folders are `shop04c_sK+ov2+ownshop` and `shop04c_sK+ov2+shopAO`. They were copied
from the clone with rsync.

**Checks.** The copied `per_seed.csv` has sha256 `22cf5c6e…`, the same file the verdict read
(`results/readout/inputs.json`). The six new `identity.json` hashes also equal those in `inputs.json`.

**results.json.** The file is too large to commit (150,533,587 bytes). It stays on the Mac at
`~/jru/shop09_run/panel/results.json`, sha256 `49e9ce1f57c80b3168aabeff855e7f16aa1be9679a16a1a2a2217af92d9ef3f6`
(`results/results.sha256`). The checkpoint `~/jru/shop09_run/panel/ckpt` is kept beside it. Under the owner's
instruction of 13 Nov 16:50 SGT, the clone is not removed.
Superseded (build thread, 13 Nov 2026, close): the owner lifted the Mac pause and approved the recommendations
(Round 11). The build thread removes `~/jru/shop09_run` (results.json, the checkpoint and the clone) after the Sol
close-out AGREE; the build close row in the campaign log records the removal. What stays: the committed rows,
shop_baseline folders, validity, readout and logs in this folder, and the sha256 above.

## Wall time

- **Panel:** 08:06:23Z to 08:32:15Z (16:06 to 16:32 SGT), 25 min 52 s for 1,800 games on 9 workers. The projection was
  15-25 minutes.
- **Machine:** `machine.py` reported 15 cores, 8.6 GB available, 9 workers; load average 1.3 at launch.
- **Steps 3-5:** 6 s together.
- **Interruptions:** none, so there was no resume.

## Commands

The launcher is `results/launch.sh`, started on the Mac as `nohup ./launch.sh fresh` and run unchanged from section C.
`results/status.txt` holds its per-step exit codes.

Step 0, in a fresh clone of `~/jru/shop09_freeze_7073103.bundle` at `~/jru/shop09_run/wt`:

- HEAD = `70731034c563789c5d49a6204f8f245019d338c6`, dirty 0;
- the only code change since `718fa86` is `scripts/rust_shop_panel.py`;
- runs symlink to `~/jru/wt_launch/runs/jackdaw_0.2.3+scoreapi.597d581`.

```bash
P=~/jru/venvs/py-rust023/bin/python; R=~/jru/shop09_run
# 1. pins: verify-manifest exit 0; expected_identities sha256 aa597138…; v2 digest 7d6e2895…
$P scripts/shop09_check.py verify-manifest
shasum -a 256 notes/decisions/rust_port/shop09/expected_identities.json
$P -c 'import sys; sys.path.insert(0,"scripts"); import public_view as pv; print(pv.digest())'
# 2. panel (exit 0)
$P scripts/rust_shop_panel.py --agents shop04c_s1+ov2 shop04c_s2+ov2 shop04c_s3+ov2 --arms A AO --workers 9 \
    --out $R/panel --fresh > $R/panel.log 2>&1
# 3. validity (exit 0, PASS)
$P scripts/shop09_check.py validity --expected notes/decisions/rust_port/shop09/expected_identities.json \
    --results $R/panel/results.json --json-out $R/validity.json
# 4. record from the validated file (exit 0; shasum -c OK)
shasum -a 256 $R/panel/results.json > $R/results.sha256
$P scripts/rust_shop_panel.py --agents shop04c_s1+ov2 shop04c_s2+ov2 shop04c_s3+ov2 --arms A AO \
    --record --record-from $R/panel/results.json --export-arm-a --entry "shop09 obs v2 re-evaluation" >> $R/panel.log 2>&1
shasum -a 256 -c $R/results.sha256
# 5. verdict (exit 2, ESCALATE_TO_OWNER)
$P scripts/shop09_check.py verdict --validity $R/validity.json \
    --expected notes/decisions/rust_port/shop09/expected_identities.json --results $R/panel/results.json \
    --per-seed data/jackdaw_0.2.3/per_seed.csv --out $R/readout
```

## Files here

| File | What it holds |
|---|---|
| `validity.json` | Step 3 output |
| `step3_validity.txt` | Step 3 printout |
| `readout/` | Step 5: `readout.txt`, `command.txt`, `inputs.json` |
| `step5_verdict.txt` | Step 5 printout |
| `results.sha256` | Hash of `results.json` |
| `panel_log.txt` | Panel summaries per cell |
| `status.txt` | The launcher's per-step exit codes |
| `step1_manifest.txt` | Step 1 printout |
| `launch.sh` | The launcher |

## What happens next (frozen stop rule)

ESCALATE_TO_OWNER means:

- **Nothing else launches.**
- **No measurement pass starts while the escalation is open.**
- **The build thread brings the owner option B:** a +1M continuation under obs v2.
