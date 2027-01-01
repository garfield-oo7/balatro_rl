# Copier facts: tell the network what Blueprint and Brainstorm would copy

Draft of 1 Jan 2027. The owner asked for this design. Nothing is built, and building and training each need approval.

## Problem

For each joker the network gets an ID and numbers for mult, multiplier and chips. Blueprint's and Brainstorm's numbers are
blank, because what they do depends on a neighbour. In the champion replay (3,000 games, Antes 1-5):

- Plain Blueprint at $10 with a slot free: taken 3 of 85. Free of charge with a slot free: 7 of 7.
- Taken no more often when a multiplying joker is owned (9%) than when none is (13%).
- 73 of 332 copiers held at boss blinds (22%) were copying nothing.

Scripts and output: `../low_rate_tail/analysis/copier_*`. These are observations. They do not show that buying more copiers would win more.

## Change: facts only

| Moment | New input |
|---|---|
| A copier is for sale or in a pack | for each held joker: can it be copied, and which joker it is |
| A copier is held | the joker it copies now, chains followed, or "nothing" |
| A joker move is being chosen | what each held copier would copy after that move |

The facts come from the engine's own copy rule (`resolve_copy_target` in `fast_scorer.rs`) and the game's "compatible" label.
The network still chooses every purchase and every move.

**Left out on purpose:** score previews, "best target" flags, any ranking, any reward for buying, any mask or scripted move.

## Test

The low-rate tail already holds the comparison group: the same six 200M copies, 50M steps at 3e-5, without the facts. So the
test forks the same six checkpoints with the new inputs starting at zero effect, trains the same 50M steps, and compares each
copy with its own tail run. About 80 minutes of training and 5 of scoring.

| Measure (per copy, paired with its tail run, t interval over six) | Tail baseline | Works if |
|---|---|---|
| Affordable copiers taken, Antes 1-5, slot free, at least one joker held | 166 / 533, 31% (18% to 37% by copy) | up at least 15 points, interval above 0 |
| Held copiers copying nothing at boss blinds | 148 / 723, 20% (14% to 27%) | falls, interval below 0 |
| Win rate on V3_DEV | 45.2% | guardrail: the mean does not fall by 2 points or more |

Both behaviour measures must pass. A win-rate gain is not the test: an affordable copier appears by Ante 5 in only 14% of
games, so even 10 more points in those games is 1.4 points overall, and six copies resolve about 3.

## Risks

- **The trainer is hand-written for the Mac's GPU.** New inputs may need matching changes there and in the fast evaluator,
  with parity tests. Sizing that comes first; it is the main cost.
- **A finished copy may be too settled to change.** It now plays with little exploration and a small learning rate. A
  failure would then mean "not learned from here", not "the facts do not help"; fresh copies would be the next test.
- **Showing examples to older agents did not stick** (shop26 Stage C, entry 72). That test added no missing information.

## Order

Open: the owner said "after this training ends over here". The test does not depend on the half-starting-rate run, because it
forks the 200M copies and its comparison group is finished. The build is what it waits for, and that can be done while the
half-rate run trains. If a later recipe replaces this one, the comparison group must be remade.
If the facts work, the same idea fits other jokers that depend on the deck, such as Baron and the number of Kings.
