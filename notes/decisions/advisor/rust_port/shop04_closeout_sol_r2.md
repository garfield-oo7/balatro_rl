# shop04 close-out review — Sol round 2

Verdict: **AGREE. All three round-1 blocking findings are resolved.** No remaining blocking objection to the reporting close-out. This does not approve another experiment, resolve the outstanding Spectral guard, or certify publication availability.

Fresh independent GPT-6.1-Sol review, 11 November 2026, round 2 of at most 3. Reviewed campaign commit `7e886033fe99ec25763c6294947b86cd973c95c0` and main commit `dde8baf8ee68b0084f94314ebbd610581b6a0625`. Read-only except this uncommitted report. No training, panels, SSH, simulator execution, commits or external writes. Diagnostics used single-process standard-library Python on committed inputs. An unrelated modification to `notes/decisions/handoff.md` appeared during review; it was neither used nor changed.

## Round-1 findings

**B1 — Offers-check interpretation: resolved.** Entry 44 now says the reroll comparison covers all Ante 4–7 shop visits, reports shares of visits rather than mean reroll counts, discloses the different entry-money distributions, and states that profitable extra rerolls were not measured. Its next-step proposal starts by measuring those counterfactual offers. From committed shop03 visits, the shares with any reroll reproduce as 27.05% / 57.37% / 65.33% for the learned shop and 96.08% / 96.42% / 96.84% for C. Mean entry money is $67.08 / $67.24 / $61.54 versus $18.06 / $17.96 / $17.86. These support the rounded notebook wording. Agreement with C on displayed purchases remains a heuristic comparison, not proof that more search would improve play; the revised paragraph respects that limit.

**B2 — Incomplete secondary status and running checkpoints: resolved.** The checkpoint evaluations now have committed results. Compared with the parent of `7e88603`, the CSV changes are exactly +5,400 per-seed rows, +18 summary rows and +400 histogram rows, with zero removals or changes to previous rows. All 18 added checkpoint cells have exactly one greedy outcome per deal 100000–100299, and every checkpoint histogram reproduces its per-seed distribution. Entry 44 explicitly marks drift and checkpoint rows complete; training diagnostics partial, with entropy and critic curves unreviewed; board dumps not done; and the guard partial, with Ankh and training checks outstanding. This is an honest reporting close-out with disclosed omissions, not a claim that every promised diagnostic was performed. There is no remaining checkpoint job awaiting results in the supplied close-out record.

**B3 — Baseline Wilson intervals: resolved.** Entry 44 and `results/win_panel.txt` now include shop03's per-copy Wilson 95% intervals: 16/3000 = 0.53% [0.33%, 0.86%], 18/3000 = 0.60% [0.38%, 0.95%], and 33/3000 = 1.10% [0.78%, 1.54%]. I recomputed these and all six shop04 intervals from `win_panel.csv`; every interval and reported per-copy mean blinds agrees. All nine cells contain the complete unique deal range 400000–402999, and win flags agree with blinds beaten being at least 24. Pooled counts remain descriptive only.

**Earlier nonblocking points:** the body now explicitly identifies the training recipe as a bundle whose nudge and pack rules cannot be separated, including the recovered control copy's different history. Negative retention and training guard omissions are named. The card uses “Spectral recipe,” and its copy-2 continuation half-width is corrected to 0.50. “Suspected too little experience” and “same error” remove the earlier overstatements. These repairs are adequate.

## New checkpoint and drift numbers

All checkpoint means below reproduce from `per_seed.csv`, agree with `eval_summary.csv`, and match both `results/checkpoint_rows.txt` and entry 44. The start is the matching shop03 final. Intermediate columns are additional policy steps after the 2,002,432-step start. These are monitoring readouts, not model-selection results.

| Training copy | Start | 250k | 500k | 750k | Final |
|---|---:|---:|---:|---:|---:|
| shop04c_s1 | 13.55 | 13.76 | 13.67 | 13.83 | 13.92 |
| shop04c_s2 | 13.60 | 13.74 | 13.49 | 14.45 | 14.17 |
| shop04c_s3 | 14.22 | 13.71 | 14.07 | 14.31 | 14.37 |
| shop04s_s1 | 13.55 | 13.73 | 13.89 | 14.20 | 14.66 |
| shop04s_s2 | 13.60 | 13.70 | 13.85 | 14.06 | 14.05 |
| shop04s_s3 | 14.22 | 13.94 | 14.06 | 14.32 | 14.06 |

The treatment checkpoint rows are plain/rules-off, as the report states; the final rules-on and rules-off outcomes agree on every deal for every shop04 copy. No claim that the intermediate rows establish a rules-on learning curve is needed.

I checked all 24 shop04 drift-table rows against their committed JSON files, including counts and both agreement fractions. Final shop04 agreement is 0.5337–0.6136 over all fixed hand-play decisions and 0.5096–0.6125 over boss decisions. The committed shop03 final JSONs give 0.5716–0.6560 and 0.5414–0.6415 respectively. The notebook's rounded shop04 ranges and its shop03 all-decision range are numerically correct. Agreement with shop02 measures changed choices, not their quality; the notebook explicitly avoids claiming deterioration.

## New nonblocking wording refinements

1. **Drift comparator could be clearer.** Entry 44 puts two shop04 ranges before “against 0.57–0.66 for shop03.” That final range is shop03's **all-decision** range only. Prefer “shop03: 0.57–0.66 overall and 0.54–0.64 on boss decisions” to prevent readers from applying the overall range to both subsets. The underlying table is correct; this does not alter the monitoring conclusion.
2. **Checkpoint summary is approximate.** “Copy 3 of shop04s ends where it began” means roughly, not exactly: its mean falls from 14.22 to 14.06, about 0.15 blinds using unrounded data. Prefer “ends near its starting level, slightly below it.” Five of six copies do finish above their starting mean, but these intermediate descriptive rows supply no new confidence interval or verdict about the curve.

Neither refinement is a blocking objection.

## Verdicts, scope and evidence limits

The frozen pre-registration SHA256 still reproduces as `547dfbddfef08fad04388a57e917b0d7917d681bd7533844763c22bd7f5c9712`. Independently recomputing the frozen copies-mean rule over paired panel deals gives:

- Primary: +0.104444 ± 0.276159, CI [−0.171714, +0.380603]: **NO MEASURED READING**.
- Secondary 1: +0.365556 ± 0.316375, CI [+0.049181, +0.681930]: **HELPS**, for these trained copies on this panel.

The README, notebook and Rust card preserve those verdicts, rare test-time Spectral uptake, no demonstrated win-rate improvement, and the recovery limitation. The generated dashboard contains the current `RUST_CARD` verbatim. Next steps remain explicitly proposals for the owner's questions round, including the unposted bug report; no new build or run is authorized by this review.

Outstanding guard checks and missing diagnostics remain limitations, not reassuring negative findings. Raw training JSONL, production gate/health logs and trainer traces are not supplied locally, so the reported production checks cannot be independently regenerated here. Their provenance remains the committed campaign record and corrected summaries, as accepted in round 1. I did not re-run the simulator replay or verify publication/HTTP availability. None of these limits is concealed by the revised readout-status section.

AGREE
