# Handoff (written 28 Oct 2026 by the teacher01 thread)

Follow `notes/campaign_protocol.md`. Campaign log for slot01: `notes/decisions/slot01_campaign.tsv` (start and
freeze rows written). teacher01's log, `notes/decisions/teacher01_campaign.tsv`, holds the slot01 draft, its advisor
review and the owner's answers (rows of 27-28 Oct); read its last 30 rows for context.

## Experiment: slot01 (approved and frozen)
Pre-registration: `notes/decisions/slot01_preregistration.md` (frozen 28 Oct, sha256 72bdcf87…, commit 7c0b71b).
One change from teacher01's amended cloning recipe: a per-slot scoring head (`SlotHeadPolicy`) that scores every
hand-play slot from its own cards. Seeds K = 1, 2, 3 with a seed-1 gate (slot01_s1 + C minus run07_s1 + C: >= -0.5
go, <= -1.0 stop, between: owner). Readout 6 (one seed-1 copy on both recorded batches) outside the verdict. No
DAgger. Design checks and pitfalls: `notes/decisions/advisor/slot01_draft_review.md` (read it before writing code;
the hand-size-above-8 subsampling is the silent failure).

## What is running
- Unit `teacher01-readouts` (logs/teacher01_readouts.sh, progress logs/teacher01_readouts.log), last step:
  `failure_analysis.py --run lookahead --workers 6` (lookahead + C, readout 10 for the teacher), started 11:25 SGT
  28 Oct, expected 7-9 h (about 18:30-20:30 SGT). It is NOT resumable: after a reboot, rerun that one command.
  Output: `data/jackdaw_ca0c061/failure_analysis/lookahead+shopC.csv`, `summary_lookahead.txt`,
  `logs/failure_analysis_lookahead.log`. It uses all 6 workers: no heavy CPU work beside it until it ends.
- `balatro-site` (keep it).

## What finished (teacher01; all in the log and data/)
- teacher01 closed at amendment 1's gate (entry 33; README row; results page). Every remaining readout the owner
  asked for (28 Oct) has landed except the lookahead failure analysis above: sampled rows (9); hand-play diagnostics
  of the lookahead and the clones (8); failure analysis of the frozen clones and the amended clone (4, 5, 10); matched
  panel states (2, no compounding signature). Numbers in the log rows of 27-28 Oct.
- Recording batch 2: `runs/teacher01_data2`, 435 games, 29,014 decisions (TEACH 435-869), live counters.

## Next steps, in order
1. Pick up per protocol step 1; the slot01 log already has start and freeze rows (add a pick-up row).
2. When the lookahead failure analysis ends: log its result in teacher01_campaign.tsv, commit the data, then
   **update entry 33** with all the late readouts (the 27-28 Oct rows: 2, 4, 5, 8, 9, 10 and the lookahead's), mark
   it updated, rebuild the results page, give the owner the URLs, advisor round on the readouts (protocol step 6).
3. slot01 tooling, test-first, before anything trains (the pre-registration's "Monitoring" list of tests):
   `SlotHeadPolicy` in `scripts/` (style of `scored_menu.py`, loadable by `MaskablePPO.load`), `train_bc.py
   --policy slot`, registration of slot01 in `scripted_shop.py` and `reevaluate.py`. Cloning and tests can run once
   the failure analysis has finished, or at 1-2 cores beside it.
4. The seed-1 gate, then the rest of the pre-registration; an advisor round after every finished run and evaluation.

## Open decisions waiting on the owner
None. (Trail-review flags from teacher01 for the owner's attention are in the log rows of 27 Oct.)

## Standing owner instructions
- An advisor round with a Claude Fable sub-agent after every finished training run and evaluation; check its claims
  against the data before relaying them.
- Times to the owner in SGT. Replies that need a decision open with "Decision needed".
- Ask before any experiment decision; every amendment needs the owner's recorded answer before it takes effect.
- Push to GitHub only when asked (last push 27 Oct, through the teacher01 close-out; everything since is local).
- The tailnet pages are the published copies (http://lostcase.taile462c1.ts.net:8080/); rebuild the results page
  with `scripts/build_results_page.py` and give the owner those URLs.

## Unusual on the box
- A reboot kills every job (the box was off 27 Oct 00:31-09:41 SGT; nothing was running then).
- Swap stays full while RAM has 6-8 GB free; keep total workers at 6.
- `scripted_shop.py --record` and `reevaluate.py` both rewrite `data/jackdaw_ca0c061/*.csv`: never run two at once.
- `record_teacher.py --prefix EVAL` records on panel deals (evaluation only); `train_bc.py` refuses such folders.
