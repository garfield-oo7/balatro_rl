# v3.1 deep dive: council review (Opus 5.5, fresh reviewer, 16 Dec 2026)

Brief: `notes/decisions/v3/v31/deep_dive/council_brief.md`. I reviewed `OPUS_REPORT.md` and `neon/REPORT.md`
read-only. No training, no panels. Labels: (measured) I recomputed it, or read it from code. (reported) the number
comes from a report and I did not recompute it. (inferred) it follows from numbers. (guess) reasoning only.

## Verdict and recommendation

- **Keep A2 as the base.** Both reports and the pre-registered rule agree.
- **Neither report shows why v3.1 lost wins.** Both measure the same mechanisms. Neither ran a training test linking a
  mechanism to wins.
- **The Opus report is more careful, but its next step does not work as written.** Option B needs a code change:
  `--resume` refuses a changed learning-rate schedule (`scripts/train_ppo_baseline.py:1015-1016`), and refuses
  any other changed flag (`check_resume_v3`, line 640). There is no `target_kl` flag. B's pass bar is A2's progress
  rate at a matched ante, which A2 earned at about 3 times B's learning rate. So a pass is unlikely, and the report
  itself says a fail would not clear its rank 1.
- **The Neon report overstates.** It calls saturation the primary cause while its own table shows the gap opened first.
  Its v3.1b bundles about eight changes, so no result could say which change mattered.
