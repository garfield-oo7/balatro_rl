# Pre-Launch Review: `v3-noao-200m` (GPT-6.3-Astra, `high`, read-only, blockers-only)

Date: 2026-12-19
Reviewer: GPT-6.3-Astra (`codex` / `gpt-6.3-astra`, `reasoningEffort: high`, strictly read-only)

---

**Verdict:** FIX (2 blockers)

**Blockers**

1. **The evaluation plan changes the inference route.** `hypothesis.md:55` specifies `--fast-amx`. The 100M reference manifest (`jobs/v3noao100m/run/eval/v3_noao100m_100M_dev/v3_eval.json`) and all 3,000 underlying game records omit that flag. `v3_eval_amx.py:524–525` selects a different inference implementation when enabled. Earlier parity tests covered other models. **Required fix:** remove `--fast-amx` from all three planned evaluations to preserve the single-variable comparison.

2. **The live guard misses transient non-finite metrics.** `guard_200m.sh:26–33,51,66` scans only the latest 2,000 lines every five minutes. The 100M s1 log (`jobs/v3noao100m/run/logs/v3_noao100m_s1.log:35199–71550`) contains 36,351 lines between elapsed seconds 300 and 600. The guard would miss an isolated offending row in approximately 94.5% of that interval. Native fail-fast checks protect losses and gradients but do not implement the promised all-metric log check. **Required fix:** scan every newly appended complete line since the previous heartbeat, including completed copies, and perform a final scan before declaring success. Preserve the `explained_variance` exemption.

**Checks Verified**

- Parsed all three launch recipes through the actual trainer argument parser and compared each with its 100M manifest. Exactly the four intended arguments differ. Fresh weights, `V3`, no AO, no joker moves, no resume or warm start.
- Clean job checkout at `77565a0ba942e99715a31885a05557acc95661b3`, equal to `origin/main`. Zero script or native-code differences against `da53f784`.
- Python 3.13.14, jackdaw 1.3.0, `official: true`, `native_dirty: false`. Native module SHA-256 `f54126f2b97a7fea846fb8e648e59005f1e4b99c4c46546606e1443ad7b17e69`. The observation digest, policy, trainer, Metal and AMX sources match the reference.
- The retention calculation reproduces all 102 actual 100M checkpoints. At 200M it predicts **202 checkpoint bundles per copy plus `final.zip`**, assuming uninterrupted training.

| Requested milestone | Actual retained step |
|---|---:|
| 60M | 60,014,592 |
| 100M | 100,024,320 |
| 130M | 130,007,040 |
| 150M | 150,011,904 |
| 200M | 200,007,680 |

- The trainer completes 24,415 rollouts of 8,192 steps. Both linear schedules clamp to their intended endpoints at the final update.
- Measured clone size plus twice the three reference run directories and logs projects approximately **19.2 GiB**, leaving approximately **12.8 GiB** below the 32 GiB guard cap.
- Both shell scripts pass `bash -n`. AC power is present. The existing-run directories are absent. RSS thresholds, macOS swap and memory-pressure parsing, cumulative overflow checks, and the metric regex match the observed formats.
- The pre-registration specifies the hypothesis, runtime, disk budget, collapse and outlier thresholds, and paired panel analysis.

**Non-blocking observations**

- Pass `--ref-arm V3` to `paired_noao.py`. Its default reference arm is `V3AO1` (`notes/decisions/v3/noao_baseline/paired_noao.py:75`).
- The nominal 100M comparison differs by two rollouts between the retained 200M checkpoint and the original 100M final. Record the actual steps.
- The launch log currently contains only its header. Freeze the corrected pre-registration and record its hash and commit before launch.
- This was a strictly read-only review. No files changed, and no training, evaluation, smoke or live signal-handling test was launched.

---

## Coordinator Resolution (2026-12-19, pre-launch)

Both blockers were verified against the code and 100M reference manifest and fixed before launch:
1. **Blocker 1 fixed:** Removed `--fast-amx` from `notes/decisions/v3/noao_200m/hypothesis.md`. All three `V3_DEV` evaluations (`100M`, `150M`, `200M`) run with `--workers 12 --worker-threads 1 --chunks 12` (the exact-parity native route matching `v3_noao100m`'s `v3_eval.json`).
2. **Blocker 2 fixed:** Replaced the `tail -n 2000` scan in `jobs/v3noao200m/guard_200m.sh` with `scan_logs()`, which tracks per-copy complete newline-terminated line counts (`seen[1..3]` via `wc -l`) and scans every newly appended complete line (`sed -n "$((seen[k]+1)),${cur}p"`) across all 3 logs (including completed copies) on every heartbeat plus one final scan before declaring `DONE`, preserving the `explained_variance` exemption. Verified via `bash -n` and synthetic unit checks in scratch space.
3. **Non-blocking items folded in:** Recorded `--ref-arm V3` for `paired_noao.py`, documented the exact retained milestone steps (`60,014,592`, `100,024,320`, `130,007,040`, `150,011,904`, `200,007,680`) and 2-rollout offset at 100M, and froze `hypothesis.md` with its SHA-256 and commit recorded in `launch_log.tsv` prior to launch.
