# Strategy review: independent reviewer (Claude Opus 5.5), 9 Nov 2026

Read-only review. Nothing was trained, played or evaluated. The only computations were `awk` counts over existing CSV
rows (`data/jackdaw_*/per_seed.csv`); no game was run. The advisor tool (Claude Fable) was consulted twice (before writing,
and on the draft), and its points were checked against the files cited below. Every number cites its file.

## Summary (5 lines)

1. **Partly on track.** The measurement discipline is right, and blinds are rising (7.8 → 11 → 13). The route will not reach 50% wins. No public bot reaches 50% in a faithful game.
2. **The bottleneck is board strength in Antes 5-8, and it is set by the shop.** 62 of the 70 wins on jackdaw 42404f6 fall on four panel seeds (100279, 100079, 100230, 100276), where the shop happened to offer an X-mult or scaling joker. The agents do not build winning boards; they wait for one to be offered.
3. **Bold moves:** (a) train on the late game, with a mid-game start-state curriculum, 10x the steps, and the MacBook in use; (b) give the shop computed values for the offers, as the scored menu did for hand play; (c) a value-guided shop search, determinized; (d) a larger panel for measuring the win rate; (e) pause the one-to-one Rust port.
4. **shop03:** approve it, but run its three seeds and the control arm in parallel on the MacBook, so the control costs no extra wall-clock. Treat it as the last single-change step on this recipe.
5. **Rust port:** stop after Stage 1. By its own plan it costs 7-9 agent-weeks and forecasts about 1x speed on shop C and 1.2-1.6x on the honest-menu recipes. File the upstream API request instead; it was recommended on 31 Oct and was never filed.

---

## 1. Is the project on the right track toward a high win rate?

**Partly.** The method is on track. The direction is not on track for 50%.

**What is right.**
- The evaluation is honest and paired. Every verdict has a confidence interval across three training seeds. The
  shop02 result was recomputed by an independent reviewer and found real (`advisor/shop02_result.md:3-12`).
- Blinds have risen in real steps: run07 7.76 (`README.md:66`), + shop C 11.2-11.7 (`README.md:65`),
  lookahead + C 13.09 (`README.md:57`), shop02 13.07 / 13.06 / 13.60 (`README.md:51`).
- The two large gains have a clear pattern. Both came from **computed values the network could read** (the scored
  menu, +2.1 to +3.4, `README.md:67`; shop C's with/without test, +3.3 to +4.1, `README.md:65`) or from **PPO learning
  from outcomes where the teacher was weak** (shop02, +2.81 ± 0.39, `data/shop02/primary.txt`).

**What is not right.**
- **The win rate has not moved.** The best copy wins 4 of 300 (`data/jackdaw_42404f6/eval_summary.csv:135,137`).
  shop02 wins 5 of 900 (`eval_summary.csv:157,160`; `advisor/shop02_result.md:42`). No experiment could detect a change in
  win rate at this level (facts.md:26-27, correct).
- **The wins come from a few lucky deals, not from skill** (section 2). This is the most important finding of this
  review, and the facts file does not have it.
- **The pace does not reach 50%.** About +2 blinds per week of campaign time (shop01-shop02: 7.5 days,
  facts.md:96). To win 50%, the agent must pass Antes 5-7 about 90% of the time. Today shop02 passes them at 0.49,
  0.32 and 0.16 (`advisor/shop02_result.md:108-110`, seed 1). Multiplying the per-ante pass rates for shop02_s1
  (Ante 1 290/300 from `data/shop02/readouts.txt` item 2; Antes 2-8 from `shop02_result.md:105-111`) gives about
  0.7%, which matches the measured 2 of 300. Moving each late ante from 0.2-0.5 to 0.9 takes a change in kind,
  not 0.3-1.0 blinds per experiment.
- **50% is above every result anyone has published in a faithful game.** JackPotts claims 7% on the real game,
  unverified (`03_github_projects.md:50`). The best learned agent is about 2.35%, and that was on a simulator later
  found to be broken (`02_research_survey.md:131-137`). The survey cites "skilled human ~70%"
  (`02_research_survey.md:131`). The 50% bar is human-level play. The owner should know that no known method is
  sure to reach it. A realistic next milestone is 5-10% wins on a panel large enough to measure it (recommendation D).

## 2. The binding bottleneck between ~1% and 50%

**Board strength in the late game (Antes 5-8), and the shop and deck building that set it.** Hand play is a real
but bounded second limiter, worth about +1.5 to +1.9 blinds. It is not the gate to winning.

The evidence, in order of weight:

1. **The wins sit on a few deals.** These counts are greedy panel rows on 42404f6 with secondary variants left out
   (shop02c/c3, shop01c/c3, shopC3). 122 agent rows hold 70 wins, and **62 of the 70 are on four panel seeds**:
   100279 (21 rows), 100079 (21), 100230 (12), 100276 (8). All rows on ca0c061 (greedy and scripted) hold 171 wins,
   and 155 of them are on the same four seeds (63 / 57 / 27 / 8). Counted here with `awk` over
   `data/jackdaw_42404f6/per_seed.csv` and `data/jackdaw_ca0c061/per_seed.csv`. Even the lookahead teacher + C won
   only 100079 and 100230 (`jackdaw_ca0c061/per_seed.csv`, `lookahead+shopC` rows).
   On 100079, C bought Bootstraps; on 100279, C found Cavendish (X3) at Ante 8 (`advisor/shop02_result.md:149-150`).
   shop02 kept **none** of C's won seeds and won four other seeds instead (`data/shop02/vs_C.txt`: "always-won seeds kept []"
   on all three copies). In plain words: every agent wins when the deal offers the right multiplier early enough. A
   different shop policy just meets different lucky deals. Better hand play does not change that.
