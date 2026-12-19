# Performance detour handoff

Branch `perf-detour-astra-blitz`, archive reference `77565a0b`. Keep all measured code on this branch. Each benchmark runs alone on the Mac with AC power. The raw commands, harnesses, per-process outputs and power log live in `/tmp/perf_detour_bench/`. See [results.md](results.md) for numbers and [blueprint.md](blueprint.md) for the original hypotheses.

## Verified

- W1, `463a40d0`, pushed. Kept the per-user Metal lock, parallel staging, order-preserving shop and column reductions and fused loss on the no-KL path. Strictly concurrent blocks in `w1_strict`, `m1_strict` and `w1_ablate_strict`. Parity evidence in `w1_verify.log`, `w1_eval_same.log`, `w1tests.log` and `w1_finaltests.log`.

- W2, `b0daddd8`, pushed. Kept the retention-aware checkpoint cadence, atomic streaming writer, buffered deal logs and the exact built-in callback, reward and advantage path. Check `w2_strict`, `w2_steady`, `p1_cross`, `w2_clean_tests.log`, `w2_clean_verify.log`, `w2_sweep.log`, `w2_retention.log`, `w2_eval.log` and `w2stock.log`. All 19 full-suite failures reproduce on the archive.

## Rejected

- Reordering the shop reductions changed deal streams during shop stress. Preserving accumulation order fixed it.
- Two-stage slot reduction and the coalesced shop-output kernel did not improve three-copy time consistently. Both remain out.

## Next

Measure W3 actor layouts, allocations, shop scratch and slot reuse on real Step-0 and 100M inputs. Reject drift and sub-2% three-copy changes. Keep the stock native extension through W3. Build W4 in the worktree only, using the pinned jackdaw bundle. Profile before deciding on a fused rollout loop. Complete and push the exact Tier A comparison before testing opt-in B1 and B2. Only consider B3 if the late-policy Rust profile justifies it. No scripted play, changes to game decisions, global fast math, fork repin or edits to the shared environment.
