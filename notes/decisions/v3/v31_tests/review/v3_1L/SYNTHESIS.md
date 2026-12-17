# Arm L (latent LayerNorm) at 5M: synthesis of the blind review (17 Dec 2026, 04:15 SGT)

Two analysts evaluated arm L on their own (`analyst_1/REPORT.md`, `analyst_2/REPORT.md`, from `../analyst_brief.md`).
Two council seats reviewed both reports without knowing who wrote which (`council/seat_a.md`, `council/seat_b.md`,
from `../council_brief.md`). Who wrote which file: `../REVIEWERS.md` (revealed after arm S's council finished).

## Gate (hypothesis.md): PASS on both bars, agreed by all four

| Bar | Arm L | A2 | v3.1 | Bar | Margin |
|---|---|---|---|---|---|
| Training mean ante, (4.5M, 5.0M], s1 / s2 / s3 | 3.82 / 3.95 / 3.81 | 3.75 / 3.89 / 3.87 | 3.46 / 3.47 / 3.42 | ≥3.65 in 2 of 3 | 3 of 3; smallest +0.16 |
| Ante 5 Boss beaten, 600 curve games | 34.0% (34.5 / 44.0 / 23.5) | 35.3% | 24.3% | ≥30% pooled | +4.0 points, narrow |

- Bar 1 is a clear pass. Bar 2 is narrow: the copies spread from 23.5% to 44%, and without s2 the pooled share is
  about 29%. Seat a puts the chance that three fresh seeds land under 30% at about 1 in 5.
- Paired on the same 200 deals: L minus A2 is −1.3 points (95% range −6.0 to +3.3); L minus v3.1 is +9.7 points
  (+5.0 to +14.3).
- No bug, broken evaluation or new confound found by any of the four. ao_check PASS.

## What the arm shows (agreed)

1. **The LayerNorm did its job, in part.** The input to the actor heads is now bounded (per-element RMS about 1.1;
   L2 norm about 17-18 on a width of about 256: the two reports used these two scales). The trunk output before the
   LayerNorm still grows. approx_kl stopped rising and closed 42% of its gap to A2 (0.022 against v3.1's 0.029 and
   A2's 0.013); clip fraction closed 64%.
2. **Learning pace now matches A2 to 5M.** L's training ante passed v3.1's at about 2.5M and ran level with A2's from
   about 3.5M. At 5M, L matches plain v3.1 at 10M on the curve games.
3. **One v3.1 habit is gone, one has spread.** All three L copies now skip blinds (v3.1's s2 never did). But s1 and s3
   almost never sell jokers in the shop (5 of 2,071 and 2 of 1,916 visits), while s2 sells about 0.4 per visit and is
   the best copy. Plain v3.1's s1 had the same habit at 5M and kept it at 10M and 15M. This is the main risk for the
   15M bar.
4. **The shop still under-spends** (seat b; checked by me from the three `results.json` files). Entry cash at Ante 4-6
   shops: L median $30 (copies $29 / $32 / $30), v3.1 $19, A2 $15; visits at $60 or more: L 16.1%, v3.1 11.3%, A2 7.6%.
   This holds in the best copy too. Whether that cash is wasted depends on the interest cap: on Red Deck, White Stake
   interest stops at $25 held, unless the run owns Seed Money (cap $50) or Money Tree (cap $100), or a joker such as
   To the Moon. In L's 600 curve games Seed Money was redeemed in 11, Money Tree in none and To the Moon held at the end
   of none (owner's correction, 17 Dec; counts from `eval/v3_1L_5M_dev200/results.json`), so in most games cash
   above $25 earned nothing extra.
5. Skipping still treats all 24 tags almost alike (tag entropy 3.11-3.15 against A2's 2.81-3.03).
6. Not judgeable at 5M: wins (L 1, A2 2, v3.1 1 of 600), and the 5M-10M stretch where A2 pulled away from v3.1.

## Where the reviewers split: what to run next

Both seats agree that nothing can launch before tonight's 23:00 window, so waiting for arm S's gate (about 07:20 SGT)
costs nothing. They split on the default after that:

- **Seat a (ranks Report 2 first):** continue L alone to 15M tonight, about 7.2 hours (one night), with a 10M curve
  point and tripwires on Ante 5 Boss share, approx_kl and shop sells per copy. If S also passes, the owner chooses, as
  pre-registered. Any L+S run needs its own 5M check first.
- **Seat b (ranks Report 1 first):** if S passes, or fixes the shop-sell and cash habits even while missing the gate,
  run L+S combined (5M check, then 15M), rather than spend a night on L alone with 2 of 3 copies already locked out of
  selling. If S fails and does not fix selling, continue L to 15M with seat a's tripwires.

Corrections the council made to the analysts, both accepted: +10M steps of L takes about 7.2 h, not 6.4 h (measured
active speed 386-393 steps/s); L+S from scratch to 15M takes about 10.7 h, which is two nights, not one.

## Open for the owner after arm S's gate

The pre-registration says a passing arm's 15M continuation goes to the owner, and that if both arms pass the owner
chooses. The choice will be one of: L alone to 15M (one night), L+S from scratch (a 5M check of about 3.6 h one night, then about
7.2 h more the next night to 15M), or S alone, depending on S. This synthesis adds no recommendation of its own until S is read.
