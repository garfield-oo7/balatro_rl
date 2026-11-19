# How the training process could raise the win rate: evidence and proposals

Read-only research, 19 Nov 2026. Repo `/home/lostcase/personal_projects/balatro_rl` at `221e5ee0e` (main).
Nothing was run, trained or edited. These are proposals for the owner's next questions round, not a plan.
None of them puts strategy into the reward.

Verdict words are the repo's own. **NO MEASURED READING (NMR) is not "no effect"**: it means the interval
contains zero. I keep the interval beside every verdict. Win counts are descriptive throughout the notebook
and are quoted here as such. Items I could not check are marked UNVERIFIED.

Sources used most: `site/lab_notebook.html` entries 42-63, `notes/decisions/handoff.md`,
`data/jackdaw_0.2.3/eval_summary.csv`, `notes/decisions/training_process_audit.md`,
`notes/decisions/rust_port/shop17/facts/diagnosis.md`, `notes/decisions/rust_port/shop19/facts/money.md`,
`notes/decisions/rust_port/round24/results/results.md`, `notes/design_ideas.md`, `02_research_survey.md`,
`05_recommended_roadmap.md`, `scripts/balatro_wrappers.py`, `scripts/shop_head.py`, `scripts/rust_shop_view.py`.

---

## 1. What has been tried

### 1a. Before the Rust engine (entries 7-42, shown briefly)

| Experiment | Idea | Outcome | Source |
|---|---|---|---|
| run01 | 1M steps, jackdaw reward | Reward hacking (stall); fixed with idle masks and own reward | entry 7-8 |
| run02-03 | More steps, more seeds | More steps helps on every seed; soft plateau; first result was a lucky copy | entries 12-13 |
| run04-06 | Full action table, hand summary, scored menu | Scored menu was the big hand-play gain (Ante 1 cleared on 91% of seeds) | entries 16-19 |
| run07 | Honest observation | No measured cost overall | entry 22 |
| Scripted shop C | Rule shop + run07 hands | +2.5 to +4.1 blinds; first wins; "the shop is the limiter" | entry 24 |
| run08 | Train with shop C in the loop | No measured difference | entry 27 |
| run09 | Wider network (256 256 ReLU), sharper menu | Neither changed blinds with shop C | entry 31; `notes/decisions/run09_preregistration.md:26` |
| run10 | Scored discards | No measured difference; changed which cards, not when it discards | entry 32 |
| teacher01, slot01, gapw01 | Clone the lookahead hand player | 1-2 blinds below run07 + C; agreement rose, blinds did not | entries 33-35 |
| ft01 | PPO fine-tune the clones | +0.46 +/- 0.36, lands on the same plateau; win rate about 1% | entry 36 |
| shop01, 01b, 01c | Clone shop C into a shop head | 0.76-1.21 below C | entries 39-41 |
| shop02 | PPO on the shop head, hands frozen | +2.8 blinds over the clone, passes C by 2.0; hoards cash late | entry 42 |

### 1b. Rust engine line, shop03 to Round 24

T = a trained change (new copies). R = a test-time rule on fixed copies (no training). F = facts only.

