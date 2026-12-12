# v3.0 build status (checkpoint; updated 13 Dec 2026 by the build thread)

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

## Running (T3 child threads, Opus 5.5 high, each in its own worktree)
| Builder | Part |
|---|---|
| S1 | actions 21/22, reference shop keys, prefix-protected subsample, N3 |
| S2 | `v3` obs key, unseen pool, memo and Gate F fixes, N1 |
| S3 | v3/legacy reward, 30-move visit cap, forced exits, trainer readback, A5 |
| S5 | V3Policy over reference rows, packed (populated-only) compute, no double obs copy |

## Next
Merge S1-S3, S5 -> one re-pin of the closed-round digest -> N2, A7-A10 and the integration checklist (build_plan 7)
-> one blockers-only review by GPT-6.3 Astra -> launch request for the first Mac night (speed/memory A6, smokes,
3 copies of v3.0).
