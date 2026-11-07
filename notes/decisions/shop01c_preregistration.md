# shop01c pre-registration: a sell rule on the trained shop01b heads (FROZEN 7 Nov 2026)

Experiment: shop01b's cloned shop sells too rarely (0.39-0.61 sells per game against C's 0.74-0.83). The head ranks
C's sell states well (full-slot sell AUC 0.96), but its argmax spreads the sell probability over up to five SellJoker
rows, so a Reroll or NextRound row wins. What does a greedy rule that moves the operating point toward selling do to
blinds, and what is a false sell worth? Approved by the owner 7 Nov 2026 (round 1, `notes/decisions/owner_questions.md`:
"Ok go please go ahead with your recommissions sounds good to me", 10:51 SGT). Design: `advisor/shop01b_result.md`
section 3 item 1; facts `notes/decisions/shop01c_facts.md`; plan by the advisor tool (campaign log
row 2026-11-07T03:11:47Z). Campaign log `notes/decisions/shop01_campaign.tsv`. Simulator jackdaw 42404f6;
comparisons only with `data/jackdaw_42404f6/` rows. Frozen under the owner's standing instruction by the fresh Fable
reviewer's conditions (`advisor/shop01c_preregistration_review.md`: FREEZE AFTER 2 CHANGES, both applied, no
re-review needed; optional suggestions 2-5 applied, 1 not: torch threads stay at the defaults shop01b's rows were
produced under). The sha256 and commit are in the campaign log's freeze row.

## Question and hypothesis
**Question:** on the same three heads, does a greedy rule that sells more often change own-shop blinds, and by how much
per extra sell?
**Hypothesis (mass arm):** the mass rule raises own-shop blinds over shop01b by a small amount (see prediction).
**Mechanism (`advisor/shop01b_result.md` 2b, verified on all three heads in `shop01c_facts.md` section 2):** on
held-out full-slot shop states the rule lifts recall of C's sells from 0.36-0.45 to 0.47-0.57, at false-sell rates
1.5-2.5 % instead of 0.9-1.6 %. Offline that is about +0.10 true and +0.07 to +0.11 false sells per held-out game per
head. The ln 3 arm moves further: about +0.20 true and +0.19 to +0.31 false sells per game.
**How it moves the win rate:** directly, little (one own-shop win in 900 shop01b games). Its value is a bound on what
extra sells are worth, per arm, at the head's present ranking: blinds per extra own-shop sell (readout 4). It does not
price a false sell on its own (review change 1: the two-arm solve is too ill-conditioned at 300 seeds). Stated now:
class weighting (a 1.5 h retrain) or the composite swap action is worth building if blinds per extra sell is above 0
with its CI on the mass arm; shop02's design (round 2 for the owner) gets that bound instead of a guess.

## The recipe (one change from a named baseline)
- **Baseline:** shop01b (`notes/decisions/shop01b_preregistration.md`, frozen sha256 dc23bfec...610b): the three heads
  `runs/shop01b_sK/final.zip`, unchanged. No training.
- **The change:** `ShopHeadPolicy(sell_rule=...)` (`scripts/shop_head.py`, `_predict`). It acts only on a greedy
  prediction with a mask (`deterministic=True`, `action_masks` given), which is how both panel paths predict
  (`reevaluate.py:164-165`, `scripted_shop.py:739`), and only in the shop phase with five or more jokers held and at
  least one legal SellJoker row: the full-slot states the rule was measured on. Elsewhere, and with `sell_rule=None`, the
  prediction is shop01b's exactly. The panel mode is still called "greedy"; for these agents greedy means argmax with
  this override.
  - **shop01c (primary arm), rule "mass":** if the total probability on the legal SellJoker rows exceeds the
    probability of every other row, take the most probable SellJoker row; else argmax.
  - **shop01c3 (secondary arm), rule "ln3":** argmax after adding ln 3 to the legal SellJoker logits.
- **Models:** `scripts/derive_sell_rule.py` copies shop01b_sK's weights into `runs/shop01c_sK/final.zip` and
  `runs/shop01c3_sK/final.zip` with `sell_rule` in the saved policy_kwargs; after a reload every parameter is checked
  with `torch.equal` (593,720 parameters), and `derived.json` records the source sha256.
- **Not in the recipe:** retraining, class weighting, thresholds tuned on panel seeds, the composite swap action, PPO.
  The two rules and their scope were fixed from held-out label games before any panel game was played.

## Evidence before the run
- Offline rule counts on each head's held-out games (`logs/shop01c/facts_rule_scope.py`, `.log`); s1 reproduces the
  advisor's `diag3.log` exactly. The panel path (`_predict` on full recorded observations) reproduces s1's counts
  exactly: 255 / 129 for mass and 321 / 242 for ln 3 (`tests/test_shop01c.py`).
