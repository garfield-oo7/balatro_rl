# Council review — GPT-6.3 Astra

1. **v3.0 is probably still improving at 30M.** Move on to the next experiment. The evidence for extending this particular recipe is weak.
2. **Ablation A wins under the exploratory rule.** It gained 3.27 percentage points across all three paired training seeds. The cause remains unresolved.
3. **Run A2 next.** Keep the v3 reward and shorten the horizon. Build v3.1 during the day. Verify skip-tag logging before launch.
4. **The comparison passes integrity checks.** Recovery restored the saved states, although continued training was not bit-for-bit reproducible. I found one forced shop exit in an intermediate evaluation and a missing next-pass prerequisite.

## 1. Is v3.0 still improving?

I independently counted wins, blinds beaten and the highest Boss beaten from all 12 curve `results.json` files under [the curve evaluations](~/personal_projects/balatro_rl/jobs/v3a/run/eval/curves). Each point uses the same 200 game seeds per copy.

| Steps | v3.0 wins / 600 | A wins / 600 | v3.0 mean blinds | A mean blinds | v3.0 mean highest Boss | A mean highest Boss |
|---|---:|---:|---:|---:|---:|---:|
| 5M | 0 | 0 | 9.52 | 13.55 | 3.42 | 3.78 |
| 10M | 0 | 10 | 8.70 | 15.27 | 3.58 | 4.31 |
| 15M | 8 | 28 | 9.60 | 17.11 | 4.18 | 4.86 |
| 20M | 19 | 41 | 12.17 | 17.75 | 4.65 | 5.05 |
| 25M | 39 | 64 | 13.04 | 18.72 | 4.94 | 5.38 |
| 30M | 50 | 82 | 14.75 | 18.96 | 5.30 | 5.48 |

The Boss measure matters because skipping changes the number of blinds available to beat. Between 5M and 10M, v3.0 actually progressed further despite beating fewer blinds. Skips rose from 2.23 to 3.52 per game.

**The final interval is encouraging but uncertain.** From 25M to 30M, v3.0 gained 3, 10 and −2 wins across its three copies. Of the paired games, 32 changed from loss to win and 21 from win to loss. Averaging the three changes on each game seed before calculating a normal-approximation 95% interval gives +1.83 points, with an interval of −0.44 to +4.11. For A, the corresponding counts are 45 and 27, giving +3.00 points and +0.33 to +5.67. These intervals describe deal uncertainty for the existing copies.

Training provides supporting evidence. I read all six TensorBoard event streams under the two jobs' `runs/jackdaw_0.2.3/` directories. Mean logged `balatro/win_rate` over 24–25M and 29–30M rose for every v3.0 copy:

- s1 improved from 1.56% to 4.35%.
- s2 improved from 3.33% to 7.65%.
- s3 improved from 2.25% to 5.25%.

These are overlapping 200-episode training windows with sampled actions. They are supporting diagnostics, separate from greedy evaluation.

The draft's final entropy, clipping and approximate KL numbers check out. Across all six copies between 2M and 5M, the lowest explained variance was 0.363, the highest approximate KL was 0.0173 and the largest clip fraction was 0.128. None crossed the instability thresholds in [ADVICE.md §9](<repo>/notes/decisions/v3/ADVICE.md:227). Shop-specific entropy was absent from these event streams, so I could not verify that particular warning.

All six models reached their scheduled floors of approximately 0.00003 learning rate and 0.005 entropy coefficient. The schedules are keyed to cumulative steps in [v3_train.py](~/personal_projects/balatro_rl/jobs/v3/run/scripts/v3_train.py:39).

**Recommendation:** move on. I would reconsider if a broader paired checkpoint comparison showed sustained gains across the copies and v3.1 failed to improve on the winning flat network. I would then test a separately declared continuation from the 30M weights with a new schedule. A fresh longer run answers a different question about allocating the entire training budget.

## 2. Ablation A verdict

The [hypothesis](<repo>/notes/decisions/v3/ablation_a/hypothesis.md:30) requires a pooled improvement of 2–3 points and at least two improved copies. A clears both conditions.

| Training seed | v3.0 | A | Gain | A-only wins | v3.0-only wins |
|---|---:|---:|---:|---:|---:|
| 1 | 6.6% | 9.4% | +2.8 pp | 80 | 52 |
| 2 | 11.8% | 12.9% | +1.1 pp | 90 | 79 |
| 3 | 6.5% | 12.4% | +5.9 pp | 109 | 50 |
| Pooled | 249/3,000 | 347/3,000 | **+3.27 pp** | 279 | 181 |

