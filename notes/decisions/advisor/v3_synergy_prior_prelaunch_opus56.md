# Pre-launch blocker review: `v3_synergy_prior` 3 x 200M (Claude Opus 5.6)

**Date:** 27 Dec 2026. **Reviewed:** `48aca84c` against `aaa3fa07`. Read-only; this file is the only repo file written.

## Verdict: BLOCK, on the pre-registration text only

- **Code: APPROVE.** I found no code, gradient, parity, resume or evaluator blocker.
- **Pre-registration: BLOCK** until B1 is fixed. The fix is a text edit. It needs no code change, no new prototype and no
  second code review.

## B1 (blocker). H1 has no pass/fail test, and the evidence behind it does not carry over to greedy play

`notes/decisions/v3/synergy_prior/prereg.md:11` says the recipe "keeps all three mechanics alive", with no metric or
threshold. The panels are greedy (`prereg.md:49`). The revival gate in `design.md:66` was passed on moves sampled in training.
The greedy panels show almost none:

| Copy | Sampled joker moves/game (`design.md`) | Greedy joker moves/game (`summary.json`) | Greedy hand moves/game |
|---|---:|---:|---:|
| `protoA_s1_on_g1` | 1.20 | **0.000** | 0.000 |
| `protoA_s2_on_g1` | 1.62 | **0.005** | 0.005 |
| `protoB3_g1000_sc` (chosen recipe, 20M) | not listed | **0.015** | 0.000 |

My probe of the same models (2,048 sampled states each, real games, no panel deals) agrees:

| Model | Legal joker-move entries | Highest entry probability | Times greedy picked it |
|---|---:|---:|---:|
| `protoA_s1_on_g1` | 1,474 | 0.092 | 0 |
| `protoA_s2_on_g1` | 1,459 | 0.121 | 0 |
| `protoB3_g1000_sc` | 1,280 | 0.116 | 0 |

Why this makes the result untrustworthy:

1. The loss itself pulls the sampled entry probability toward 1% (`v3_policy.py:_move_prior_kl`; `v3_metal_train.mm:2297`,
   `write_logits_grad`). A healthy `diag/p_move_*` therefore shows that the prior works, not that the agent uses moves.
   Stop rule 3 (`prereg.md:64`, below 2e-4) is unlikely to fire for the same reason.
2. The previous run had the right test: `G2_active_moves_3of3`, greedy joker moves/game >= 1.0 on 3/3 copies
   (`synergy_stack/prereg.md:48`). It failed that test. This pre-registration drops it without saying so, so H1 could be
   declared a pass on a policy that never moves a joker in evaluation.
3. `design.md:66` credits the drop in `blinds_lost_after_rescue` (21 to 15, 15 to 9) to revived moves. Those panels had 0 and
   0.005 joker moves/game, so moves cannot explain it.

**Fix before launch:**
- Define H1 on the greedy 200M `V3_DEV` panel, for example joker moves/game >= 1.0 on 3/3 copies (the old G2), plus a stated
  threshold or "descriptive only" for `MoveCard` and Tarot. Label `diag/p_move_*` as a check on the prior, not a success test.
- Correct the takeaway at `design.md:66` and add the greedy move counts.

**What this does not show.** It does not prove the recipe will fail. 20M is early, and the earlier `ent100_200m` run also
dipped to 0.001-0.024 moves/game around 10-20M before it recovered (`synergy_stack/readout.md`).

**Risk to watch (derived, not measured).** The prior also pulls down any entry above 1%. At `p = 0.5` a move needs a sustained
advantage of about 0.08 normalised units to hold its place (`0.04 x 0.49 / 0.25`). `kappa` never decays, so this could keep
moves below the greedy threshold for all 200M steps. The 100M panel's greedy move count is the first real check.

## Correct in the same edit (would not block alone)

- **Milestone validity check.** `prereg.md:50` requires `panel_valid.py` on every panel. It refuses any model not named
  `final.zip` (`scripts/panel_valid.py:62-66`; reproduced on a real checkpoint), so the 100M and 150M panels would be INVALID.
  Name the inline milestone check from `synergy_stack/launchers/eval_batch.sh:195`. `panel_valid.py` also never checks
  forced exits, although `prereg.md:50` says it does.
- **Disk.** `prereg.md:70` says about 1.5 GiB. `--keep-ckpt 2` also keeps one checkpoint per 1M steps: B3 used 612 MB at 20M,
  so expect about 18 GB. 201 GiB is free, but a guard cap set from 1.5 GiB would kill the run.

## Not covered: launchers and guard

`48aca84c` contains no launcher or guard for this run. If the `synergy_stack` ones are copied, `guard.sh` needs changes: it has
the old job path, the retired night-window stop, a 0.50 sub-step limit (this plan says 15%) and no `p_move` rule.

## What was checked

| Area | Result |
|---|---|
| Reverse-KL gradient, anchor cancellation, repeat brake, Tarot and move sub-step exclusion | Correct by derivation. Metal FP32 vs autograd on 4 trained prototypes: relative gradient error <= 7e-5 on every slice with a non-negligible gradient, with `target_kl` None and 100 |
| Metal 4 NA path (used in this run) | Prior KL agrees to 3e-6. Phase-bias gradients within 0.14%. Other slices within 6% (reduced precision; the largest are small critic slices) |
| Buffers and structs: `b_mv_meta_all` (3 per row), `b_prior_kl_rows`, stats stride 7, params struct, 51 slices, Adam step flags | Consistent across `.mm` and `.py` |
| `--move-phase-bias` | Same phase index in PyTorch, Metal, `FastCPURolloutActor`, `AMXRolloutActor` and `AMXEvalActor`. Values are refreshed every rollout (`v3_buffer.py:939`) |
| `--slot-center` | Forward and backward match. The two-chunk solo hand centres after both chunks finish (`v3_amx.cpp:1691`). The eval error bound covers all valid slots and doubles the slot term (`v3_eval_amx.cpp:511`) |
| Rollout actor vs PyTorch, trained weights | Largest log-probability difference 1.3e-4 |
| `AMXEvalActor` vs PyTorch, `fast_amx` False and True | 0 mismatches in 512 decisions per mode on each of 4 models. B3 fell back to PyTorch on 92 of 512: slower, not wrong |
| Resume and manifest | B2 and B3 resumed 5M to 20M with these flags and scored under `--fast-amx`. A mid-run B3 checkpoint passes `v3_eval.copy_spec`. The frozen command parses and differs from B3 only in budget, name and `--keep-ckpt-at` (`honest_menu` is set later by `--discard-menu`) |
| `ao_check.py` | PASS on both prototype panels, 0 firings |
| `tests/test_v3_synergy_prior.py` | 8 passed. I did not rerun the full 406-test suite |

B3 was chosen over B2 on 11 vs 8 wins in 200 games, while B2 beat more blinds (11.22 vs 10.82). That is within noise, so treat
the choice as a design preference, not a measured gain.
