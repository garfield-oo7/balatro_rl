# Joker moves: which mask rule? A simulation (16 Dec 2026)

The owner asked: "we need to ensure that [the rule] does not exhaust all the moves while ensuring that it gets the
best possible score, run some simulations". This folder answers that by simulation, before the rule is built.
No training or evaluation ran. Scores come from the jackdaw engine. The agents are scripted stand-ins.

## Answer

**D (undo allowed, no redo) is the best of the masking rules. Against no mask at all (NONE) it is a judgment call:
D ties NONE on A2 sets with 5 jokers and trails it by 1 to 7 points elsewhere, in exchange for fewer moves and no
loops. Keeping moves from running out is the cap's job, not the mask's. Corrections from the independent check are in
`verify.md`. Below, "guided" is the agent that reads the scored menu.**

- **Score: D gives up little against "any move" (NONE).** Paired differences, D minus NONE, guided agent:
  - A2-style sets with 5 jokers: +0.0 points of the best score (95% interval -0.3 to +0.4).
  - 4 jokers: -0.8 points on A2 sets and -2.7 on stress sets.
  - 3 jokers: -3.1 points on A2 sets and -6.6 on stress sets. With only 6 orders, D's mask also cuts routes (see the
    trade-off below).
- **Moves: D never repeats a move.** NONE repeats 0.3 to 1.3 moves per decision, and D uses 0.04 to 0.47 fewer
  moves. Under D the guided agent ends below its starting order in 0.0 to 2.8% of decisions.
