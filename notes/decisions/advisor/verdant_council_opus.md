# Verdant Leaf council: Opus 5.5 seat (19 Dec 2026)

This is a read-only review of `notes/decisions/advisor/verdant_council_brief.md` at worktree head `a81b4ef1`. Paths are
relative to the worktree. `jd_src/` is the pinned jackdaw clone named in the brief. HEAD moved to `299a263a` during the
review, but `git diff --stat a81b4ef1 HEAD -- scripts native` is empty, so the teacher I ran is the one reviewed.

## Facts checked first

- Verdant Leaf debuffs every card outside the joker area while it is not disabled (`jd_src/crates/jackdaw-core/src/blind.rs:250-252`).
  Selling a joker queues `blind_disable` (`jd_src/crates/jackdaw-core/src/shop.rs:340-349`). A debuffed card scores no
  chips and no enhancement, edition or seal, and triggers no per-card joker. The scoring loop skips debuffed cards
  (`jd_src/crates/jackdaw-core/src/scoring.rs:285-287`, :458-466). The hand type still counts, so +Mult and ×Mult
  jokers that pay on the hand type keep paying.
- Verdant Leaf is a showdown boss, so it appears only as Ante 8's boss. Beating it wins the run, and every row in
  `verdant_branch.json` has target 100,000 (Ante 8 base 50,000 × 2, `scripts/bu_teacher.py:187`). **A sale costs nothing
  after this blind.** That makes the keep-or-sell choice a short, self-contained decision.
- SellJoker is legal at every hand-play decision (`jd_src/crates/jackdaw-env/src/mask.rs:193-212`, the
  `sell_jokers` call at :209). The native table drops it only in round_eval (`native/crates/balatro_native/src/table.rs:300`).
- The 37-game counts in the brief match `verdant_branch.json`: never 22, if_needed 17, judge 25, always 13. The
  discordant pairs (games where one rule won and the other lost) are judge vs always 12-0, vs if_needed 8-0, and vs
  never 4-1.
- The A2 figure is a loss rate. The swarm brief lists Verdant Leaf among "Ante 5–8 Per-Boss Loss Rates" as 42.3%
  (80/189) (`bu_swarm_brief.md:329-334`). So A2 **cleared about 58% (109/189)** of its Verdant Leaf blinds, almost
  always without selling. A cross-check confirms the reading: A2's clears at the five showdown bosses (Violet Vessel
  29, Amber Acorn 59, Crimson Heart 91, Verdant Leaf 109, Cerulean Bell 120; `bu_swarm_brief.md:330-335`) add up to
  408, which is A2's win count (`AGENTS.md`, 408 of 3,000). On the teacher's boards never-sell cleared 22/37 = 59%
  (fresh deals: 64/120 = 53%). "78/80 no-sell" counts only the losses and says nothing about whether a sale would have
  saved them.

## Q1. Is "judge" sound as an offline labelling rule?

**Verdict: sound, and it replicates on fresh games. One fix is worth making, plus one reproducibility fix.** I tried to
break it five ways. Two attempts found real flaws, both small and both fixable inside the offline teacher. The other
three failed.

### Out-of-sample replay (new evidence)

The 37-game test chose judge on the same games it was scored on. So I ran teacher v8 on 6,000 fresh scratch deals
(1452000-1457999; 226 wins, 3.8%; 0 dead ends, 0 truncations). I then replayed every game that reached Ante 8 to its
first hand on an active Verdant Leaf and finished it under each rule, paired by game. The script is like
`verdant_branch.py`, except that it replays every Ante 8 game, so wins kept without a sale are not dropped. 120 games
met Verdant Leaf.

| Rule | Wins of 120 | Against judge (judge better - worse) | Exact sign test, two-sided |
|---|---|---|---|
| judge | **76** | | |
| never sell | 64 | 18-6 | p = 0.023 |
| sell if menu × hands left < 1 (if_needed) | 65 | 18-7 | p = 0.043 |
| always sell one joker | 43 | 40-7 | p < 0.001 |
| judge only at the first hand of the blind (probe) | 74 | 2-0 | p = 0.5 |
| judge only when keep × hands left cannot reach the target (probe) | 73 | 3-0 | p = 0.25 |

So the brief's 4-1 against never (p = 0.375 on 37 games) is no longer "too few to separate". On fresh deals judge
beats never-sell by 12 of 120 Verdant blinds, 10 points of clear rate. Judge sold in 87 of the 120 games, so
"keep the jokers" in the write-up is the wrong summary. Judge usually sells, and it beats "always" because it picks
**which** joker to sell from the board. It beats "never" because a debuffed hand usually scores less than the same hand
with one weak joker gone.