| Exp | Kind | Idea | Outcome (blinds per game, 95% CI) | Obs | Source |
|---|---|---|---|---|---|
| shop03 | T | +1M steps, hands unfrozen | **HELPS** +0.54 (+0.21, +0.86); hoarding got worse ($69 at Ante 5) | v1 | entry 43 |
| shop04c | T | Plain +1M continuation | **HELPS** +0.37 (+0.05, +0.68); wins 8 of 900 in every recipe | v1 | entry 44 |
| shop04s | T | Spectral nudge in training | NMR +0.10 (-0.17, +0.38); exposure worked, uptake did not | v1 | entry 44 |
| shop05 | R | Block "leave shop" while rich (AM) | NMR +0.03 (-0.14, +0.20); the money gets spent, blinds do not move | v1 | entry 45 |
| shop06 | R | Ban Popcorn / Ice Cream late | **HURTS** -0.29 (-0.40, -0.19) | v1 | entry 46 |
| shop07 | R | Joker-order rule AO; lookahead LH | **HELPS** AO +0.31 (+0.21, +0.42); LH +0.35 | v1 | entry 47 |
| shop08 | T | Agent reorders its own jokers, +1M | NMR -0.04 (-0.35, +0.27); a third of swaps undid the previous swap | v1 | entry 48 |
| shop09 | F/R | Hidden-information audit, obs v2 | Seven leaks fixed; re-evaluation -0.11 (-0.37, +0.16), escalated | v1 to v2 | entry 49 |
| shop10 | T | +1M on obs v2 | NMR -0.07 (-0.37, +0.24) vs own start; becomes the base | v2 | entry 50 |
| shop11 | R | LH v2 from Ante 5 + AO | **HELPS** +0.42 (+0.30, +0.54) | v2 | entry 51 |
| shop12 | T | LH v2 as hand-play teacher, +1M | NMR +0.10 (-0.21, +0.41); agreement +17 points | v2 | entry 52 |
| shop13 | T | Half of training games start at Ante 4+ | NMR +0.08 (-0.25, +0.42); late games were only about a quarter of the steps | v2 | entry 53 |
| shop14 | R | Owner's shop habits (OH) | NMR -0.169 (-0.338, +0.0003), all three copies down | v2 | entry 54 |
| shop15 | R | OH taken apart, four arms | All NMR (-0.023 to -0.076) | v2 | entry 55 |
| shop16 | R | Owner-fit xMult buy filter | NMR -0.046 (-0.186, +0.095) | v2 | entry 56 |
| shop17 | R+F | LH v2 headroom again, fresh deals; failure diagnosis | **HELPS** +0.380 panel, +0.382 fresh | v2 | entry 57 |
| shop18 | T | Teacher v2 (targets the network can see) | NMR +0.064 (-0.071, +0.199); two plain continuations differed by +0.252 | v2 | entry 58 |
| shop19 | T+R | Training-deal stream; copy spread; voucher rule | Stream NMR +0.039 (-0.109, +0.187); **copy spread 0.144**; voucher NMR -0.010 +/- 0.088 | v2 | entry 59 |
| shop20 | R | LH from Ante 4 | **HELPS** +0.160 (+0.084, +0.237) | v2 | entry 60 |
| shop21 | R | One score-checked joker swap per shop exit (R) | **HELPS** +0.340 (+0.254, +0.426) | v2 | entry 61 |
| shop22 | R | Swap rule scored against the coming boss | **STOPPED**, no verdict (24 of 450 games diverged, 45 needed) | v2 | entry 62 |
| Round 24 | F | Engine clear-chance from the shop | Predicts the boss outcome (AUC 0.975); one-joker trades raise it by 0.10+ before only 6.3% (3.5-13.0%) of Water/Needle/Wall fights: "little to act on" | v2 | entry 63 |

### 1c. Other sources

- `05_recommended_roadmap.md` section 6 lists known time-wasters: scaling the network before the environment is
  right, and expecting imitation of a heuristic teacher to exceed the teacher. Both match what the repo then measured.
- `02_research_survey.md` sections 0 and 4: every learned agent reports 0-3% wins on Red Deck; a 310M-step PPO
  hoarded cash; "the shop/economy is the hardest sub-problem"; imitation is capped by its teacher; decision-time
  search with small budgets is a recurring design.
- `notes/research/` holds only the Spectral card notes (`spectral_cards.md` and its review).
- `notes/decisions/training_process_audit.md` (19 Oct) listed design limits that were never tested: item 7
  (hyperparameters never tuned), item 8 (discount horizon shorter than the economy), item 13 (greedy is the
  primary metric for a policy trained to sample). Item 6 (width) was tested by run09.

---

## 2. Where the agent loses

All on the fixed shop13c copies with the joker-order rule unless stated.

- **Antes 5 and 6 end more than half of all games.** 18,000 fresh games of 18 copies: Antes 1-3 9.4%, Ante 4 13.8%,
  Ante 5 30.3%, Ante 6 25.4%, Ante 7 12.9%, Ante 8 6.2%, won 2.0% (entry 59).
- **Losses are at the Boss, on score.** 807 of 1,177 losses at a Boss, 307 at a Big blind. Boss loss rate by ante:
  0.14 / 0.32 / 0.44 / 0.51 / 0.68 for Antes 4-8 (`shop17/facts/diagnosis.md` section 1).
- **Close losses.** Median score reached is 0.76 of the target; 25% of losses reach 0.9 or more. Per hand the agent is
  short by a median factor of 1.32 (same file).