- **A (block straight back, the rule in today's build plan) depends on whether the network learns a two-move
  return.** A masks only the straight move back, but a detour through a third order still gets back in two moves.
  That is always possible: the run checked it for every move at k = 3, 4 and 5.
  - **Single-move returns only** (`guided_direct`, the brief's literal agent 2): under A the agent cannot go back.
    D beats A by 12 to 21 points of the best score in every pool and k, and A ends below the start in 30 to 45% of
    decisions.
  - **Returns by detour** (`guided`): A ties D on A2 sets at k=4 and 5 (D minus A -0.6 and +0.1 points), but uses
    0.8 to 1.1 more moves. On stress sets D leads by 1.4 to 6.5 points, and A uses 1.4 to 1.6 more moves and hits the
    cap in 38 to 57% of decisions.
  - Either way, D matches or beats A. The one exception is A2 sets at k=4, where A is 0.6 points ahead (interval
    -1.2 to 0.0).
  - A does not stop loops: A-B-A is blocked, but a two-move detour is not.
- **B (tried orders blocked, start allowed) and C (no revisits) save moves and lose the score.**
  - After a worse try the agent cannot go back, except under B when it left the start. D beats B by 10.6 to 17.2
    points and C by 13.1 to 23.1 points.
  - Under B and C the agent ends below its starting order in 14 to 48% of decisions.
  - C also runs out of legal moves with 3 jokers (6 orders, cap 8): in 34 to 46% of the guided agent's decisions, and
    in every decision of an agent that never stops.
- **Aim 1, plainly: with 4 or more jokers, no mask bounds the number of moves; only the cap does.**
  - The persistent agent (never stops on its own) hits the cap in 100% of decisions under every rule at k = 4 and 5.
    The masks change how many moves are repeats and where the agent ends, not how many moves it uses.
  - For an agent stopped by the cap, "best unreachable by cap" is the same as "not on a best order". So the 30 to 91%
    figures in those rows describe the cap, not the mask.
  - Even under D, the persistent agent ends below its start 10 to 18% of the time. The cap arrives right after a
    worse try, with no move left to undo it; 21 to 46% of persistent decisions stop that way under NONE, A and D
    (`cap_right_after_worse_try`).
  - So the step budget of a decision is set by the cap (k+5 moves, 3 steps each) and by the policy learning to play.
- **The trade-off with D.**
  - An undo is final: the order left by an undo is masked for the rest of the decision. An explorer that undoes by
    mistake out of a good order loses it.
  - With 3 jokers there are only 6 orders, so the visited set also cuts routes. Under D the best order became
    unreachable by mask in 2.6% (A2) and 24.6% (stress) of the guided agent's decisions. That is why D trails NONE
    at k=3. The same figure is 21% and 43% under B, and 37% and 63% under C.
  - D's mask needs the visited set as well as the undo path. Both are small: at most cap + 1 = 11 orders.
- **Order rarely matters on what A2 holds today.**
  - Only 12% (k=3) to 25% (k=5) of A2-style situations have any order effect.
  - Where order matters, many orders tie for best: 43 of 120 on average at k=5.
  - The planner needs at most 2 moves on A2 sets and at most 3 on stress sets. The cap of k+5 is generous for a
    policy that plans; it matters only for one that explores.

**Choices added beyond the brief:**
- the stress pool;
- the persistent agent;
- the two-move detour for A (`guided`; `guided_direct` is the brief's literal agent);
- a random start order (A2's recorded order is the AO-sorted one);
- paired differences.

## What was simulated

**A decision.** The time before a hand is played. A move takes the joker at slot p out and inserts it at slot s.
A move costs 3 agent steps (Move, From, To). At most k+5 moves per decision for k jokers (8, 9 and 10 for k = 3, 4
and 5). After every move the agent sees the scored menu. So the value of an order is the best score on the menu:
the engine's maximum over every 1 to 5 card play of the dealt hand. The same order value is used for every rule
and agent.

**Situations.** Each situation is one joker set in a start order, plus a dealt hand.
- Game: Red Deck, White Stake, ante 1 Small Blind, a fresh game seed per situation.
- The jokers are added with `debug_add` after blind select, so Ceremonial Dagger, Madness and Riff-raff do not fire.
- For every one of the k! orders, every play is scored: 6, 24 and 120 orders times 218 plays.

There are two pools:
- **a2.** These are the sets A2 (v3.0-short, the 30M V3_DEV evaluation, 3,000 games) held at the end of its games
  (`jokers_at_end` in `jobs/v3a2/run/eval/v3_0_short_30M_dev/ckpt/*.jsonl`). Each situation takes a random game with
  at least k jokers, a random k-subset, and a random start order. The start order is random because A2's recorded
  order is the AO-sorted one.
  - Sizes of A2's end sets: 5 jokers in 1,857 games, 6 to 8 in 721, 4 in 233, 3 in 61. So the k=3 and k=4 sets are
    mostly subsets of larger real sets.
  - Drawing continued until at least 2,000 order-sensitive situations per k. That gave 17,500, 11,000 and 8,000
    situations for k = 3, 4 and 5.
- **stress.** As a2, then Blueprint goes in one random slot, Brainstorm goes in another with probability 1/2, and
  one other joker gets the Polychrome edition (x1.5 Mult, applied in joker order). This stands in for order-heavy
  late builds. It has 2,000 situations per k.

**What drives order on A2 sets** (k=5; share of situations with an order effect, when the set holds that joker):
Ramen 86%, Cavendish 78%, The Duo 73%, Seeing Double 61%, against 25% overall. These are the xMult jokers that fire
at ante 1. Throwback, Obelisk and the other scaling xMult jokers start at x1 here (see Limits).

**Rules** (the mask on which order a move may produce, within one decision):

| rule | masked | summary the observation would carry | size |
|---|---|---|---|
| NONE | nothing | nothing | 0 |
| A, block straight back | the order before the last move | that one order | k slot indices |
| B, tried orders blocked, start allowed | every visited order except the start | visited set and the start | at most cap+1 orders |
| D, undo allowed, no redo | every visited order except the previous order on the undo path | undo path and visited set | at most cap+1 orders in all |
| C, no revisits | every visited order, start included | visited set | at most cap+1 orders |

- Under D an undo pops the path. The order left behind is in the visited set, so it stays masked ("no redo").
- **D's mask is not a function of the path alone.** Two decisions with the same undo path can have different masks,
  because their abandoned orders differ. `results.json` counts 72,662 such decisions (`mask_summary.D_path_collisions_with_different_masks`). The observation therefore needs the visited
  set as well; the path alone is not enough.
- Each mask was also recomputed from the full order history at every step, and it agreed with the summary every time
  (0 failures).
- At most k(k-1) (From, To) pairs are legal per step, and they lead to (k-1)² distinct orders: a move to the
  neighbouring slot and the reverse move give the same order.

**Agents** (stand-ins that bracket the real network):
1. **random** (early training): each step it plays with probability 0.2. Otherwise it makes a uniformly random
   legal (p, s) move. It plays when no move is legal or at the cap.
2. **guided** (the network reading the scored menu): it tries a uniformly random legal move.
   - If the score fell, it goes back to the order it came from by the shortest legal route. That is one move under
     NONE and D (undo), and under B only when that order is the start. Under A it takes two moves, a detour through
     a third order adjacent to both; it stays at the detour order if that order beats the best seen. Under C there
     is no route.
   - It plays after 3 tries in a row that do not beat the best score seen, at the cap, or when no move is legal.
   - It plays the order it is in when it stops.
3. **guided_direct**: the guided agent, but it goes back only by a single legal move. Under A it cannot go back at
   all. Under the other rules it is the same agent as guided (the brief's literal agent 2).
4. **persistent**: the guided agent without the 3-try stop. It keeps trying until the cap or until no move is legal.
   It stands for a network that has not learned when to stop, the shop08r pattern.
5. **planner**: the fewest moves from the start to a best order, found by BFS on the move graph. A shortest path
   never revisits an order, so it is the same under every rule. The run checked this on 500 situations per pool and k.
   After the other agents stop, the planner's search under the rule gives "best unreachable": by mask (no legal route
   at all) or by cap (a route longer than the moves left).

The same random stream is used for one situation and agent under every rule, so the rule comparisons are paired
(the streams diverge once the legal sets differ). The intervals are 95%: Wilson for shares, normal for means.

## How to rerun

```bash
cd ~/personal_projects/balatro_rl   # or this worktree
RAYON_NUM_THREADS=1 .venvs/py-rust023/bin/python notes/decisions/v3/two_step_tarot/move_rule_sim/sim.py \
    --n 3000 --min-sensitive 2000 --n-stress 2000 --workers 2 --cache /tmp/mrs_tables.json.gz
```

- The engine part took about 28 minutes on 2 processes (jackdaw 0.2.3, Rust core). `engine_seconds` in
  `results.json` shows the time of the last run, which read the cache.
- The A2 end-of-game sets come from the job copy `jobs/v3a2/run/eval/v3_0_short_30M_dev/ckpt/*.jsonl`. The data
  under `data/v3/` holds only summaries, without `jokers_at_end`. To keep the simulation rerunnable after that copy
  is removed, `results.json` keeps all 3,000 sets (`setup.a2_end_sets`). `sim.py` falls back to them when the glob
  finds nothing.
- With `--cache` present, a second run skips the engine and takes about 20 seconds.
- The script writes `results.json` (every rule x agent x k x pool cell, for all situations and for the
  order-sensitive ones) and `episodes.json`.
  - `episodes.json` holds 720 example decisions: 6 order-sensitive situations per pool and k, under every rule and
    agent (36 per rule and agent).
  - The situations are chosen so that each signature event appears: an undo under D, a detour under A, no legal
    move under B and C, a cap stop, and a best order lost to the mask.
  - Each step records the move (from slot, to slot), the order (indices into `jokers_start_order`), its score, the
    moves used, and the orders masked for the next move.
  - The step kinds are start, move, undo, return, detour and play.
- The same seed (20261216) gives the same draws.

## Engine checks

The engine is the scorer, so no scoring model needed validating. The checks below test that the engine scores order
the way the joker texts say: 44 of 44 match (`results.json` `engine_checks`).
- The earlier probe reproduces. Blueprint left of Joker scores 117 chips; Joker left of Blueprint scores 65.
- 14 joker orders were played on a High Card in 3 seeds and checked against formulas from the base chips c and Mult m:
  - Joker (+4) then Cavendish (x3) gives c(m+4)·3. Cavendish then Joker gives c(3m+4).
  - Blueprint copies to its right. Brainstorm copies the leftmost, and copies nothing when it is leftmost itself.
  - A Polychrome Joker before Abstract Joker gives c((m+4)·1.5+6), floored.
  - Three-joker chains with Blueprint, Brainstorm, Ramen and Cavendish are also covered.
- A separate check found that random jokers (Misprint, Bloodstone, Space Joker) next to additive jokers give one
  score across all 120 orders. So the random draws do not create order effects of their own.

## Results

"Order-sensitive" means situations where not all orders tie. Tables over all situations are in `results.json`
(`cells.all`). On the a2 pool those are 75 to 88% ties, where every rule scores 100%.

### Situations, ties and the planner

| pool | k | situations | order matters | one best order | 2-5 best | 6+ best (not all) | all orders tie | planner moves: mean (sensitive) | max | max over all order pairs (theory k-1) | start order already best (sensitive) | start score % of best (sensitive) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| a2 | 3 | 17500 | 2032 (11.6%) | 22 | 2010 | 0 | 15468 | 0.57 | 2 | 2 | 43.1% | 81.2% |
| a2 | 4 | 11000 | 2075 (18.9%) | 0 | 63 | 2012 | 8925 | 0.61 | 2 | 3 | 39.6% | 80.4% |
| a2 | 5 | 8000 | 2016 (25.2%) | 0 | 0 | 2016 | 5984 | 0.67 | 2 | 4 | 36.1% | 79.0% |
| stress | 3 | 2000 | 1635 (81.8%) | 672 | 963 | 0 | 365 | 0.79 | 2 | 2 | 27.4% | 71.9% |
| stress | 4 | 2000 | 1895 (94.8%) | 160 | 1345 | 390 | 105 | 1.12 | 3 | 3 | 14.0% | 65.7% |
| stress | 5 | 2000 | 1974 (98.7%) | 14 | 306 | 1654 | 26 | 1.31 | 3 | 4 | 9.8% | 61.7% |

### Pool a2, order-sensitive situations, all agents, k=5

| k | agent | rule | n | ends on a best order % (95% CI) | score % of best (95% CI) | ends below start % | moves | agent steps | repeat moves | hit cap % | no legal move % | best unreachable at stop % (mask / cap) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 | random | NONE | 2016 | 34.2 (32.2-36.3) | 78.1 (77.2-79.0) | 22.8 | 3.60 | 11.8 | 0.29 | 10.4 | 0.0 | 7.7 (0.0 / 7.7) |
| 5 | random | A | 2016 | 34.3 (32.2-36.4) | 78.8 (77.9-79.7) | 21.7 | 3.60 | 11.8 | 0.10 | 10.6 | 0.0 | 6.6 (0.0 / 6.6) |
| 5 | random | B | 2016 | 35.1 (33.1-37.2) | 78.9 (78.0-79.8) | 22.7 | 3.59 | 11.8 | 0.07 | 10.5 | 0.0 | 7.3 (0.0 / 7.3) |
| 5 | random | D | 2016 | 35.4 (33.4-37.5) | 79.1 (78.3-80.0) | 22.0 | 3.60 | 11.8 | 0.00 | 10.4 | 0.0 | 6.3 (0.0 / 6.3) |
| 5 | random | C | 2016 | 33.9 (31.9-36.0) | 78.1 (77.2-79.0) | 23.3 | 3.60 | 11.8 | 0.00 | 10.7 | 0.0 | 6.9 (0.0 / 6.9) |
| 5 | guided | NONE | 2016 | 64.6 (62.5-66.7) | 89.4 (88.7-90.2) | 0.1 | 4.68 | 15.0 | 0.28 | 2.0 | 0.0 | 1.0 (0.0 / 1.0) |
| 5 | guided | A | 2016 | 64.4 (62.3-66.5) | 89.4 (88.6-90.1) | 0.7 | 5.44 | 17.3 | 0.11 | 7.6 | 0.0 | 2.9 (0.0 / 2.9) |
| 5 | guided | B | 2016 | 35.8 (33.8-37.9) | 78.9 (78.0-79.8) | 22.4 | 4.06 | 13.2 | 0.10 | 0.4 | 0.0 | 0.4 (0.0 / 0.4) |
| 5 | guided | D | 2016 | 64.1 (62.0-66.1) | 89.5 (88.7-90.2) | 0.0 | 4.63 | 14.9 | 0.00 | 2.1 | 0.0 | 0.9 (0.0 / 0.9) |
| 5 | guided | C | 2016 | 29.2 (27.3-31.2) | 76.4 (75.5-77.3) | 31.9 | 3.82 | 12.4 | 0.00 | 0.7 | 0.0 | 0.5 (0.0 / 0.5) |
| 5 | guided_direct | NONE | 2016 | 64.6 (62.5-66.6) | 89.8 (89.1-90.5) | 0.1 | 4.68 | 15.1 | 0.24 | 2.6 | 0.0 | 1.1 (0.0 / 1.1) |
| 5 | guided_direct | A | 2016 | 29.6 (27.7-31.6) | 76.3 (75.4-77.2) | 32.3 | 3.80 | 12.4 | 0.06 | 0.2 | 0.0 | 0.2 (0.0 / 0.2) |
| 5 | guided_direct | B | 2016 | 35.6 (33.5-37.7) | 78.8 (77.9-79.7) | 23.0 | 4.06 | 13.2 | 0.10 | 0.4 | 0.0 | 0.6 (0.0 / 0.6) |
| 5 | guided_direct | D | 2016 | 63.2 (61.1-65.3) | 89.4 (88.7-90.2) | 0.0 | 4.63 | 14.9 | 0.00 | 2.1 | 0.0 | 1.1 (0.0 / 1.1) |
| 5 | guided_direct | C | 2016 | 30.6 (28.6-32.6) | 77.0 (76.1-77.9) | 31.6 | 3.84 | 12.5 | 0.00 | 0.6 | 0.0 | 0.6 (0.0 / 0.6) |
| 5 | persistent | NONE | 2016 | 67.7 (65.6-69.7) | 90.5 (89.8-91.3) | 10.4 | 10.00 | 31.0 | 0.89 | 100.0 | 0.0 | 32.3 (0.0 / 32.3) |
| 5 | persistent | A | 2016 | 58.1 (56.0-60.3) | 87.2 (86.4-88.0) | 16.6 | 10.00 | 31.0 | 0.41 | 100.0 | 0.0 | 41.9 (0.0 / 41.9) |
| 5 | persistent | B | 2016 | 35.6 (33.6-37.7) | 79.2 (78.3-80.1) | 33.4 | 10.00 | 31.0 | 0.16 | 100.0 | 0.0 | 64.4 (0.0 / 64.4) |
| 5 | persistent | D | 2016 | 67.9 (65.8-69.9) | 90.9 (90.2-91.6) | 11.3 | 10.00 | 31.0 | 0.00 | 100.0 | 0.0 | 32.1 (0.0 / 32.1) |
| 5 | persistent | C | 2016 | 35.8 (33.7-37.9) | 79.0 (78.1-79.9) | 32.1 | 10.00 | 31.0 | 0.00 | 100.0 | 0.0 | 64.2 (0.0 / 64.2) |

### Pool a2, order-sensitive situations, k=3 and k=4

| k | agent | rule | n | ends on a best order % (95% CI) | score % of best (95% CI) | ends below start % | moves | agent steps | repeat moves | hit cap % | no legal move % | best unreachable at stop % (mask / cap) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3 | random | NONE | 2032 | 46.5 (44.3-48.6) | 81.8 (80.9-82.6) | 19.9 | 3.33 | 11.0 | 1.26 | 16.4 | 0.0 | 8.6 (0.0 / 8.6) |
| 3 | random | A | 2032 | 46.6 (44.4-48.7) | 82.0 (81.1-82.9) | 21.9 | 3.28 | 10.8 | 0.96 | 16.7 | 0.0 | 8.8 (0.0 / 8.8) |
| 3 | random | B | 2032 | 46.9 (44.7-49.1) | 82.2 (81.3-83.0) | 14.9 | 3.08 | 10.2 | 0.68 | 3.1 | 19.4 | 14.9 (14.9 / 0.0) |
| 3 | random | D | 2032 | 45.3 (43.2-47.5) | 81.4 (80.5-82.3) | 21.6 | 3.32 | 11.0 | 0.00 | 17.0 | 0.0 | 11.3 (3.6 / 7.7) |
| 3 | random | C | 2032 | 48.1 (45.9-50.2) | 82.4 (81.6-83.3) | 23.5 | 2.62 | 8.9 | 0.00 | 0.0 | 33.6 | 21.3 (21.3 / 0.0) |
| 3 | guided | NONE | 2032 | 86.7 (85.1-88.1) | 96.0 (95.5-96.5) | 0.5 | 5.38 | 17.1 | 1.16 | 11.7 | 0.0 | 4.6 (0.0 / 4.6) |
| 3 | guided | A | 2032 | 72.4 (70.4-74.3) | 91.0 (90.3-91.7) | 9.6 | 6.62 | 20.9 | 0.93 | 27.6 | 0.0 | 10.7 (0.0 / 10.7) |
| 3 | guided | B | 2032 | 40.8 (38.7-43.0) | 80.2 (79.3-81.0) | 18.6 | 4.40 | 14.2 | 0.65 | 1.0 | 6.1 | 21.4 (21.4 / 0.0) |
| 3 | guided | D | 2032 | 78.0 (76.1-79.8) | 92.9 (92.2-93.5) | 0.1 | 4.95 | 15.8 | 0.00 | 3.8 | 0.0 | 4.0 (2.6 / 1.4) |
| 3 | guided | C | 2032 | 33.7 (31.7-35.8) | 77.6 (76.7-78.5) | 38.8 | 3.83 | 12.5 | 0.00 | 0.0 | 34.1 | 36.8 (36.8 / 0.0) |
| 3 | guided_direct | NONE | 2032 | 86.9 (85.4-88.3) | 96.2 (95.7-96.7) | 0.2 | 5.26 | 16.8 | 1.11 | 9.2 | 0.0 | 2.9 (0.0 / 2.9) |
| 3 | guided_direct | A | 2032 | 36.8 (34.7-38.9) | 78.9 (78.0-79.7) | 30.0 | 3.91 | 12.7 | 0.69 | 0.5 | 0.0 | 0.3 (0.0 / 0.3) |
| 3 | guided_direct | B | 2032 | 38.9 (36.8-41.1) | 79.6 (78.7-80.4) | 19.3 | 4.36 | 14.1 | 0.65 | 1.1 | 7.5 | 22.3 (22.3 / 0.0) |
| 3 | guided_direct | D | 2032 | 78.5 (76.7-80.3) | 93.2 (92.5-93.8) | 0.4 | 4.91 | 15.7 | 0.00 | 3.9 | 0.0 | 4.0 (3.1 / 0.9) |
| 3 | guided_direct | C | 2032 | 32.6 (30.6-34.6) | 77.2 (76.3-78.0) | 39.0 | 3.83 | 12.5 | 0.00 | 0.0 | 33.3 | 39.4 (39.4 / 0.0) |
| 3 | persistent | NONE | 2032 | 64.1 (62.0-66.1) | 88.5 (87.7-89.3) | 16.0 | 8.00 | 25.0 | 2.46 | 100.0 | 0.0 | 35.9 (0.0 / 35.9) |
| 3 | persistent | A | 2032 | 50.7 (48.6-52.9) | 83.9 (83.0-84.7) | 24.1 | 8.00 | 25.0 | 1.65 | 100.0 | 0.0 | 49.3 (0.0 / 49.3) |
| 3 | persistent | B | 2032 | 42.9 (40.7-45.0) | 80.9 (80.0-81.8) | 8.2 | 7.01 | 22.0 | 1.54 | 31.7 | 68.3 | 57.1 (57.1 / 0.0) |
| 3 | persistent | D | 2032 | 57.0 (54.8-59.1) | 85.9 (85.1-86.8) | 10.3 | 8.00 | 25.0 | 0.00 | 100.0 | 0.0 | 43.0 (25.1 / 18.0) |
| 3 | persistent | C | 2032 | 44.0 (41.9-46.2) | 81.4 (80.5-82.3) | 30.9 | 4.89 | 15.7 | 0.00 | 0.0 | 100.0 | 56.0 (56.0 / 0.0) |
| 4 | random | NONE | 2075 | 39.1 (37.0-41.2) | 80.2 (79.3-81.0) | 21.5 | 3.56 | 11.7 | 0.58 | 13.6 | 0.0 | 8.2 (0.0 / 8.2) |
| 4 | random | A | 2075 | 39.1 (37.0-41.2) | 80.1 (79.2-81.0) | 23.4 | 3.56 | 11.7 | 0.29 | 13.8 | 0.0 | 8.6 (0.0 / 8.6) |
| 4 | random | B | 2075 | 38.9 (36.9-41.1) | 80.2 (79.4-81.1) | 22.8 | 3.57 | 11.7 | 0.19 | 13.8 | 0.0 | 8.4 (0.0 / 8.4) |
| 4 | random | D | 2075 | 37.9 (35.9-40.0) | 80.0 (79.1-80.9) | 23.5 | 3.56 | 11.7 | 0.00 | 13.8 | 0.0 | 8.4 (0.0 / 8.4) |
| 4 | random | C | 2075 | 40.4 (38.3-42.5) | 80.7 (79.8-81.5) | 23.9 | 3.51 | 11.5 | 0.00 | 12.6 | 0.0 | 7.3 (0.0 / 7.3) |
| 4 | guided | NONE | 2075 | 74.6 (72.7-76.4) | 92.7 (92.0-93.3) | 0.1 | 4.83 | 15.5 | 0.48 | 4.5 | 0.0 | 1.3 (0.0 / 1.3) |
| 4 | guided | A | 2075 | 74.9 (73.0-76.7) | 92.5 (91.8-93.2) | 1.4 | 5.79 | 18.4 | 0.27 | 14.2 | 0.0 | 5.1 (0.0 / 5.1) |
| 4 | guided | B | 2075 | 38.0 (35.9-40.1) | 79.2 (78.3-80.0) | 22.1 | 4.11 | 13.3 | 0.19 | 0.4 | 0.0 | 0.6 (0.1 / 0.6) |
| 4 | guided | D | 2075 | 73.4 (71.4-75.2) | 91.9 (91.2-92.6) | 0.1 | 4.70 | 15.1 | 0.00 | 3.3 | 0.0 | 1.1 (0.0 / 1.1) |
| 4 | guided | C | 2075 | 32.9 (30.9-35.0) | 77.6 (76.7-78.5) | 32.9 | 3.86 | 12.6 | 0.00 | 0.6 | 0.0 | 0.8 (0.0 / 0.8) |
| 4 | guided_direct | NONE | 2075 | 77.0 (75.1-78.8) | 93.2 (92.6-93.8) | 0.0 | 4.86 | 15.6 | 0.48 | 3.9 | 0.0 | 0.9 (0.0 / 0.9) |
| 4 | guided_direct | A | 2075 | 31.3 (29.4-33.4) | 77.1 (76.3-78.0) | 31.9 | 3.83 | 12.5 | 0.17 | 0.6 | 0.0 | 0.4 (0.0 / 0.4) |
| 4 | guided_direct | B | 2075 | 39.1 (37.0-41.2) | 80.0 (79.1-80.9) | 22.2 | 4.13 | 13.4 | 0.20 | 0.9 | 0.0 | 0.8 (0.0 / 0.8) |
| 4 | guided_direct | D | 2075 | 73.8 (71.9-75.6) | 92.3 (91.6-92.9) | 0.1 | 4.75 | 15.2 | 0.00 | 2.8 | 0.0 | 0.9 (0.0 / 0.9) |
| 4 | guided_direct | C | 2075 | 31.2 (29.2-33.2) | 76.9 (76.1-77.8) | 34.4 | 3.87 | 12.6 | 0.00 | 0.6 | 0.0 | 0.5 (0.0 / 0.5) |
| 4 | persistent | NONE | 2075 | 69.3 (67.3-71.3) | 91.1 (90.4-91.8) | 13.1 | 9.00 | 28.0 | 1.48 | 100.0 | 0.0 | 30.6 (0.0 / 30.6) |
| 4 | persistent | A | 2075 | 57.4 (55.3-59.5) | 86.9 (86.1-87.7) | 19.7 | 9.00 | 28.0 | 0.82 | 100.0 | 0.0 | 42.6 (0.0 / 42.6) |
| 4 | persistent | B | 2075 | 41.6 (39.5-43.7) | 80.9 (80.0-81.7) | 28.1 | 9.00 | 28.0 | 0.46 | 100.0 | 0.0 | 58.4 (0.1 / 58.3) |
| 4 | persistent | D | 2075 | 68.2 (66.2-70.2) | 90.4 (89.7-91.1) | 12.5 | 9.00 | 28.0 | 0.00 | 100.0 | 0.0 | 31.8 (0.0 / 31.8) |
| 4 | persistent | C | 2075 | 39.2 (37.1-41.3) | 80.0 (79.1-80.8) | 33.0 | 9.00 | 28.0 | 0.00 | 100.0 | 0.0 | 60.8 (0.3 / 60.5) |

### Pool stress, order-sensitive situations, all agents, k=5

| k | agent | rule | n | ends on a best order % (95% CI) | score % of best (95% CI) | ends below start % | moves | agent steps | repeat moves | hit cap % | no legal move % | best unreachable at stop % (mask / cap) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 | random | NONE | 1974 | 8.3 (7.2-9.6) | 60.7 (59.7-61.7) | 30.6 | 3.56 | 11.7 | 0.30 | 10.8 | 0.0 | 11.2 (0.0 / 11.2) |
| 5 | random | A | 1974 | 9.4 (8.2-10.7) | 61.5 (60.5-62.4) | 29.9 | 3.57 | 11.7 | 0.10 | 11.0 | 0.0 | 10.7 (0.0 / 10.7) |
| 5 | random | B | 1974 | 8.0 (6.9-9.3) | 61.0 (60.1-62.0) | 29.8 | 3.56 | 11.7 | 0.07 | 10.6 | 0.0 | 10.6 (0.0 / 10.6) |
| 5 | random | D | 1974 | 8.3 (7.1-9.6) | 61.0 (60.0-61.9) | 31.1 | 3.59 | 11.8 | 0.00 | 11.3 | 0.0 | 11.7 (0.0 / 11.7) |
| 5 | random | C | 1974 | 8.7 (7.5-10.0) | 60.9 (59.9-61.8) | 31.3 | 3.56 | 11.7 | 0.00 | 11.0 | 0.0 | 11.5 (0.0 / 11.5) |
| 5 | guided | NONE | 1974 | 31.7 (29.7-33.8) | 79.0 (78.0-79.9) | 1.2 | 6.48 | 20.4 | 0.37 | 16.0 | 0.0 | 12.8 (0.0 / 12.8) |
| 5 | guided | A | 1974 | 28.9 (26.9-30.9) | 76.6 (75.6-77.6) | 6.2 | 8.01 | 25.0 | 0.27 | 37.7 | 0.0 | 33.5 (0.0 / 33.5) |
| 5 | guided | B | 1974 | 9.4 (8.2-10.7) | 61.2 (60.3-62.2) | 30.7 | 5.11 | 16.3 | 0.10 | 3.0 | 0.0 | 5.1 (0.2 / 4.9) |
| 5 | guided | D | 1974 | 30.8 (28.8-32.9) | 78.0 (77.0-78.9) | 1.1 | 6.38 | 20.1 | 0.00 | 14.7 | 0.0 | 11.7 (0.0 / 11.7) |
| 5 | guided | C | 1974 | 4.7 (3.9-5.7) | 56.7 (55.8-57.6) | 47.7 | 4.49 | 14.5 | 0.00 | 2.3 | 0.0 | 3.1 (0.2 / 2.9) |
| 5 | guided_direct | NONE | 1974 | 32.7 (30.7-34.8) | 79.7 (78.7-80.6) | 1.3 | 6.51 | 20.5 | 0.38 | 15.6 | 0.0 | 12.3 (0.0 / 12.3) |
| 5 | guided_direct | A | 1974 | 4.3 (3.5-5.3) | 57.3 (56.3-58.2) | 45.4 | 4.49 | 14.5 | 0.09 | 1.6 | 0.0 | 2.4 (0.0 / 2.4) |
| 5 | guided_direct | B | 1974 | 8.1 (6.9-9.3) | 60.8 (59.8-61.7) | 30.8 | 5.11 | 16.3 | 0.10 | 2.6 | 0.0 | 4.0 (0.1 / 3.9) |
| 5 | guided_direct | D | 1974 | 30.3 (28.4-32.4) | 78.1 (77.1-79.0) | 1.0 | 6.38 | 20.1 | 0.00 | 14.4 | 0.0 | 12.1 (0.0 / 12.1) |
| 5 | guided_direct | C | 1974 | 3.6 (2.9-4.5) | 56.6 (55.7-57.5) | 47.2 | 4.55 | 14.7 | 0.00 | 2.1 | 0.0 | 3.4 (0.1 / 3.3) |
| 5 | persistent | NONE | 1974 | 26.6 (24.6-28.5) | 76.2 (75.2-77.2) | 15.1 | 10.00 | 31.0 | 0.82 | 100.0 | 0.0 | 73.5 (0.0 / 73.5) |
| 5 | persistent | A | 1974 | 22.7 (20.9-24.6) | 72.0 (71.0-73.0) | 23.1 | 10.00 | 31.0 | 0.41 | 100.0 | 0.0 | 77.3 (0.0 / 77.3) |
| 5 | persistent | B | 1974 | 10.0 (8.8-11.4) | 63.0 (62.0-64.0) | 35.7 | 10.00 | 31.0 | 0.15 | 100.0 | 0.0 | 90.0 (0.1 / 89.9) |
| 5 | persistent | D | 1974 | 27.6 (25.7-29.6) | 77.0 (76.1-78.0) | 14.8 | 10.00 | 31.0 | 0.00 | 100.0 | 0.0 | 72.4 (0.1 / 72.3) |
| 5 | persistent | C | 1974 | 9.0 (7.8-10.4) | 61.7 (60.7-62.6) | 40.9 | 10.00 | 31.0 | 0.00 | 100.0 | 0.0 | 91.0 (0.1 / 90.9) |

### Pool stress, order-sensitive situations, k=3 and k=4

| k | agent | rule | n | ends on a best order % (95% CI) | score % of best (95% CI) | ends below start % | moves | agent steps | repeat moves | hit cap % | no legal move % | best unreachable at stop % (mask / cap) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3 | random | NONE | 1635 | 25.1 (23.1-27.3) | 71.4 (70.3-72.5) | 27.7 | 3.29 | 10.9 | 1.23 | 16.5 | 0.0 | 12.8 (0.0 / 12.8) |
| 3 | random | A | 1635 | 26.9 (24.8-29.1) | 72.0 (70.8-73.1) | 29.2 | 3.26 | 10.8 | 0.90 | 15.9 | 0.0 | 13.4 (0.0 / 13.4) |
| 3 | random | B | 1635 | 26.3 (24.2-28.5) | 71.6 (70.5-72.7) | 21.9 | 3.07 | 10.2 | 0.65 | 2.6 | 19.5 | 26.0 (26.0 / 0.0) |
| 3 | random | D | 1635 | 25.3 (23.3-27.5) | 70.9 (69.7-72.0) | 29.5 | 3.29 | 10.9 | 0.00 | 16.2 | 0.0 | 17.4 (10.5 / 6.9) |
| 3 | random | C | 1635 | 26.0 (23.9-28.2) | 71.3 (70.2-72.4) | 32.9 | 2.62 | 8.9 | 0.00 | 0.0 | 31.8 | 36.8 (36.8 / 0.0) |
| 3 | guided | NONE | 1635 | 68.1 (65.8-70.3) | 90.2 (89.4-91.0) | 3.8 | 6.48 | 20.4 | 1.29 | 28.5 | 0.0 | 13.4 (0.0 / 13.4) |
| 3 | guided | A | 1635 | 37.2 (34.9-39.6) | 77.1 (76.0-78.2) | 29.1 | 7.42 | 23.3 | 1.14 | 55.9 | 0.0 | 44.2 (0.0 / 44.2) |
| 3 | guided | B | 1635 | 27.7 (25.6-29.9) | 72.6 (71.5-73.7) | 13.6 | 5.20 | 16.6 | 0.69 | 5.9 | 12.5 | 42.9 (42.9 / 0.0) |
| 3 | guided | D | 1635 | 50.0 (47.6-52.4) | 83.6 (82.6-84.6) | 1.6 | 6.01 | 19.0 | 0.00 | 20.3 | 0.0 | 27.8 (24.6 / 3.2) |
| 3 | guided | C | 1635 | 17.5 (15.7-19.4) | 67.5 (66.5-68.6) | 45.4 | 4.05 | 13.2 | 0.00 | 0.0 | 45.9 | 62.9 (62.9 / 0.0) |
| 3 | guided_direct | NONE | 1635 | 68.4 (66.1-70.7) | 90.5 (89.7-91.3) | 3.9 | 6.48 | 20.4 | 1.29 | 28.7 | 0.0 | 13.4 (0.0 / 13.4) |
| 3 | guided_direct | A | 1635 | 26.2 (24.2-28.4) | 71.3 (70.2-72.4) | 32.0 | 4.33 | 14.0 | 0.94 | 2.6 | 0.0 | 2.9 (0.0 / 2.9) |
| 3 | guided_direct | B | 1635 | 27.9 (25.8-30.1) | 72.8 (71.7-73.9) | 14.1 | 5.23 | 16.7 | 0.67 | 5.8 | 13.3 | 43.9 (43.9 / 0.0) |
| 3 | guided_direct | D | 1635 | 49.9 (47.4-52.3) | 83.5 (82.5-84.5) | 1.5 | 5.99 | 19.0 | 0.00 | 19.2 | 0.0 | 28.0 (24.8 / 3.2) |
| 3 | guided_direct | C | 1635 | 20.1 (18.2-22.1) | 68.5 (67.4-69.6) | 44.9 | 4.05 | 13.2 | 0.00 | 0.0 | 45.8 | 61.2 (61.2 / 0.0) |
| 3 | persistent | NONE | 1635 | 48.4 (46.0-50.8) | 81.4 (80.3-82.5) | 16.3 | 8.00 | 25.0 | 1.98 | 100.0 | 0.0 | 51.6 (0.0 / 51.6) |
| 3 | persistent | A | 1635 | 34.3 (32.0-36.6) | 75.2 (74.1-76.3) | 31.9 | 8.00 | 25.0 | 1.43 | 100.0 | 0.0 | 65.7 (0.0 / 65.7) |
| 3 | persistent | B | 1635 | 26.7 (24.6-28.9) | 71.9 (70.8-73.0) | 8.5 | 7.20 | 22.6 | 1.31 | 43.7 | 56.3 | 73.3 (73.3 / 0.0) |
| 3 | persistent | D | 1635 | 37.7 (35.4-40.1) | 77.7 (76.6-78.8) | 10.0 | 8.00 | 25.0 | 0.00 | 100.0 | 0.0 | 62.3 (46.7 / 15.6) |
| 3 | persistent | C | 1635 | 24.4 (22.4-26.5) | 70.9 (69.8-72.0) | 42.9 | 4.91 | 15.7 | 0.00 | 0.0 | 100.0 | 75.6 (75.6 / 0.0) |
| 4 | random | NONE | 1895 | 15.0 (13.5-16.7) | 65.0 (64.0-66.1) | 30.1 | 3.55 | 11.6 | 0.58 | 13.6 | 0.0 | 12.4 (0.0 / 12.4) |
| 4 | random | A | 1895 | 14.5 (13.0-16.2) | 65.1 (64.1-66.1) | 30.5 | 3.56 | 11.7 | 0.30 | 13.6 | 0.0 | 12.8 (0.0 / 12.8) |
| 4 | random | B | 1895 | 15.6 (14.0-17.3) | 65.4 (64.4-66.4) | 29.9 | 3.54 | 11.6 | 0.19 | 13.1 | 0.0 | 14.1 (2.0 / 12.1) |
| 4 | random | D | 1895 | 15.2 (13.7-16.9) | 65.2 (64.1-66.2) | 31.3 | 3.53 | 11.6 | 0.00 | 13.6 | 0.0 | 13.0 (0.4 / 12.7) |
| 4 | random | C | 1895 | 14.5 (13.0-16.1) | 65.2 (64.1-66.2) | 31.1 | 3.57 | 11.7 | 0.00 | 13.2 | 0.0 | 14.8 (3.0 / 11.8) |
| 4 | guided | NONE | 1895 | 47.6 (45.4-49.9) | 84.9 (84.0-85.8) | 1.9 | 6.63 | 20.9 | 0.68 | 25.1 | 0.0 | 14.8 (0.0 / 14.8) |
| 4 | guided | A | 1895 | 37.9 (35.7-40.1) | 78.3 (77.2-79.3) | 11.8 | 8.00 | 25.0 | 0.56 | 56.7 | 0.0 | 41.1 (0.0 / 41.1) |
| 4 | guided | B | 1895 | 14.0 (12.6-15.7) | 65.0 (63.9-66.0) | 28.6 | 5.20 | 16.6 | 0.20 | 4.0 | 0.0 | 9.5 (4.5 / 5.0) |
| 4 | guided | D | 1895 | 42.4 (40.2-44.7) | 82.2 (81.2-83.1) | 2.8 | 6.45 | 20.3 | 0.00 | 23.2 | 0.0 | 15.6 (0.6 / 14.9) |
| 4 | guided | C | 1895 | 6.7 (5.6-7.9) | 59.0 (58.1-60.0) | 48.3 | 4.51 | 14.5 | 0.00 | 3.2 | 0.0 | 9.2 (5.2 / 4.0) |
| 4 | guided_direct | NONE | 1895 | 44.9 (42.7-47.2) | 83.1 (82.2-84.0) | 2.3 | 6.55 | 20.7 | 0.67 | 24.3 | 0.0 | 14.7 (0.0 / 14.7) |
| 4 | guided_direct | A | 1895 | 8.4 (7.2-9.7) | 60.2 (59.2-61.2) | 45.0 | 4.44 | 14.3 | 0.25 | 2.4 | 0.0 | 3.8 (0.0 / 3.8) |
| 4 | guided_direct | B | 1895 | 14.6 (13.1-16.3) | 64.8 (63.8-65.9) | 28.9 | 5.23 | 16.7 | 0.20 | 5.2 | 0.0 | 10.8 (3.6 / 7.2) |
| 4 | guided_direct | D | 1895 | 38.5 (36.3-40.7) | 80.1 (79.1-81.1) | 2.9 | 6.33 | 20.0 | 0.00 | 20.3 | 0.0 | 16.0 (0.6 / 15.4) |
| 4 | guided_direct | C | 1895 | 6.4 (5.4-7.6) | 58.7 (57.8-59.7) | 48.6 | 4.49 | 14.5 | 0.00 | 2.9 | 0.0 | 8.3 (4.4 / 3.9) |
| 4 | persistent | NONE | 1895 | 36.0 (33.9-38.2) | 78.3 (77.3-79.3) | 18.4 | 9.00 | 28.0 | 1.23 | 100.0 | 0.0 | 64.0 (0.0 / 64.0) |
| 4 | persistent | A | 1895 | 29.0 (27.0-31.1) | 73.7 (72.7-74.8) | 24.4 | 9.00 | 28.0 | 0.75 | 100.0 | 0.0 | 71.0 (0.0 / 71.0) |
| 4 | persistent | B | 1895 | 14.3 (12.8-16.0) | 65.1 (64.1-66.1) | 37.8 | 9.00 | 28.0 | 0.39 | 100.0 | 0.0 | 85.7 (7.4 / 78.3) |
| 4 | persistent | D | 1895 | 37.3 (35.1-39.5) | 79.0 (78.0-80.0) | 17.8 | 9.00 | 28.0 | 0.00 | 100.0 | 0.0 | 62.7 (1.2 / 61.5) |
| 4 | persistent | C | 1895 | 13.6 (12.1-15.2) | 64.6 (63.5-65.6) | 41.9 | 9.00 | 28.0 | 0.00 | 100.0 | 0.0 | 86.4 (8.4 / 78.0) |

### Paired differences, D minus each other rule (order-sensitive situations)

Same situations and the same random stream under each rule. Points of the best score and moves per decision, with 95% intervals.

| pool | k | agent | D - NONE score | D - A score | D - B score | D - C score | D - NONE moves | D - A moves |
|---|---|---|---|---|---|---|---|---|
| a2 | 3 | guided | -3.1 (-3.8 to -2.4) | +1.9 (+1.0 to +2.7) | +12.7 (+11.8 to +13.6) | +15.3 (+14.2 to +16.4) | -0.43 (-0.49 to -0.38) | -1.68 (-1.74 to -1.61) |
| a2 | 3 | guided_direct | -3.1 (-3.7 to -2.4) | +14.3 (+13.3 to +15.3) | +13.6 (+12.7 to +14.5) | +16.0 (+14.9 to +17.1) | -0.35 (-0.41 to -0.30) | +1.00 (+0.95 to +1.05) |
| a2 | 4 | guided | -0.8 (-1.2 to -0.3) | -0.6 (-1.2 to +0.0) | +12.8 (+11.9 to +13.6) | +14.3 (+13.4 to +15.3) | -0.12 (-0.17 to -0.08) | -1.08 (-1.16 to -1.01) |
| a2 | 4 | guided_direct | -0.9 (-1.4 to -0.5) | +15.1 (+14.2 to +16.1) | +12.2 (+11.4 to +13.1) | +15.3 (+14.3 to +16.3) | -0.10 (-0.15 to -0.06) | +0.92 (+0.86 to +0.99) |
| a2 | 5 | guided | +0.0 (-0.3 to +0.4) | +0.1 (-0.5 to +0.6) | +10.6 (+9.8 to +11.4) | +13.1 (+12.2 to +14.0) | -0.04 (-0.09 to +0.00) | -0.81 (-0.89 to -0.72) |
| a2 | 5 | guided_direct | -0.4 (-0.8 to -0.0) | +13.1 (+12.2 to +14.0) | +10.6 (+9.8 to +11.4) | +12.4 (+11.5 to +13.3) | -0.06 (-0.10 to -0.01) | +0.83 (+0.76 to +0.90) |
| stress | 3 | guided | -6.6 (-7.6 to -5.6) | +6.5 (+5.1 to +7.8) | +10.9 (+9.8 to +12.0) | +16.1 (+14.6 to +17.5) | -0.47 (-0.54 to -0.41) | -1.41 (-1.48 to -1.34) |
| stress | 3 | guided_direct | -7.0 (-8.0 to -6.0) | +12.2 (+10.8 to +13.6) | +10.7 (+9.7 to +11.8) | +15.0 (+13.5 to +16.5) | -0.49 (-0.55 to -0.43) | +1.66 (+1.59 to +1.74) |
| stress | 4 | guided | -2.7 (-3.5 to -1.9) | +3.9 (+2.8 to +5.0) | +17.2 (+16.1 to +18.2) | +23.1 (+22.0 to +24.3) | -0.19 (-0.26 to -0.12) | -1.56 (-1.64 to -1.47) |
| stress | 4 | guided_direct | -3.0 (-3.9 to -2.2) | +19.9 (+18.7 to +21.0) | +15.2 (+14.2 to +16.3) | +21.3 (+20.2 to +22.5) | -0.23 (-0.30 to -0.15) | +1.89 (+1.80 to +1.99) |
| stress | 5 | guided | -1.0 (-1.6 to -0.3) | +1.4 (+0.5 to +2.3) | +16.8 (+15.8 to +17.7) | +21.3 (+20.3 to +22.4) | -0.10 (-0.17 to -0.03) | -1.63 (-1.73 to -1.53) |
| stress | 5 | guided_direct | -1.6 (-2.3 to -0.9) | +20.8 (+19.8 to +21.9) | +17.3 (+16.3 to +18.3) | +21.4 (+20.4 to +22.5) | -0.13 (-0.20 to -0.05) | +1.89 (+1.79 to +1.99) |

## How to read the columns

- **ends on a best order**: the decision plays an order that scores the maximum.
- **score % of best**: the played order's value divided by the best order's value, averaged.
- **ends below start**: the played order scores less than the order the decision started from.
- **moves**: moves used. Agent steps are 3 per move plus 1 for the play.
- **repeat moves**: forward moves onto an order already seen in this decision. Undo, return and detour moves are not
  counted.
- **hit cap**: the agent stopped because it used k+5 moves.
- **no legal move**: the mask left no move.
- **best unreachable at stop**: from where the agent stopped, no best order can be reached in the moves left, either
  because the mask cuts every route (mask) or because the shortest legal route is longer than the moves left (cap).

## Limits

- **Ante 1, fresh jokers.** Every situation is an ante 1 Small Blind with base hand levels. Scaling jokers start at
  their base value: Throwback, Obelisk, Hologram, Madness and Campfire are x1, and Green Joker and Ride the Bus are
  +0 or +1. Late in a real run these jokers carry large xMult or +Mult, so order would matter more often than the
  a2 pool shows. The stress pool covers that side.
- **Editions rolled at random (found by verify.md).** A2's records do not keep joker editions, and `Game.debug_add`
  rolls a random edition at about the shop rate, so 11.3 / 15.3 / 18.3% of a2 situations (k = 3, 4, 5) carry one.
  Without the Holo and Polychrome ones, "order matters" falls from 11.6 / 18.9 / 25.2% to 11.0 / 17.8 / 24.0%. An
  edition stays on its joker through every move, so the rule comparisons hold.
- **One hand, no discards.** The order value is the top of the menu for the dealt hand. Retriggers on held cards,
  Baron and similar effects are scored by the engine where they appear, but the sample is one random hand per
  situation.
- **Stand-in agents.** The guided agent picks its tries uniformly and has no memory beyond "best seen" and "came
  from". A trained network can learn to avoid an undo that lowers the score, or to stop sooner. The three agents
  bracket it: random (early training), guided (reads the menu), persistent (never learned to stop).
- **The detour under A** uses the first order adjacent to both, with no lookahead. A network might choose better.
  Under A two moves always suffice to restore any order.
- **The A2 pool reflects A2's shop**, which trained with AO on. A network that orders its own jokers may buy
  differently.
- **Random jokers.** Misprint and similar jokers draw from the cloned game state, so every order sees the same draw.
  In a live game the scored menu would show the draw too, if it is computed the same way.
- **Shares on the a2 pool** come from a pool drawn until 2,000 order-sensitive situations were reached per k. The
  "order matters" share is still a plain random sample, since the draws did not depend on the outcome.
