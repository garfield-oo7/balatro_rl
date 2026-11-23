DISAGREE

Sol, round 3. I verified plan v3 at SHA-256
`f28e6a50e69e059ef46bd61a9388b16943b011e4eca59bb3bba194e22cb72e91`
and the brief at SHA-256
`4cf92c2d04b7e3e6c5cab6c6dae752db67e03426035212b971769c7bfc5d5468`.

## Round 2 objections

- **Sol B1 and Opus N1, resolved.** Section 3.5 adds `rr_steps` to both arms, sets `dc_steps` to zero in control, and
  reconciles treatment DC steps to accepted actions and events. The RR and AO checks stay in force. I checked both
  B00 outputs against their pinned Round 29 readout hashes. All 220 rows pass the corrected reference formula and RR
  counter formula. The v2 formula fails 200. Sections 7.3 and 8.4 apply the corrected invariant to the evidence.
  [Plan §3.5](../round30_plan.md#35-step-accounting-of-the-dc-actions)
  [RR gate](../../../../scripts/shop25_check.py#L544)
  [Pinned readout](../round29/stageB/readoutB.json)
- **Sol B4, resolved for approval and admission.** Section 7.6(ii) requires the two-machine check, agreeing lists,
  minimum offer share, and enough offers for the unchanged sample size. It pins both blocks' full schedules and
  recalculates hours before approval or play. Section 10 binds the amendment hash to jobs in either block. The
  remaining sizing objection concerns when the checker reaches 7.6(ii).
  [Plan §7.6](../round30_plan.md#76-sizing-for-stage-b-fixed-before-stage-a-data)
  [Deal permissions](../round30_plan.md#10-deal-permissions-frozen)
- **Sol B5, resolved.** Sections 1 and 8.8 attribute the win difference to the whole rule. The tables show the original
  and selected boss, the arm, and paired gains and losses by reroll status. The policy weights stay fixed. The report
  identifies the hidden voucher bit.
  [Plan §1](../round30_plan.md#1-question-hypothesis-forecast-what-the-test-estimates)
  [Plan §8.8](../round30_plan.md#88-routes-fixed-before-data)

## Blocking item

**B1. The provisional two-block screen count can produce the wrong S3 decision.** Section 7.6 defines the council
region by `T(N_sized) <= 30 h` and sends everything else to the stop region. It then permits a provisional estimate of
the second block's screen count before the amendment. If the provisional hours exceed 30, the literal region test
can stop Stage A before the exact count is available. The exact check added by Sol r2 B4 prevents an over-budget
launch. The converse still matters because an S3 stop closes the round.

For example, `s_A = 0.136` gives `N_sized = 1,900`. The first block has 48 exact screen checks over its full scheduled
offer range. Scaling that rate to the remaining 680 offers gives about 27 more. Suppose the second block passes its
checks and has 20 exact screen checks. With illustrative inputs of 28.55 hours before screen checks, `c0 = 103 s`,
and `f = 1.42`, the estimate gives 30.07 hours. The exact schedule gives 29.93 hours and belongs in the council
region. These are arithmetic examples. Stage A timings and the second block's exact count are still unknown.
[Plan §§7.5–7.6](../round30_plan.md#75-stop-rules-valid-evidence-every-rule-that-fires-is-reported-s1-s2-or-s3-stops-round-30-before-stage-b-with-a-descriptive-spent-deal-result-and-the-baseline-unchanged)
[F1 list](../round30/facts/voucher_list_983000_985999.tsv)

Insert after the hours formula in §7.6 and replace the sentence that authorizes the provisional estimate with:

> Apply the hour thresholds to exact M for the scheduled ranges. If the other Stage A stop checks pass and
> 1,220 < N_sized <= 2,440, complete the two-block checks in (ii) at N_off = N_sized before classifying the schedule
> as council or stop. A provisional M or T is for planning only. If the block checks fail or the exact T exceeds 30
> hours, stop under S3. Otherwise the council confirms that exact schedule or cancels. Keep the amendment and
> admission requirements below.

## Should fix at freeze

- Clarify §8.3 so the 20 screen checks apply to each scheduled block. If a block's scheduled range has fewer than 20
  screened-out deals, it cannot supply the required check sample. Make that a schedule check before approval. At the
  smallest two-block size, the second block contributes 30 offered deals, so its full-block offer share alone cannot
  establish the screen floor for its scheduled prefix.
- Define chunk boundaries by the pinned ordered offered list. At a two-block boundary, say whether the one 50-offer
  chunk can contain offers from both blocks. Assign a screen check between chunk ranges by a fixed rule within its
  own block. This keeps the schedule reproducible across the checker and admission code.
- State in the §10 table that the second block rejects all play from the freeze until the dated amendment admits the
  exact Stage B games. This makes the worker rule match the reservation in §7.6.

## Answers to §14

1. Yes. Sol r2 B1 and Opus r2 N1 are resolved by the accounting invariant. Sol r2 B4 is resolved for the schedule
   amendment and launch permission. Sol r2 B5 is resolved by the whole-rule write-up.
2. Yes. The provisional estimate added to §7.6 can incorrectly stop an affordable Stage B schedule. The replacement
   above leaves the sample size, exact time ceiling, permissions, and evidence gates intact.

## Independent checks

From the pinned F4 rows, I counted 533 purchase-qualified pairs and 51 predicted rerolls, split 13, 13, and 25 by copy.
I recomputed the in-sample loss rates from arrivals and wins and used the Round 27 arrival and win counts for the
sensitivity. Averaging each predicted reroll's loss-rate difference against the four possible replacements and
dividing the sum by 3,000 gives +0.395552719 and +0.488272791 percentage points, respectively. The lower value is
the F4 gate. The 1,220 fresh offers give `δ = 0.009726706` in win-rate units per offered deal. The three sizing
examples round up to 700, 850, and 2,400 offers. The power sketch's scenario M stays descriptive. The rule sizes from
the observed Stage A spread.
[F4 game rows](../round30/facts/f4_games.tsv)
[F4 loss counts](../round30/facts/f4.json)
[Power check](../round30/power_check.md)

I used records and plan text for these checks. Engine behavior and second-block freshness remain for the prescribed
build tests and no-play checks.
