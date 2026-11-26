# Round 34 plan council: brief round 1 (Sol and Opus)

Written 27 Nov 2026 by the Round 34 thread. Repository root `/home/lostcase/.t3/worktrees/balatro_rl/round34-698c39afa3637f3f`,
branch `round34`, head `ae73b433c`. AGENTS.md "Autonomy": the plan passes when both seats AGREE with no open
objection, at most 3 rounds; after that the more conservative text is taken and logged. Then the coordinator freezes it
(sha256 + log row).

## Read

1. `notes/decisions/rust_port/round34/prereg.md` (DRAFT v1), end to end. It is what you vote on.
2. `notes/decisions/rust_port/round34/facts/prereg_facts.md` (the facts it rests on; marked [read] or [run]).
3. `notes/decisions/rust_port/round34/lever_decision.md` (the lever council's agreed text; do not reopen the lever).
4. As needed: `advisor/round34_lever_{sol,opus}_r2.md`, `round33/step1_prereg.md` (structure precedent),
   `round32/closeout/process_note.md`, `data/round29_lhf_980000/`, `scripts/rust_scripted_shop.py`,
   `scripts/rust_shop_panel.py`.

## The question

Is DRAFT v1 right to freeze? In particular:

1. **The two open choices (draft section 0).** The draft recommends them as a pair: Opus's pilot kill (paired blinds
   >= +0.10 and net wins >= 0) with a blinds-primary fresh verdict (paired 95% blinds interval above zero and the win
   point estimate >= 0). The alternative pair is Sol's (>= 8 net wins; wins-primary). The headline is the panel win
   rate; say whether a blinds HELPS is an adequate route to swapping the baseline network, and what it must disclose.
2. **The drafter's new finding:** in this stack the parents win 3.4%, so the per-deal win spread is about 0.11-0.17,
   and the agreed win-spread stop (0.1383) would remove a third to four fifths of real passes. The draft ties the
   spread stop to the chosen primary. Accept or replace.
3. **The 30-hour cap fit:** about 24 Mac h at W=12, 28 at W=10, 29.85 if P costs 10% more. The draft offers an
   optional 27-hour launch margin. The owner allows the Mac with Firefox open (about 0.35 GB per worker). Decide.
4. **Unverified items the draft lists** (no LHF replay at this head since Round 29/32; P copies never outside the Stage
   C route; Mac manifest paths unchecked). Are the smoke's 12 parent replays, compared stream by stream, enough, and
   what does a mismatch do?
5. **Feasibility first** (process note rule 1): are the pass probabilities and costs computed right? Recheck any
   number you rely on.
6. **Build list and review plan (sections 13, 15)** against the agreed S5 and the owner's direction (review effort on
   code quality; price from measured runs; no new spikes). Is anything built that no reachable case needs (process
   rule 3)?

## Owner directions in force

- Price from measured Mac runs; review effort on code quality.
- Once preparation and testing are done, the run launches on the MacBook without asking again (power rule and
  machine.py sizing still apply).
- GLM and Gemini sparsely: one blind Gemini code review at the build, one GLM recompute at the result.
- Joker reorder kept (AO); never a reward term; no file removal without the owner's path list.

## Limits

Read-only: no code edits, no commits, no games, no training, no Mac access. Small diagnostics on existing records
(at most 2 cores, with nice). Scratch under `/tmp/round34_plan_<seat>/`. Do not read the other seat's plan note.

## Output

- Sol: `/home/lostcase/.t3/worktrees/balatro_rl/round34-698c39afa3637f3f/notes/decisions/rust_port/advisor/round34_plan_sol_r1.md`
- Opus: `/home/lostcase/.t3/worktrees/balatro_rl/round34-698c39afa3637f3f/notes/decisions/rust_port/advisor/round34_plan_opus_r1.md`

Plain language. Numbered findings, each **blocking** or **non-blocking**, each blocking one with exact replacement
text for the draft. Answer questions 1-6 by number. End with `VERDICT: AGREE` (freeze as written, or with only
non-blocking notes) or `VERDICT: DISAGREE`, then `CHOICES: <kill option>, <verdict primary>`.