2. **With strong hand play, deaths are weak boards.** With the lookahead hand player, 67% of deaths are on a weak
   board (no hand player clears the blind from there), and the best combo was played in 100% of hands
   (`data/jackdaw_ca0c061/failure_analysis/summary_lookahead.txt:3,8`). By Ante 5, 71% of its deaths are weak boards;
   at Ante 6+, 74% (`summary_lookahead.txt:37-38`).
3. **At Ante 8, every death is a weak board in both analyses.** For ft01 + C: Ante 8, 4 deaths, 0% in reach, weak
   board 100% (`summary_ft01@1M.txt:33`). For the lookahead + C: 7 deaths, 100% weak board (`summary_lookahead.txt:33`).
   Average X-mult jokers at death across all antes: 0.18 (ft01) and 0.20 (lookahead) (`summary_ft01@1M.txt:7`,
   `summary_lookahead.txt:7`).
4. **The learned shop finds money but does not turn it into late power.** shop02 enters the Ante 7-8 shops with $80
   to $88 on average and buys almost nothing. Money above $25 earns nothing (`advisor/shop02_result.md:118-123`). Its
   extra survivors die at Ante 7 on boards of +chips and +mult (`shop02_result.md:152-157`).
5. **Shop C cannot plan.** It values a joker on one sampled hand today. It overrates fading jokers (Popcorn 3,561
   buys, Ice Cream 3,432), credits growing jokers with one step, and never opens the Tarot, Spectral or Standard packs
   that unlock deck-gated jokers (`notes/design_ideas.md:44-57`). So no teacher in the project can show a deck plan.

**Hand play's share.** The ft01 failure analysis puts 68% of ft01 + C deaths "in reach", 62% with deterministic
players only (`summary_ft01@1M.txt:3,39`). The lookahead closes much of that gap, but it is worth +1.35 to +1.88 blinds
and the same ~1% wins (`README.md:57`). Seven hand-play experiments after run07 moved nothing past run07 + C
(facts.md:53-54; `README.md` rows run08-ft01). So: improving hand play buys about one ante; it does not buy wins.

**Not the bottleneck:**
- Simulator fidelity. The shop02 review found no exploit and vanilla economy rules (`shop02_result.md:61-77`).
- Raw engine speed of the plain env. Upstream's 30M-step PPO on Rust reached 4.52 blinds and 0 of 1,000 wins
  (`advisor/overall_and_rust_training.md:61-66`).

