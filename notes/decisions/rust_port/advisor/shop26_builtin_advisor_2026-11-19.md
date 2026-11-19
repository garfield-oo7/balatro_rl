# shop26: built-in advisor (Fable, the Claude Code advisor tool), 19 Nov 2026, about 14:10 SGT

Asked at the owner's request ("ask what the advisor would do and review everything; this has been a big mistake").
The advisor read the whole planning thread. Its findings, and what the planning thread checked.

## Findings
1. Keep the native scripted step and the training layer. The experiment design (AO in training alone, +1M) no longer
   answers the owner's concern: the exposure estimate is thin and the plan kept +1M anyway.
2. Check whether "the agent sold 19 of 28 rule-bought Blueprints" is only the base rate of reselling rule buys.
3. Option B (a scripted training nudge that buys the copy joker) is overstated: a scripted buy never enters PPO's
   buffer, so it can teach keeping and board value, not the buy choice. Its precedents were cited unread.
4. Option C (a test-time keep rule) will likely miss its exposure gate: a copier is held in 55 of 1,350 reference games.
5. Measure first how often the sampled policy acquires a copy joker; this decides whether any +1M warm start can work.
6. Redesign around buying. Candidates that put gradient on the buy action without a reward term: an offered-joker
   value feature, a learnable buy offset (as shop08's swap offset), the teacher machinery. Check whether a
   continuation from shop13c can undo what the lineage learned.
7. The plan routes a failed buy readout to learned swaps, which do not fix buying.

## Checks by the planning thread
- Finding 2: not a base rate. `data/shop21_rao_952000/shop_baseline/*LH2RAOa4/rao_track.csv` (455 rule-R buys):
  Blueprint 19 of 28 sold by the agent in a shop (68%), 14 within one blind (50%); every other R buy 159 of 416 (38%),
  41 within one blind (10%); Brainstorm 4 of 11 (36%), 1 within one blind.
- Finding 3: confirmed. shop04s's training nudge opened Spectral packs for the agent in a quarter of training games;
  at test the agent bought Spectral packs itself 1 / 6 / 0 times in 300 games against 1 / 1 / 0 before: "the Spectral
  idea did not take" (`README.md` shop04 row). run08 (shop C in training) read no measured difference.
- Finding 5: measurement delegated (Opus 5.5, high): `rust_port/shop26/facts/buy_probability/`.
