# v3.0 build status (checkpoint; updated 13 Dec 2026, about 01:00 SGT, by the build thread)

Plan: `build_plan.md`. Decisions: `decisions.md`. Branch `v3-build` (pushed after every merge or decision).

## Landed on v3-build
| Piece | Branch, head | Result |
|---|---|---|
| P0 table-size probe | (report only) `p0/` | 192 rows / 640 actions overflow -> owner decision D-caps |
| S0 v3 plumbing | `t3/v3-scaffold-plumbing` d66b158a3 | v1/v2 byte-identical (golden); parity harness 49 passed |
| S4a trainer, V3Policy, exact resume | `t3/v3-trainer-pooled-critic-resume` dad9537c1 | stop-at-update-2 + resume = straight run, bit-identical weights; no repeated deals |
| S4b AO1 trim, V3AO1 arm, v3_eval | `t3/v3-ao1-evaluation` 7a38f32f3 | AO1 decisions unchanged (4,000 lockstep steps); network + AO1 only (A7) |
| Merge f25c27512 | | 244 passed, 10 skipped (v3 + native + shop-head + AO sets) |
| D-caps (owner, 13 Dec) | 69fc2b143 | (a2): 2,304 actions, reference-stored shop rows (build_plan 2.2); reviews `advisor/v3_caps_review_{astra,neon}.md` |

| S1 actions 21/22, reference shop keys, prefix-protected subsample | `t3/build-v3-actions-shop-rows` a2fdb85a | N3 26 tests; P0 extremes fit, 0 overflow |
| S2 `v3` obs key, public fixes (Gate F: OPEN/POOL/CONCEALED) | `t3/v3-observation-public-info-fixes` c3ba77cc | N1 59 tests (25 states x 3 determinizations, both routes) |
| S3 reward tables, 30-move visit cap, forced exits, readback | `t3/build-v3-s3-reward-cap` b0a6a9e3 | A5 13 tests both routes; legacy unchanged (golden) |
| S5 V3Policy over reference rows, packed compute | `t3/build-s5-reference-shop-rows` 45e9805d | packed = dense to 1e-6; Linux minibatch 8.3 s -> 0.76 s (B=512) |
| Integration 61e11752 .. 1497a5d02 | | one digest re-pin; AO1 exposure off for v3 + startup check; end-to-end test (tiny v3 run -> v3_eval); 507 passed, 1 known failure (round30 needs a runs/ manifest absent on Linux); golden v1/v2 identical; cargo tests pass |

## Checks done after integration
- A9: route parity with the official 0.2.3 wheel (sha256 07d093d1..., `official: True`, venv `py-v3official`): test_v3_parity, test_v3_public, test_v3_actions, test_v3_reward, test_v3_integration 158 passed.

## Fix round 1 (13 Dec, after the Astra review r1 `advisor/v3_build_review_astra_r1.md`; each fix with a test that failed first)
| Item | Fix | Test |
|---|---|---|
| B1 slot head on with more than 8 cards (The Serpent) | `v3[184]` = actual hand cards / 16 on both routes (D_V3 185; build plan 2.1); `slot_head.slot_layout` turns the head off above 8 when the obs has the `v3` key (v1/v2 unchanged) | `test_v3_slot_gate.py`: Serpent on both routes, the V3Policy slot term, head on => slots equal the table (natural lockstep, N1 states, P0 hand extremes) |
| B2 V3AO1 accepted a sell-rule policy | `rust_shop_panel.refuse_scripted_policy` after the load in `run_job` (before any game or cached row); `v3_eval.copy_spec` reads `sell_rule` from the zip's saved kwargs | `test_v3_eval.py`: mass and ln3 refused at both points, an ordinary ShopHeadPolicy copy accepted and played, historical arms unchanged |
| AO1 counts 0/0 in the readout | sum the rows' `ao_firings` / `ao_changing_firings` | cross-checked against `ao_check.arm_counts` (fixture and the tiny run) |
| completeness BuyAndUse | the charge is checked apart from the item's money effect (Hermit, Temperance) | `test_v3_completeness.py` on both routes |
| readout deal coverage | refuses a deal played twice in a copy; each copy must cover `seed_offset..+n` | `test_v3_eval.py` |
| Petroglyph | regression test (replay pays 0, 0, 0, 1) | `test_v3_reward.py` |
| N4 with the v3 episode rules | the resume test also runs with `--reward v3 --shop-visit-cap 30`; its live games stop before any blind is beaten (measured), so a replay test reaches a shop under the v3 rules (credited slot, visit counter, rewards equal after the replay) | `test_v3_trainer.py::test_n4_with_the_v3_episode_rules`, `::test_replay_restores_the_v3_episode_rules_mid_shop` |
| Mac speed gate's number | the A6 gate reads `time/steps_per_second_window` (TensorBoard, every rollout end after a process's first; now logged even when no episode ended). `time/steps_per_second` is cumulative from the process start and counts a resumed run's earlier steps: do not gate on it | `test_v3_trainer.py::test_windowed_throughput_logged_every_rollout_after_the_first` |

