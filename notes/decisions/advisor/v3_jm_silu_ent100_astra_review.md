# GPT-6.3-Astra Blocker Review: `--ent-schedule-steps` & `v3_jm_silu_ent100` (22 Dec 2026)

- **Reviewer:** GPT-6.3-Astra (`codex`, `gpt-6.3-astra`, `reasoningEffort: "high"`, strictly read-only)
- **Reviewed commit:** `893764a7` (parent `097980ba`) on branch `v3-jm-silu-disc-run`
- **Verdict:** **`PASS`** — 0 blockers found for the gated 3×200M → 3×300M campaign.

## Summary of checks

- All six launch commands passed argument parsing (`--keep-ckpt-at` stops cleanly at `--joker-moves`).
- CPU, MPS, Metal FP32, and Metal NA share the scheduled entropy coefficient via `Schedules.ent_at`. Resume rejects
  changed, added, or removed `--ent-schedule-steps`; legacy schedule configurations remain intact.
- Both manifests pass `v3_eval` validation. Exact SiLU flags (`BALATRO_*_FAST_SILU=0`), per-batch disk caps (32 GB /
  48 GB), panel paths, and gate thresholds match `notes/decisions/v3/jm_silu_ent100/prereg.md`.
- `gate_200m.py` correctly rejected the previous `jm_silu_200m` panel (`s2`/`s3` starved) and passed a synthetic case
  at 36.0%.
- All eight Entry 84 CSV rows in `data/jackdaw_1.3.0/v3_dev_eval.csv` matched the finalized panels, including model
  SHA-256 hashes and pooled wins of 950/3,000 (`jm_silu_100m`) and 1,078/3,000 (`jm_silu_200m`).

## Non-blocking notes

- `chain.sh` records `DONE` even after a failed gate or batch; inspect `status/` and `launch_log.tsv` to distinguish
  successful completion from an early stop.