- **Unused discards.** 51% of losses end with at least one discard unused, 217 of 1,177 with all four (same file).
- **Worst bosses.** The Needle (one hand; observed/expected losses 2.50), The Wall (1.98), The Fish (1.38),
  The Mouth (1.31), The Water (1.29). Water, Needle and Wall end about two thirds of their Ante 5-6 fights (entry 63).
- **Idle money.** Median dollars at shop entry: $50 / $71 / $92 / $111 / $142 for Antes 4-8, against a $25 interest
  cap; the board is full at 90-97% of those visits (`shop19/facts/money.md` section 1). In the last three shops of
  a lost game the agent buys a median of one joker and rerolls twice (`diagnosis.md`).
- **Buying habits.** In Antes 4-7 it buys Ice Cream at 92% and Popcorn at 83% of affordable offers, Constellation 0 of
  45, Campfire 0 of 29, Baseball Card 2 of 33 (`notes/design_ideas.md`, citing `shop06_facts.md`). Blocking the fading
  jokers hurt, because it interrupted sell-then-buy swaps (entry 46).
- **Flat late hands.** Late games end with mostly Pair and High Card hands on a five-joker board (entry 46).
- **Hand play has measured headroom.** A scripted lookahead from Ante 4 adds about +0.38 and +0.16 (entries 57, 60).
- **What does not explain it:** rare-card exposure (entry 44), forced spending (entry 45), vouchers (entry 59), the
  owner's shop habits as rules (entries 54-56), a better one-joker trade selector (entry 63).

---

## 3. The pattern

1. **Every gain since shop04c is a hand-written rule at test time.** AO +0.31, LH +0.42 / +0.38, LH from Ante 4
   +0.16, R +0.34. The notebook says the same each time: "a scripted rule at test time, not a better network".
   Of the 21 passes from shop03 to Round 24, 13 are test-time rules or facts stages.
2. **No trained change has read HELPS on obs v2.** shop10, shop12, shop13, shop18 and the shop19 stream test are
   all NMR. The last trained HELPS results (shop03, shop04c) are on obs v1, which leaked hidden information.
3. **The reason is measurement power, not proof that training stopped working.** A trained comparison with three
   copies per arm reads to about +/-0.31-0.33. shop19 measured the spread between copies of one recipe at 0.144
   blinds, so three copies per arm detect about +0.33, and +0.15 needs about 15 copies per arm (40 at the upper
   end). Test-time rules read to about +/-0.1 because the same copy plays both arms. The project moved to what it
   could measure.
4. **Is the trained policy still improving? Slowly, and only descriptively.** Own-shop panel means along the plain
   line (my grouping of `data/jackdaw_0.2.3/eval_summary.csv`): shop04c on v2 14.04, shop10v 14.03, shop12c 14.13,
   shop13c 14.40, then the +1M continuations of shop13c: shop18c 14.29, shop18d 14.45, the 18 shop19 copies
   14.56-14.69. That is on the order of +0.1 to +0.2 per extra million steps. No pre-registered test covers it, the
   panel is reused, and the copies differ in training seed and deal stream.
5. **Training is now cheap; evaluation with the lookahead is not.** Three copies train +1M steps in about 21
   minutes side by side on the Mac (786-821 steps/s per lane; entries 50, 58). An AO game costs about 4-5 s; an LH
   game 62-74 s on the Mac and about 280 worker-seconds on Linux (entry 57, handoff). The whole lineage has about
   6-7M steps per copy (`shop13c_s1_manifest.json`: `timesteps 6005312`).
6. **Blinds moved, wins did not show.** Own-shop panel wins are 5-14 of 900 from shop02 to shop13c. The shop19 copies
   show 13-28 of 900 per trio on the reused panel and 2.0% on fresh deals. The reference stack LH2RAOa4 won 44 of
   1,350 (3.3%, descriptive, entry 61). A 300-deal panel cannot separate 1% from 2%.

---

## 4. Facts about the current recipe that bear on the proposals

- **Command** (entry 53): `--n-envs 5 --n-steps 512 --batch-size 1024 --n-epochs 10 --resume-lr 1e-4
  --resume-ent-coef 0.01`, gamma 0.99. One PPO update sees 2,560 steps, about 23 games at 106-116 steps per game.
  At a 2% win rate that is about one won game every two updates (my arithmetic).
- **Reward** (`scripts/balatro_wrappers.py:208-400`): +1 per blind beaten, +1 per new ante, +10 for the win, -1 for a
  loss, **-0.02 per agent step in every phase, shop steps included**. No strategy term.
