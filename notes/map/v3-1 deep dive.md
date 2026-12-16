---
tags: [experiment]
---
# v3.1 deep dive: why it lost to A2

**About:** [[notes/map/v3-1|v3.1]], which won 80 of 3,000 V3_DEV games against [[notes/map/Ablation A2|Ablation A2]]'s 408. **Led to:** [[notes/map/v3-1 tests L and S|v3.1 tests L and S]]. Hub: [[notes/map/Experiments|Experiments]].

On 16 Dec 2026 four read-only investigations ran on the saved logs, checkpoints and game records. No new training. Three Opus tracks split the work by material, training logs, game behaviour and code, and one Gemini Neon report covered all three on its own. Two fresh reviewers then read both reports ([[notes/map/Councils and reviews|Councils and reviews]]).

## What each investigation found

- **Training logs (Opus T).** v3.1's updates move the policy about 3 times as far as A2's for the same parameter step (approx_kl 0.034 against 0.012 at 10M, clip fraction 0.15 against 0.08). The gap in update size opens at 2M steps, before the gap in ante reached at 4M. Most of it lands in the shop and pack choices. See [[notes/map/KL and PPO update size|KL and PPO update size]] and [[notes/map/Latent growth|Latent growth]].
- **Game behaviour (Opus B).** v3.1 loses at A2's walls, earlier. Five of A2's six deadliest Bosses at Antes 5 to 7 are also v3.1's, and v3.1 adds The Serpent, which kills 45% of its encounters there against A2's 17%. Its loss rate per Boss played is about 2.4 times A2's at Ante 4 (10.5% against 4.4%) and Ante 5 (28.5% against 12.0%). Board strength explains about a third of the Ante 5 gap. At Antes 4 to 6, before The Needle, which allows one hand only, v3.1 discards 0.25 times and A2 1.34; over all antes it is about 0.27 against 1.02. Each copy also has a fixed habit: s1 almost never sells a joker in the shop, s2 never skips a blind.
- **Code (Opus C).** No bug. Every parameter trains, no legal action is masked, and `hand_refs` matched in 2.34M rows. The finding that mattered is a design difference: A2's shop head reads money, ante, jokers, consumables and the offers directly, and v3.1's reads only the trunk's output. See [[notes/map/Shop context|Shop context]].
- **Independent report (Neon).** The same two suspects, plus two of its own. One shared LayerNorm over the whole input shrinks money and skip tags to 12% and 0.1% of the first layer's energy, against A2's 36% and 0.6%. In pack choices the simulator's face-down dummy cards take 48% to 55% of that energy, against 0.9% in A2.

## Where they disagreed

- **Is the saturated head a cause or a side effect?** Neon's report ranked it first. The Opus reviewer called it a side effect of the growing latent, and the Neon reviewer called the two one coupled cause. Both agreed that the heads are not starved: the learning signal reaching the item rows is as large as A2's. Fewer units carry it, 7 to 9 of 64 against A2's 17 to 26 (measured 6.7 to 8.7 against 16.8 to 25.7 at the finals; both council reviews rounded A2's top down to 24).
- **Did hand play fail?** Neon's report ruled it out from Ante 1, where both clear 97% to 99%. Opus found a late deficit at Boss rules. Both reviewers backed Opus. The Opus reviewer cited the Needle counts, and the Neon reviewer ran the check Opus had proposed and found that A2 at 10M, weaker overall, already discards 3.4 times more before The Needle.
- **How sensitive are the heads?** Opus T reported 6 to 19 times A2's. The Neon reviewer measured against a fixed nudge instead and found v3.1's heads less sensitive, not more, which is what saturated units must be. The figure came from scaling the nudge by the latent's own size, a relative-noise artifact. The Opus reviewer did not test this figure. Its remark that a figure is "close to the KL ratio restated" was about another Opus T figure, the "effective step 3x" (KL per squared parameter step), because both runs' raw parameter steps are about equal, 0.53 against 0.51 at 10M.
- **How much does the shop churn?** Neon said twice as much. Opus measured the same per step and found the extra in hand play. The councils preferred the Opus measure.
- **How many sells did s1 make?** Opus wrote 0.07 per game per ante and Neon 0.00 per visit. Both pooled differently. The figure is 1 sell in 5,300 Ante 4-6 shop visits, against 138 mid-blind sells in the same antes and 154 over all antes. Over all antes the three v3.1 copies sold 154 to 182 jokers mid-blind against A2's 10 to 39.

## How the council settled it

Both reviewers agreed on two things. Keep A2 as the base, as the pre-registered rule says. There is no bug. The Opus reviewer added a third point, which the readout adopts: no mechanism has yet been linked to wins, because nobody trained anything to test one. They split on the next step. The Opus reviewer proposed two single-change tests at 5M steps, one per suspect, and objected that a bundle cannot say which change helped. The Neon reviewer proposed one bundle of four fixes with a hard 15M gate, on the grounds that testing them one at a time would cost 4 to 8 nights. Both told the owner to move two-step Tarot targeting off v3.1. The Opus reviewer asked for a count of the targeting chances first, and the Neon reviewer ran a first count of packs opened and Tarots picked or used and recommended deferring the work; the fuller count is running in the A2 Tarot thread and has not reported yet ([[notes/map/Two-step Tarot targeting|Two-step Tarot targeting]]).

The owner chose the single-change tests on 16 Dec ([[notes/map/Owner decisions|Owner decisions]]).

Sources: [[notes/decisions/v3/v31/deep_dive/OPUS_REPORT|OPUS_REPORT.md]], [[notes/decisions/v3/v31/deep_dive/neon/REPORT|Neon report]], [[notes/decisions/advisor/v3_31_deepdive_council_opus|Opus council review]], [[notes/decisions/advisor/v3_31_deepdive_council_neon|Neon council review]], the tables under `notes/decisions/v3/v31/deep_dive/behaviour/tables/`.
