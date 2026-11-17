# First Rust campaign: owner answers (10 Nov 2026, about 02:10 SGT)

The owner's words: "Go with all your recommendation, but do you want to wit for the native rust build first?"

| # | Question (plan.md) | Answer | Rule taken |
|---|---|---|---|
| 1 | Meaning of "not from scratch" | A | Warm start: existing trained copies continue on Rust from their checkpoints. Retrain scope B's "run07 from scratch" chain is not the first campaign (supersedes owner decision 1 for the first campaign; the chain stays a dated backlog) |
| 2 | First campaign | shop03 on Rust | shop03_sK = shop02_sK + 1M steps, hand play unfrozen, lr 1e-4, own shop, 3 training seeds |
| 3 | Baseline and control | yes, both | Primary base: shop02_sK re-played on the Rust panel (own shop, greedy, `data/jackdaw_0.2.3/`). Control: shop02x_sK on Rust (trunk frozen, 1M more). Answers shop03 round 4 Q1 |
| 4 | Engine build | A, with the floor | Official 0.2.3 wheel. If the step-4 training smoke measures below 30 steps/s per copy, the number goes to the owner before the freeze. Builds change only between campaigns once launched |
| 5 | Run from the branch | yes | Campaign runs from `jackdaw-rust-upgrade` with `py-rust023`; Stage 6 not required before launch (plan amendment for the coordinator to log: Stage 7 "on main") |
| 6 | Mac share | A | Training uses what the port threads leave (about 9 of 15 cores, two copies side by side) |
| 7 | shop03 round 4 Q2-Q7 | as recommended | Report Spectral bugs upstream: yes; no Soul/Black Hole rule; no Spectral teacher; Spectral guard: yes; sell-rule rows dropped; no pre-set 2M extension |
| 8 | Approve the plan | yes | Build, tests, one Sol code review, Sol freeze review of the pre-registration, launch |

## The follow-up question: wait for the native Rust build?

**Answer given: no, do not wait; build in parallel and take the native build at step 4 if it is ready.**

- The native-obs thread (`rust-native-obs`) builds run07 and run10 first and the shop rows (piece S) last
  (campaign log row 2026-11-09T17:21:27Z: "not warm-start ready for shop02/shop03 until piece S; first campaign stays
  on the Python-layer route"). Pieces A and B are proven; C/D/E/O are building; S has no date.
- Its target is today's observation bit-equal (coordinator blocking rule), so a network trained on the current route
  sees exactly the same inputs on the native route. Waiting buys speed only, not different results.
- Steps 2-4 (builder A's commit, the step-10 build, the training smoke) take 1-2 days whichever route is used.
- Rule taken: at step 4, if piece S has passed its gates, the training smoke is measured on both routes and the faster
  one is pre-registered (it goes to the owner only if it would be below the 30 steps/s floor or the native route is
  not yet bit-equal on shop rows). After launch, no switch until the campaign closes.
