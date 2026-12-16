# v3.1 single-change tests L and S: one-page hypothesis (16 Dec 2026, written before any code)

Owner, 16 Dec about 16:55 SGT: "just run and build that into entity tests now in the afternoon ... then in the meantime we
can work on A2 afterwards with all of the tarot card fixes as well." This approves the launch of both arms on the
MacBook this afternoon and evening, once the checks below pass.

## Question

v3.1 (entity network, A2's recipe) won 80 of 3,000 V3_DEV games against A2's 408. The deep dive
(`notes/decisions/v3/v31/deep_dive/`, two reports and two council reviews) found no bug, but did find two design
suspects, neither yet linked to wins:

- **L, the latent grows unchecked.** v3.1's actor trunk output (the "latent") grows from about 0.7 to 6.3 in size
  while A2's stays near 1.5-1.9; the same parameter step then moves the policy about 3x as far (approx_kl 0.03 vs 0.01).
- **S, the shop sees the game faintly.** v3.1's shop head reads only the latent. A2's shop head also reads `global`,
  the joker rows, the consumable rows, pooled held-joker embeddings and the pooled shop offers directly
  (`scripts/shop_head.py` `shop_context`).

Does either single change, alone, bring v3.1's learning up to A2's pace by 5M steps?

## The two arms (one change each, both off by default)

- **Arm L** (`v3_1L_sK`): v3.1 plus a LayerNorm on the actor's trunk output, before every actor head (action_net, hand
  head, shop head). The critic is unchanged.
- **Arm S** (`v3_1S_sK`): v3.1 plus A2's direct shop context: the shop head's context projection reads `[latent,
  global, joker rows, consumable rows, pooled held-joker key embeddings, pooled offers]` as A2's does, built from v3.1's
  own modules.

Everything else is the V31 recipe (`tests/test_v3_trainer.py` `V31`): A2's recipe, `--policy v31 --hand-cap 32`, seeds
1-3, the same deal streams, and the 30M schedules (`--schedule-steps 30000000`), trained to `--timesteps 5000000`. So
at 5M each arm sits at the same schedule point as A2 and v3.1 did at 5M. The arms run one after the other, 3 copies at
a time, about 3.2 hours each.

## Reading at 5M (fixed before launch)

Two measures, checked against the runs we already have (16 Dec):

| Measure at 5M | A2 copies | v3.1 copies | Pass bar |
|---|---|---|---|
| Training mean ante reached (SB3 log, 0.5M window ending at 5M) | 3.83 / 3.75 / 3.90 | 3.45 / 3.50 / 3.41 | 3.65 or more in at least 2 of 3 copies |
| Share of the 600 curve games (first 200 V3_DEV deals x 3) beating the Ante 5 Boss | 35% pooled | 24% pooled | 30% or more pooled |

Both bars separate every A2 copy from every v3.1 copy on the first measure, and the pooled values on the second.

- **An arm passes** only if it meets both bars. It then becomes a candidate for a 15M continuation (it needs 30 or
  more wins of 600 there; A2 had 37, v3.1 had 9), which goes to the owner first.
- **Neither arm passes:** the entity network is set aside; all following nights go to A2.
- **Both pass:** the owner chooses (combine them, or take the one with the higher Ante 5 Boss share).

Diagnostics, reported but not part of the bar: approx_kl and clip fraction against A2 and v3.1 at the same steps; the
latent size; wins at 5M (both A2 and v3.1 had 0-2, so wins cannot judge 5M).

## Confounds

- Two arms, three copies each, one 5M point: directional only. A pass says "worth a longer run", not "better than A2".
- The Mac is shared with a video-rendering thread; speed affects the clock, not the per-step result.
- `hand_cap=8` and every existing recipe stay byte for byte (golden check) because both flags default off.

## Correction before launch (16 Dec, before install)

The reference antes in the table above (A2 3.83 / 3.75 / 3.90, v3.1 3.45 / 3.50 / 3.41) came from the 0.5M window
5.0M-5.5M, not the window ending at 5M that the text names (my bucketing error, found by the build agent). The arms stop
at 5M, so the gate reads the window 4.5M-5.0M, as the text says. In that window A2 reads 3.75 / 3.89 / 3.87 and v3.1
3.46 / 3.47 / 3.42: the 3.65 bar still separates every A2 copy from every v3.1 copy. The bars are unchanged.
