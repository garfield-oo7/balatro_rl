# Pre-Launch Blocker Reviews: `v3_capacity_sell_anneal` (`ad133a57`)

**Date:** 28 Dec 2026
**Reviewed Commit:** `ad133a57bca42b05ace7ceee8bed5ff1b8376492` (`v3-capacity-sell-anneal`, branched from `origin/main` `7772b50e`)
**Reviewers:** Claude Opus 5.6 (`claudeAgent`, `effort: "high"`) and GPT-6.3 Astra (`codex`, `reasoningEffort: "high"`), fresh parallel read-only passes.

---

## 1. Claude Opus 5.6 — Verdict: `APPROVE`

- **Result:** Zero blockers in `ad133a57`.
- **Checks run:** `149` passing tests (`test_v3_sell_floor`, 5 trainer suites, `test_ao_rule`, `test_data_csv_gz`) + `gzip_data_csv.py check` PASS; independent eligible-row math verification across PyTorch / Metal FP32 / Metal 4 NA at `128/64` and `256/128` (`0.34860 / 0.34860 / 0.34858`); Metal buffer strides (`10` stats, `3*B` rows) verified; `0.0 ULP` off-switch verified; linear annealing `0.04 -> 0.0` at `30M` verified; real `--resume` before and after annealing to `0.0` bit-identical; `--fork-from` verified; `v3_eval.py` manifest flags & engine digests matched all 3 archived controls.
- **Non-blocking caveats noted:** Lane 3 vs `s5` changes capacity and sell-floor together (clean capacity isolation is Lane 2 vs Lane 1); eligible-row metrics stop once `sell_prior_coef` hits `0.0` at `30M` (`diag/p_sell_full_shop` covers `30–50M`).

---

## 2. GPT-6.3 Astra — Verdict: `BLOCK` (Latent Bug Outside 3 Planned Lanes — Reconciled)

- **Blocker:** In `scripts/v3_buffer.py:1559-1566`, when `sell_prior_coef > 0.0` was used *without* `--joker-moves`, `--tarot-steps`, or `--hand-moves`, `self._ensure_mps_hybrid()` had already created `self._mps_trainer` before falling back to CPU (`tr = None`). A subsequent `save()` (`v3_buffer.py:793-795`) or annealing `sell_prior_coef -> 0.0` could overwrite CPU progress from stale GPU weights/Adam state.
- **Three planned lanes:** Confirmed no blocker specific to the 3 planned `v3_capacity_sell_anneal` lanes (all 3 enable `--joker-moves`, `--tarot-steps`, and `--hand-moves`).

---

## 3. Reconciliation

- Fixed `scripts/v3_buffer.py` to check `sell_prior_coef > 0.0` without move/tarot heads *before* `_ensure_mps_hybrid()` and call `self._retire_mps_hybrid()`, permanently retiring any GPU mirror before falling back to CPU.
- Added regression test `test_sell_floor_without_move_heads_retires_hybrid_cleanly` in `tests/test_v3_sell_floor.py` proving `_mps_trainer` stays `None`, `save()` preserves CPU progress, and annealing to `0.0` continues cleanly on CPU.