I reproduced these counts from the [v3.0 raw evaluation](~/personal_projects/balatro_rl/jobs/v3/run/eval/v3_0_30M_dev/results.json) and [A raw evaluation](~/personal_projects/balatro_rl/jobs/v3a/run/eval/v3_0_myopic_30M_dev/results.json). Both committed summaries match their job outputs byte for byte.

**Confidence depends on the question.** The 95% deal-clustered interval for the difference, conditional on these six trained models, is approximately **+1.66 to +4.87 points**. The three paired training-seed differences have a sample standard deviation of 2.43 points. An illustrative paired t interval across those three differences is **−2.78 to +9.31 points**. With only three copies it is imprecise. The exact two-sided copy sign test gives 0.25. This is a good exploratory result with substantial uncertainty about fresh training seeds.

The draft's individual paired tests reproduce. Its pooled p-value of 0.00000566 treats repeated game seeds as independent, so I would remove it from the headline evidence.

**A learns faster early and remains ahead through 30M.** Both recipes have zero wins at 5M, but A already clears more Bosses. A leads in pooled wins at every later checkpoint. The final curve subset overstates A's full-block success. It won 82/600 on the first 200 deals per copy and 265/2,400 on the remaining 800, or 13.67% and 11.04%. There is no observed lower plateau for A.

### What changed in play

I verified the reward implementation in [obscompat.rs](~/personal_projects/balatro_rl/jobs/v3/run/native/crates/balatro_native/src/obscompat.rs:88) and its [blind-credit calculation](~/personal_projects/balatro_rl/jobs/v3/run/native/crates/balatro_native/src/obscompat.rs:628).

- Legacy awards +1 for each actual blind beaten. Skipping forfeits that blind's credit. It imposes no separate −1 action penalty.
- v3 catches up skipped slots when a later blind is beaten. A loss before that happens leaves the credit unpaid.
- The win bonus also changes from +25 to +10, and the step cost changes from zero to −0.02. Both can change shopping and hand-play behaviour independently of skipping.

The raw finals confirm 2.886, 1.671 and 3.593 skips per game for v3.0 and zero for A. However, **241 of v3.0's 249 wins included a skip**. This observation cannot establish whether those skips helped or hurt. The three-copy correlation is a clue for further investigation.

The Boss clear percentages, paired highest-Boss gains of 0.113, 0.115 and 0.261, and paired standard errors of 0.069, 0.067 and 0.072 all reproduce. Antes 5–7 account for 1,832 v3.0 losses and 1,844 A losses.

The shop comparison also holds. v3.0 opened 36,235 packs and redeemed 862 vouchers. A opened 20,703 and redeemed 3,471. Ante 8 shop-entry cash medians were $23 across 2,215 visits and $50 across 2,527 visits. These are conditional on reaching those shops.

## 3. Next training pass

**Run A2 with the existing v3.0 network, gamma 0.99, GAE lambda 0.95, v3 reward, AO1 and three paired training seeds.** Keep the 30M schedule for comparability. Build the entity network separately during the day.

**Hypothesis:** the shorter horizon retains a substantial part of A's win-rate improvement while preserving the owner's skip-neutral reward. Compare A2 with v3.0 to estimate the horizon change under v3 reward. Compare A2 with A to estimate the combined reward change under the short horizon. Neither comparison isolates skipping.

This uses the Week 2 validation opportunity in [ADVICE.md](<repo>/notes/decisions/v3/ADVICE.md:250). It is a proposed departure from the hypothesis's literal instruction to carry A forward. The owner should decide that departure explicitly.

Two prerequisites affect the choice.

1. **Legacy reward bypasses the softlock fix.** The owner's [decisions](<repo>/notes/decisions/v3/decisions.md:28) require the next pass to count softlocks as losses. Both [Rust](<repo>/native/crates/balatro_native/src/obscompat.rs:675) and [Python](<repo>/scripts/balatro_wrappers.py:449) apply that change exclusively to v3 reward. Candidate 1 would still truncate a softlock.
2. **I could not verify skip-tag logging on main.** Remote `main` resolved to `5fad5af3`. Its [v3_eval.py](<repo>/scripts/v3_eval.py:93) counts `SkipBlind` but records no tag. The existing [tag extractor](<repo>/scripts/rust_shop_panel.py:146) runs through `exec_log`, enabled only for the Round 30 route at line 565. The separate skip census on `origin/v3-skip-census` is a diagnostic replay. Verify production logging before launch.

At the measured 754–759 steps/s, 30M takes roughly 11 hours per concurrent copy. Budget two normal approved nights including evaluation. The owner's normal window is nine hours.

## 4. Integrity

**No finding invalidates the primary comparison.**

