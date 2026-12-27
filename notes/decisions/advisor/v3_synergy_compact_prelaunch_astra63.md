# Pre-launch blocker review: `v3_synergy_compact` (3 × 200M)

- **Reviewer:** GPT-6.3 Astra (`codex`, `reasoningEffort: "high"`), read-only, HEAD `78644765`.
- **Safety:** worktree unchanged; `V3_CONF_1` and `V3_CONF_2` untouched.

The training implementation passes review. Two pre-registration issues remain before freezing the campaign.

1. **H1 can pass with zero confident joker moves.** `prereg.md:11–14` claims the recipe eliminates suppression at `p >= 0.90`. H1a counts all greedy joker moves, regardless of confidence. The new training diagnostic (`scripts/v3_train.py:715`) measures a fraction of eligible training decisions. Neither establishes confident greedy moves per evaluation game. Freeze the confidence probe's deal set and pass threshold, or explicitly classify confidence as descriptive and narrow H1 accordingly.

2. **The blanket zero-overflow evaluation gate cannot be certified.** `prereg.md:19` requires zero `ref_overflow`. The evaluator (`scripts/v3_eval.py:167`) records both move-family counters but omits `shop/ref_overflow`. `hand_ref_overflow` is unavailable with the frozen eight-card configuration. Explicitly scope the evaluation gate to the recorded move-family counters and require both in `.VALID`, or capture the additional applicable counters before scoring. Missing evidence cannot establish zero.

I independently verified the CPU finite-difference test, legacy PyTorch bit identity, native module hash, effective model configuration, checkpoint scheduling, and Metal ABI. Both Metal gradient paths passed source inspection. I did not execute GPU tests, training, or evaluation. The worktree remains unchanged.

**Verdict: `BLOCK`**
