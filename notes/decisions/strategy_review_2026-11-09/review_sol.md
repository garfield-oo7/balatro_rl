Partly: the project has learned useful components, but has not demonstrated a route to 50% wins (README.md:44-57; AGENTS.md:15-18).
The main strategic gap is turning money and early strength into a late-game board; hand play remains a second bottleneck (§2).
Make an honest full-run search player the next major direction, then learn its long-term shop values (§3).
Keep shop03 as one bounded, controlled experiment; ask the owner to judge the Rust port by real search/training workloads (§4).
Do not promise a win-rate breakthrough: the evidence supports these tests, not a numerical forecast of 50% (§3, §5).

# Independent strategy review — Sol, 9 November 2026

Reviewer: GPT-6.1-Sol. This is advice to the coordinator, not approval of a new experiment. No games, training, panels or simulator scripts were run. The only computation was a short, one-core CSV read and arithmetic check. Git use was limited to the requested `git show` reads. Only this note was written. References to the Rust branch below mean `git show jackdaw-rust-upgrade:<path>`; they are branch snapshots, not inspection of its worktree.

## 1. Is the project on the right track?

**Partly.** It is on a productive path for learning RL, building trustworthy tools and improving play. It is not yet on an evidenced path to a high full-run win rate. Those are different achievements. The owner explicitly values both learning and reproducibility, alongside winning (AGENTS.md:10-38).

Shop02 is substantial progress. Its three trained copies average 13.07, 13.06 and 13.60 blinds. The paired gain over shop01b is +2.81, with a reported 95% interval of +2.41 to +3.20. Against the same hand players with C, I independently recomputed +2.048 ± 0.442 blinds by averaging the three copy differences within each panel game seed. But shop02 wins only 5/900 games, versus 10/900 for ft01 + C. More progress through a run has not yet become more wins (data/shop02/primary.txt:1-9; data/jackdaw_42404f6/eval_summary.csv:135-137,157,160,163; per_seed.csv:46502-46801,47402-47701,48302-48601).

The hand-play sequence is a warning against continuing by small adjustments alone. Run08, the stronger menu bias, scored discards, cloning, clone architecture changes and fine-tuning did not establish a recipe above run07 + C. The search teacher itself achieved 13.09 blinds and only two wins. A policy that perfectly copied that teacher with that shop would still have a weak demonstrated full-run baseline (README.md:44-46,52-57). This is evidence for changing the question, not evidence that RL cannot work. Shop02 already disproved the idea that the cloned teacher necessarily bounds later learning (README.md:51; site/lab_notebook.html:1408-1416).

My interpretation: keep RL, but make it learn the long-term decisions the current scripts cannot price. Give short tactical decisions to an honest simulator search when that is affordable. Stop treating every additional blind as evidence that the same recipe will eventually reach 50%.

## 2. What binds between today's win rate and 50%?

**The strongest current diagnosis is long-term board construction and conversion of money into scoring power, coupled to imperfect hand play.** It is not simply insufficient dollars, nor simply insufficient PPO steps. This is an inference, not a measured causal decomposition for shop02.

The direct shop02 evidence is unusually clear about where the run stops. Summing its three death histograms gives 310 deaths in Ante 5 and 220 in Ante 6: 530 of 900 games, about 59%. Ante 4 contributes another 137. Only 102 games reach Ante 7, and 13 reach Ante 8; five win. These totals are calculated from data/shop02/readouts.txt:14-23. The histograms show a midgame wall, not an agent usually one good decision from winning.

The result reviewer reports that shop02 reaches interest income of $2.37-$2.61 per blind and buys more midgame jokers, while mean cash entering later shops grows to $50-$63 in Antes 5-6 and $80-$88 in Antes 7-8 (notes/decisions/advisor/shop02_result.md:85-123). The event-based account and notebook agree, but I did not independently replay those mechanisms; the numerical outcome is independently checked above (site/lab_notebook.html:1400-1413). Cash has option value only if the player knows which purchases make a run viable. Hoarding is consistent with weak long-term valuation. It does not prove the critic alone causes it.

