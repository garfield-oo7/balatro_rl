# v3.1 (entity network): readout (16 Dec 2026)

Exploratory track. The reading rule is the one `hypothesis.md` fixed before launch. Deals: V3_DEV
(1,100,000-1,100,999), 1,000 per copy, greedy, arm V3AO1, `scripts/v3_eval.py` from the job copy at `50fa836c`.
Recipe `V31`: Ablation A2's recipe and seeds with two changes, the entity network (`scripts/v31_policy.py`,
`--policy v31`) and hand slots raised to 32 (`--hand-cap 32`). Sources: `data/v3/v3_dev_eval.csv` (rows `v3.1`),
`data/v3/v3_1_30M_V3_DEV_summary.json`, `data/v3/v3_1_30M_V3_DEV_v3_eval.json`, the deep dive in `deep_dive/`
(`behaviour/numbers.json` and `behaviour/tables/`), and `launch_log.tsv` rows B0-B16.

Training ran from 15 Dec 14:21 SGT to 16 Dec 11:47 SGT. The evaluation finished at 12:00 SGT and the six curve
points at 12:16 SGT.

## Verdict

**The third row of the rule matches: the entity network is worse at 30M.** v3.1 won **80 of 3,000** games
(**2.7%**) against A2's 408 (13.6%). Every copy lost to its A2 twin (13 against 133, 36 against 149, 31 against
126), and all three fell below the collapse line of 63 wins. The rule's next step is "keep A2's network;
diagnose". The owner kept A2 as the base on 16 Dec.

**How sure.**

- **For these six models on these deals** the loss is large and plain. It is -10.9 points pooled, with a
  deal-clustered 95% interval of -12.5 to -9.5. Per twin, the sign tests over paired deals give p 6e-29, 1e-20 and
  4e-17. A2 won 380 deals that v3.1 lost, and v3.1 won 52 that A2 lost.
- **For the recipe on new training seeds** the reading is directional, as the hypothesis said. The three twin
  differences (-12.0, -11.3, -9.5 points) give a paired t of -14.7 on 2 degrees of freedom (p about 0.005, 95%
  interval -14.1 to -7.7 points). Three copies is a small base, but the three differences agree closely, which is
  why the interval is narrow.
- **What the comparison cannot separate.** v3.1 changed two things at once, the network and the hand cap. Hand
  states above 8 cards were 0.5% of A2's hand decisions, so most of any difference is expected to come from the
  network (`hypothesis.md`). Nothing has measured the split: `--hand-cap 32` widens the hand input at every hand
  decision, not only above 8 cards, and both arms L and S keep it, so the bundle is still unseparated. The result is
  also per step and not per hour. v3.1 is the slower network, so its 30M steps cost about 1.7 times A2's training
  hours.

## Numbers

### Finals, 1,000 deals per copy

| Copy | A2 wins (Wilson 95%) | v3.1 wins (Wilson 95%) | Difference | Deals won only by v3.1 / only by A2 | Top Boss ante (A2 / v3.1) | Skips per game (A2 / v3.1) |
|---|---:|---:|---:|---|---|---|
| s1 | 133 (11.3-15.6%) | 13 (0.8-2.2%) | -12.0 pts | 8 / 128 | 5.58 / 4.23 | 4.00 / 3.38 |
| s2 | 149 (12.8-17.2%) | 36 (2.6-4.9%) | -11.3 pts | 23 / 136 | 5.54 / 4.62 | 5.02 / 0.00 |
| s3 | 126 (10.7-14.8%) | 31 (2.2-4.4%) | -9.5 pts | 21 / 116 | 5.49 / 4.67 | 5.50 / 3.40 |
| Pooled | 408 (12.4-14.9%) | 80 (2.2-3.3%) | -10.9 pts | 52 / 380 | 5.54 / 4.51 | 4.84 / 2.26 |

"Top Boss ante" is the mean of the highest Ante whose Boss the game beat (a Boss cannot be skipped, and a replayed
Boss counts once). Source: `deep_dive/behaviour/tables/q1_readout.csv` and `numbers.json`.