Golden v1/v2 (`s0/golden_v12.py`) identical to c9893ee78's output (1,594 records). One digest re-pin (fix1, 50b16164);
the commits after it leave `native/` and the v2 sources unchanged, so the pin holds. For the Mac: `D_V3` is 185, so
rebuild the module; `pv.digest()` changed.

## Known risk for the first night
Update speed: with 2,304 actions the slot head and the five menus dominate a minibatch (S5 report). The Mac A6 check
(>= 450 steps/s per lane, 3 lanes) decides; if it fails, profile the slot head and menu inputs first.

## Next
Fix review blockers -> launch request for the first Mac night (module build + unit tests on the Mac by day, then at
night: A6 speed/memory, the S1 completeness run N=500, 10-deal and 500k smokes, 3 copies of v3.0).

## Night 1 preparation (13 Dec, about 01:15 SGT)
- Fix round 1 final: full pytest 536 passed, 19 skipped, 1 known failure (round30); cargo 65 passed; golden_v12 identical at c68c965b4.
- 32dc5a51: the trainer logs `shop/ref_overflow`, `table/subsampled`, `run/forced_exits` (gate A6 needs them); integration + trainer tests 36 passed, 1 skipped.
- Night plan: `night1_plan.md`. Astra review r2 of fix round 1 + the plan running (`advisor/v3_build_review_astra_r2.md`). Training waits for its verdict.
- Linux /tmp quota: 2.6 GB of old pytest folders moved (not deleted) to `~/.cache/moved-from-tmp/`; tests use `--basetemp` under `~/.cache`.
- Mac preparation (run thread, branch `v3-night1-run`, launch log `notes/decisions/v3/launch_log.tsv` there): native module sha256 d8ebfb0f..., official wheel; Mac tests at 32dc5a51 298 passed, 1 skipped; completeness N=500: 0 subsampled, 0 overflow, 0 legal shop move without a reference (RerollBoss never legal in those games). Mac clock is IST: copies launch with `TZ=Asia/Singapore`.
- Astra r2 (`advisor/v3_build_review_astra_r2.md`): B1 and B2 verified fixed; 2 new blockers, both in the gate checks: B3 the 200-episode mean could hide an overflow (fixed: per-process totals `balatro/ref_overflow_total`, `balatro/subsampled_total`, test with one event then 200 clean episodes); B4 the disk projection counted pruned checkpoints (fixed in the plan: project retained files; checkpoint with Adam about 26 MB). Fixes in e89087c3, logging and plan only, so no second review round.
- Launch head: e89087c3. GO sent to the run thread about 01:40 SGT.
- Linux /tmp: the 2.6 GB of old pytest folders (`pytest-3`, `pytest-85` to `pytest-89`, test scratch only) were deleted on the owner's "delete the pytest folders" (13 Dec). The owner then added "only delete them once the Linux dev box retires", which arrived after the deletion. They cannot be restored; nothing in them was a kept result (each pytest run recreates its own). Rule taken: for deletions, wait for the owner's timing as well as the approval.

## Night 1 result (13 Dec, 01:03-10:40 SGT; run report `night1_report.md` on `v3-night1-run` aabec143)
- 3 copies of v3.0 to 25.19M / 25.35M / 25.29M steps, about 800 steps/s at the end; exact resume checked on the real run (06:12 RSS stop, 06:13 resume).
- Training deals, last 200 episodes (sampled, not a panel): mean blinds 10.9 / 12.8 / 11.5, max ante 9, win rate 0.010 / 0.045 / 0.010. Entropy loss -3.4 -> -1.34, explained variance 0.20 -> 0.78.
- ref_overflow_total, subsampled_total, forced_exits 0 all night. One dead end in s3 (pack_opening, ante 7, table_len 0, TRAIN3x1 episode 40,293): to diagnose before night 2.
- RSS peaks 3.4-7.2 GB per copy, no upward trend (update cycle, not a leak). Disk jobs/v3 4.53 GB.
- Open for night 2: finish the 30M schedule (about 4.7M steps per copy), the dead-end diagnosis, the V3_DEV evaluation, the merge into main.
