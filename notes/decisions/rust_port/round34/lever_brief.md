# Round 34 choice-of-lever council: brief (round 1, both seats)

Written 27 Nov 2026 (about 03:10 SGT) by the Round 34 thread. Both seats (Sol: gpt-6.2-sol, high effort, normal
speed; Opus: claude-opus-5-5, high) get this same file and work independently. AGENTS.md "Autonomy": the council
passes when both seats AGREE with no open objection, at most 3 rounds; after that the more conservative text is taken
and logged.

Repository root for every relative path below: `/home/lostcase/.t3/worktrees/balatro_rl/round34-698c39afa3637f3f`
(branch `round34`, head `548855dd0` plus this brief; it holds everything on `round33`, `main` and Stage C).

## The goal and where we are

The aim is an agent that wins Balatro, Red Deck, White Stake (a win = beating the Ante 8 Boss, 24 blinds). The
headline is the panel win rate on the fixed 300-deal panel (100000-100299, three copies, 900 games).

Two agents matter:
- **The baseline, LHF2RR78AOa4**: the three fixed shop13c finals (obs v2, greedy) plus scripted test-time rules (LH v2
  hand play from Ante 4 with LHF at the face-down bosses; R/RR/RR78 score-checked joker trades and rerolls at the shop
  exit in Antes 4-8; AO joker reorder). The network makes every buy, pack and sale decision. Panel 28 of 900 wins
  (3.1%); 105 of 3,000 on 980000-980999 (README rows Round 27, Round 29).
- **The learned agent on its own, AO1C**: the 15 shop26 Stage C P copies (`shop26c2p{1..5}_s{1,2,3}+ov2`, shop13c plus
  1M more steps) playing their own shop and hands, plus AO1. About 14.6 blinds per game; P won 560 of 30,000 C2-O games
  (1.87%). Stage C's O copies (AO1 inside training) won 666 of 30,000 (2.22%), descriptive, not a verdict
  (`shop26/stageC/c2o/c2o_result.md`). Not comparable with the baseline's numbers (different hand play, no R/RR).

**Round 33 (just closed, notebook entry 74 `round33-r-teacher-step1`)**: a no-training facts step for an R teacher.
- (a) shadow: R found a legal upgrade in 160 of 900 copy-deals (needed 264). Mostly at Ante 4.
- (b1) RAO1C (AO1C + R acting at Antes 4-6), 15 copies x 1,000 spent deals: **+0.2373 blinds per game** (SE 0.0121,
  95% CI +0.211 to +0.264) against a +0.24 bar; positive on all 15 copies (+0.137 to +0.311); wins 396 vs 317 of
  15,000 (2.64% vs 2.11%, descriptive). The agent later sold 49.9% of R's buys.
- (b2) RR78AO1C (R plus up to 5 rerolls, Antes 4-8), 15 copies x 939000-939499: **capped** at 7,342 of 7,500 games;
  unresolved under the frozen plan; gates nothing. Its identity check I4 never ran, so its prefix identity to C2-O is
  unverified.
- Routing (prereg section 10): the teacher stops. "A new council starts from (b2) and RRL's facts. RRL may be reopened
  only with a measured forecast of about +0.17 blinds."

**Process cost, for your weighing.** Rounds 32 and 33 were both no-training facts steps. Round 32 took about 400
commits and 46 advisor reports and resolved nothing (`round32/closeout/process_note.md`). Round 33 took four Sol code
review rounds, two owner-requested Gemini reviews of the build, a Sol fix round, then GLM and Gemini reviews of the
fix, before about 3.5 Mac hours of play
(`round33/fix5_report.md`, campaign log rows 25-27 Nov). The last training of the shop was Stage C (closed 25 Nov).

## The question

**What should Round 34 be?** Pick one lever (or one cheap first step toward a lever) with the best plausible effect on
the panel win rate per unit of cost, and say how its first step could rule it out cheaply.

Standing owner direction (25 Nov 2026): **"give the agentic shop a better try; I think we have very few tries for that
right now."** Treat it as real weight for learned-shop levers (training changes to the network's shop decisions), not as
an exclusion of scripted rules.

### Candidates on the table (hypotheses, not findings; none endorsed)