Of the 1,000 deals, A2 won 266 with at least one copy and 31 with all three. v3.1 won 70 with at least one copy and
none with all three (`numbers.json` `q6`).

### Share of games that beat each Ante's Boss, pooled

| Recipe | Ante 1 | Ante 2 | Ante 3 | Ante 4 | Ante 5 | Ante 6 | Ante 7 | Ante 8 (win) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A2 | 97.1% | 95.0% | 93.3% | 88.6% | 75.7% | 56.7% | 33.7% | 13.6% |
| v3.1 | 97.5% | 93.5% | 90.7% | 79.4% | 51.5% | 25.5% | 10.0% | 2.7% |

v3.1 is level with A2 at the Ante 1 Boss and falls behind from Ante 2 on. The gap grows with the ante up to Ante 6,
where it is widest at 31 points, then narrows because few games of either agent get further.

### Where the games end

Loss rate per Boss played, pooled (`tables/q2_loss_rate_per_blind_played.csv`):

| Ante | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A2 | 1.4% | 1.7% | 1.6% | 4.4% | 12.0% | 20.8% | 32.7% | 56.3% |
| v3.1 | 1.3% | 3.0% | 2.2% | 10.5% | 28.5% | 41.2% | 50.3% | 68.1% |

Five of the six deadliest Bosses are the same for both agents, and The Serpent is v3.1's alone. By deaths per
encounter at Antes 5-7 (`tables/q2_boss_death_rate.csv`, band A5-7), A2's six are The Wall 55.0%, The Needle 42.9%,
The Water 28.1%, The Mouth 26.9%, The Eye 22.8% and The Flint 22.6%. v3.1's six are the same five plus The Serpent,
which kills 45.0% of its encounters against A2's 17.4%, twelfth of A2's 23 Bosses. v3.1 dies at the shared walls
about 2.4 times as often per Boss played at Antes 4 and 5.

### Why mean blinds beaten is not comparable here

v3.1's mean blinds beaten is 12.88 against A2's 13.28, a gap of 0.4 next to a win gap of 10.9 points. A skipped
blind is not "beaten", and A2 skips 4.84 blinds per game against v3.1's 2.26, so A2 gives up more countable blinds
per game. Within v3.1 the measure also tracks the skip habit rather than strength: s2 never skips and scores the
highest blinds (15.48) while winning 36 games, and s1 skips 3.38 and scores 10.95 while winning 13. Wins, Boss
clears per ante and top Boss ante are the comparable measures.

### Skips and tags