### Attempts to refute it

1. **Comparing only the current hand.** Partly refuted, and this is the main flaw. Some jokers are worth nothing on
   the current hand but a lot later. **Card Sharp** gives ×3 only when the hand type was already played this round
   (`jd_src/crates/jackdaw-core/src/joker/batch_b.rs:145`). On the first hand it adds nothing, so the scratch board says
   selling it is free. Card Sharp was judge's most-sold joker: 19 of 87 sales. In 5 of the 10 games that judge lost and
   another rule won, judge had sold Card Sharp (deals 1452004, 1452170, 1455812, 1456013, 1457887). Mr. Bones
   (saves a lost round, `joker/batch_d.rs:803`) has the same problem (deal 1456259).
   A variant `judge_x`, which never offers Card Sharp or Mr. Bones for sale and otherwise is judge, won **80 of 120 vs
   76** (5-1). That is in-sample: I picked those two jokers by looking at these games. On a holdout (teacher v8 on the
   last scratch deals, 1458000-1459999: 2,000 games, 72 wins, 28 Verdant Leaf games) judge_x won 20 and judge 18
   (2-0, p = 0.5). The direction held, but 28 games cannot confirm it. On the holdout judge itself beat never 5-2
   (18 vs 15). Pooled over the 148 fresh games, judge vs never is 23-8 (p ≈ 0.01).
   The rest of the "current hand only" worry does not hold. The game ends after this blind, so a sale has no
   long-term cost. Re-judging at every hand is slightly better than judging once (2-0). Gating sales on "keep cannot
   reach the target" is slightly worse (0-3). My guess is that best hand × hands left overestimates the hands still to
   come.
2. **The scratch board vs the real sale.** Mostly faithful, with one exception. At the first Verdant decision of all
   120 games I sold each joker for real and read the live menu right after, then compared it with
   `Scorer.best_now(snap, i)` (`scripts/bu_teacher.py:359-372`).
   - Keep matched exactly (within 0.001 of the need) in 116 of 120 states; 513 of 601 sales matched.
   - **Every keep mismatch is a hand of more than 8 cards** (9 of the 120 states). There the action table keeps a random
     218 of the play combos (`native/crates/balatro_native/src/table.rs:207-211`, `CARD_COMBO_BUDGET` at :34). The
     scratch env's table RNG carries over from earlier injections, so `best_now` is **not a function of the snapshot**.
     Same board, same joker dropped (deal 1456904, Hologram): 0.092, 0.320, 0.263 or 0.085 of the need, depending
     on call order. It also explains the 2 of 120 games where the branch did not reproduce teacher v8's own result
     (1456904 with 9 cards, 1455973 with 11). A whole teacher game *is* reproducible from its deal: `bu_teacher_run`
     builds a fresh `Scorer` for each deal and resets its env with seed 1 (`scripts/bu_teacher_run.py:100-101`,
     `bu_teacher.py:318-322`). Rerunning deal 1455973 gave the same actions and the same final state hash. What is not
     reproducible is a mid-game branch with a fresh Scorer, or any label in a >8-card state if the call history
     changes. In those 9 states judge's labels are partly random. Judge still beat never 3-0 there, so the damage is
     small.
   - The committed row 1451196 (judge sold at a live menu of 1.129 and landed at 0.931) is outside my deal range, so I
     could not replay it. In the fresh games judge sold 3 times with a live keep of 1.0 or more (1457380, 1453085,
     1456691, all with 8 or fewer cards). Each time the live menu rose after the sale, as predicted. Row 1451196 is
     therefore unexplained. The >8-card noise is a plausible cause, but I have not checked it. That game was won anyway.
   - Selling **Stuntman** draws 2 cards at once (`jd_src/crates/jackdaw-core/src/cards.rs:196` and :483-497), which
     `best_now` leaves out. 19 of 43 live Stuntman sales scored more than the scratch estimate. But this changes
     nothing. A version that values the Stuntman sale as the mean over 8 random 2-card draws from the public unseen
     pool never sold Stuntman in 120 decisions and had the same outcome as judge in all 43 Stuntman games (0-0).
     "Sell Stuntman first" lost to judge 0-21.
   - In the 111 states with at most 8 cards, keep matched in all 111. Of the 511 non-Stuntman sales, 38 scored more
     live than on the scratch board, by at most 0.04 of the need, and every one was on a board with Bull or
     Bootstraps. A sale pays its sell value (`jd_src/crates/jackdaw-core/src/shop.rs:345`), and those two jokers grow with money. Swashbuckler (20
     sales) matched every time: it is recomputed from the board every frame (`cards.rs:428-436`). These gaps are small
     and all favour selling, so judge is slightly too cautious there.