- **The sequence I recommend (one MacBook):**
  1. **Today, no compute.** Build two single-change versions of v3.1. **L** adds a LayerNorm on the trunk output.
     **S** gives the shop head A2's direct context. Each gets one review round. Also count the Tarot offers and
     targeting chances in A2's V3_DEV records, which takes seconds.
  2. **Night 1, about two thirds of a night (guess, from the brief's rate).** L and S, 3 copies each, with A2's full
     recipe and its 30M schedule, stopped at 5M. The trainer reads the schedule from steps taken, so stopping early
     keeps the A2 comparison and lets a later `--resume` pass its check.
  3. **Stop rule at 5M.** An arm passes only if both hold:
     - training ante reached is at least 3.65 in 2 of 3 copies (v3.1's copies were 3.41-3.46 and A2's 3.70-3.91);
     - at least 30% of the 600 curve games beat the Ante 5 Boss (v3.1 24.3%, A2 35.3%).

     If neither arm passes, stop work on the entity network for this phase.
  4. **If an arm passes,** continue it to 15M (about two thirds of a night). Go on to 30M (about 1 more night) only if
     it wins at least 25 of 600 curve games at 15M (v3.1 won 9, A2 37). Combine L and S only after each has passed on
     its own.
  5. **Every other night goes to the A2 plan** (ADVICE Week 4: extend the winner or test one improvement; Week 5:
     Ablation C on it). Extending A2 by 20M takes about 1 night at its measured speed (reported). It runs at the floor
     learning rate of 3e-5. Keep the extension only if 50M beats 13.6% by 3 points with 2 of 3 copies higher (Opus D).

  The entity line costs two thirds of a night at least and about 2.5 nights at most.

## 1. Agreements, disagreements, and who the evidence supports

**Agreed.** I recomputed the per-copy KL means, the ante gains and the Ablation A wins. Ablation A had no skips and won
347 of 3,000, 11.6% (`ablation_a/paired.json`). So skipping is not A2's main edge. I also read the resume code, the
pack-card encoding, the cash probe and three behaviour tables. The other agreed points are the reports' own numbers,
and each report backs the other on them (reported): the code is correct, the critic is fine, Ante 1 play is equal, and
the slow start closed by about 0.8M. The latent (the trunk's output) grows 3-5 times. v3.1's update size (`approx_kl`)
is about 3 times A2's. Most of that lands in shop and pack. The shop head sees the game only through the latent.

**Latent growth and saturation: cause or symptom?** Neon's rank 1 is a chain of four links.
1. *The latent grows.* Both measure it.
2. *Growth makes the heads over-sensitive, so each update moves the policy about 3 times as far.* Supported by both.
   The Opus "effective step 3x" is this link. Both runs' raw parameter steps are about equal (0.53 against 0.51 at
   10M), so "KL per squared parameter step" is close to the KL ratio itself, not an independent finding (inferred).
   It rises with the latent: 1.0x at 1M, 1.4x at 2M, 1.9x at 5M, 3x from 10M (`training/README.md` Q5).
3. *Saturated heads stop learning which item is which.* Not supported. At the finals, the learning signal reaching the
   item inputs is as large as A2's (`code/data/grad_s*.json`). But fewer units carry it (7-9 against 17-24), and
   nobody checked whether those units still rank items correctly. "No consequence" (Opus line 116) is too strong.
4. *Bigger updates cost wins.* Untested. After 3M, v3.1 gains 0.05-0.10 ante per 1M whatever its KL (0.014-0.034).
   At 5M its shop saturation was 67% against A2's 73% (Neon line 157), yet the gap was already open.

On this question the evidence supports Opus. Latent growth causes the large updates, and saturation is a side effect.
Neither is shown to cost wins.

**Hand play.** Neon calls it equal or better and "ruled out", based on Ante 1 with no jokers, where both clear 97-99%.
Opus finds a late deficit. Before The Needle's single hand, v3.1 discards 0.25 times against A2's 1.34, and it still
held discards in 99% of its 220 Needle deaths (measured, `behaviour/tables/q4_needle.csv`). Opus is right here. Its
"same hand type scores 8-14% less" may instead reflect board strength the board groups miss. The groups count jokers,
rarity and editions, not xMult jokers, and Neon reports half as many xMult and Polychrome jokers for v3.1 (reported).

**Shop churn.** Neon says the shop goes back and forth more. The Opus checkpoint comparison finds the shop's
back-and-forth per step equal to A2's, and the extra in hand play. Both compare policies far apart, where KL does
not add up step by step. A run that moves more scores worse on Neon's ratio for that reason alone. The Opus measures
are better (inferred).

**Two Ante 5 figures.** Neon's 51.5% against 75.7% is the share of all games that beat the Ante 5 Boss. The Opus 28.5%
against 12.0% is the loss rate per Ante 5 Boss played. Both are right (measured, `behaviour/tables/q2_*`).

## 2. Claims that would change a decision

- **Neon line 266:** the 1M pre-flight check (KL 0.010-0.018) cannot catch this failure. At 1M v3.1 was at 0.0163 and
  A2 at 0.0142, and the runs separated at 2M. Its fallback, cutting the learning rate, breaks the A2 twin comparison.
- **Neon lines 19 and 186-188, "cash-blind":** the probe edits only the dollar fields in `global` and leaves each shop
  row's "affordable" flag at its real value (`probe_internals_a.py:292-305`, `scripts/shop_view.py:15`). It shows weak
  use of `global` cash, not blindness. In real shops v3.1's rerolls still rise 3.6 times with cash (its line 117).
- **Neon lines 69 and 173:** "regressed from 9 to 3 wins as KL spiked". 9 against 3 of 600 is noise (two-sided p about
  0.15), and the Ante 5 and Ante 6 Boss clears rose over that window (measured, `neon/curves_summary.csv`).
- **Neon lines 169 and 293:** a one-third learning rate shrinking one update's KL "confirms Rank #1". KL falls with
  the learning rate in both networks (`training/README.md` Q5). That says nothing about wins.
- **Neon, smaller points:** "3.1-3.7x from 2M" is 2.0x over 2-5M (its lines 81-82). "Half the progress in every seed"
  fails on s3 (net shop KL 5.20 against 4.83). The `pack_card` point holds in code (`scripts/shop_view.py:4-6`), but
  most Neon probe numbers exist only as console output, so I could check them only where the Opus data agrees.
- **Opus line 56, "hand play lacks menu context":** v3.1's hand head takes each slot's menu channels
  (`scripts/v31_policy.py` docstring). What is missing is a menu summary in the trunk.
- **Opus line 105, N1 "separates" ranks 1 and 2:** a descriptive comparison cannot separate them.
- **Opus line 32:** a correct catch. Launch log row B15 swaps A2's s1 and s3.

## 3. Ranked explanation

The percentages are guesses at the chance that each item is a major contributor, and the items can overlap. Items 1
and 2 are close. I rank 1 higher because of where the loss shows. Antes 1-3 match, and the loss opens at Ante 4 and
later, where money and the build decide. The timing favours neither: KL separates first, at 2M, but v3.1 led on ante
reached at 1-2.25M under both explanations.

1. **The shop and blind-select heads see the game only through a shared trunk that also shrinks `global` and `v3` by
   about 3.4 times.** This fits the weaker shop habits and the thinner late boards. The trunk-input numbers are s1
   only. About 45%. (measured mechanism, inferred link)
2. **The larger latent makes each update about 3 times bigger, and fitted more to its own batch.** About 35%.
   (measured mechanism, untested link)
3. **Boss-specific hand play,** The Needle above all. This may be part of item 1, since the Boss's rule reaches the
   trunk through `global`. About 25%. (measured behaviour, inferred cause)
4. **Habits of single copies** (s1 does not sell, s2 does not skip). They explain the spread between copies, not the
   gap. (measured)
5. **Ruled out:** code bugs, the critic, the slow start, hands above 8 cards. (reported by both, partly measured)

## 4. Why not the other options

- **Neon v3.1b.** Only two of its fixes have support from both reports: the latent LayerNorm (L) and the shop context
  (S). Width, the tanh swap, splitting `key_emb`, pooling and dropping `pack_card` each rest on one report. Its 15M gate
  has a grey zone of 20-29 wins out of 600. At 390 steps/s, 15M takes 10.7 hours, longer than the 9-hour night window,
  unless its guess of a faster speed holds.
- **Opus B.** It needs a code change. It tests the learning rate, not a design fix, and it inherits the habits formed
  by 5M. L asks the same question at its root, for the same cost.
- **Two-step Tarot targeting.** Not on v3.1. It goes on whichever base wins, which today is A2. On A2 the second step
  needs a per-card encoder, an architecture change in its own right. A2 opens 0.18 Arcana packs per game (reported), so
  run the count in step 1 first. The environment half can be built in the daytime meanwhile.

## 5. What could mislead the owner

- Neon's headline says v3.1 "did not fail at playing poker hands". That rests on Ante 1. The Needle data says otherwise.
- "Effective step 3x" (Opus) reads like a second finding. It is close to the KL ratio restated.
- Neither report ran training. Every cause in both is inferred.