- **v3.1 skips less than A2 overall, and much less late.** Skips per game 2.26 against 4.84. Late Small blinds
  (Antes 5-8) 7.6% of those reached against 37.1%. At Antes 7-8 it skipped 7 blinds in 3,000 games. Read per copy,
  because s2's zeros pull the pooled figure down: at the Ante 2 and Ante 3 Small blinds s1 and s3 sit inside A2's copy
  range (66% and 66% against A2's 57%, 67% and 56%, then 68% and 62% against 61%, 71% and 66%), and they fall below
  A2's lowest copy from Ante 4 (`tables/q5_skip_rate_by_ante.csv`).
- **Copy habits differ.** s2 never skips in greedy play, in the final and at every curve point. s1 and s3 skip 3.38
  and 3.40 per game (`tables/q5_skip_watch_row.csv`).
- **Tags taken per game, pooled:** Polychrome 0.21, Holographic 0.19, Foil 0.18, Buffoon 0.11, Negative 0.10,
  Investment 0.10. The top three come in the same order as A2's, at under half the rate
  (`tables/q5_skip_tags.csv`).
- **Win rate by skips is not readable pooled.** The 0-skip bucket holds 1,150 games, of which 1,000 are s2's, so
  that bucket mostly measures one copy. Read it per copy instead (`summary.json`).

The skip watch is in `notes/decisions/v3/skip_watch.md`. One of its three flags fires, late edition tags left
unused.

### Mechanics per game, pooled

| | A2 | v3.1 |
|---|---:|---:|
| Boosters opened | 7.31 | 6.40 |
| Pack cards picked | 7.92 | 6.45 |
| Arcana packs opened | 0.18 | 0.27 |
| Bought and used, Planet | 2.85 | 2.12 |
| Bought and used, Tarot | 1.00 | 0.49 |
| Used from the consumable slots, Tarot | 0.08 | 0.13 |
| Vouchers redeemed | 0.34 | 0.34 |
| Boss rerolls | 0 | 0 |

v3.1 opens more Arcana packs and uses more Tarots out of its consumable slots, but buys half as many Tarots for
immediate use, and it picks 1.5 fewer pack cards per game.

### Hand sizes above 8, above 32, and reference overflow

The hand cap worked. The largest hand any copy saw was 14 cards (s1 14, s2 13, s3 14), against a cap of 32. There
were 2,266 hand decisions above 8 cards (969, 448, 849), none above 32, and `hand/ref_overflow` was 0 in all 3,000
games.

Games that reached a hand above 8 cards show no clear effect either way, and the counts are too small to settle it.
Per copy, those games won 1 of 127 against 12 of 873 (s1, lower), 3 of 58 against 33 of 942 (s2, higher) and 8 of
142 against 23 of 858 (s3, higher). Pooled, the evaluator's fields give 12 wins of 327 (3.7%) against 68 of 2,673
(2.5%), but the pooled figure mixes copies with very different win rates, so read it per copy. The behaviour track
counted these games from the saved records with its own rule and got 265 games and 7 wins, 2.6% against 2.7%
(`tables/q4_hand_over_8.csv`). A2's evaluation predates these fields, so A2's figures come only from that table: 73
games, 6 wins (8.2%) against 13.7%.

### Learning curve, first 200 V3_DEV deals, 600 games per point

| Steps | A2 wins | v3.1 wins | A2 top Boss ante | v3.1 top Boss ante |
|---|---:|---:|---:|---:|
| 5M | 2 | 1 | 3.96 | 3.77 |
| 10M | 8 | 2 | 4.39 | 3.93 |
| 15M | 37 | 9 | 4.87 | 4.16 |
| 20M | 60 | 3 | 5.18 | 4.26 |
| 25M | 84 | 16 | 5.54 | 4.44 |
| 30M | 94 | 20 | 5.61 | 4.64 |

v3.1 was still rising at 30M on top Boss ante, and its 30M value sits between A2's 10M and 15M points. Its win
counts move about (9 at 15M, 3 at 20M), which is what 600 games at a 1 to 3% win rate look like. For both recipes
the 30M point equals the first 200 deals of the 1,000-deal evaluation game for game, checked by
`deep_dive/behaviour/curves.py`. Those 200 deals are kinder than the full 1,000 to both agents, so the 30M point
reads 3.3% for v3.1 and 15.7% for A2 against the full figures of 2.7% and 13.6%. Use the full figures for results.

### Health

- Evaluation: forced exits, truncations, dead ends and masked actions 0 in all 3,000 games. `ao_check` passed with
  2,593 reorder events from 38,568 firings.
- Training: reference overflow, subsampling, dead ends and hand reference overflow all 0 at the last heartbeat of
  each copy.
- The three `final.zip` files hash to the sha256 values recorded in `v3_eval.json` (rechecked on 16 Dec).

## What v3.1 did better

- **It started faster.** It led A2 on training ante reached from about 1.25M to 2.25M steps, 3.33 against 3.05 at
  2M, and the curves cross at about 2.5M (`deep_dive/training/README.md`, "Which signal moves first", the 250k grid,
  3-copy means). The coarser 1M bins in `deep_dive/training/data/log_1m.csv` read 3.16 against 2.95 at 2M and have no
  2.5M point. Under the strict test the two curves first stay apart, with v3.1 lower, from 4M
  (`training/data/separation.csv`).
- **The critic is better.** Explained variance 0.85 against 0.78 at 30M (0.77 against 0.73 at 10M), and value loss
  0.18 against 0.33 at 30M.
- **It plays a clearing hand when one exists.** On identical states it takes a hand that beats the blind 97% to 98%
  of the time, against A2's 90% to 93% (`deep_dive/code/README.md` section 4).
- **The 32-card hand support caused no failure.** The largest hand was 14 cards, there were 2,266 hand decisions
  above 8 cards and none above 32, and no reference overflowed. It says nothing about what the wider hand input cost
  or gained: the win rates above 8 cards show no clear effect either way and the counts are too small to settle it,
  and nothing separates the cap's effect from the network's.
- **It makes far fewer late skips, and wastes a larger share of the ones it makes.** It made 173 late edition-tag
  skips against A2's 1,129, and no Ante 8 skip whose tag could not pay off before the game ended, against A2's 27 (9
  per 1,000 games, almost all in A2's s3). Against that, it left 111 of its 173 late edition tags unused, 64% (s1
  86%, s3 50%), against A2's 26% and the watch's 30% threshold. That share is the one skip-watch flag that fires.
- **It is smaller.** 1.64M parameters against 2.16M, and most of the difference is A2's 12,439-wide first trunk
  layer. It is still the slower of the two per step, so the smaller network buys no wall time.

## The deep dive: why it lost

Three Opus tracks and one Gemini Neon track investigated the loss on 16 Dec, read-only, with no new training. The
combined report is `deep_dive/OPUS_REPORT.md` (sections T for training, B for behaviour, C for code), Neon's is
`deep_dive/neon/REPORT.md`, and two fresh reviewers checked both in
`notes/decisions/advisor/v3_31_deepdive_council_opus.md` and `..._neon.md`.

What they agree on:

- **No bug.** `hand_refs` matched in 2.34M rows, no legal action was masked, every one of the network's 84
  parameter tensors sits in the optimizer group and gets updated, and the actor and critic gradients stay separate.
  The critic is healthy. The early lag of the zero-initialised hand head closed by about 800k steps.
- **The shop head sees the game only through the trunk latent.** A2's shop head also reads money, ante, hands and
  discards left, boss effects, tags, the joker and consumable rows and the offer pool directly. The trunk's share of
  one update therefore moves v3.1's shop choices about 9 times as much as A2's at 10M, and shop and pack decisions
  make 62-71% of the KL gap from 5M on.
- **The latent is not normalised and grows.** On hand decisions the length (norm) of v3.1's actor latent is 30 at
  1M, 49 at 5M, 74 at 10M and 96 at 20M, a growth of about 3.2 times, while A2's stays at 17 to 19, so v3.1's ends
  about 5 times A2's (`deep_dive/training/README.md`; the training track's hypothesis line says "grows 3-5 times").
  The same parameter step then moves the policy about 3 times as far: `approx_kl` 0.034 against 0.012 and clip
  fraction 0.151 against 0.084 at 10M. Both runs' raw parameter steps are about equal (0.53 against 0.51 at 10M), so
  this is the KL ratio itself, not a second finding.
