# Round 32 choice-of-lever council: brief (round 1, both seats)

Written 24 Nov 2026 by the Round 31 close-out thread. Both seats (Sol: gpt-6.2-sol, xhigh, priority; Opus:
claude-opus-5-5, high) get this same file and work independently. AGENTS.md "Autonomy": the council passes when both
seats AGREE with no open objection, at most 3 rounds; after that the more conservative option is taken and logged.

Repository root for every relative path below: `/home/lostcase/.t3/worktrees/balatro_rl/round31-notes` (branch
`round31`). Git-ignored raw data: Linux `/home/lostcase/personal_projects/balatro_rl/archive/` (`round29/out/`,
`round30/`) and the Round 31 second copy `/home/lostcase/balatro_backup/from_mac/round31/out/`.

## The goal and where we are

The aim is an agent that wins Balatro, Red Deck, White Stake (a win = beating the Ante 8 Boss, 24 blinds). The
headline is the panel win rate on the fixed 300-deal panel (100000-100299, three copies, 900 games). The reference,
**LHF2RR78AOa4** (the three fixed shop13c finals, obs v2, greedy, plus scripted test-time rules: LH v2 hand play with
LHF at the face-down bosses, R/RR/RR78 score-checked shop trades and rerolls, AO joker reorder), wins **28 of 900
(3.1%)** on the panel and 105 of 3,000 on 980000-980999.

Recent rounds: Round 29 (LHF) helped on blinds (+0.153 per deal) with an unresolved win effect. Round 30 (DC, a
Director's Cut purchase and boss reroll) stopped on its harm rule. **Round 31 (LD, just closed, entry 71
`round31-ld-pilot`)**: on the last hand, when every searched play scores 0 and a public bound says no play reaches the
target, discard to dig. The spent-deal pilot replayed the 1,245 trigger games: 9 saves, +26 blinds (+0.0087 per
deal, sd 0.117), 0 wins, 0 saves at the Ante 8 Boss (152 games). Both go gates failed (a blinds-powered fresh test
would need 25.3 Mac hours > 16; 0 net wins < 9): adopt nothing. Both verdict seats recommended **a shop-records facts
pass** next (`advisor/round31_verdict_{sol,opus}_r1.md`, "Next experiment").

## The question

**What should Round 32 be, and with what scope?** The working proposal is the shop-records facts pass both Round 31
verdict seats recommended. Confirm it, rescope it, or replace it, with reasons. Rank by the plausible effect on the
win rate of the lever the pass would lead to, and by what it costs.

For your recommendation give:
1. the hypothesis in one or two sentences, and how its answer moves the project toward a higher win rate;
2. the exact questions the pass answers, each with the decision it feeds (which shop or economy lever it would rank,
   and what result would rule a lever out);
3. scope: which deals (spent only: the pass is facts, not a verdict), which copies and arms, which games (all, or
   those losing at named cells), which antes' shops, and what gets recorded (offers, prices, cash, interest, what was
   bought or skipped, the board before and after, a score estimate of each offer);
4. the identity check the offer log must pass before its records are used (on/off: actions, state hashes, outcomes),
   and the stop rules;
5. cost in Mac and Linux hours and disk, measured where possible (Round 31: 136.6 s per game on the Mac at W=12,
   elapsed factor 1.08; Round 29 records about 25 KB per game);
6. what would come after it: the shape of the lever council the pass feeds, and the threshold a candidate shop lever
   must reach in the pass's numbers to be worth a plan.

You may argue for something other than a facts pass (a learning lever, a training change, a different scripted rule).
Say so plainly, with the evidence.

## What Round 31 adds (descriptive; recomputed by `scripts/round31_closeout.py`)

Source: `notes/decisions/rust_port/round31/closeout/closeout_facts.json` (and `data/round31_ld_980000/pairs.csv`).
- **The last hand is far short.** At LD's first decision the upper bound U on the best play over the chips still
  needed had median 0.32 over the 1,231 trigger games with an LD row, 0.23 at the Ante 8 Boss (152). Saves by that
  ratio: 2 of 361 below 0.2, 1 / 403, 1 / 297, 2 / 129, 3 of 41 at 0.8-1.0.
- **Where the Round 29 world's 3,000 games end** (`world_end_cells`): won 105; Ante 6 Boss 606, Ante 5 Boss 475, Ante
  7 Boss 323, Ante 6 Big 273, Ante 7 Big 241, Ante 8 Boss 236, Ante 4 Boss 167, Ante 5 Big 107, Ante 3 Boss 106, the
  rest below 80 each.
- **Chips over target in the losing blind** (`world_gap_chips_over_target_ante5_8`): Ante 8 Boss median 0.52 (109 of
  236 below half, 36 at 0.8 or more); Ante 5, 6, 7 Bosses 0.69, 0.70, 0.68 (below half 123 / 147 / 84); Big Blinds
  0.76-0.82.
