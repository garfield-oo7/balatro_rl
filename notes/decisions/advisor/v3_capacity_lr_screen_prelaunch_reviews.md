# `v3_capacity_lr_screen` Pre-Launch Reviews (29 Dec 2026)

Independent read-only pre-launch blocker reviews of `notes/decisions/v3/capacity_lr_screen/design.md` (commit `45874659`, zero code changes relative to `7eec9206`).

| Reviewer | Provider / Model | Verdict | Findings & Resolution |
|---|---|---|---|
| **GPT-6.3 Astra** | `codex` / `gpt-6.3-astra` (`high`) | **BLOCK** (design §4 wording only; recipes/LR/hashes passed) | Requested explicit paired `t(999)` two-sided `p < 0.05`, explicit `0–50M` logged KL spike window (noting 10-rollout logging cadence), numeric definition of no sustained collapse, and per-copy behavioral thresholds. All reconciled in `design.md` §4 before staging/launch. |
| **Claude Opus 5.6** | `claudeAgent` / `claude-opus-5-6` (`high`) | **BLOCK** (design §4 wording only; commands cleared to launch unchanged, no 2nd review needed) | Flagged B1 (paired test/alpha/sidedness), B2 (`20–50M` mean vs `0–50M` spike window), B3 (require `L1 + L2 + L3` for `256/128` promotion so weak `s5_sellanneal` cannot lower the bar), plus non-blocking notes (`--schedule-steps 200000000` for Phase 2, seeds `7, 8, 9` unseen for this recipe, early `train/learning_rate` sanity check at `~1.5e-4`). All reconciled in `design.md` §4 before staging/launch. |
