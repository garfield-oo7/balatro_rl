# Handoff (written 10 Nov 2026, about 19:00 SGT, by the questions-and-next-plan thread mcp:2634a544)

Supersedes the shop03 close-out handoff of 16:45 SGT (git history, 3c7f5bf). **The owner's round 5 is answered and the
shop04 plan is approved and reviewed.** Next: the **shop04 build-and-launch** thread builds, freezes the
pre-registration with a fresh Sol review, starts its own run-and-results thread, and launches.

## The experiment to build: shop04 (pass 2 on the Rust engine)
- Plan: `notes/decisions/shop04_plan.md` (c660775). Read sections 1-10; sections 9-10 supersede earlier text they name.
- Owner answers: `notes/decisions/owner_questions.md`, "Round 5" to the end (Q1-Q10, the interest-cap correction
  block, Q1r/Q3r, Q8 8a-8f). The owner's words "you may start building this training and let me know once the results
  are in" (10 Nov) approve the plan as derived from those answers; the pre-registration freeze is delegated to the Sol
  council (AGREE, max 3 rounds, then the owner). **Any change of substance (arms, seeds, verdict rule, Spectral rules,
  evaluation route, budget beyond plan section 6) goes back to the owner first.**
- Plan reviews: built-in advisor (Fable, twice); Sol `notes/decisions/advisor/rust_port/shop04_plan_sol_r1.md` (OBJECT,
  fixed in section 9) and `..._r2.md` (AGREE; pre-freeze items in section 10).
- Campaign log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (round 5 rows from 2026-11-10T08:30:33Z).
- Heartbeat: none (this thread armed none; the run thread arms its own before launch).

## In short
- Arms from `runs/jackdaw_0.2.3+scoreapi.597d581/shop03_sK/final.zip` (Mac), 3 training seeds x 1M each:
  **shop04c** (plain continuation, control) and **shop04s** (+ Spectral layer: training-only nudge p = 0.25 opening an
  affordable Spectral pack; pack rules in training and evaluation: The Soul always taken when legal, Black Hole always
  taken from a Celestial pack; every other pick is the agent's). Primary: shop04s minus shop04c (rules on vs off),
  300 panel deals, shop03's HELPS/HURTS/NO MEASURED READING rule; four-cell attribution replays; Spectral use (headline:
  packs the agent opens itself); Spectral guard; win panel 400000-402999 (shop03, shop04c, shop04s finals; per-copy
  Wilson); shop04c minus shop03.
- Before the freeze (plan section 4, in order): housekeeping; crash capture hook + 1 h model-play hunt; shop-offers
  check on shop03 finals (result to the owner; decides the pass after this one); Spectral layer (tdd, blast-radius,
  review-diff); win-panel seed check; Mac smoke (stop and ask the owner if nudged games see fewer than about 1 Spectral
  pack per 10 games); one Sol code review; pre-registration and Sol freeze.
- No Rust change and no module rebuild: campaign module c25bdbf6 stays.

## Owner-facing items the build thread must bring to the owner
- The shop-offers check result and its recommendation for the following pass.
- Any jackdaw issue draft for the refused-consumable crash, **before** anything is posted (round 5 Q4 (i)).
- A smoke result below the Spectral-exposure bar, or any substance change.
- The final results (the run thread): data, entry 44, Rust card, published URLs.

## On the machines
- Mac: idle at 16:27 SGT. `~/jru/wt_launch` @ 6164c51 still dirty (3 CSVs, 9 untracked `shop_baseline/` folders, all
  byte-identical to this branch; campaign log row 2026-11-10T08:30:33Z). Cleanup approved (round 5 Q10a): restore the
  CSVs, move the folders to `~/jru/attic/wt_launch_20261110/`, after re-checking the hashes. Campaign venv (module
  c25bdbf6) untouched; never rebuild or upgrade it. shop03 and shop02x models in `runs/jackdaw_0.2.3+scoreapi.597d581/`.
- Linux: no job; stays off the native route until G6 (port backlog item 6, parked: round 5 Q9 = A).

## Ownership
The build-and-launch thread becomes the sole writer of `data/jackdaw_0.2.3/` and of main's `site/` (and
`scripts/build_results_page.py` there) and hands both to its run thread. This thread stops writing on launch.

## Standing owner instructions in force
Advisor round after every run and evaluation (built-in advisor; fresh GPT-6.1-Sol for code reviews, freezes, results
and close-outs, max 3 rounds then the owner); branch rules fixed in a pre-registration are allowed (Q7); no Fable
sub-agents; Opus 5.5 medium for new threads; questions in one round with "Decision needed" first, repeated in every
waiting reply; times in SGT; steer/auto, never queue; no pushes; the port backlog stays parked (Q9).