The older failure analyses separate two problems:

- With ft01_s1 + C, 200/296 deaths are classified in reach. Lookahead clears 60% of those fatal-blind starting positions. The policy plays the highest-scoring offered combo on only 46% of fatal-blind hands (data/jackdaw_ca0c061/failure_analysis/summary_ft01@1M.txt:1-9). Tactical hand play is still costly.
- With lookahead + C, 201/298 deaths are labelled weak board. At Antes 5 and 6, weak-board counts are 76/107 and 47/64. Playing the highest-scoring combo on every hand does not overcome that board-building limitation (summary_lookahead.txt:1-9,29-38).

These labels are diagnostics, not mathematical ceilings. A weak board means sampled scoring probability below 0.5 after specified counterfactual players fail; it does not mean no possible policy can win. Counterfactual replays share the actual fatal-blind deck order, and the ceiling uses sampled hands (scripts/failure_analysis.py:7-18). Also, these are C-board analyses on ca0c061, not a shop02 decomposition. Different policies reach different states. We must not multiply their percentages by shop02's deaths and call the result recoverable wins.

Deck building is an important missing capability to test, not a proven single cure. C's one-hand valuation misses growth outside its test hand and cannot introduce enhancement-gated jokers without the relevant deck changes (notes/design_ideas.md:44-83). However, adding Arcana valuation alone gave only +0.18 ± 0.27 blinds, no measured gain (README.md:47). A broader deck plan needs to earn its place through outcomes.

Compute is an enabling bottleneck. It controls how much honest search and experience the project can afford. It is not itself a strategy: the older Rust review records a 30M-step upstream PPO demo at 4.52 blinds and zero wins, under different rules (notes/decisions/advisor/overall_and_rust_training.md:54-72). Simulator fidelity remains a condition for trusting future improvement, especially new consumable strategies; shop03 already identifies Spectral exploit triggers (notes/decisions/shop03_plan.md:49-51). There is no evidence here that a simulator defect explains today's entire performance gap.

## 3. Five bold recommendations

All gains below are **my planning estimates**, not measurements or confidence intervals. Costs are proposed budgets. A box-hour means one machine reserved for one hour, not one CPU-core-hour. Agent-days mean active implementation/review effort, not elapsed time. Estimates are incremental from the present best own-shop recipe unless specified. Effects overlap and must not be added together. None supports promising 50%.

### A. Build a search player that plans the run, not just the next blind

Use Rust for batched, full-state transitions in hypothetical games. Start with a practical rollout comparison of a few shop choices: buy, replace, reroll or leave, followed by a fixed continuation policy. Use the same sampled hidden worlds for competing actions. Only later add Monte Carlo tree search, which allocates more simulations to promising choices.

The current lookahead samples draws, but recursively changes a local hand/deck and remaining-hand budget against the same scoring view. It considers playing the best immediate combo plus candidate discards, rather than evolving every joker and economy effect through complete run continuations (scripts/baselines.py:118-170,210-234). The Rust parity plan explicitly preserves that frozen-view behavior (Rust branch, notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:74-81). A faithful port therefore does not create this stronger planner automatically.

**Gain:** low-confidence planning range 0 to +3 blinds for a first useful version. My first advancement target would be +1 blind and a better Ante-6/7 survival curve. A hand-only search upgrade could still produce no measurable win-rate gain, as the current teacher illustrates (README.md:57). I cannot defend a 10%, let alone 50%, forecast.

**Cost:** a 2-3 agent-day prototype, capped at 8-16 box-hours; a general planner could take 1-2 agent-weeks plus 50-200 box-hours. Do not authorise the larger budget before the prototype passes.

**Cheapest test:** benchmark clone, hidden-state sampling, transition and batched continuation on representative non-panel midgame states. Then compare a small, frozen search budget against the identical continuation player with no root search. Measure paired full-run outcomes on development deals before one frozen panel test. First isolate search on hand play and shop choices separately; then test their combination. Reuse the current network through a correct adapter only if that is cheap; do not make a long retraining chain the prerequisite for testing search.