- **Habits freeze early, one per copy.** s1 almost never sells a joker in the shop, s2 never skips, and both
  habits are in place by 10M. These explain the spread between copies more than the gap to A2. The shop is the
  scope that matters: in Antes 4-6 shops s1 sold 1 joker in 5,300 visits, while it sold jokers mid-blind freely,
  138 times in Antes 4-6 and 154 times over all antes. Over all antes the three v3.1 copies sold 154 to 182 jokers
  mid-blind against A2's 10 to 39, so all three sell mid-blind far more often than A2 (counted from the two
  `results.json` files). The earlier figure of 0.07 sells per game per ante pooled shop sells with mid-blind sells.
- **Ruled out:** a code bug, a weak critic, larger parameter steps, weights blowing up, gradient starvation in the
  saturated heads, clipping or advantage scale, hands above 8 cards, matched-state hand-type choice, new ways to
  die, one bad copy, and voucher or planet use. Hand-type choice as a whole is not ruled out: over the 2,244
  paired Ante 1 Small deals v3.1 opened with Two Pair 688 times against A2's 333 and with a Flush 299 against 472,
  and the behaviour track names "a Two Pair habit that The Eye punishes" among the reasons v3.1 dies
  (`behaviour/numbers.json` `q4_ante1_small_paired`, `behaviour/README.md` section 4).

