# Pre-Launch Blocker Review: `v3_synergy_stack` (Option S2) — Claude Opus 5.6

- **Reviewer:** Claude Opus 5.6 (`claudeAgent`, `claude-opus-5-6`, `effort: "high"`, strictly read-only)
- **Date:** 27 Dec 2026 (`06:26 SGT`)
- **Commit audited:** `d874160b` (`v3-synergy-stack`, diff `4c53b1e3..d874160b`)
- **Thread:** `thread:delegated-task:command%3Amcp%3A403e55a6-c79e-45c8-b337-73da72e08520%3Adelegate-task%3Av3-synergy-stack-opus56-prelaunch-review-1`
- **Verdict:** **`APPROVE`** (zero blockers)

---

## Blockers
None.

## Pre-Launch Checklist Confirmed
1. Plain-merge and push `origin/main` before staging APFS job copy `jobs/v3_synergy_stack`.
2. Verify `run` HEAD matches pushed commit, launchers (`train_batch.sh`, `eval_batch.sh`, `guard.sh`, `chain.sh`, `batches.tsv`, `gate_synergy_stack.py`, `balatro.v3synergystack.chain.plist`) are byte-identical, and isolated `_native.abi3.so` has SHA-256 prefix `0ddf0796d20e`.
3. Run `train_batch.sh synergy_stack smoke` (`16,384` steps, Metal 4 NA + exact SiLU) and verify zero `ref_overflow` rows + 3-deal `V3_SMOKE` `--fast-amx` eval check before full `launchd` launch.

## Audited Areas
| Area | Result |
|---|---|
| Dual move anchors (`--jmove-anchor`, `--hmove-anchor`) | PyTorch, CPU fallback, AMX, Metal, and eval all exclude both move entries from `lse_real`, skip substeps, and add the same `stop_grad(lse_real)` constant to each entry. |
| Metal kernels (`check_kl=0` & `1`) | Both kernels bind `b_jm_anchor_a`, host and shader structs match, anchor adds zero gradient. |
| Shop rows during move substeps | Skipping matches `v3_policy.py:202-205`; Rust env already clears them there. |
| Eval overrides (`v3_eval_amx`) | Held-consumable `shop_head` scores applied before `lse_real`; `< 436` actions handled. |
| Substep GAE discounting | Joker & hand moves use `0.997 / 0.95`; Tarot substeps use `1.0 / 1.0`. |
| Resume & eval wiring | Anchor flags checked on `--resume` and accepted by `v3_eval.py`; compiled-lib caches keyed by source hash. |
| Compute window (`is_ext_morning`) | Simulated at 12 timestamps across 27 Dec and other dates; 27 Dec extended cutoff (`11:15`/`11:28`/`11:29` -> dead `~11:29:15 SGT`) and standard `23:00–08:00 SGT` otherwise behave as specified. |
| Milestones & holdouts | `100M`, `150M`, and `final` (`200M`) required; launchers score `V3_DEV` only (`V3_CONF_1`/`V3_CONF_2` untouched). |
| Launch files | `bash -n`, `plutil`, and 3-flag native module load pass. |

## Non-Blocking Notes Actioned
1. **Wall-time estimate updated in `prereg.md`:** `3 × 200M` with hand moves at `15.6k–16.8k fps` (observed on `hm_fork100m`) takes `~3.3–3.6 h` (launching at `~06:35 SGT` -> finishes `~10:00–10:15 SGT`, `> 1 h` inside the `11:30 AM SGT` cutoff).
2. **Plist cleanup on completion/pause:** Unload `balatro.v3synergystack.chain` from `launchd` upon completion or pause so `RunAtLoad` never restarts unapproved.
3. **Preflight wording in `prereg.md`:** Clarified that `train_batch.sh`/`eval_batch.sh`/`chain.sh` verify isolated `_native.abi3.so` path + 3-flag support, `chain.sh` logs its SHA-256 prefix, and staging explicitly verifies full SHA-256 `0ddf0796d20e...`.
4. **Smoke log check:** Explicitly verify zero `ref_overflow` rows in the `16,384`-step staging smoke log before full launch.

---

## Round-2 Focused Review (Exact `lse_real` Chain-Rule Gradient Fix) — `27 Dec 2026` (`07:11 SGT`)
- **Commit audited:** `402ca77e` (diff `882701c3..402ca77e`)
- **Thread:** `thread:delegated-task:command%3Amcp%3A403e55a6-c79e-45c8-b337-73da72e08520%3Adelegate-task%3Av3-synergy-stack-opus56-prelaunch-review-2`
- **Verdict:** **`APPROVE`** (zero blockers)
- **Independent checks verified by reviewer:**
  - Formula vs autograd across `4,320` float64 cases (`anchors on/off`, illegal entries, `0/1` real actions, `jm_move_scale` `1.0/0.2/0.0`): worst error **`6.7e-16`**.
  - Real Metal trainer vs PyTorch across `192` custom rows (dual anchors + held consumables + shop + sub-steps, `ent_coef = 0.03`, `target_kl = None` & `100`): worst parameter diff **`1.2e-7`** (vs `5.9e-4` when `.detach()` bug is restored).
  - All 4 launcher scripts + plist consistently point to `jobs/v3_synergy_stack_v2`, pass `bash -n` and `plutil -lint`.
- **Minor notes actioned:** Updated stale `stop_grad(lse_real)` docstrings in `scripts/v3_policy.py`; explicitly run `launchctl bootout` before installing & bootstrapping the `v3_synergy_stack_v2` plist.