- **Discount.** gamma 0.99 weights a reward 100 steps later at 0.37. `gae_lambda` is not an argument of
  `train_ppo_baseline.py`, so it is presumably SB3's default 0.95 (UNVERIFIED); gamma times lambda is then 0.94, and
  an action is credited directly for only about the next 17 steps (roughly two blinds). Beyond that, credit depends
  on the critic's estimate. The audit's item 8 called the horizon "shorter than the economy" and named gamma
  0.995-0.999 as an experiment with its own pre-registration. I found no run that tried it: the shop13c manifest
  still says gamma 0.99. (UNVERIFIED that no later run changed it; I checked the shop13 manifest, the shop10 and
  shop13 commands, and grepped the plans.)
- **The step cost has a job.** The wrapper's own note says -0.02 per step exists "so that an infinite stall
  (discounted sum = -2 at gamma 0.99) is strictly worse than losing" (-1), and a truncated game gets 0, not the loss
  (`scripts/balatro_wrappers.py:7-9`, `r_truncation`).
- **Network.** A flat 3,875-number observation into a Tanh MLP of 64 and 64 units, plus the scored-menu, slot and
  shop heads (`scripts/shop_head.py` docstring: "the actor's latent (64)", "the trunk's input is the base's (3875)").
  The manifest's `net_arch: None` means SB3 defaults. run09 tested 256 256 ReLU at Level 2 with shop C and saw no
  change; that was before the agent ran its own shop.
- **Joker identity.** jackdaw's joker row (15 numbers) carries identity as **one scalar**: the joker's index in the
  sorted key list divided by the number of keys (jackdaw `env/observation.py:15` and `:79-81`, read in
  `~/.cache/jdvenvs/py-rust023`; the same formula in `scripts/rust_shop_view.py:141` and native `shop.rs:435`). The
  same row also carries the joker's live mult, xMult, chips and "extra" values, its edition and its position, so the
  trunk and critic can read a board's current numbers; what they lack is a usable identity (which joker scales,
  fades or copies a neighbour). Only the shop head has a learned 8-number embedding per joker
  (`scripts/shop_head.py:89`). Hand play is further helped by the scored menu's engine-computed scores.
  PARTLY VERIFIED: I did not read the native v2 code that fills `obs["joker"]` for the trunk; I rely on the
  compatibility layer's stated design (same values as jackdaw's encoder).
- **Critic.** Explained variance 0.83-0.87 at shop03 (`first_campaign/results/training_diagnostics.txt`). Entropy and
  critic curves are not in the committed record for shop10 onward (entry 50).
- **What the shop head already sees:** money above the interest floor and the interest bracket (entry 43's
  correction). Do not propose those again.

---

## 5. Proposals

Ordered by my view of value over cost. Every hypothesis ends in the win rate by the same route: more Ante 5-6
bosses cleared puts more games in Antes 7-8, where the wins are.

### P1. Make trained comparisons readable: 15 or more copies per arm, fresh deals, a win panel

- **Hypothesis.** The training process has not been shown to be stuck; it has been unreadable. With enough copies
  the project can again tell which training changes help, and that is the precondition for every proposal below.
- **Evidence.** shop19: copy spread 0.144, about 15 copies per arm for +0.15, three copies detect about +0.33
  (entry 59). shop18: two plain continuations differed by +0.252 (entry 58). shop12 and shop13 were forecast NMR before
  the data (entries 52, 53); shop10's expected gain did not show (entry 50).
- **Cost.** Training is the cheap part: 15 copies per arm, two arms, is ten waves of three lanes at about 21
  minutes, about 3.5 hours on the Mac. Evaluation with AO: shop19 played 24,000 fresh games in under 3 hours at 12
  workers. Disk: `--keep-ckpt 2` per copy.
- **Risk.** The Mac power rule; a habit of running three copies returns. shop19's budget is an approximation for one
  parent and one block.