**Risk:** expensive trees, poor continuation policies, and false gains from hidden information. Determinization means sampling a plausible hidden world from what the player knows. Never reuse the actual future deck order, shop RNG or hidden face-down identities. All decisions across sampled worlds must be selected from the current visible information; avoid branches that assume the player will know hidden cards later before they are revealed. Add an invariance check: changing only hidden future order or private RNG must not change the root decision when visible state and search seed stay fixed.

**Stop:** larger shallow search budgets on a frozen one-hand model as the main route to wins; from-scratch AlphaZero-style self-play before a useful planner is demonstrated. The local survey's zero-win search example is a warning, not independent proof that search fails (02_research_survey.md:42-43).

### B. Learn future run value, with a late-game curriculum

Train a value model to answer: “From this visible board, deck, money, boss and hand levels, how likely is this continuation to win?” Use it to rank search leaves and shop alternatives. This is distinct from asking an action network to discover every long-run dependency through PPO alone. Keep the existing game-outcome reward; spending, multipliers and deck plans enter as inputs or candidate decisions, never reward bonuses (notes/design_ideas.md:3-4,19-40).

Generate continuations from varied reachable training states around Antes 4-7, including poor boards and losing outcomes. Mix them with complete starts. This curriculum means practicing the part of a run where the current agent struggles, instead of repeatedly paying for early play before getting one late decision. The death distribution motivates the choice (data/shop02/readouts.txt:14-23). Do not train only on cherry-picked winning states or label C's preferences as truth.

**Gain:** low confidence, 0 to +2 blinds for an initial value-guided shop comparison. No defensible win-rate estimate yet. Advancement target: better paired purchase rankings and held-out continuation outcomes, followed by full-run gains.

**Cost:** 3-5 agent-days and 20-80 box-hours after a fast, honest continuation API exists. First test: 1-2 days and 4-8 box-hours on a small dataset with complete outcome labels.

**Cheapest test:** on held-out training-origin states, compare value-guided choices with direct rollouts and with the current policy. Split by original game seed, keeping every continuation from a state in the same split. Require calibration by ante and improvement from actual selected actions. Only then try integrated search. Final evidence must still come from full fresh starts on the fixed panel and multiple trained copies.

**Risk:** learning “cash predicts survival” again, overestimating unseen synergies, and curriculum states unlike naturally reached ones. Evaluate uncertainty on those states; fall back to more rollout evidence where predictions are unreliable. The present shop critic does train, so merely adding a value head is not a new idea; its use, targets and state coverage must change (scripts/train_ppo_baseline.py:244-260).

**Stop:** indefinite 1M-step continuations whose only hypothesis is “more practice”; money or shopping bonuses in the reward; treating good critic explained variance as evidence of calibrated win probability.

### C. Establish a stronger full-run teacher before another cloning campaign

Prototype a full-run controller with honest tactical search and an explicit long-term shop/deck strategy. Learn the shop and deck-construction choices first while keeping the hand controller fixed. This directly tests the binding diagnosis and reduces the number of moving learned parts. Once it wins substantially more often, distil its decisions into a faster policy and fine-tune from outcomes.

Investigate external implementations as code and strategy sources. JackPotts' own repository claims 7% and describes a rule-based bot; it has not been measured on our panel ([primary repository](https://github.com/DrLatBC/JackPotts); local pointer 03_github_projects.md:150-152). The makemake card says its 74.56% is a Blue Deck dataset result, with a full-state score/RNG oracle and selected seed ranges. It explicitly disclaims an independent general-strength estimate ([primary dataset card, Generation](https://huggingface.co/datasets/makemake/5k-balatro-games#generation); local pointer 03_github_projects.md:116-117). That information advantage is a serious transfer caveat. Reimplement useful shop/scaler ideas using honest inputs; do not copy its reward or assume its action labels are reproducible from our observations.

