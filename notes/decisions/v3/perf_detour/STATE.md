# Performance detour handoff

Branch `perf-detour-astra-blitz`, archive reference `77565a0b`. Keep all measured code on this branch. Each benchmark runs alone on the Mac with AC power. The raw commands, harnesses, per-process outputs and power log live in `/tmp/perf_detour_bench/`. See [results.md](results.md) for numbers and [blueprint.md](blueprint.md) for the original hypotheses.

## Verified

- W1, `463a40d0`, pushed. Kept the per-user Metal lock, parallel staging, order-preserving shop and column reductions and fused loss on the no-KL path. Strictly concurrent blocks in `w1_strict`, `m1_strict` and `w1_ablate_strict`. Parity evidence in `w1_verify.log`, `w1_eval_same.log`, `w1tests.log` and `w1_finaltests.log`.

- W2, `b0daddd8`, pushed. Kept the retention-aware checkpoint cadence, atomic streaming writer, buffered deal logs and the exact built-in callback, reward and advantage path. Check `w2_strict`, `w2_steady`, `p1_cross`, `w2_clean_tests.log`, `w2_clean_verify.log`, `w2_sweep.log`, `w2_retention.log`, `w2_eval.log` and `w2stock.log`. All 19 full-suite failures reproduce on the archive.

- W3, `83911afb`, pushed. Kept the four-row Accelerate transpose and parallel, reusable shop inputs. Fresh three-copy paired gain over W2 was +2.48% across both workloads. Evidence in `w3_gate.log`, `w3_verify.log`, `w3_sweep.log`, `w3_eval.log`, `w3_bench`, `w3_nested`, `w3_screen`, `w3_candidates.log` and `c1/`.

## Rejected

- Reordering the shop reductions changed deal streams during shop stress. Preserving accumulation order fixed it.
- Two-stage slot reduction and the coalesced shop-output kernel did not improve three-copy time consistently. Both remain out.

- W3 rejected split products (slower, still allocated), BNNS (rounding), NEON multiplication (slower), preprojecting shop prefixes (no material gain), sharing biased Play and Discard sums (changed log probabilities) and an exact partial slot variant (−3.38% in the nested test).

## W4 progress

The three-copy profile measured 16.0 and 18.4 ms of host handoff. R1 passed the release checks, nine sweeps, repeat, resume and evaluation. Compared with the original installed extension, the candidate won seven of eight pairs (+3.24%). Its code remains uncommitted until the matched rebuild comparison. Evidence in `w3_profile`, `r1_gate.log`, `r1_replaycheck.log`, `r1-release.log`, `r1-lint-compare.log`, `r1_ab` and `r1_matched`. The pinned Clippy reports three existing lint errors on the archive and R1. The worktree wheel and scripts are in `builds/r1`, `build_native.sh` and `compare_build.py` under the scratch root.

I froze the W3 trainer in `w3` and `r1control` before implementing the one-call driver. Its first combined build passed 71 release tests, 270 focused Python tests, all nine trajectory checks, resume and both 20-game smoke evaluations. Trace logs count a single native call for each 8,192-step rollout. The driver still needs its three-copy comparison. Its source is saved in `r2a.patch`, separate from `authors/rust/r1.patch`. Logs are in `r2a_gate.log`, `r2a_verify.log`, `r2a_sweep.log`, `r2a_eval.log` and `slices-compare.log`. The Clippy comparison against archived sources with only the mutable slice fix shows no new diagnostics. A new handle-expiry regression still needs its first run.

## Next

On AC in the approved window, finish the matched R0 and R1 comparison with `bash /tmp/perf_detour_bench/clean.sh bash /tmp/perf_detour_bench/matched.sh --continue-blocks` from the worktree. The first attempt stopped at the idle check when AC disconnected. The current attempt uses the frozen trainer and restores the prototype wheel between blocks. Check the active session before resuming. Verify the eight matched pairs and keep R1 only at a pooled gain of at least 2%. If R1 is dropped, rebuild and re-verify R2 without it. Keep the pinned engine, Python setup and all original runs untouched. Commit and push the full Tier A comparison before opt-in B1 and B2. Only test B3 if the late-policy Rust profile warrants it. No scripting, changes to game decisions, global fast math or fork repin.