3. **Which joker it sells.** The highest scratch score after the sale is the right choice when the game ends this
   blind, apart from the Card Sharp / Mr. Bones blind spot in point 1.
4. **Hidden information.** None used. `best_now` injects a copy of the live snapshot, deck order and RNG included, into a
   scratch env, but it reads only `obs["menu"]` (`bu_teacher.py:370-372`). That is the low-bound score of each play
   (`menus.rs:109`), built on roll-bound boards (`native/crates/balatro_native/src/bounds.rs:16-17`), so chance effects
   take their low value whatever the RNG holds. Scoring a play draws no card, so deck order never enters. The only
   randomness that leaks in is the table-subsample RNG from point 2. It is not game information, only noise.
   (`Scorer.best` for the shop reads the same scratch env, so it has the same >8-card noise.)
5. **The paired test.** The 37-game result was in-sample and underpowered: 4-1, p = 0.375. Judge has no tuned threshold,
   so there was little room to overfit, and the fresh 120 games confirm it. Two limits remain. These are the
   teacher's own boards: 43 of 120 hold Stuntman, and Card Sharp and Swashbuckler are common. And "wins" here means
   clearing Verdant Leaf from the first hand of the blind, so a PPO agent's boards could weigh the rules differently.

**Proposed rule:** judge_x (judge with Card Sharp and Mr. Bones never offered for sale), plus a fixed table RNG in the
scratch env (reseed it before each injection). Reseeding makes the labels repeatable. It does not make them match the
live menu in >8-card states, since both see only a random 218 of the combos (deal 1455973: fresh-Scorer keep 0.54 of
the need, live 0.17). Scoring every combo in the scratch env would fix both. The evidence for judge_x is +4 in-sample and +2 on a small holdout,
so treat it as likely, not proven. Both changes are teacher-only and change no observation. The general form of the fix is "a joker whose effect depends on what was already played this round is
valued as if that condition will be met". I name only the two jokers the data showed.

**Strongest argument against my verdict.** Judge uses a counterfactual (the menu after a sale) that the network cannot
see (Q2). A behaviour-cloned network can match judge's labels only to the extent that obs v3 predicts them. In the
states where it can't, BC teaches a noisy "sometimes sell". Judge is a sound rule for **playing**, and as a **label**
it is only as good as the network's ability to imitate it.

## Q2. Can PPO learn keep-or-sell with no script, on untouched obs v3?

**Verdict: yes, in principle. Nothing needs to change now.** The network can tell that Verdant Leaf is active and
what keeping costs, and SellJoker is legal. What it cannot see is the score after a sale. It would have to learn that
from outcomes, in a state that is rare and where the payoff is small. I expect it to settle on "never sell", as A2 did,
and to learn "which joker to sell" poorly if at all. Against the best public rule that costs about 0.6 win points (Q1,
Q3).

What the network sees in this state:

