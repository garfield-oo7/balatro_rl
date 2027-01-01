# Does the champion protect its interest?

1 Jan 2027. The owner asked whether the agent ever drops below $25 once it has reached it. No new games: the champion replay
(`v3_synergy_compact` s1-s3, 3,000 V3_DEV games). Scripts and full output: `analysis/cash_*.{py,txt}`, `analysis/copier_buys.*`.
Interest is $1 per $5 held at the end of a round, at most $5 at $25.

**It drops below $25 often, and the line itself barely matters to it.**

| | |
|---|---|
| Games that reached $25 and later left a shop below it | 1,996 of 2,866 (70%) |
| Shop visits that started at $25 or more and ended below | 5,421 of 29,239 (19%) |
| Left with $20-24 / $10-19 / under $10 | 54% / 41% / 5% of those |
| Interest lost in the next round | $1.50 on average |
| Back at $25 or more at the next shop | 82% |
| What the money went on | rerolls 44%, jokers 22%, planet packs 13%, vouchers 8%, other 13% |

- It depends on the cash: 72% of visits entered with $25-26 end below $25, 48% with $30-34, 12% with $40-49, 3% with $50-74.
- It leaves the shop slightly more often at exactly $25 (44%) than at $24 (36%) or $26 (38%). For similar jokers it buys about
  as often whether the purchase leaves it just above $25 or just below.
- It paid for a Blueprint or Brainstorm 40 times, 28 of them with $25 or more in hand, and 12 of those took it below $25.
- It hoards late. The median Ante 8 shop is entered with $74 and left with $64. Holding neither Bull nor Bootstraps, which grow
  with cash, it still meets the Ante 8 boss with a median of $55.

Not shown: that spending more would win more. Forcing an older agent to spend above $25 gained nothing (shop05, +0.03 blinds).