**No mechanism is linked to wins by a training run.** Nobody ran one. Every cause below is measured as a mechanism
and inferred as a cause. The Opus reviewer says so in its verdict. The Neon reviewer still ranks its coupled cause
(below) as primary at 85-90% confidence, without a training test.

Where they disagree:

- **Hand play.** Neon's track report ruled hand play out ("v3.1 did not fail at playing poker hands", from Ante 1
  play with no jokers, where both clear 97-99%). Opus track B found a late deficit at Boss rules, and both reviewers
  backed Opus. At Antes 4-6, before The Needle's single hand, v3.1 discards 0.25 times against A2's 1.34
  (`tables/q4_boss_discards_A4_6.csv`); averaged over all antes it is about 0.27 against 1.02 (`tables/q4_needle.csv`,
  weighted by encounters: Antes 1-3 0.31 against 0.36, Antes 4-5 0.23 against 1.17, Antes 6-8 0.28 against 1.91). It
  dies there with 3.7 discards unused in 99% of its Needle deaths. Before The Serpent it discards 2.04 times against
  A2's 0.92 at Antes 4-6, and The Serpent kills 45% of its Ante 5-7 encounters against A2's 17%. The Neon reviewer ran the check Opus had proposed: A2 at 10M, weaker overall, already discards
  0.95 times before The Needle against v3.1's 0.28 at 30M. From the same eight cards v3.1 plays the same first hand
  type as A2 in 565 of 601 deals, so the deficit is in Boss-specific play, not in choosing the hand type.
- **Saturation: cause or symptom.** Most units of v3.1's shop head sit at the flat ends of tanh, the squashing
  function the heads use. Opus track C called that a symptom with "no consequence found". Neon's track report called
  it the primary cause, through gradient starvation. Both reviewers ruled out gradient starvation: the learning signal
  reaching the item rows is as large as A2's. Then they split. The Opus reviewer called saturation a side effect of
  the growing latent, while noting that "no consequence" is too strong, because only 7-9 of 64 units carry the
  signal against A2's 17-24. The Neon reviewer called it a real loss of capacity (7-8 of 64 units) that halves how
  far v3.1's shop head separates strong jokers from weak ones (+4.9 to +9.0 against A2's +13.1 to +16.8, ranking
  accuracy 72.9% against 85.9%).
- **One cause or two.** The Neon reviewer treats the growing latent and the missing direct shop context as one
  coupled cause, ranked first at 85-90%, and proposed one bundle of four fixes behind a hard 15M gate. The Opus
  reviewer keeps them apart, the shop context first at about 45% and latent growth second at about 35%, with
  Boss-specific hand play third at about 25%, and proposed two single-change 5M arms, L and S. The owner chose L and S.
- **"Heads 6 to 19 times as sensitive."** The Neon reviewer showed that the training track's figure came from
  scaling the test nudge by the latent's own size. Measured against a fixed nudge, v3.1's heads are 1.7 to 6.6
  times less sensitive than A2's, not more, which is what saturated tanh units must be. The Neon reviewer's
  explanation of the larger KL is a larger change in the latent per update, about 3.8 times A2's. The Opus reviewer
  did not test the figure. Its remark that a figure is "close to the KL ratio restated" was about another training
  track figure, the "effective step 3x" (KL per squared parameter step).

Both reviewers rejected the resume test proposed in `OPUS_REPORT.md` section 7 as option B, because at the time
`scripts/train_ppo_baseline.py` refused a changed learning-rate schedule on `--resume`. The opt-in flag
`--resume-new-schedule` landed later on 16 Dec (`notes/decisions/v3/resume_new_schedule.md`). No run has used it.

## Post-mortem on the mid-run KL call

At 2.25M steps on 15 Dec, `kl_analysis/README.md` judged the rising KL "nothing is urgent" and made it a watch item,
"not a problem while blinds keep rising", with the trigger "if the 5M curve point disappoints, check whether this
shop movement has turned into churn". Leaving the live run alone kept the pre-registered comparison clean, and v3.1
really was ahead on ante reached that day. Three things went wrong.

1. **The watch condition stopped holding, and nobody re-read it.** v3.1's training blinds beaten went flat from
   about 4M: 8.06 at 4M, 8.00 at 5M, 8.12 at 10M.