1. **RRL**: RR78 acting inside a +1M PPO continuation of the shop13c copies, so the network learns its shop around the
   baseline's exit rule (Opus r1/r2 in `advisor/round33_lever_opus_r{1,2}.md`). Reopening needs a measured forecast of
   about +0.17 blinds. Say whether (b2)'s partial record, (b1) and the undo rate can give one, and how.
2. **An R/RR78-in-the-loop or keep-what-R-buys variant**: R gains +0.24 on the AO1C copies even though the agent sells
   half of R's buys. Is there a training lever that makes the network keep and build on the trades (R inside training,
   so selling R's buy is a choice whose consequences PPO sees)?
3. **The newer network inside the baseline stack**: the 15 P copies (or a subset) in LHF2RR78AO(a4/AO1) against the
   shop13c finals, i.e. does Stage C's +1M of shop learning carry over into the baseline stack? Check whether any
   existing record already answers this before proposing play.
4. **Other learned-shop levers**: train the shop with the scripted hand player in the loop; fix the cash hoard (C2-O
   median entering-shop cash $76 at Ante 5, $153 at Ante 8; no voucher ever redeemed) through what the network sees or
   can do; a teacher from the owner's own habits (`notes/design_ideas.md`; features or teachers, never reward terms).
5. **Scripted rules** (a boss-aware Ante 8 check, a House refinement; Round 29 and 30 "next" lines), or **something
   else**, with the evidence.

## What each seat must give

1. **Recommendation and hypothesis** in one or two sentences.
2. **The route to the headline win rate.** Which agent is trained (if any), in which stack it is evaluated, against
   which control. Say how the lever can beat LHF2RR78AOa4, or why a learned-only comparison is still the right first
   step toward it.
3. **Feasibility before anything is built** (process note rule 1):
   - the exposure count, recomputed from existing records where possible;
   - a **numeric kill threshold** for the first step, stated now;
   - the detectable effect, with the right spread for the design, and whether the lever's plausible effect clears it
     within the budget:
     - **newly trained copies** (copies are the unit): within-lineage copy sd AO1C 0.228, RAO1C 0.202, Stage C 0.201;
       Round 33 gate 4 used a floor of 0.233; 15 against 15 copies detects about 0.21 blinds at 80% power;
     - **a test-time rule on the same fixed copies** (paired by copy and deal): the sd of the paired copy differences in
       (b1) was 0.0469, SE 0.012 over 15 copies (`advisor/round33_result_review_sol.md` section 1);
   - for a training lever: lanes, steps, Mac and Linux hours, from measured costs (Stage C trained 30 lanes of +1M on
     the Mac in about 5.7 h of wall time; Opus r2 put a plain +1M lane at about 2.85 Mac core-hours,
     recheck it). Round 33's council accepted a cap of about 30 active Mac hours for a lever's
     verdict stage (the Round 33 coordinator's suggestion, `round33/lever_brief_r2.md` line 90, accepted in
     `advisor/round33_lever_sol_r2.md` S3); it is not an owner rule. Keep it or argue for another.
4. **The cheapest first step that could rule the lever out**, its cost in Mac and Linux hours and disk, and the result
   that would stop it. A first step that trains is allowed if it is the cheapest honest test.
5. **What comes after** if the first step passes: copies, deals, verdict rule, cost.
6. **Review weight.** Given the process cost above, say which parts of the build need full code review and which one
   round, so the round reaches a result in days, not a week (process note rule 2).
7. **Alternatives ranked** with one line each; **open risks**.

## Hard constraints

- **Joker reorder never drops**: every arm keeps AO or a better version (AGENTS.md). AO1 and AO2 stay out of the
  baseline until their own test.
- **Never a reward term.**
- **Round 33 wording rule (T1):** (b1)'s +0.237 is "the total effect of adding R to these fixed AO1C copies on these
  spent deals", not a forecast for a trained network. Every forecast must name the measurement it rests on; a
  test-time effect on fixed copies is not by itself a training forecast.
- **Process note rules** (`rust_port/round32/closeout/process_note.md`): (1) feasibility first; (2) review where an
  outcome can move; (3) amendments only for cases that can occur; (4) one child for a red test plus a fix under 10
  lines; (5) pin a stable host identifier.