| Signal | Where | Notes |
|---|---|---|
| The boss is Verdant Leaf | `v3[24]` (the ante's boss) and `v3[28+24]` (the live boss in hand play), `native/crates/balatro_native/src/public.rs:890-898`, `BOSS_KEYS` at :647-652 | The live-boss bit stays on after a sale, because the code does not check `disabled` |
| The blind is disabled (after a sale) | `global[123]`, `jd_src/crates/jackdaw-env/src/observation.rs:790` | Flips to 1 when a joker is sold |
| Every hand card is debuffed | `global[232]` = debuffed share of the hand (`observation.rs:910-917`), and each hand-card row's debuff flag, columns 6 and 9 (`observation.rs:963-965`) | Under Verdant Leaf the share is 1.0. Other bosses debuff a subset, so this is close to unique |
| What keeping scores | `obs["menu"]`, the low-bound score of each play over the chips still needed (`native/crates/balatro_native/src/menus.rs:109`) | Already scores the debuffed cards: a debuffed card adds no chips and triggers nothing |
| The jokers | joker rows: id as one scalar `center_id / NUM_CENTER_KEYS` (`observation.rs:591-592, 1018`), sell value, +Mult, ×Mult and +Chips numbers (`observation.rs:1025, 1037-1039`) | See below on the scalar id |
| Hands and discards left, chips still needed | `global` (hands `[13]`, discards `[14]`, `scripts/slot_head.py:39`) and the menu's denominator | |

What it cannot see:

- **The score after a sale.** No observation holds the menu of a board with joker *i* removed and the debuff lifted.
  The teacher's `Scorer.best_now(snap, drop)` builds exactly that board (`scripts/bu_teacher.py:359-372`). That is a
  counterfactual computed from public information. A human can compute it in their head, but obs v3 does not hand it
  to the network.
- **Which jokers pay per card.** The actor's trunk flattens the joker rows (`scripts/v3_policy.py:101-111`), so in
  hand play the actor sees joker identity only as one scalar id (`observation.rs:591-592`). Only the critic
  (`v3_policy.py:145-147`) and the shop head, which runs in shop and pack phases only (`scripts/shop_head.py:3-4`),
  embed joker keys. To value a sale, the actor has to tell jokers that pay per scoring card (Scholar, the suit jokers,
  Photograph, Fibonacci, Hack), which the debuff switches off, from jokers that pay on the hand type, which keep
  paying. It has only that scalar and the mult/chips numbers to go on. A [128,128] MLP can do this only roughly. Judge
  itself gets Card Sharp wrong (Q1), so this is hard even with the full counterfactual.

How the decision is scored in hand play. A SellJoker logit gets no menu bias and no slot term: the slot head scores
only play and discard slots (`scripts/slot_head.py:7-17`). So the logit is the plain `action_net(latent)` at that table
index. Its table position comes after every PlayHand and Discard combo (`native/crates/balatro_native/src/table.rs:274`
loops over types in order, SellJoker is type 9, `jd_src/crates/jackdaw-env/src/action.rs:35`). With 8 cards and
discards left, joker *j* is index 436+*j*. I printed the live table on fresh Verdant states: 436+*j* with 8 cards
and discards left, 124+*j* with 6 cards (Stuntman) and discards left, 62+*j* with 6 cards and none left. The same
output unit therefore means different actions in different states. The network can learn that, but it makes a rare
action harder to learn.

How often the state occurs. A2 met Verdant Leaf 189 times in 3,000 V3_DEV games, 6.3% of games
(`bu_swarm_brief.md:334`). A from-scratch run meets it far less often early on, because it seldom reaches Ante 8.
Within one meeting there are 1-6 hand decisions. At each, SellJoker competes with hundreds of legal plays and discards.
In every other blind a mid-round sale only loses value. So I expect the policy to learn early to push SellJoker logits
down everywhere in hand play (a prediction, not measured).

Credit assignment is not the problem. The outcome arrives within a few steps: the v3 reward pays +25 for the win
(`native/crates/balatro_native/src/obscompat.rs:90-92`), and the No-AO recipe uses gamma 0.99
(`tests/test_v3_trainer.py:259-268, 296`). The problem is the size of the signal. On fresh teacher boards the best
public rule clears Verdant Leaf about 10 points more often than never-sell (12 of 120, Q1). At A2's 6.3% encounter rate
that is about 0.10 × 6.3% ≈ 0.6 win points. A policy gradient that small, on an action the network suppresses everywhere else, will
take a long time to show up.

**Should anything change?**
- **No script.** A rule that sells for the network would break "the network learns everything" (`AGENTS.md`).
- **An information-only change is possible, and it is the owner's call.** One example: a per-joker "menu after selling
  this joker" channel, computed the way `best_now` does it. That adds information, not behaviour, so it is not a
  script. It still changes obs v3, which breaks the frozen Metal/AMX trainer (`bu_swarm_brief.md:43`). The expected
  gain is about 0.6 win points, so I would not spend that cost on Verdant Leaf alone. If obs v3.2 is ever built for
  other reasons, this channel and a hand-play joker-key embedding could go in with it.
- **Readout metric.** Report the Verdant Leaf **clear rate** in the Path 2 readout, not the "sell rate" the swarm brief
  proposes (`bu_swarm_brief.md:84`). A low sell rate is often correct.

**Strongest argument against my answer.** The owner wants the network to learn this judgement, and I am predicting it
mostly won't: it will learn "never sell", because the gain is too small to pull the policy away from that. If the
owner counts that as a failure to learn, then only extra information (the per-joker channel) or behaviour cloning on
judge's labels would teach it. BC on judge labels is allowed, since the teacher is offline. That is an argument for
Path 2 rather than against it.

## Q3. Does this change the Path 2 recommendation (option A: a pure-PPO control first)?

**Verdict: no. Run the pure-PPO control first, as recommended. Change one readout metric.** The owner has since chosen
option A, and the No-AO control is training tonight (`notes/decisions/v3/decisions.md`, rows of 19 Dec 04:15-04:45 SGT).
Nothing here argues for stopping it. Add the Verdant Leaf numbers below to its V3_DEV readout.

- **The stake is small.** On fresh deals the best public rule clears Verdant Leaf about 10 points more often than
  never-sell (Q1). A2 met Verdant Leaf in 6.3% of games (`bu_swarm_brief.md:334`), so judge's gain is worth roughly
  0.1 × 6.3% ≈ **0.6 win points**. That is not a ceiling. On 86 of the 120 fresh games at least one of the four rules
  wins, against 64 for never-sell, so a perfect keep-or-sell judgement is worth at least about 0.18 × 6.3% ≈ 1.2 win
  points. That is still small. Violet Vessel, with 86.8% losses (190/219), is a far bigger showdown
  problem (`bu_swarm_brief.md:330`). Verdant Leaf is no reason to reorder the plan.
- **The control measures exactly this.** A from-scratch PPO run will show whether the network learns to keep, to sell,
  or never meets the state. Report for each training seed: Verdant encounters, **clear rate**, sale rate, and which
  joker it sold. Do not use "Verdant Leaf sell rate" as a success metric (`bu_swarm_brief.md:84`): never-sell is a
  reasonable policy (64 of 120), and A2 already clears about 58% that way.
- **The swarm brief's reading of A2 is wrong, and that weakens one of Path 2's arguments.** "Failed to sell on 78/80
  Verdant Leaf losses" was listed as evidence that A2 saw the state and "ignored/misused" it (`bu_swarm_brief.md:50,
  56`). A2's clear rate is close to the teacher's never-sell rate (58% vs 53-59%). The case for BC rests on other habits
  (packs, skips, ×Mult); Verdant Leaf adds little to it.
- **If Path 2 goes ahead later,** label Verdant Leaf with judge_x and a reseeded scratch RNG. Report the BC clone's Verdant clear rate beside the teacher's, to see whether obs v3 lets it imitate a
  counterfactual it cannot see (Q2).
- No teacher work is needed before the control. Judge already beats the other rules, and the fixes in Q1 are worth a
  fraction of a win point.

**Strongest argument against my answer.** Verdant Leaf is the clearest case of a decision PPO will find hard: a rare
state, an action it suppresses everywhere else, and a value it cannot see. If the owner's goal is "the network learns
this judgement", Path 2 (BC from judge labels) is the only route on obs v3, and it might be worth starting BC sooner.
My reply: the control still has to come first, because only it can show whether PPO alone learns the judgement. It
costs about 30 minutes of the night (`notes/decisions/advisor/bu_bc_ppo_decision_brief.md:42-43`).

## How to reproduce (all outside the repository; nothing in the worktree was changed except this file)

Scripts are in the session scratchpad,
`/private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-bu-bc-ppo-b6bd0b73050c69e1/2e1d2060-ccf1-4e1f-ac8d-2d4001408133/scratchpad/`.
Outputs are in `/tmp/verdant_opus/`. Only scratch deals 1452000-1459999 were played, and no trained network. These
diagnostics used 2 cores for about 70 minutes, overlapping the No-AO control's night-1 training. If that night's
steps/s looks low, this is one cause.

- `scripts/bu_teacher_run.py --deals 1452000:1458000 --workers 2 --out /tmp/verdant_opus/teach_v8` (teacher v8, 1,575 s),
  and `--deals 1458000:1460000` into `teach_v8_hold`.
- `vb2.py WT games.jsonl`: branch every Ante 8 game at its first Verdant Leaf hand under six rules; per-joker scratch vs
  live sale (`vb2_*.json`, holdout `hvb2_*.json`).
- `det.py`: `best_now` on one snapshot in different call orders (the >8-card nondeterminism).
- `vb3.py`: the Stuntman probes (`vb3.json`). `vb4.py`: judge_x vs judge (`vb4_in.json`, `vb4_hold.json`).
  `idx.py`: SellJoker table indices. `hs.py`: hand sizes at the branch point.