2. **The yardstick favoured v3.1.** Training blinds beaten are not comparable across runs with different skip
   rates. On that measure v3.1 stayed above A2 through 12M. Ante reached separated at 4M, and KL and clip fraction
   at 2M.
3. **The trigger could not fire.** The supervisor runs the curve points only after the final evaluation
   (`supervisor_v31.sh` lines 108-124), so the 5M point first existed on 16 Dec at 12:03 SGT, after all 30M steps. The copies had passed 5M at about
   18:05 SGT on 15 Dec (`jobs/v31/run/logs/heartbeats.tsv`), so the checkpoint waited about 18 hours. Its wins would
   not have shown much (1 against 2 of 600 is noise), but its Ante 5 Boss share, 24.3% against A2's 35.3%, would
   have.

A decision point at 4 to 5M, where both KL and ante reached had separated, could have saved about 25M steps on three
copies, close to two nights. Proposed rule, for the owner: compare runs that skip at different rates on ante reached
or on wins, never on blinds beaten, and schedule any evaluation that a watch item depends on during the run, not
after it.

## How the run differed from the plan

- **Two owner pauses.** The owner paused the run at 15 Dec 18:35 SGT for 23 minutes and again at 20:43 SGT for 41
  minutes (launch log B10-B13). Each pause was a stop signal to the copy process groups, so no steps were lost and
  no checkpoint was taken.
- **Battery and Low Power Mode.** Between the two pauses, 18:58 to 20:43 SGT on 15 Dec, the Mac ran on battery in
  Low Power Mode at about 220-310 steps/s (launch log B12). A second, shorter battery stretch on 16 Dec, 05:11 to
  05:26 SGT, ran at 244-307 steps/s, after one slow 5-minute window at 04:36 SGT (59-73 steps/s,
  `jobs/v31/run/logs/heartbeats.tsv`). Video renders by another thread also took cores during parts of the run.
- **Speed.** Median 429 steps/s per copy over 765 heartbeat readings in 5-minute windows. Outside the 15 Dec
  evening window of both pauses and the battery stretch between them (18:35 to 21:29 SGT) the median is 440, and
  inside it 252. A2's median was 736 over 435 readings, about 1.7 times
  v3.1's. From launch to verified finals v3.1 took 21.4 hours, of which 64 minutes were the owner's pauses, so about
  20.4 hours of training. A2 took about 12.1 hours: it launched at 17:27 SGT on 14 Dec (09:27:02Z) and its finals
  were verified at 06:57 SGT on 15 Dec (22:57:41Z), which is 13.5 hours, less its 1.39-hour guard stop (17:36:50Z to
  19:00:20Z). The launch log gives every stamp (`../ablation_a2/launch_log.tsv` rows B4, B7, B8 and B9). An earlier
  draft of this line read 14:57 SGT, which converted the UTC stamp with the Mac's own clock (+05:30) instead of SGT
  (+08:00).
- **Memory.** Peak resident memory per copy 3,792 to 3,946 MB, median 2,256 to 2,286 MB, over about 15,150 samples
  each (`jobs/v31/run/logs/rss_samples.tsv`). Every copy stayed under the launch gate's 4 GB limit, the highest peak
  by about 150 MB, and well under the guard's stop lines of an 8 GB peak sample or 6.5 GB at two heartbeats in a
  row.
- **No restarts.** Unlike A2, v3.1 had no guard stop and no crash resume.

## Confounds (from the hypothesis, unchanged)

Same training seeds, but a seed fixes the deal stream and not matched initial weights. Episode lengths differ, so a
deal meets a different schedule point than in A2. The code is the current branch plus the `hand_cap` option, and the
native module is rebuilt. Because `hand_cap=8` keeps v3 byte for byte, A2's saved results stand under their own
provenance. The result is per step, not per hour.

## Reviews

The deep dive this readout summarises was reviewed by two fresh reviewers on 16 Dec, Opus 5.5 and Gemini 4 Neon,
under the blockers-only rule in `AGENTS.md` (`notes/decisions/advisor/v3_31_deepdive_council_{opus,neon}.md`). Both
agreed with the pre-registered reading and with keeping A2. Where they agree and disagree is in the deep-dive
section above.