- The Opus verdict seat scoped the pass to the Ante 7-8 Boss scoring gap. Note the counts above: more games end at
  the Ante 5 and 6 Bosses (1,081) than in all of Antes 7-8 (877). A win needs every boss passed, so say which cells
  the pass should cover and why.

## Hypotheses to test, not findings

- "The shops before a losing boss offered affordable jokers that would have raised the score, and the agent (network
  plus R/RR/RR78) skipped them." If true, a buying rule or a teacher is the next lever. If the offers were not there or
  not affordable, the lever is the economy (money earlier), not the buying rule.
- "Cash and deck building at Antes 3-6 limit how far games get" (entry 70: Director's Cut bought at Antes 3-5 cost
  blinds; money in the middle antes is worth more than that rule assumed).
- The shop13c network makes the shop decisions; R/RR/RR78 only trade and reroll on a score check. Which of these the
  pass should attribute a skip to is part of the design.

## Read before proposing

Point at the files; recompute numbers you rely on rather than copying them.
- `notes/decisions/handoff.md` (top section); lab notebook entries 68, 70 and 71 in `site/lab_notebook.html`
  (anchors `round29-lhf-face-down-bosses`, `round30-dc-stop`, `round31-ld-pilot`).
- `advisor/round31_verdict_{sol,opus}_r1.md` ("Next experiment"); `advisor/round31_lever_{sol,opus}_r{1,2,3}.md`;
  `advisor/round30_lever_{sol,opus}_r{1,2}.md` (Sol's records-study proposal lost to DC there).
- The offer log: `scripts/rust_scripted_shop.py` (`offer_log` in `play_seed`, about line 1564) and
  `scripts/rust_shop_panel.py` (`run_job(..., offer_log=...)`, `--offer-log`, about lines 352-500 and 707); the shop05
  light offer log it came from (README row "shop05"). Has it ever passed an on/off identity check on the Rust engine?
- Records: `data/round29_lhf_980000/pairs.csv`; Round 29 raw outs `archive/round29/out/` (layout in
  `round29/retention.md`); Round 30 and 31 records (their `retention.md`).
- Earlier shop negatives to account for: shop22 (RB, low exposure), Round 24 (clear-the-target facts, "little to act
  on"), Round 28 (B1), Round 30 (DC); training-side rows shop12-shop19 in the README.
- `notes/decisions/external/taggarttufte_audit.md` sections 0 and 5; `notes/design_ideas.md` (the owner's play:
  features, teachers or baselines, never reward terms).
- shop26 Stage C (a separate thread, draft not frozen, council r1 waiting on the owner; copy jokers and the AO2-vs-AO
  baseline test): its draft `stageC_prereg.md` in the shop26 Stage C worktree, section 8 for its deal blocks.

## Hard constraints

- **Joker reorder never drops**: every arm keeps AO or a better version. AO2 stays out of the baseline until its
  dedicated test (shop26 Stage C).
- **Never a reward term.**
- **Deals.** 980000-980999 spent (Rounds 29-31). 981000-982499 still reserved for Round 29 (unplayed, not free).
  983000-985999 and 953000-955999 released unplayed by Round 30; `scripts/rust_scripted_shop.py` still refuses them
  outside the Round 30 and Round 31 routes, so a plan that takes either lifts that guard in its own reviewed build.
  shop26 Stage C avoids 983000-985999. A facts pass uses spent deals only; never reuse spent deals for a verdict.
- **LHF admission:** the pinned code admits LHF only on the Round 29-31 routes; a new route needs its own admission.
- **Machines:** the Mac (15 cores, 24 GB) when idle and on charge; Linux for identity checks and fallback. A Mac job
  pauses on battery.

## Your limits

Read-only: no code edits, no commits, no games, no training, no Mac access. Small diagnostics on existing records are
welcome (at most 2 cores, a few minutes each; `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python` or `python3`).
Write scratch files only under `/tmp/round32_lever_<seat>/`.

## Output

One Markdown note, by absolute path:
- Sol: `/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/notes/decisions/rust_port/advisor/round32_lever_sol_r1.md`
- Opus: `/home/lostcase/.t3/worktrees/balatro_rl/round31-notes/notes/decisions/rust_port/advisor/round32_lever_opus_r1.md`

Plain language (the owner is learning RL). Cite file paths for every number; mark which you recomputed. Sections:
recommendation; hypothesis and questions; scope; identity check and stop rules; cost; what comes after; alternatives
ranked; open risks. End with exactly one line starting `VERDICT: AGREE` (with the working proposal, as scoped in your
note) or `VERDICT: DISAGREE` (and your replacement), then one line starting `RECOMMENDATION:` naming Round 32 in one
sentence.