- **Round 32 reporting rule:** no Round 32 per-cell change or W number is evidence for a strategy or a win-rate change.
- **(b2) is unresolved** under its frozen plan. Its partial record may be read as descriptive facts for a forecast;
  say how you handle the 158 unplayed games (the cap may have cut the longest games, a biased subset).
- **Deals.** Start from the rechecked ledger in `round33/facts/step1_facts.md` section 4 (with Round 33's T4
  corrections) and recheck it against the campaign log (`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`): 939000-939999
  spent by C2-O and replayed by Round 33 (facts only); 934000-938999 reserved for Stage C's conditional C2 scan, never
  played; 927000-929999 unspent and unreserved; 922000-926999 spent by Stage B; 944000-949999 held for the AO2-vs-AO
  test; 980000-980999 spent; 981000-982499 reserved for Round 29, unplayed; 983000-985999 and 953000-955999 released
  unplayed by Round 30 but still refused by code guards. Stage C's other blocks (971000-971999, 973000-973999,
  974000-974999): check them in its prereg section 8. A facts step uses spent deals only; a verdict uses fresh ones.
- **LHF admission:** pinned code admits LHF only on named routes; a new route needs its own admission.
- **Machines:** the Mac (15 cores, 24 GB) when idle and on charge (the owner may keep Firefox open: about 0.35 GB per
  panel worker); Linux (8 cores, 14 GB) for checks and fallback.

## Read before proposing

- `notes/decisions/handoff.md` (top section); entry 74 in `site/lab_notebook.html` (anchor `round33-r-teacher-step1`).
- Round 33: `rust_port/round33/lever_decision.md`, `round33/step1_prereg.md` (sections 5, 6, 10),
  `round33/results/gates.txt`, `rust_port/advisor/round33_result_review_sol.md`, the seat notes
  `advisor/round33_lever_{sol,opus}_r{1,2,3}.md`.
- Records: Round 33 outputs on Linux `~/balatro_backup/from_mac/round33/out/{a,b1,b2w12}` (`b2w12` is the
  capped RR78AO1C run at 12 workers; `b2` holds only the never-launched W=15 manifest; per-game `ckpt/*.jsonl(.gz)`), Stage C C2-O `~/balatro_backup/from_mac/shop26c/c2o/c2o/c2o_m{1..4}/`.
  `scripts/round33_step1.py` and `scripts/replacement_rule.py` read them.
- Stage C: `rust_port/shop26/stageC/closeout/{next_step_proposal.md,failure_facts.txt}`, `.../stageC/c2o/c2o_result.md`,
  entry 72. Round 32: `round32/closeout/process_note.md`, entry 73.
- README results rows shop01-shop26 and Rounds 24-33 (count how many rounds trained the shop).
- Code you may cite: `scripts/rust_scripted_shop.py` (`ARMS`, `rr_step`), `scripts/rust_shop_panel.py`,
  `scripts/train_ppo_baseline.py`, `scripts/shop26_stage_c.py`.

## Your limits

Read-only: no code edits, no commits, no games, no training, no Mac access. Small diagnostics on existing records are
welcome (at most 2 cores, a few minutes each; `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python` or
`python3`). Write scratch files only
under `/tmp/round34_lever_<seat>/`.

## Output

One Markdown note, by absolute path:
- Sol: `/home/lostcase/.t3/worktrees/balatro_rl/round34-698c39afa3637f3f/notes/decisions/rust_port/advisor/round34_lever_sol_r1.md`
- Opus: `/home/lostcase/.t3/worktrees/balatro_rl/round34-698c39afa3637f3f/notes/decisions/rust_port/advisor/round34_lever_opus_r1.md`

Plain language (the owner is learning RL). Cite file paths for every number; mark which you recomputed. Sections:
recommendation; route to the win rate; feasibility (with the kill threshold); first step and cost; what comes after;
review weight; alternatives ranked; open risks. End with exactly one line `LEVER: <one sentence naming Round 34's lever
and its first step>`, then one line `KILL: <the numeric result of the first step that stops the lever>`.

Round 1 has no proposal to agree with, so no VERDICT line this round. Round 2 will put a synthesis to both seats for
AGREE or DISAGREE.
