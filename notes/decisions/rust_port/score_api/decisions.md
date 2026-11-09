# Score API: owner decisions (9 Nov 2026)

The owner approved every recommendation in `plan.md` ("Go with all the recommended approach"), recorded at about
12:40 SGT. What each answer means for the build:

| # | Question | Answer | Rule taken from it |
|---|---|---|---|
| 1 | Approve the plan | approved as written | build `plan.md` sections 2-10; amendment A1 (section 9) is approved text |
| 2 | Mac install now or at fold-in | at fold-in | Linux only until the coordinator folds Stage 2b in; then rustup 1.98.1 + maturin on the Mac (step 7) |
| 3 | Plain build or PGO | plain first | no `llvm-tools`; PGO only if the measured gap is reported and the owner asks |
| 4 | Where the wheel lives for Stage 6 | (A) an upstream release, with (C) a local file + sha256 until then | no GitHub push except the PR branch; no fork release |
| 5 | Scope | Stage 2 menus only | no `set_area` or shop-board primitive |
| 6 | Python-only half to the coordinator | yes, after Stage 2's council | sent as a suggestion with the same bit-equality gate; not merged by this work |
| 7 | When to file the PR | after the local bit-for-bit proof (plan 4.2) passes | council of two, both agree, then file and `link_pull_request` |
