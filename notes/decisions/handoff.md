# Handoff (written 27 Oct 2026 by the teacher01 thread)

Follow `notes/campaign_protocol.md`. Campaign log for teacher01: `notes/decisions/teacher01_campaign.tsv` (closed;
read its last 30 rows). The next experiment starts its own log (show-me-your-work skill; first row phase `start`).

## Experiment just closed: teacher01
Pre-registration `notes/decisions/teacher01_preregistration.md` (frozen 26 Oct, sha256 85325df0…, commit b4922ec);
amendment 1 (owner-approved 26 Oct) in the log. Write-up: lab-notebook entry 33 (`site/lab_notebook.html#teacher01`),
README row, results page (clones in the paired chart).

- Recording: 435 TEACH games of lookahead + shop C, 29,198 decisions in `runs/teacher01_data` (9.5 MB; git-ignored,
  moves with `scripts/sync_machines.sh`). Its `hands_left`/`discards_left` columns are stale (recorder fixed after it,
  commit 54354f0); labels and observations are sound.
- Frozen clones teacher01bc_s1-3 + C minus run07_sK + C: -1.18 / -2.19 / -1.06 (every interval below zero);
  copies-mean -1.48 +/- 0.38. Amended clone teacher01bca_s1 (lr 3e-3, 70 epochs, best epoch 24): -1.47 +/- 0.55,
  which stopped the experiment at amendment 1's gate; no DAgger; the primary result was never measured.
- Held-out hand-play agreement 40-48%, below a no-network menu-argmax rule; more agreement did not give better play
  (the gain was on the teacher's tie-break states). About a quarter of the teacher's choices fall on action slots
  with no menu feature (advisor).
- Advisor notes: `notes/decisions/advisor/teacher01_data.md`, `teacher01_bc_panel.md`, `teacher01_gate_closeout.md`.
  Trail review: `notes/decisions/trail_review_teacher01.md` (flags acted on, rows at the end of the log).
- Tooling added, tested: `train_bc.py --keep-best` and per-phase held-out agreement; `failure_analysis.py --run
  lookahead|greedy` (scripted player + C, readout "deaths holding discards"); `diagnose_hand_play.py --player KIND`;
  `record_teacher.py` live counters; teacher01, teacher01bc, teacher01bca registered in `scripted_shop.py` and
  `reevaluate.py`.

## What is running
Nothing. Units: `balatro-site` only (keep it). The teacher01 units have exited.

## Open decisions waiting on the owner (asked 27 Oct, not yet answered)
1. Remaining readouts on the clones: the lookahead's discard metrics only (`diagnose_hand_play.py --player
   lookahead --seeds 50`, about 2 h; recommended), all of them (about 8-10 h), or none.
2. Next experiment: the advisor's per-slot scoring head cloned from `runs/teacher01_data` (recommended: draft its
   pre-registration with a fixed gate and bring it to the owner), or something else. Proposal and risks:
   `notes/decisions/advisor/teacher01_gate_closeout.md` section 4.
3. Record a second batch of 435 TEACH games now (about 7 h unattended; recommended), e.g.
   `record_teacher.py --teacher lookahead --games 435 --first-seed 435 --workers 6 --out runs/teacher01_data2`.

## For the owner's attention (trail review flags not acted on)
- Amendment 1 adopted lr 3e-3 with 70 epochs, a setting no diagnosis run had tested, with the gate as its test.
- The frozen file's settings section says secondary readout 1 moves to the follow-up; its readout list defines
  readout 1 as the pre-DAgger readout that was run.

## Next steps, in order
1. Bring the owner the three decisions above (if not answered in the teacher01 thread).
2. Draft the next pre-registration (one change from a named baseline, gate stated before it runs); owner approves;
   freeze.

## Standing owner instructions
- An advisor round with a Claude Fable sub-agent after every finished training run and evaluation; check its claims
  against the data before relaying them.
- Times to the owner in SGT. Replies that need a decision open with "Decision needed".
- Ask before any experiment decision; every amendment needs the owner's recorded answer before it takes effect.
- Push to GitHub only when asked (last push 27 Oct, everything through the teacher01 close-out).
- The tailnet pages are the published copies (http://lostcase.taile462c1.ts.net:8080/); rebuild the results page
  with `scripts/build_results_page.py` and give the owner those URLs.

## Unusual on the box
- A reboot kills every job. Swap stays full while RAM has 6-8 GB free; keep total workers at 6.
- `scripted_shop.py --record` and `reevaluate.py` both rewrite `data/jackdaw_ca0c061/*.csv`: never run two at once.
- A lookahead + C game takes about 5 minutes on one core; cloning takes 86 s per 20 epochs.