**Gain:** low confidence, 0 to +4 blinds from a stronger integrated controller. I would use 5% own-shop wins as an ambitious advancement target, not a prediction. Failure to beat shop02 on development games is a reason to stop before collecting millions of labels.

**Cost:** 2-4 agent-days plus 8-24 box-hours for one teacher baseline; imitation only after success, with a separate budget of 2-4 days and 10-30 box-hours.

**Cheapest test:** audit one external controller's inputs and legality, adapt its shopping strategy on development deals, then freeze and compare it under the same honest hand controller. Test on Red Deck. Prefer generating our own state/action/outcome records to translating opaque action IDs. Include losses, not just successful runs.

**Risk:** another expensive weak teacher, mismatched simulators, inaccessible code, or an information advantage that disappears when hidden RNG is removed. Existing clones lost to their teacher and to run07 + C; offline agreement did not guarantee strength (README.md:44-46,48-49,52).

**Stop:** cloning C more accurately as the long-term objective; more slot/loss-weight variations before a stronger demonstrable teacher exists; claiming imported Blue Deck results validate Red Deck performance.

### D. Use both machines for a larger *measured* search/experience budget

Make the Mac a regular compute resource, not just a port helper. Reserve Linux for stable experiments and assign the Mac either rollout generation or whole training-copy jobs. Start with one representative end-to-end workload and tune process/thread counts separately. Distribute independent trajectories before attempting distributed gradient training.

The machines have 15 and 8 cores respectively (AGENTS.md:63-70). The Rust branch's speed check reports Mac/Linux ratios of 2.5-2.8 per process, but explicitly says random episodes mostly reset and are not the project workload (notes/decisions/jackdaw_rust_upgrade_campaign.tsv, 2026-11-08T20:07:30Z). This supports testing the Mac, not multiplying the training budget by 2.8 on paper.

**Gain:** zero direct gameplay gain. Proposed resource target: at least twice as many useful full-run continuations per elapsed hour across both boxes, conditional on measurement. Low-to-medium confidence for throughput; no confidence interval or win-rate prediction.

**Cost:** 0.5-1.5 agent-days and 2-4 box-hours for measurement and scheduling. Thereafter buy a fixed 24-48 machine-hour research block rather than hundreds of hours of unvalidated PPO.

**Cheapest test:** a quiet, identical 10-minute representative workload per machine; report complete-game throughput, sampling/scoring time, learner time and memory, with each machine's own settings. Pin versions and compare deterministic traces where appropriate. Never mix load-contaminated speed figures with the experiment's gameplay verdict.

**Risk:** RAM, oversubscription and data-transfer overhead erase the apparent benefit. Size from measured utilisation, not core counts alone; the project already warns that 12 panel workers swapped (AGENTS.md:65-67).

**Stop:** leaving one available machine unused while the other is saturated; equating random raw steps/s with search or training speed; buying more PPO steps without a stronger learning hypothesis.

### E. Replace repeated small verdict cycles with one approved research block

Ask the owner to approve a bounded block containing the search API spike, one stronger-teacher trial and one value-model trial, with explicit gates and a total cost ceiling. Keep the final panel and independent review. Use non-panel development games for rapid rejection. Maintain one concise decision record with the actual result, failed assumption and next gate.

This is a proposed process change, not permission to bypass standing rules. Current protocol requires a pre-registration, advisor round after every finished run/evaluation, close-out audit and handoff (notes/campaign_protocol.md:17-21,48-74). It also records a prior 39-hour idle wait, so overhead is a real concern, but elapsed campaign duration alone does not measure its total cost (notes/campaign_protocol.md:32-35).

**Gain:** zero direct blinds. Budget target: reduce result-to-next-approved-test latency by half. Confidence low until timestamps distinguish compute, review, owner waiting, debugging and idle time.

**Cost:** 0.5-1 agent-day, negligible box time. Cheapest test: retrospectively classify one campaign's timestamps, then try the approved block once. Keep multiple training seeds and paired uncertainty for promoted recipes; a one-copy development rejection is not a recipe-level conclusion.