- **Code and models.** Both job checkouts resolve to `e89087c3`. All six initial manifests and their recovery entries identify that commit and native module `d8ebfb0f…`, with clean scripts and native flags. I verified the six final model hashes and all raw evaluation model identities. The substantive recipe differences are gamma, lambda and reward.
- **Recovery.** The [launch log](<repo>/notes/decisions/v3/night2_launch_log.tsv) and [watchdog log](~/personal_projects/balatro_rl/jobs/v3a/run/logs/watchdog.log) document two unexplained training interruptions followed by a deliberate relaunch. I verified all nine A checkpoint ZIPs and nine matching resume bundles against `artifacts.jsonl`. Recovery steps were 393,216, 491,520 and 737,280. All six final ZIPs contain 30,007,296 steps and 18,315 updates.
- **Exactness.** The trainer verifies in-flight deals, state, observations and masks and restores normalization and random-number states. All three A copies have 24 resume records, eight per restart. Sequential deal counts reconcile after allowing for discarded tails. Overlapping TensorBoard updates differ by up to approximately 0.00000048 in entropy loss. This agrees with the documented [Mac replay limitation](<repo>/notes/decisions/v3/day1_dead_end.md:40). I cannot establish the original kill mechanism or the counterfactual uninterrupted result.
- **Training deal streams.** The copies share deterministic game-seed prefixes and ordering, but consume different lengths. For example, s1 reached 356,082 distinct training deals in v3.0 and 293,242 in A, calculated from the final eight worker counters in `deals.jsonl`.
- **Evaluation.** All 14 outputs contain exactly the declared game seeds once per copy, with complete game-end and mechanics records. The final curve points match their corresponding 1,000-deal evaluations on every shared deal for wins, blinds, highest Boss and skips. The evaluator uses [deterministic prediction](~/personal_projects/balatro_rl/jobs/v3/run/scripts/rust_scripted_shop.py:2084). I found no confirmation-block or panel deals in these outputs.
- **AO1.** Every copy at every evaluation point has actual reorder events. Raw final `ao_log` counts reproduce 43,911 firings and 4,754 changes for v3.0, and 56,295 firings and 3,170 changes for A. Training manifests and `jl/changing` also confirm active AO1.
- **Exceptions.** Finals have zero dead ends, truncations, forced exits and masked moves. The [15M v3.0 curve](~/personal_projects/balatro_rl/jobs/v3a/run/eval/curves/v3_0_15040512_dev200/summary.json:123) has one forced exit, s3 on game seed 1100084. The known v3.0 training dead end occurred at step 25,005,480 in [s3's record](~/personal_projects/balatro_rl/jobs/v3/run/runs/jackdaw_0.2.3/v3_0_s3/dead_ends.jsonl). Neither changes the final win counts.

## Disagreements with the coordinator's draft readout

1. **“Pre-registered rule”** should say “pre-specified exploratory rule.” The accepted plan explicitly distinguishes those tracks. The hypothesis commit timestamp is nine seconds after the logged launch, so I could not independently establish its precise pre-launch timing.
2. **“The gain came from the observation, actions and critic”** overstates attribution. A establishes that the long-horizon and v3-reward bundle was unnecessary to reach these development results. It does not isolate the other changes from older agents.
3. **“Ahead at every point”** overlooks the 5M win-rate tie. The Boss measure shows an early progress advantage.
4. **“Never skip”** applies to the greedy evaluations. A's training TensorBoard records nonzero skip shares, particularly early.
5. **The A2 interpretation is too strong.** Matching A would support the short horizon under v3 reward. Falling back would implicate the reward bundle or its interaction with the horizon. Neither establishes whether skips are harmful.
6. **“Both on main” and “one night”** are unsupported for the reasons above. These are the most consequential corrections before approving another launch.
7. **“Resumed exactly”** needs a distinction between exact checkpoint restoration and numerical reproducibility of subsequent updates.
8. **Minor numerical correction.** A opened 104 Standard packs in 3,000 games, or 0.0347 per game. Report 0.035 or 0.03 instead of 0.04. The other shop figures reproduce. The reduced Spectral exposure makes the Immolate route less available, but the evaluation does not count Immolate picks directly.
9. **Uncertainty should be paired and clustered.** Keep the descriptive Wilson intervals if useful, add the deal-clustered difference, and make the three-copy uncertainty explicit. The reported explained-variance difference also cannot identify the shorter horizon as its cause because the reward targets changed.

**Score: 8/10.** The primary result, paired counts, learning curves and behavioural observations are reliable. Correct the causal claims, distinguish the two kinds of uncertainty, and resolve the softlock, skip-logging and overnight-budget issues to raise it to 10/10.
