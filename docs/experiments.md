# Experiment history

How the agent went from never winning to winning about 53% of simulated games, and what went wrong on the way. All games are Red Deck, White Stake, in the [jackdaw](https://github.com/TylerFlar/jackdaw-balatro) simulator.

**Terms.** A *blind* is one score target; an *ante* is a set of three. A *win* is beating the Ante 8 boss blind. A *copy* is one network trained from its own random seed. A *recipe* is everything except that seed. A *deal* is one game seed.

## Results over time

| Date (2026) | Agent | Scripted help while playing | Deals | Copies x games | Wins | Win rate (Wilson 95%) |
|---|---|---|---|---|---|---|
| 15 Oct | Random legal actions | none | panel | 300 games | 0 | 0% (0 to 1.3) |
| 15 Oct | First PPO run, 1M steps | none | panel | 1 x 300 | 0 | 0% (0 to 1.3) |
| 16 Oct | PPO, own shop, 5M steps | none | panel | 3 x 300 | 0 | 0% (0 to 0.4) |
| 17 Oct | Learned hand play, scripted shop | whole shop | panel | 3 x 300 | 7 | 0.8% (0.4 to 1.6) |
| Nov | Learned shop, leak-free observation | none | panel | 3 x 300 | 7 | 0.8% (0.4 to 1.6) |
| Nov | Same, plus lookahead, reroll and joker scripts | heavy | 1,000 fresh | 3 x 1,000 | 105 | 3.5% (2.9 to 4.2) |
| 13 Dec | v3: new network from scratch, 30M | joker order | development | 3 x 1,000 | 249 | 8.3% (7.4 to 9.3) |
| 15 Dec | v3, shorter reward horizon, 30M | joker order | development | 3 x 1,000 | 408 | 13.6% (12.4 to 14.9) |
| 16 Dec | v3.1: entity-based network, 30M | joker order | development | 3 x 1,000 | 80 | 2.7% (2.2 to 3.3) |
| 19 Dec | v3, no scripts, 30M | none | development | 3 x 1,000 | 164 | 5.5% (4.7 to 6.3) |
| 19 Dec | Same, 100M | none | development | 3 x 1,000 | 663 | 22.1% (20.7 to 23.6) |
| 19 Dec | Same, 200M | none | development | 3 x 1,000 | 813 | 27.1% (25.5 to 28.7) |
| 22 Dec | SiLU and learned joker order, 100M | none | development | 3 x 1,000 | 950 | 31.7% (30.0 to 33.4) |
| 22 Dec | Same, 200M | none | development | 3 x 1,000 | 1,078 | 35.9% (34.2 to 37.7) |
| 22 Dec | **Same, 200M, faster entropy decay** | none | development | 3 x 1,000 | **1,197** | **39.9% (38.2 to 41.7)** |
| 22 Dec | Same, 300M | none | development | 3 x 1,000 | 1,143 | 38.1% (36.4 to 39.9) |
| 23 Dec | Lower starting entropy (0.020 -> 0.005, 200M, STOP) | none | development | 3 x 1,000 | 853 | 28.4% (26.9 to 30.1) |
| 27 Dec | Hand-card moves, started from 100M copies, 200M | none | development | 3 x 1,000 | 800 | 26.7% (25.1 to 28.3) |
| 27 Dec | Joker, Tarot and hand-card moves together, 200M | none | development | 3 x 1,000 | 961 | 32.0% (30.4 to 33.7) |
| 27 Dec | Same, with a two-sided push towards moving, 200M | none | development | 3 x 1,000 | 1,022 | 34.1% (32.4 to 35.8) |
| 28 Dec | **Same three moves, smaller network, one-sided push, 200M** | none | development | 3 x 1,000 | **1,344** | **44.8% (43.0 to 46.6)** |
| 28 Dec | **Same three copies** | none | held-out | 3 x 1,000 | **1,336** | **44.5% (42.8 to 46.3)** |
| 28 Dec | Same recipe, new copies, 300M | none | development | 3 x 1,000 | 1,146 | 38.2% (36.5 to 40.0) |
| 29 Dec | Same recipe plus a fading push towards selling, new copies, 200M | none | development | 3 x 1,000 | 1,297 | 43.2% (41.5 to 45.0) |
| 1 Jan | The six 200M copies of the last two recipes, 50M steps more at the final learning rate | none | development | 6 x 1,000 | 2,711 | 45.2% (43.9 to 46.4) |
| 1 Jan | Six new 200M copies of the same two recipes, starting learning rate halved | none | development | 6 x 1,000 | 2,287 | 38.1% (36.9 to 39.4) |
| 1 Jan | The six earlier 200M copies, 50M steps more with facts about what Blueprint and Brainstorm would copy | none | development | 6 x 1,000 | 2,774 | 46.2% (45.0 to 47.5) |
| 2 Jan | **Six new 200M copies with a longer planning horizon (discount 0.995 instead of 0.99)** | none | development | 6 x 1,000 | **3,173** | **52.9% (51.6 to 54.1)** |
| 2 Jan | **Same six copies** | none | held-out | 6 x 1,000 | **3,172** | **52.9% (51.6 to 54.1)** |

The December rows are in [data/v3](../data/v3/v3_dev_eval.csv) and [data/jackdaw_1.3.0](../data/jackdaw_1.3.0/v3_dev_eval.csv). The October and November agents are in the [project log](project_log.md).

**What you can and can't compare**

- The deals changed between November and December, so "about 1% to about 53%" is fair but "40 times better" is not.
- The simulator changed version several times, including between the 13.6% and 5.5% rows. That drop is therefore not a clean measure of the joker script's value.
- Training length explains much of the gain. One recipe scored 4.5%, 11.7% and 22.1% at 30M, 60M and 100M steps.
- More than 20 recipes were scored on the same development deals. The best of many is biased upward. The first held-out block has now scored five of them; a second block is still unused.
- The most repeated result is the 100M-step recipe: 15 trained copies across trainer variants won 3,313 of 15,000 games (22.1%, standard deviation between copies 1.7 points). Some training seeds repeat across those variants.

## What went wrong, and what it taught me

1. **The agent learned to do nothing.** Under the simulator's default reward, stalling cost less than losing. In one traced game the first agent sorted its hand 396 times until the step limit. I masked idle actions and rewrote the reward.
2. **A metric misled me.** The library's `rounds_beaten` counted rounds *reached*, so a score of 1.0 meant nothing had been beaten. Progress is now computed from the game state.
3. **A lucky seed looked like progress.** The first agent that learned anything beat 2.06 blinds per game. Three more copies of the same recipe beat 0.79, 0.66 and 0.43. Every recipe now gets several copies.
4. **The first win was a bug.** The feature that scored candidate hands was changing the live game, so the agent trained and was tested in a corrupted game. With the bug fixed the win disappeared. I withdrew the claim and added a test that scores the same hand repeatedly.
5. **Hidden information leaked, twice.** Score previews used future random rolls and face-down cards. A later audit found seven more channels, such as discard estimates drawn from the real deck order. The observation now passes through [one module](../scripts/public_view.py) that removes anything a player could not see.
6. **A reward loophole.** One voucher lowers the ante, and the old reward paid again for replayed blinds. Agents bought it in 902 of 3,000 games, which raised the blind count but not the wins. The reward now pays for each blind once.
7. **The agent farmed the exploration bonus.** The bonus ignored joker moves, so agents shuffled jokers endlessly: about 302 moves a game and 61 wins in 3,000. Weighting the bonus helped, and discounting each small move fixed it. The next 100M-step run won 31.7%.
8. **A silent NaN.** One copy broke at 22.7M steps and trained on broken weights for another 7.3M. One cause was Metal's fast-math `tanh`, which returns NaN for large inputs. Training now stops at the first bad value, with 22 regression tests.
9. **A richer network was much worse.** An entity-based design won 80 of 3,000 games against 408 for the simpler network on the same deals, so I dropped it.
10. **Entropy decay is a trade-off.** With slow decay, two of three copies almost never moved jokers. Fast decay fixed that in all six copies, but the policy became nearly deterministic and 300M steps scored no better than 200M. That is my reading of the logs, not an isolated test.
11. **Average entropy can hide a vanishing action.** Lowering starting entropy from 0.030 to 0.020 left two of three copies nearly unable to sell jokers early. One recovered around 57M steps and reached 33.0%; the other made one shop sale across 1,000 games, finished at 12.8%, and separately developed late losing-blind joker stalling. The automatic gate halted the run before 300M.
12. **Higher mid/late entropy alone does not break the ~40% ceiling.** Forking from `ent100_200m`'s three healthy 50M checkpoints and decaying `ent_coef` gently from `0.0175` to `0.005` over 50M–200M kept all three copies healthy (3/3 selling, 3/3 active shop reordering, near-zero losing-blind stalling, `H@150M = 0.554`) and scored **38.33%** (−1.57 pp vs `ent100_200m`'s 39.90%, Welch `p = 0.47`). All nine healthy 200M–300M SiLU joker-move copies across three runs now cluster tightly at 38.1%–39.9%, showing that further entropy-schedule tweaks have hit diminishing returns.
13. **Decoupling the joker-move entropy penalty kept 3/3 copies healthy but did not reproduce 46.3%.** Holding `--jm-ent-move 0.015` flat while decaying `ent_coef` from `0.030 → 0.005` over 200M gave 3/3 active movers (`2.62–6.77` moves/g), 3/3 healthy sellers (`4,211–4,425` strict shop sales/1k), low average losing-blind overhead (`0.0924` extra steps/lost blind), and a tight `1.18 pp` copy spread — scoring **36.17%** (`s1` 34.8% / `s2` 36.9% / `s3` 36.8%; `−3.73 pp` vs `ent100_200m`, 1k-deal sign `p = 6.0e-4`, Welch `p = 0.115`). Across four entropy-schedule recipes (12 healthy copies), none beat `39.90%`, while `73.8%–76.4%` of remaining losses occur in Antes 6–8; next step is scaling network capacity beyond `[128, 128]`.
14. **Doubling network width under the unchanged LR schedule regressed sharply.** Widening `V3Policy` trunks (`[128, 128] → [256, 256]`) and all four row heads (`64 → 128`, `4,487,941` vs `2,179,141` parameters, `2.06×`) on top of `ent100_200m` with the same `3e-4 → 3e-5` learning rate dropped pooled `V3_DEV` win rate to **26.60%** (`s1` 23.1% / `s2` 24.4% / `s3` 32.3%; `−13.30 pp` vs `ent100_200m`, 1k-deal sign `p = 4.4e-32`, Welch `p = 0.026`; gate `FAIL`). Two copies stayed infrequent movers while PPO policy updates ran `2.33×` larger in mean `approx_kl` (`0.0410` vs `0.0176`) and `1.54×` higher in `clip_fraction` across 50M–150M, digging the full `−13.47 pp` deficit by 100M. Next pivot: **Two-Step Tarot / Spectral Targeting** (`arm T`) on the proven `(128, 64)` `ent100_200m` backbone.
15. **Two-step Tarot/Spectral targeting (`--tarot-steps`, `arm T`) unlocked `9.29×` more Arcana packs and tied the `~40%` record across both `V3_DEV` and `V3_CONF_1`.** Adding two-step targeting for all 21 targeting consumables (`+2,080` params, `2,181,221` vs `2,179,141`) on top of `ent100_200m` jumped Arcana packs **`9.29×`** (`0.505` vs `0.054/g`), Spectral packs **`1.86×`** (`0.163` vs `0.087/g`), and Tarot/Spectral pack picks **`3.17×`** (`2,605` vs `822`), scoring **39.77%** `V3_DEV` (`s1` 40.7% / `s2` 39.1% / `s3` 39.5%, SD `0.83 pp`; `−0.13 pp` vs `ent100_200m`, Welch `p = 0.939`; `PASS_HEALTHY`) and **37.97%** on unseen `V3_CONF_1` (`s1` 37.0% / `s2` 38.1% / `s3` 38.8%, SD `0.91 pp`; `−0.13 pp` vs `ent100_200m`'s `38.10%`, Welch `p = 0.880`). Targeting volume stayed sparse (`0.258/g`; `6` held uses vs `344` targeting sales) and `75.26%` of losses remained in Antes 6–8. Next lever: **Hand Card Moves (`MoveCard`)** on `(128, 64)`.
16. **From-scratch hand-card reordering (`--hand-moves`, `MoveCard`) ran cleanly (`36.57%` `V3_DEV`, `PASS_HEALTHY`), but `MoveCard` was rarely used for scoring (`0` score-improved plays).** Adding factorized `MoveCard -> From -> To` (`+22,977` params, zero-init `hmove_out`, Rule (d) loop guard + `max(4, cards+2)` cap, combined `H_eff`, `0.997/0.95` substep discount) on top of `ent100_200m` trained in `157 min` (`0` eval integrity errors across `9,000` `V3_DEV` games) and scored **36.57%** `V3_DEV` (`s1` 34.4% / `s2` 35.5% / `s3` 39.8%, SD `2.85 pp`; `−3.33 pp` vs `ent100_200m`, 1k-deal CI `[−5.24, −1.42]` pp; `V3_CONF_1`/`V3_CONF_2` untouched). Under `ent_coef 0.030 -> 0.005` + `H_eff` (`0–30M` mean hand entropy `3.66–3.78` nats vs `0.77–0.78` in shop), `diag/p_hand_move` fell from `1.3e-3–2.8e-3` to `1.4e-11–1.3e-8` by `31M`; despite transient late spikes (`s2` `0.0407` at `150M`, `s1` `0.0287` at `177M`), at `200M` `67/68` hand moves occurred in `PackOpening` (`0` plays after move). Next: warm-start `MoveCard` from `ent100_200m` (`ent_coef = 0.005`) so hand reordering is tested while active on late-game combo boards.
17. **Three moves together only worked with a smaller network.** Joker, Tarot and hand-card moves in one agent first scored 32.0% and 34.1%, below the single-move agents. The first of these had a gradient bug, and the second pushed confident moves down. Dropping 11,520 unused inputs, giving each held joker its own small embedding and making the push one-sided gave 44.8%. Four things changed at once, so I can't say which one did it.
18. **300M steps gave no clear gain, again.** Two copies reached 43.3% and 47.2%. The third stopped selling jokers in the first few million steps and won 24.1%. A longer run also stretches the learning-rate schedule, so this does not show that extra steps are useless.
19. **A push towards selling rescued the stuck copy, once.** On that copy's training seed it lifted 5.2% to between 16.9% and 18.5% at 50M steps. On three new copies at 200M it scored 43.2%, no better than without it. It looks like insurance against a bad copy, on the evidence of one seed.
20. **Doubling the width lost again.** At 50M of a 300M schedule the wide network won 7.2% and 12.0%, against 18.5% and 17.3% for the narrow one. Halving its learning rate helped one copy and not the other. No wide network has finished a tuned schedule, so its limit is still unknown.
21. **Training longer at the final, small learning rate gave little.** Six finished copies went from 44.0% to 45.2% with 50M more steps. The gain of 1.2 points (95% interval across copies -1.8 to +4.1) was under the 2 points I had set beforehand, so I count this recipe as levelled off.
22. **The agent passes on jokers it could buy.** In Antes 1 to 5 the champion takes 42.7% of the multiplying jokers it can afford. It almost never pays for Blueprint, whose effect depends on its neighbour and is invisible in the network's inputs. Whether buying more would win more is not tested.
23. **Halving the starting learning rate did not help.** Six new copies averaged 38.1% against 44.0%. The 95% interval across copies, -14.7 to +2.9 points, leaves out the 4-point gain I had set as the bar. It includes zero, so I can't call the lower rate worse. Over half of the gap is one copy that never learned to sell jokers, a failure I had seen once before at the old rate.
24. **Showing the agent what Blueprint and Brainstorm would copy changed nothing I could measure.** Six trained copies got the facts and 50M more steps. They bought these jokers no more often (25% against 31% of the affordable ones) and placed them no better. An affordable one turns up by Ante 5 in only about 14% of games, so I expect about 1.4 points at most from using them well. Fresh copies might still learn it; I have not tested that.
25. **Planning further ahead was worth about 9 points.** I raised the discount from 0.99 to 0.995, so a win 78 decisions away counts 68% instead of 46%. Six new copies averaged 52.9% against 44.0% (difference +8.9, 95% interval across copies +5.7 to +12.1), and the worst of them beat the best older copy. They skip fewer than half as many blinds and open almost twice as many packs. I had settled on 0.99 in mid-December after one short test that changed two settings at once, and left it there for more than fifteen campaigns. A default that was never tested alone deserves a proper test early. On held-out deals the same six copies won 52.9% again.

## Training speed

Three copies training together on one Apple M5 Pro laptop (15 CPU cores, 16-core GPU, 24 GB).

| What | Before | After | How it was measured |
|---|---|---|---|
| Whole training runs, 32-bit arithmetic | about 2,250 steps/s | 46,800 steps/s | full runs; the engine version and joker script also changed |
| Rust environment, one thread | 4,358 steps/s | 43,491 steps/s | simulator only, identical results over 25,000 steps |
| Rust environment called from Python, 4 threads | 7,617 steps/s | 64,929 steps/s | 8 environments |

A later version reached 89,800 steps/s with 16-bit matrix multiplication and an approximate `tanh`. Three copies each at 100M steps won 22.1% (baseline), 22.3% (16-bit) and 21.7% (both). With three copies a small loss can't be ruled out.

## How a result is judged

- Each recipe trains at least three copies, and each plays the same 1,000 deals, always taking its most probable action.
- Goals and stop rules are written down before the run.
- Comparisons are paired by deal, and also tested between copies, because treating the copies as fixed overstates certainty.
- The evaluator records model, engine and code hashes, and counts truncated games, dead ends and illegal actions. All were zero for the headline result.