**Risk:** faster work can become less accountable or repeatedly tune to the public panel. Freeze recipes before panel use, disclose prior panel exposure, and consider an additional untouched confirmation set without replacing the standing panel or its promotion bar. Use intervals clustered by game seed, since all trained copies share panel deals; separately show training-copy variation.

**Stop:** redundant narrative reviews of unchanged facts, indefinite rounds over tiny weak-teacher variations, and repeated panel-driven development. Do not remove owner approval, exploit checks or independent final review.

## 4. Recommendation for shop03 and the Rust port

### shop03

**Recommend one bounded shop03 pass, with its attribution control, after the owner answers the existing round.** It has a reasonable concrete question: can hand play adapt to boards built by the improved shop? But call it a short experiment within the strategy shift, not the strategy itself. The plan predicts +0.3 to +1.0 blinds at low confidence and estimates 17-19 hours with control, versus 9-11 without (notes/decisions/shop03_plan.md:7-34,75-77). I would budget for a possible zero result, given earlier hand-play plateaus (README.md:46,53-56).

The control matters if the conclusion is about unfreezing hand play: otherwise shop03 also gives the shop head and critic another million steps. The current plan recognises this (shop03_plan.md:30-34). I recommend the control because this decision determines whether to invest next in hand learning or long-term shop valuation. If the owner values best attainable performance per hour above attribution, dropping it is defensible, but the result must then remain “continued joint training,” not “better hand play.”

Do not justify the pass mainly as fixing board dumps. The later counterfactual found 16/19 dump blinds were lost anyway; masking sales recovered 15 blinds across 900 games, about 0.02 per game (notes/decisions/shop01_campaign.tsv:152). Keep the readout, but it is not an explanation for the 50% gap.

Also disclose that resumed training restarts shop02's training deals. It does not use panel seeds, but it is repeated experience rather than another million entirely fresh deals (shop03_plan.md:17-19). Keep the Spectral guard and evaluate +C anew after trunk changes (shop03_plan.md:36-51). No new shop03 build or run is approved by this review. The existing blocking questions remain with the owner (owner_questions.md:61-75).

### Rust

**Recommend continuing the isolated port, while asking the owner for a performance gate and permission to defer historical retraining.** Do not abruptly discard verified infrastructure. Stage 0 passed two independent reviewers; Stage 1 is in progress with explicit observation/table compatibility work (Rust branch, campaign.tsv:73-83; rust_port/stage1.md:1-31). That is meaningful correctness work.

But a one-to-one port buys continuity, not stronger strategy. Current scope carries every historical module, C2/C3 variants and old behavior tests; it deliberately reproduces the old lookahead's frozen state (Rust branch, advisor/jackdaw_rust_upgrade_plan.md:18-27,74-81,94-111). Correctness parity should stay. Speed acceptance must additionally cover actual current-policy training, hypothetical-board setup/scoring, full-state clone/step rollouts and complete search decisions across early and late boards. A random fast-path figure cannot pass those gates.