- Outside full-slot shop states C never sells in the labels (473 of 473 sell labels in full-slot shop states, first 600
  r0 games), and the rules almost never fire there offline (at most 3 states per head).
- **Panel seeds seen before the freeze (tooling check, disclosed):** `shop01c_s1` arm A on seeds 100000-100007 (the rule
  changed no decision; 8 of 8 rows equal shop01b_s1's) and `shop01c3_s1` arm A on seeds 100000-100019 (the rule changed
  decisions in 8 games; G2c passes, 12 identical and 8 changed, 0 bad). Outcomes of those 8 changed games were seen:
  net +2 blinds over the 20 games. Both rules were fixed before these ran; nothing was chosen from them
  (`logs/shop01c/tooling_check/`, campaign log disclosure row).
- Tests: `tests/test_shop01c.py` 13 passed; `test_shop01b.py` and `test_shop_head.py` 11 passed unchanged; full suite
  209 passed, 3 failed in 10 min 20 s (`logs/shop01c/full_suite.log`): the 3 were this change's `play_seed` reading
  `model.policy` on scripted players that have none; fixed with `getattr`, and those modules plus `test_scripted_shop.py` and
  `test_shop01c.py` then pass (55 passed).

## Primary verdict
Per seed K, `shop01c_sK` own shop (reevaluate greedy row, 300 panel seeds, offset 100000) minus `shop01b_sK` own shop
(its recorded greedy row), paired per panel seed; mean and 95% CI 1.96 sd (ddof 1) / sqrt(300). Copies-mean: the
per-panel-seed mean of the three differences, with its CI (`logs/shop01c_primary.py --arm shop01c`):
- **HELPS:** all three seeds present and the copies-mean CI entirely above 0.
- **HURTS:** the copies-mean CI entirely below 0 (over the seeds present).
- Otherwise **NO MEASURED READING.**

**Detectability, stated now.** Hand play and weights are identical, so every game the rule never changes gives a
difference of exactly 0. If the rule changes 10-20 % of games and a changed game moves by about 3 blinds (sd), the per-seed
sd is about 1.0-1.3 and the CI half-width about 0.12-0.15 per seed, smaller for the copies-mean. The predicted effect
sits near that limit: NO MEASURED READING then means "the effect is inside the CI", which is a result, and the
interval is reported as the bound. The ln 3 arm changes more games (8 of 20 in the tooling check), so its sd and CI
will be wider. About 80 % of paired differences are expected to be exactly 0; the better / worse / same counts are
printed beside the CI.

**Prediction (low confidence):** mass arm copies-mean +0.0 to +0.15; ln 3 arm -0.1 to +0.25 (the design source's
ranges); both inside +/- 0.3.

**Wins readout beside it:** panel seeds won per copy, paired with shop01b_sK's (new, lost).

## Secondary arm and readouts (`logs/shop01c_primary.py --arm shop01c3`, `logs/shop01c_readouts.py`; predictions)
1. shop01c3 vs shop01b, same statistic, named a secondary arm (no verdict claim beyond its interval).
2. Own-shop sells per game (arm A events, shop phase), by ante, vs shop01b's arm A and + C's: mass about +0.1 to +0.3
   per game over shop01b (0.39-0.61), ln 3 about +0.3 to +0.6; both still below C's 0.74-0.83 at Antes 4-5.
   Greedy decisions the rule changed per game (`sell_rule_changed`, counted in the policy).
3. Deaths by ante: Ante-4 deaths fall toward + C's (shop01b 98 / 97 / 108, C 69 / 74 / 72).
4. **Blinds per extra own-shop sell** (review change 1), per arm and seed: the arm's mean blinds difference over
   shop01b (primary rows, with its 95% CI) divided by its extra shop-phase SellJoker per game (arm A events, arm minus
   shop01b_sK's arm A); the numerator's CI carried through. Prediction: mass about +0.0 to +0.8 blinds per extra sell,
   ln 3 lower (more of its extra sells are false offline). Appendix only: the two-arm 2x2 solve for a true-sell and a
   false-sell price, printed at every corner of the two arms' CIs to show its width (condition numbers 14.6 / 17.8 /
   32.4; inverse entries 10-72); it is not read as a price.