- **Measurement.** Trained copy as the unit. Primary: mean blinds on a fresh 1,000-deal block per copy, AO on,
  difference of arm means with the between-copy interval. Wins: a win panel of about 3,000 deals per copy
  (`scripts/export_win_panel.py`, used in shop04). The reused 300-deal panel stays as the paired record row. My
  arithmetic: separating a 2% from a 3% win rate needs about 4,000 games per arm for deal noise alone, so it cannot
  be read on 900. Copies also differ in win rate (shop04's win panel: 0.53-1.53% per copy, handoff "Results in one
  screen"), so the copy is the unit here too. A full win panel is large: 3,000 deals for each of 30 copies is about
  90,000 AO games, roughly 10 hours at shop19's pace of 24,000 games in under 3 hours. Blinds stay the primary;
  the win panel is a second, slower reading.

### P2. Longer credit for late outcomes: gamma, GAE lambda and a larger batch (audit items 7 and 8, untested)

- **Hypothesis.** The choices that decide Antes 5-8 are made many steps earlier, and the current settings credit an
  action directly for about 17 steps. A win bonus about 150 steps away arrives at a weight of about 0.2. Raising
  gamma (0.997-0.999) together with lambda (0.98-0.99), with a batch several times larger to carry the extra
  variance, gives shop and early-ante choices credit for late boss clears and for the win itself. This is a
  hypothesis about credit for late outcomes. It is not offered as a fix for the idle money.
- **Evidence for.** `training_process_audit.md` items 7 and 8, never run. One update holds about 23 games, so the
  win bonus is seen about once per two updates. Blinds rose with training while wins did not (shop04: 8 of 900 in
  every recipe). The survey's 310M-step PPO also hoarded.
- **Evidence against, from this repo.** shop02 trained the shop head at gamma 0.99 and gained +2.8 blinds, learning
  to save for interest and spend in the middle antes (entry 42), so the shop is not invisible to the gradient as
  the audit feared. Entry 43 says hoarding is "the leading candidate, not a proven cause". Forced spending (shop05)
  and voucher spending (shop19) both read NMR. `shop19/facts/money.md` section 4 found the unspent surplus could
  mostly buy vouchers, packs and Planets, and that a free joker slot was rare (the board is full at 90-97% of
  visits). So more spending is not known to add blinds.
- **Cost.** Flags for gamma and lambda, and a resume path that honours them (the resume path ignores `--gamma`,
  `ft01_preregistration.md:35-36`): a small code change plus a test. More environments per update need throughput.
  Whether the learner or the environment limits training speed is UNVERIFIED; `port_backlog.md` item 7 gives 2,342
  steps/s for the run10-style native environment alone, measured checkpoint-driven, against about 800 in training.
- **Risk.** A warm start's critic was fitted to gamma 0.99, so the first updates see a wrong value scale: it needs a
  critic-only warm-up or a short stop rule on update size. Higher variance. Two knobs changed together cannot be
  told apart; a second arm that changes lambda alone would separate them.
- **Measurement.** P1's design: plain +2M continuation against the same with the new settings, 15 copies per arm.
  Readouts that name the mechanism: Ante 5 and 6 boss clear rates, games reaching Ante 7, and (descriptive only)
  dollars at shop entry and rerolls per visit.

### P3. Remove the step cost from shop steps (a cheap side arm)

- **Hypothesis.** Every reroll, buy, sell and consumable use costs -0.02 on top of its money. That is a small
  standing push toward leaving the shop early, in the phase where the agent searches little. Dropping it in shop and
  pack phases removes the push without telling the agent what to buy.
- **Evidence.** `balatro_wrappers.py:379` charges `r_step` on every agent step. The agent rerolls 0.43-0.71 times per
  rich visit; shop C rerolled in about 96% of visits (entry 44; not like for like, C arrives with $18).
- **Cost.** A few lines and a regression test; a wrapper change, so `blast-radius` and `review-diff` apply.
- **Risk.** The step cost is what makes a stall strictly worse than losing, and a truncated game scores 0 against -1
  for a loss. With free shop steps, an agent that could idle in the shop until the 600-step cap would prefer that to
  losing the next blind. The change is only safe with a hard cap on agent steps per shop visit that ends the visit
  (not the game), plus a test that no shop action is free in money and repeatable. Whether such an action exists
  today is UNVERIFIED (joker swaps are masked; sell-then-rebuy loses money each cycle). The effect may also be
  small: -0.02 against +1 per blind, and shop05 showed that forced spending alone does not add blinds.
- **Measurement.** A third arm inside P2's campaign, same design. Readouts: steps per shop visit, rerolls, the
  longest game, truncations (must stay 0).

### P4. Show the critic and the trunk which jokers are held

- **Hypothesis.** The critic reads a board's current numbers but not which jokers it holds. With identity as one
  scalar it is hard to learn that Constellation, Campfire or Baseball Card will be worth more on this board than
  Ice Cream is now, so the shop head gets a weak advantage signal for buying them. Feeding the trunk and critic a learned embedding per held joker (the shop
  head's `key_emb` is a ready start) plus rule-derived tags (scaling, fading, xMult, hand type; `design_ideas.md`
  "derived from rules") gives the critic the inputs for that judgment.
- **Evidence.** Section 4 above (jackdaw `env/observation.py:15`; PARTLY VERIFIED for the native route). The buying
  habits in section 2. shop08: "the shop head has
  not learned what an order is worth" (entry 48). This differs from run09: it changes what the network is told, not
  how wide it is.
- **Cost.** A policy migration with zero-initialised new inputs so the warm start plays the same (precedent
  `scripts/shop08_migrate.py`). An observation change, so the clean-clone regression and an honesty check on the
  new inputs are required. About a week of build, then P1's design.
- **Risk.** Critic explained variance is already 0.83-0.87, so identity may not be the limit. Tags written by hand
  can drift into strategy; keep them to facts read from `centers.json`.
- **Measurement.** P1's design against a plain continuation. Mechanism readouts: buy rate of the named jokers at
  affordable Ante 4-7 offers, critic explained variance by ante.

### P5. Train with the cheap rules in the loop (AO and R)

- **Hypothesis.** The network is trained without AO and R but always judged with them. Its shop head learns the
  value of boards that are then reordered and traded after it decides. Training with AO and R acting inside the
  training games lets the policy adapt to the boards it will actually play, and sends more training games into
  Antes 7-8.
- **Evidence.** AO and R each read HELPS and roughly add (entries 47, 51, 61). With LH on in both arms, adding R moved
  games later (233 / 100 / 44 ending in Ante 7 / Ante 8 / won, against 215 / 79 / 31 of 1,350, entry 61); what R
  alone does to the late-game share without LH was not measured. AO is almost free; R costs about 0.9 s per
  game (entry 61) against roughly 0.15 s for a plain training game at 800 steps/s (my arithmetic), so R slows
  training several times over. LH is too slow for this (62-74 s per game).
- **Cost.** AO alone: small. With R: +1M steps goes from about 21 minutes to a few hours per wave unless R is
  moved into the native crate.
- **Risk.** run08 trained with shop C in the loop and measured no difference (entry 27). That replaced the whole
  shop; this keeps the agent's shop and adds two narrow rules, but the precedent stands. Scripted steps must stay
  free of step cost and out of the agent's rollout, as `self.scripted` already does.
- **Measurement.** P1's design, both arms evaluated with AO and R on (no LH, to keep evaluation cheap).

### P6. Late-game practice by step share, from the reference player's boards, weighted to the worst bosses

- **Hypothesis.** shop13 did not give the late game much extra practice: half the games were only about a quarter of
  the steps. Setting the late share by steps (about half), drawing start states from boards the reference stack
  reaches, and over-sampling Water, Needle and Wall gives the hand player and critic several times more practice
  where 55% of games end.
- **Evidence.** shop13 NMR +0.08 (-0.25, +0.42) with a known under-dose (entry 53); its wins were 21 against 8
  (descriptive). Boss loss rates and the worst bosses in section 2. Sol preferred late starts after shop12 (entry 52).
- **Cost.** The bank recorder and replay route exist (`scripts/late_starts.py`); banks of 30,000 games took 6.5
  minutes. A bank from the LH stack is slow to record (LH game cost); a bank from AO plus R boards is cheap.
- **Risk.** Start states built by another policy are off the agent's own distribution. Early play can decay:
  monitor Antes 1-4, as shop12 and shop13 did. Boss weighting changes the training distribution, which is a
  curriculum choice, not a reward term.
- **Measurement.** P1's design; judged on full games from Ante 1. Readouts: boss clear rate at Antes 5-7 by boss.

### P7. Put the lookahead's numbers into the observation instead of its labels into the loss

- **Hypothesis.** Five cloning passes raised agreement with the lookahead and not blinds (entries 33-35, 52, 58). The
  one hand-play change that clearly worked gave the network engine-computed values to read: the scored menu, and
  slot01's per-action scores (+0.6 over the clones). Giving each play and discard row the lookahead's estimate
  (chance to clear the blind with the hands and discards left) lets PPO learn when to trust it.
- **Evidence.** LH v2 headroom +0.38 and +0.16 (entries 57, 60). 51% of losses leave a discard unused. Round 24: an
  engine clear estimate predicts the boss outcome (AUC 0.975 on boards the game reached).
- **Cost.** The largest build here. The lookahead must run at training speed, which means a native port and a
  speed-up of about 100 times, or a cheaper estimator. An observation change: honesty audit, clean-clone regression.
- **Risk.** run10 is the direct precedent: scored discards changed which cards were discarded, not when, and no
  outcome moved (entry 32). Honesty: the Round 24 estimate saw simulated face-down cards for four bosses.
- **Measurement.** First a no-training check: how often the estimate's best action differs from the network's on
  recorded late blinds. Then P1's design, with LH switched off in both arms.
- **Related owner question.** If a network plus an honest lookahead counts as "the agent", the reference stack is
  already at about 3% wins (descriptive), and the training target becomes the network as the search's prior and
  value: labels taken from the lookahead on states the student itself visits, as Sol suggested after shop12.

### P8. Auxiliary predictions for the critic: "will the next blind be cleared", "will this game be won"

- **Hypothesis.** The critic predicts one discounted sum. Extra heads that predict the next blind's outcome and the
  game's final result, trained on labels every rollout already contains, force the trunk to represent board
  strength against the coming target. That is the judgment the shop needs.
- **Evidence.** Round 24 shows the outcome of the next blind is highly predictable from the shop state (entry 63),
  so the signal exists. The survey lists dual value heads, P(win) plus furthest ante, as a recurring design
  (`02_research_survey.md` section 5). Labels cost nothing and involve no search.
- **Cost.** A custom policy class and loss term (precedent: the teacher loss in `train_ppo_baseline.py`).
- **Risk.** A modest effect; it must not leak the coming boss beyond what a player sees. Best paired with P4.
- **Measurement.** P1's design. Readouts: the head's AUC on held-out deals, by boss.

### P9. A long plain continuation with a learning-rate schedule, read by checkpoint

- **Hypothesis.** The plain recipe is still gaining about +0.1 to +0.2 blinds per million steps (section 3, point 4)
  and has only 6-7M steps behind it. Twenty million more, with the learning rate decayed, is one overnight job.
- **Evidence.** shop03 +0.54 and shop04c +0.37 (obs v1); the descriptive v2 trend. Audit item 7: no schedule was
  ever tried.
- **Cost.** About 7 hours per lane at 800 steps/s; three lanes side by side on the Mac.
- **Risk.** A plateau: every earlier 5M run flattened after about 2M (audit item 7), and ft01 gained only in its
  first 500k. Blinds may rise while wins do not, as at shop04. Hoarding may deepen.
- **Measurement.** Checkpoints at +5M, +10M, +20M named with `--keep-ckpt-at`, each on a fresh block and the win
  panel, at least six copies. This is the baseline arm that P2 to P8 need anyway.

### Not proposed again, and why

- **A wider network alone:** run09, no change.
- **Cloning the lookahead with more labels:** five passes, agreement up, blinds flat.
- **Exposure nudges:** shop04s, exposure without uptake.
- **Hand-written shop habits as rules:** shop14-16 all NMR, shop14 pointing down.
- **A better single-trade selector:** Round 24, little to act on.
- **Picking the best copies** (train many, select on validation deals): honest if the panel stays untouched, but the
  training part of the spread is only about 0.09 blinds, so the gain is small.

---

## 6. Suggested order

1. P1 as the standing design, with P9's plain arm as the control.
2. P2 and P3 as arms in the same campaign: both are small code changes, and P2 is the audit's oldest untested item.
3. P4 with P8, one build.
4. P6, then P5, as the late-game exposure pair.
5. P7 only after an owner decision on whether search at decision time is part of the agent.

## 7. Limits of this note

- I read the first 2,200 characters of each notebook entry and the failure sections of entries 43-62, not every
  line. The README results table was read through `eval_summary.csv`, not the README text.
- The lineage trend in section 3 is my own grouping of CSV rows, not a repo result.
- Arithmetic marked "my arithmetic" was not checked by a second reader.
- UNVERIFIED: that gamma was never varied after the audit; that GAE lambda is SB3's default 0.95; that the learner,
  not the environment, limits training speed; the exact cost of R inside training; whether a money-free repeatable
  shop action exists. PARTLY VERIFIED: the joker row the trunk sees on the native v2 route.
