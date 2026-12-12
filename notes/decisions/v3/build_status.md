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

## Running
| Check | |
|---|---|
| Astra blockers-only review r1 | `advisor/v3_build_review_astra_r1.md` |

## Known risk for the first night
Update speed: with 2,304 actions the slot head and the five menus dominate a minibatch (S5 report). The Mac A6 check
(>= 450 steps/s per lane, 3 lanes) decides; if it fails, profile the slot head and menu inputs first.

## Next
Fix review blockers -> launch request for the first Mac night (module build + unit tests on the Mac by day, then at
night: A6 speed/memory, the S1 completeness run N=500, 10-deal and 500k smokes, 3 copies of v3.0).
