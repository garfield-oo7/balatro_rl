# Offer log: does the champion pass on multiplying jokers?

1 Jan 2027. One replay of `v3_synergy_compact` s1-s3 on V3_DEV (3,000 games) with the offer log, code `8d1d9a21`. Control
passed: wins 481 / 429 / 434, the recorded counts, and the panel is valid. Full table: `offers_readout.txt`, made by
`readout.py offers`.

**Verdict by the frozen rule (50% or less): it passes on them.** In Antes 1 to 5 it took 4,536 of the 10,626 multiplying
jokers it could afford, 42.7% (copies 42.9%, 44.4%, 40.8%).

| Antes 1-5 | Taken / affordable | Share |
|---|---|---|
| Multiplying, all | 4,536 / 10,626 | 42.7% |
| Multiplying, a joker slot free | 3,278 / 6,902 | 47.5% |
| Multiplying, slots full | 1,258 / 3,724 | 33.8% |
| All other jokers | 18,685 / 73,635 | 25.4% |

Money is not the limit: 99% of the multiplying jokers in shops cost no more than the cash in hand when they appeared. The
median cash at that moment was $29 in Ante 3, $39 in Ante 4 and $45 in Ante 5. Shop luck is not it either: 121 of 3,000
games saw none by the end of Ante 5.

## It is selective (found after the fact, not part of the rule)

| Group | Examples, share taken |
|---|---|
| Takes nearly always | Throwback 99%, Ramen 99%, Card Sharp 98%, Baseball 97%, Cavendish 96%, Duo 96%, polychrome on another joker 94% |
| Mostly passes | Blueprint 15%, Brainstorm 25%, Photograph 18%, Hologram 9%, Baron 11%, Trio 13%, Tribe 6%, Family 5% |

Many of the second group only pay off with the right deck or hand type, so a pass can be correct. Blueprint and Brainstorm
copy a neighbouring joker and depend on the joker order, so the low share there is the one most worth a closer look.

## Limits

- The share says what it does, not what each pass cost. Nothing here shows that buying more would win more.
- Games that took more multiplying jokers won more (33% with none, 53% with three), but games that last longer also see
  and take more, so this is not evidence of cause.
- Five slots cannot hold every offer, so 100% was never the target.