Compute and process overhead are secondary limiters: they slow the search for a fix (section 3, E and F).

## 3. Bold recommendations

Each one names its expected gain, cost, risk, the cheapest test, and what to stop. The gains are my estimates, with
confidence stated. Nobody has measured them.

### A. Re-aim training at the late game: a mid-game start-state curriculum, 10x the steps, both machines

**What.** Train the shop head and the trunk (after shop03) with about half the episodes starting from Ante 4-7 shop
states. Collect those states from the agent's own games on **training** deals. Today the agent sees an Ante 7 shop in
about 1 game in 9 (shop02: 32-35 of 300 reach Ante 7, `shop02_result.md:110`). It almost never sees what an X-mult
purchase at Ante 5 is worth at Ante 8. A start-state curriculum multiplies that experience without touching the
reward. Then scale the budget from 1M to 10M+ steps. The case for more steps rests on the late-game argument, not on
the curve: at 1M, shop02_s1 still rose +0.44 over its previous 250k, but s2 and s3 rose only +0.10 and +0.16, and
the frozen extension rule said no (1 of 3 seeds met it; `data/shop02/readouts.txt` item 6).

**Honesty constraints.** The restored state must get a **fresh RNG seed**. A snapshot carries its RNG state, and
replaying it gives the same future draws and shops, which the agent could memorize. Evaluation stays the full-run
panel from Ante 1. The reward is unchanged. The start-state distribution is a training choice, not a strategy term.