5. vs C (the campaign's non-inferiority rule, `logs/shop01_primary.py --run shop01c` and `--run shop01c3`): reported;
   prediction NO MEASURED READING for both (copies-mean -0.75 to -0.55).
6. Learning curve (diagnostic, owner round 1; review change 2): BC s1 with shop01b_s1's command plus `--train-frac 0.5`
   and `--epochs 120`, so it takes the full run's number of optimizer updates (`train_bc.py` has no learning-rate
   schedule); held-out and validation games unchanged (the test checks it). **Statistic:** mean held-out BuyCard
   agreement over the last 20 epochs, half-data run vs shop01b_s1's own log (0.8632; its epoch-to-epoch sd 0.0128 over
   those 20 epochs, binomial SE about 0.007 at n 2,684). SellJoker the same way, reported. **Reading:** half-data lower
   by more than 0.015 (about one epoch-to-epoch sd) means agreement may still rise with data, and collecting 3,000 more
   games goes into round 2 as a question for the owner; within 0.015, flat, and the buy errors point to shop02. One
   half-data draw cannot separate data from training noise: this is a question for round 2, not a decision.
   Prediction: within 0.015 (flat). The chosen-epoch numbers are printed for reference only.
7. shop02 steps/s smoke: `train_ppo_baseline.py --resume runs/shop01b_s1/final.zip --shop-actions --discard-menu
   --actions 640 --seed-in-prefix --timesteps 20480 --n-envs 4 --subproc --torch-threads 1`: the shop head acting, C out
   of the loop, every parameter trainable, 10 rollouts. Throughput only; reported against run10's logged 72-104 fps
   (conditions in `shop01c_facts.md` section 4) and ft01's 29. Prediction 60-150 fps on 4 envs. Not a recipe; its model
   is never evaluated.
8. Dead ends and masked actions in the arm A panels: 0.
9. Determinism (review suggestion 4): the panel's arm A rows on the seeds of the pre-freeze tooling check equal the
   tooling-check rows (8 of 8 shop01c_s1, 20 of 20 shop01c3_s1).

## Gates (enforced by `scripts/shop01c_lanes.sh` through `scripts/shop01_gates.py`; a fired gate stops the unit)
- **Arm A check** (built into `scripted_shop.py`): each agent's arm A rows must equal its plain greedy rows, else the
  panel exits and nothing downstream runs.
- **G2c** per agent (replaces G2, which compares arm C, where shop C takes every shop decision, and so cannot see a
  shop-phase rule): arm A of `shop01c*_sK` vs shop01b_sK's recorded arm A (`runs/shop01b_sK_panel/results.json`), game
  by game. A game the rule never changed, or whose shop events equal shop01b's, must give shop01b's row (blinds, steps,
  jokers at end); otherwise the first differing shop event must be the agent's SellJoker in the shop phase. Any other
  game fires. All six G2c gates are computed before the unit stops (review suggestion 2). If one fires: no verdict;
  diagnose; advisor round. (A rule never removes a sell or changes the joker sold, so the prefix test is exact; a leak
  after a legitimate rule sell is unobservable in that game, and unchanged games carry the check.)
- **Time cap:** the unit runs with `RuntimeMaxSec=7200` (2 h, about twice the cost below); a unit stopped by it is
  diagnosed before any restart.

## Cost (measured on this box; 5 workers while the Spectral-cards thread runs)
Derive 6 models: seconds. Learning-curve BC: about 11-22 min, 3.7 GB, 2 threads (shop01b_s1: 682 s for 60 epochs on all
training games; here 120 epochs on half). Plain rows: 6 agents,
about 4.3 min each at 1 worker, 5 in parallel: about 9 min. Arm A: about 0.9-1.1 s per game per worker alone (tooling
check), 1,800 games at 5 workers: about 6-10 min. Smoke: 20,480 steps, a few minutes. Primary and readouts: seconds.
**About 45-60 min** for the unit, steps one after the other so no more than 5 workers run at once.

## Schedule
Heartbeat armed (T3 schedule_task, about 2 h, bound to this thread) before the unit launches; then
`systemd-run --user --unit=shop01c-lanes --same-dir --property=RuntimeMaxSec=7200 scripts/shop01c_lanes.sh`. Advisor round (fresh Fable) on the
verdict and readouts; notebook entry 41, README row, results page; then round 2 for the owner (shop02's design) with
the blinds-per-extra-sell bound, the learning curve and the smoke's steps/s in hand.

## Known limits, stated now
- The rule cannot exceed the head's ranking: it changes which row wins, not what the head knows.
- Arm A events show sells made, not whether C would have made them; true vs false in own play is not observable.
- The scope uses "five or more jokers", not the live slot count (Negative jokers, Antimatter), as the measured states did.
- shop02 must start from shop01b's zips, not these derived ones: PPO rollouts ignore the rule (`forward`), evaluation
  would not. Recorded here for round 2.