The early plan measured about 2.5 ms per `from_dict` load, and the older port analysis identified hypothetical-state construction as the danger (Rust branch, advisor/jackdaw_rust_upgrade_plan.md:86-92; this worktree's advisor/rust_port_decision.md:25-42). Stage 0's parity achievements mean the old “no possible API route” objection is stale. They do not establish a production search speedup. Measure the full inner loop before promising a factor.

My preferred amendment: build a native search/rollout route beside the compatibility route; keep that new policy a separately registered strategy experiment. Defer recreating historical trained networks unless needed for a current comparison. Of the existing retrain options, B is preferable to A (30-40 versus 80-120 estimated box-hours), but even B should not consume the first strategic compute block just to reconstruct the past (Rust branch, advisor/jackdaw_rust_upgrade_plan.md:29-44). That is a recommendation to change an owner-approved scope; only the owner can authorise it. If they retain full scope, label the effort maintenance and reproducibility, and preserve a separate budget for improving win rate.

## 5. Corrections and omissions in the coordinator's facts

1. **The win-rate interval is wrong, and “no experiment could detect a change” is too strong.** At exactly 3/300 wins, a Wilson 95% interval is about 0.34%-2.90%, not 0%-2.4%. At 9/900, the corresponding independent-game calculation is 0.53%-1.89%. I recomputed these with the Wilson formula, z=1.96. But 900 rows here share 300 game seeds across copies, so the latter is only an illustrative independent-trial interval, not the recipe's proper paired uncertainty. The data can detect a large win-rate jump; it has low power for small changes around 1%. “No measured win-rate improvement” is fair. “Win rate is not measurable” is not (facts.md §1, §7; shared wins visible in per_seed.csv:39981,40281,40581 and 46738,47638).

2. **The 68% in-reach figure mixes definitions with the quoted ante bands.** The full ft01 label is 68% overall and 93% for Antes 1-3. The 84%, 48% and 40% bands are the deterministic greedy/lookahead-only definition, whose overall rate is 62%. Use one definition consistently (summary_ft01@1M.txt:34-39). The qualitative diagnosis survives.

3. **The board-selling follow-up deserves equal prominence to its discovery.** Sixteen empty end boards are not sixteen proven avoidable losses. The follow-up explicitly tested board dumps and found about 0.02 recoverable blinds/game under ft01 + C (shop01_campaign.tsv:152; shop03_plan.md:62-66). This materially weakens a “fix board selling, then win” rationale.

4. **The 74.6% teacher claim omits its most important caveat.** Its primary dataset card discloses full simulator state and a current score/RNG oracle, plus non-random seed coverage and no claim of independently estimated general strength. This is more than a deck mismatch. It is a potential mismatch with our observation-honesty rule. The same card warns that token/action IDs are Pylatro-specific, so direct label import also needs a semantic adapter ([dataset card, Generation and Decision fields](https://huggingface.co/datasets/makemake/5k-balatro-games#generation)).

5. **The survey is not one internally consistent external leaderboard.** It also records BalatRobot's claimed 35% White-stake certification, while the roadmap calls 7% the best scripted result (02_research_survey.md:51,214-216; 05_recommended_roadmap.md:9-13). I did not verify BalatRobot's claim. Do not use these sources to assert a hard ceiling on what non-learning bots can do. The roadmap's original goal was a clean testbed/early-ante result, less ambitious than today's explicit 50% promotion goal (05_recommended_roadmap.md:15-34; AGENTS.md:15-18).

6. **Some project documentation is stale or overstates inference.** AGENTS.md still says the project is at L1 and own-shop wins only occur on 100281 (AGENTS.md:40-45), contradicted by shop02's CSV rows. The notebook's “money above $25 earns nothing” should say “earns no additional ordinary capped interest”; extra cash can still fund purchases, scoring effects or special interest jokers (site/lab_notebook.html:1409-1411; notes/decisions/advisor/shop02_result.md:65-69,147-155). The critic-causes-hoarding account remains a hypothesis, explicitly so in the advisor report (shop02_result.md:118-123).

7. **Port timing and status need branch-qualified references.** The new port plan is absent from this strategy worktree but exists on `jackdaw-rust-upgrade`. Its random speed row explicitly disclaims representativeness; carry that caveat whenever quoting 20x. The plan's “shop03 ... approved” means parallel continuation was allowed, not that its unanswered detailed plan round can be bypassed (Rust branch, advisor/jackdaw_rust_upgrade_plan.md:18-27; campaign.tsv:83; this worktree's owner_questions.md:68-75).

8. **Process duration is not process waste.** Campaign first-to-last timestamps include useful compute, debugging, owner availability and machine contention. The facts file provides no complete breakdown. The protocol proves at least one 39-hour idle delay, not a general percentage wasted (notes/campaign_protocol.md:32-35). My proposed process block should earn its keep through measured latency, just as a strategy should earn its keep through measured play.