**Expected gain:** +1 to +3 blinds over shop03, mostly at Antes 6-8. Wins from about 0.6% to 1-4%. Low-to-moderate
confidence (about 40% that it gains 1 blind or more).
**Cost:** about 2 agent-days to build (state harvest, reseeded restore, a start-mix option in the trainer, tests).
Box: shop02-class training runs at 90-109 steps/s on Linux (`readouts.txt` item 4), so 10M steps is about 28 h per
seed on Linux. The MacBook is 2.5-2.8x faster per process, and three runs side by side cost it about 10%
(facts.md:107; `README.md:144-145`). Three seeds x 10M on the Mac is therefore about 11-12 h wall-clock, an estimate to measure.
**Risk:** Python jackdaw may not reseed a restored game cleanly. That is the first thing to check. The curriculum
can also skew the critic's state distribution; the panel is still full-run, so any harm shows up there.
**Cheapest test:** (1) half a day: prove on non-panel seeds that a restored, reseeded state plays out a different
future and keeps every rule. (2) shop02 head, frozen trunk, 1M steps with 50% late starts, against a 1M continuation
without them (that continuation is shop03's control arm, `shop03_plan.md:30-34`). Read the Ante 6-8 pass rates and
blinds on the panel.
**Stop:** treating 1M steps as the default budget on the shop line. Stop keeping the MacBook off training.

### B. A "scored shop": give the shop head computed values for each offer

**What.** The biggest hand-play gain came when the network could read a computed score for each option (the scored
menu, `README.md:67`). The shop head today reads identity embeddings and raw item fields, and no value
(`scripts/shop_view.py:10-23`, `scripts/shop_head.py:19-21`). Add C's with/without value per offered and held joker
as a feature. Add a short-horizon version (several sampled hands, the rest of the ante) and rule-derived flags
(X-mult, scales, fades, deck-gated). These enter as **features**, never as reward, which matches
`design_ideas.md:3-4`. PPO can then learn when C's number is wrong, as it learned when C's choices were wrong in
shop02.

**Expected gain:** +0.5 to +1.5 blinds over the matching run without the features. Moderate confidence (about 50%).
Wins will not move measurably on their own.
**Cost:** about 1-2 agent-days; scripted_shop.py already computes the values. Training slows to about 80 steps/s
(C's scoring is 79% of the time with C in the loop, facts.md:101), about 3.5 h per 1M per seed on Linux.
**Risk:** the features carry C's blind spots (one hand, no deck plan). PPO can only correct them where the outcome
signal reaches. Pair B with A for that reason.
**Cheapest test:** shop02's recipe with the scored-offer features, 1M steps, 3 seeds, against shop02. Primary
verdict as usual.
**Stop:** cloning shop teachers. Cloning never beat its teacher here (teacher01, slot01, gapw01, shop01, shop01b:
facts.md:69; `README.md` rows), and PPO beat C by +2.05 within 1M steps (`data/shop02/vs_C.txt`).

### C. Search over shop decisions with a learned value of the whole run

**What.** The TD-Gammon / expert-iteration pattern: a one-step search over shop decisions using a value network
trained on full-run outcomes. At each shop decision, step a copy of the game for each **deterministic** action (buy,
sell, use, next round), score the resulting state with the critic, and pick the best. Later, train the policy toward
the search's choices. The critic already exists: shop02's critic explained 0.80-0.84 of the variance in returns at
1M (`readouts.txt` item 4). So far the project's only search is the within-blind lookahead
(`scripts/baselines.py:113-170`). Nothing has searched the shop, which is where section 2 puts the bottleneck.

**Honesty constraint.** Stepping a live-RNG copy on Reroll, OpenBooster or a pack pick shows the next shop or pack,
which is a peek. Leave those actions to the policy, or determinize them with an independent RNG. The project has
already met this trap (entry 20, nopeek). balatro-1v1 measured it: Ante 1 clears fell from 63% to 33% once its search
was determinized (`02_research_survey.md:141-142`).

**Expected gain:** −1 to +2 blinds. Low confidence (about 30% for +0.5 or more). The critic learned that money
predicts survival (`shop02_result.md:121-123`), and a greedy search on that critic could amplify the hoarding.
**Cost:** 1-2 agent-days and one panel. No training for the first test. A Python game copy costs about 72 µs
(`rust_speed_measurement.md:47`), so a 1-ply search over 10-30 actions is cheap.
**Cheapest test:** shop02_s1 plus 1-ply critic search over deterministic shop actions, on pilot seeds 200000-200029,
then the panel paired against shop02_s1. If it loses, the critic is not yet a usable run value. Record that and
move on.
**Stop:** treating "search" as a hand-play-only tool.

### D. Measure the win rate where it can move: a larger win panel and per-ante pass rates as the lead metric

**What.** Keep the 300-seed panel for blinds. Add (1) a separate, larger held-out panel used **only** for the win
rate of final candidates, for example 3,000 seeds outside every training and pilot range. (2) The per-ante pass rates
(Antes 5, 6, 7, 8) as a pre-registered secondary in every experiment, with the survivorship caveat already used in
`shop02_result.md:113-116`.

**Why.** At 1% on 300 games, the 95% interval is about 0-2.4% (facts.md:26). And wins today come from four deals
(section 2), so a 300-seed win rate mostly measures which deals an agent happens to fit. On 3,000 games, 1% has an
interval of about ±0.36 points, so a move from 1% to 2.5% becomes detectable. Changing the panel is a protocol
change and needs the owner's approval.
**Expected gain:** none in play. It makes progress toward the bar readable at 1-10% wins. The owner's Blue Deck rule
itself (50% on the 300-seed panel, AGENTS.md "Goals") is readable on 300 games (about ±5.7 points at 50%).
**Cost:** about 0.5 agent-days. An own-shop panel takes about 20 min per copy per 300 seeds on Linux
(`shop03_plan.md:76`), so 3,000 seeds is about 3.3 h per copy, faster on the Mac.
**Cheapest test:** replay shop02_s1 and ft01_s1@1M + C on 3,000 new seeds, and check whether wins still cluster on
a few deals.
**Stop:** reading win counts from 300-seed panels as evidence of anything.

### E. Pause the one-to-one Rust port after Stage 1; put the compute where the results come from

**What.** The port's own plan costs **7-9 agent-weeks for Stages 0-6**, plus weeks of retraining, and states that
"speed is not part of done". It forecasts shop C at 0.12-0.5 s per visit against 0.33 s today, honest-menu recipes at
1.2-1.6x on deterministic boards and **slower on random boards**, and only the plain env at about 3x
(`git show jackdaw-rust-upgrade:notes/decisions/advisor/jackdaw_rust_upgrade_plan.md`, lines 466-472). The 20x
fast-path number (facts.md:118) applies to the plain env, which is the setup upstream trained for 30M steps to get 4.5
blinds and no wins (`advisor/overall_and_rust_training.md:61-66`). So the port buys about 1x on the recipes that
produce this project's results, for about two months of agent time.

Do three things instead:
1. Finish and commit Stage 1 as a parity record. Freeze the branch.
2. File the upstream request the 31 Oct advisor called "the highest-leverage Rust move": a cheap hand or deck setter
   and RNG-controlled previews (`overall_and_rust_training.md:42-47`). I found no sign that it was filed: the only
   upstream PR is #45 (`notes/upstream/jackdaw_spectral_fixes.md:300`). That API is what would make honest
   (determinized) search fast. Today a determinized state on Rust 0.2.3 costs about 1.8-2.5 ms through `from_dict`
   (`rust_speed_measurement.md:68-71`), against a 1.6 µs clone (`:47`).
3. Use the MacBook for training now. It is 2.5-2.8x faster per process than the Linux box (facts.md:107) and runs
   three jobs side by side at about 10% cost (`README.md:144-145`). Models replay identically across machines
   (`README.md:133`). Combined throughput is roughly 4-5x today's, an estimate to measure. That is more speed, sooner,
   than the port forecasts for the recipes that matter.

Reopen Rust when (a) the upstream API lands, or (b) recommendation C works and needs many more simulations per
decision than Python can give. Then use Rust natively for the new search line, with its own baselines, not as a port
of every old module.
**Expected gain:** no blinds directly. About 7-9 agent-weeks freed, and 4-5x more training throughput from the Mac.
High confidence on the cost side; moderate on the throughput figure.
**Risk:** if Blue Deck or a Rust-only rule fix becomes urgent, the port restarts from a frozen Stage 1, which is
cheap to resume.
**Cheapest test:** a 10-minute steps/s smoke of shop02's recipe on the Mac with 1, 2 and 3 runs side by side.
**Stop:** the per-stage council rounds on parity (up to three rounds by two reviewers per stage, plan section 2).

### F. Batch the process: one owner round approves a sequence with branching rules

**What.** The checks keep results honest, and they should stay. But the box idles between experiments.
shop03 has been in planning since 8 Nov 21:21 SGT and is still not approved (facts.md:104-105). shop01 to shop02 took
7.5 days and a 157-row decision log for four experiments (facts.md:94-96). Under the owner's rules
(`~/.claude/AGENTS.md` "Finish the questions before starting new work"), one round can approve a **sequence** of two or
three experiments with pre-registered branches, for example: "shop03; then A's test; if A's Ante 6-8 pass rate
rises, scale A to 10M with B's features; if not, run C's test." The fresh freeze review then covers the sequence once.
The per-seed advisor rounds become exception-only (a stop rule fired, or a result outside the predicted range).
**Expected gain:** about 2x experiments per week; no direct blinds. Moderate confidence.
**Cost:** one owner round. The campaign protocol needs a small edit.
**Risk:** less review per step. Mitigation: keep the fresh freeze and the result review, and drop only the routine
per-seed rounds.
**Stop:** one owner round per single-change experiment. Also fix the Fable inconsistency: AGENTS.md:107 and
`campaign_protocol.md:53-54` still tell agents to use Fable sub-agents, against the owner's rule of 9 Nov. Every new
thread will trip on it.

### Considered and not recommended now

- **Imitating an external bot (JackPotts, makemake).** Cloning has never beaten its teacher in this project, five
  times out of five. JackPotts' 7% is unverified, is on the real game, and would need a port from balatrobot to
  jackdaw. makemake's 74.6% is on pylatro, a simplified game (see section 5). Its value would be as a baseline or as a
  source of rules for features (recommendation B), not as a teacher.
- **From-scratch training on Rust.** The plain-observation plateau is measured, here and upstream
  (`overall_and_rust_training.md:49-72`).
- **More hand-play-only experiments.** Seven experiments in a row showed no difference. Hand play should train
  inside A, under the learned shop, not alone.

## 4. shop03 and the Rust port

**shop03: approve it, with one change of venue.** The owner already chose shop03 in round 3 Q1
(`owner_questions.md:47`); round 4 settles the details (`owner_questions.md:61-75`). shop03 is worth running. Hand
play must eventually train under the learned shop, and seed 2's board-selling at bosses is a trunk defect only
trunk training can remove (`shop02_result.md:130-143`). Its predicted +0.3 to +1.0 (`shop03_plan.md:26`) will not
change the direction. My recommendation:

- **Run the three seeds and the control arm in parallel on the MacBook**, once the Rust helper jobs stop
  (recommendation E). Results are identical across machines (`README.md:133`), and three runs side by side cost the
  Mac about 10% (`README.md:144-145`). The control arm then adds no wall-clock time, and Q1's attribution comes for
  free. If the Mac cannot be freed, drop the control: attribution does not change what comes next.
- Answer the rest of round 4 as recommended there (`owner_questions.md:69-75`).
- Treat shop03 as the **last single-change step on this recipe**. Approve it in the same round as the sequence in F,
  so recommendation A's tooling is built while shop03 trains.

**The one-to-one Rust port: pause after Stage 1** (recommendation E). File the upstream API request, and reopen the
port only on the conditions in E. The speed-up the owner wants is available now from the MacBook, without two months
of parity work.

## 5. What the facts file gets wrong or leaves out

1. **Missing: the wins sit on four deals** (section 2, item 1). Facts.md:19 notes "4 distinct seeds" for shop02. It
   does not say that 62 of 70 wins on 42404f6, and 155 of 171 on ca0c061, fall on 100279, 100079, 100230 and 100276,
   or that shop02 kept none of C's won seeds (`data/shop02/vs_C.txt`). This changes the diagnosis: the win rate
   measures deal luck under a shop policy, not skill.
2. **Missing: the Rust plan's own cost and speed forecast.** Facts.md section 5 cites the 20x fast path and the 30-40
   box-hour retrain. It leaves out the 7-9 agent-weeks for Stages 0-6 and the forecast of about 1x on shop C and
   1.2-1.6x (slower on random boards) for the honest menu (plan lines 466-472). Also, facts.md:113 cites
   `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md`, which exists only on the `jackdaw-rust-upgrade` branch,
   not in this worktree.
3. **The makemake 74.6% needs a caveat.** It is a pylatro number. The survey itself says pylatro (balatro-rs) has 74
   of 150 jokers and no tags, decks or stakes (`03_github_projects.md:105`), yet calls the dataset Blue Deck/White
   Stake (`:116-117`). Those cannot both hold. Treat it as a simplified-game number, not a reference point.
   Michael-OvO's "69% → ~100%" is its own simulator, unverified (`03_github_projects.md:38`).
4. **The human reference has a number in the survey:** "skilled human ~70%" (`02_research_survey.md:131`, from
   taggarttufte's write-up). Facts.md:33 calls it common knowledge.
5. **The reward has a step cost.** Reward is +1 blind, +1 ante, +10 win, −1 loss **and −0.02 per step**
   (`scripts/balatro_wrappers.py:8,161`). Facts.md:128-129 leaves out the step term.
6. **The upstream API request appears unfiled.** The 31 Oct advisor recommended it (`overall_and_rust_training.md:42-47`);
   the only filed upstream PR is #45 (`notes/upstream/jackdaw_spectral_fixes.md:300`).
7. **The "search" in the project is within-blind only.** The lookahead plans plays and discards inside one blind,
   depth 2 (`scripts/baselines.py:113-170`). No search has touched the shop. Facts.md:49 is correct, but the
   distinction matters for direction.
8. **"In reach" is 62%, not 68%, with deterministic players only.** The 68% counts a sampled ft01 replay that clears in
   any of 8 tries (`summary_ft01@1M.txt:3,5,39`). Minor, but it slightly overstates the hand-play share.
9. **The process rules conflict.** AGENTS.md:107 and `campaign_protocol.md:53-54` still require Fable sub-agents,
   against the owner's 9 Nov rule. The shop03 plan already follows the new rule (`shop03_plan.md:4-5`).