A fresh Gemini 4 Neon review of the whole write-up (this readout, entry 78, the map pages and the explainer page)
returned FIX FIRST on 16 Dec (`notes/decisions/advisor/v31_writeup_neon.md`). Its fixes are in this version: the
council disagreements are reported as disagreements, the 138 and 154 mid-blind sells carry their scopes, the
resume flag and arm L have their current status, and the 5M timing reads about 18 hours.

A fact-check on 16 Dec then read this readout against its sources and corrected what follows: A2's launch time in
SGT; the Boss list; the latent's growth; the scope of s1's missing sells, of the Needle discard figures and of the
skip comparison; the "cost nothing" reading of the hand cap; "almost all of the difference"; the late-skip bullet,
which now leads with the share of tags wasted; the citation for the 2M ante figures; "hand-type choice" in the
ruled-out list; and arm L's status. The numbers each correction rests on are cited where it sits.

The four CSV rows are the unmodified output of `notes/decisions/v3/ablation_a/export_rows.py`, run on the
evaluation folder with recipe `v3.1`, 30,000,000 steps and code `50fa836c`. Two checks back them: re-running the
same exporter on A2's output reproduces A2's four rows byte for byte, and the three model sha256 values in the v3.1
rows match the `final.zip` files on disk. The `evaluated_utc` column reads 2026-12-16T04:00Z, which is 12:00 SGT and
matches the supervisor's logged exit of the V3_DEV evaluation.

## Decisions taken (owner, 16 Dec)

1. **Keep A2 as the base**, as the pre-registered rule says. Do not extend v3.1.
2. **Run two one-change 5M tests** before setting the entity network aside: arm L adds a LayerNorm on the actor's
   trunk output, arm S gives the shop head A2's direct context. Both are read at 5M against bars fixed before the
   code was written (`notes/decisions/v3/v31_tests/hypothesis.md`). Arm L started at 17:14:53 SGT on 16 Dec and the
   owner paused it at 17:57 SGT, on a request made at about 17:53 (`notes/decisions/v3/v31_tests/launch_log.tsv` rows
   T7 and T8). Its three copies stopped at about 0.97M steps and, as of 19:00 SGT on 16 Dec, are still paused and
   wait on the owner's word to resume.
3. **Move two-step Tarot targeting onto A2**, in its own thread.
4. **An opt-in resume with a new schedule.** It landed on 16 Dec as `--resume-new-schedule`
   (`notes/decisions/v3/resume_new_schedule.md`). No run has used it, v3.1 included.

## Follow-up: tests L and S (17 Dec 2026)

Neither arm changed anything except the one fix it tested. Both were trained to 5M steps on A2's settings and judged by the gate fixed before launch: a training mean ante of at least 3.65 in two of three copies, and at least 30% of 600 evaluation games beating the Ante 5 Boss.

**Arm L**, which adds a LayerNorm to keep the network's internal signal (its "latent") bounded, passed both bars. Its training antes were 3.82, 3.95 and 3.81, and it beat the Ante 5 Boss in 34.0% of games, level with A2 (35.3%) and well ahead of plain v3.1 (24.3%).

**Arm S**, which gives the shop decisions A2's direct view of the game state, failed both. Its training antes were 3.46, 3.54 and 3.54, and its 24.2% Ante 5 Boss share was no different from plain v3.1's.

So v3.1's main flaw was its growing latent: arm L fixed it, and the shop inputs arm S added mattered little.

Arm L still has weaknesses:
- The pass on the boss bar was narrow; the three copies scored 23.5%, 34.5% and 44%.
- approx_kl, a measure of how far each update moves the policy, fell but stayed above A2's.
- Two of its three copies almost never sell jokers.
- It holds more cash than A2 at Ante 4-6 shops, a median of $30 against $15.

Four independent reviewers, two Opus 5.5 and two Gemini Neon, reproduced every gate number and found no bug. The finding to carry forward is to keep the LayerNorm on the latent in any future entity network. The owner decided not to continue arm L to 15M.

Full note: `../v31_tests/results.md`.
