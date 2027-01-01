# Copier facts: does the network use them?

Written 1 Jan 2027 (SGT). The owner approved the smoke, the training and the scoring ("yes do A first and then B", A being this
test). Frozen by the `freeze` row in `launch_log.tsv`, which holds this file's sha256 and commit. Any later change is a dated
amendment below. Background, the exact input and its limits: `design.md`.

## Question

Blueprint copies the joker to its right; Brainstorm copies the first joker. To the network both look blank: no multiplier, no chips.
If it is shown which joker each would copy, does it buy them more often, and place them better?

## Design

| | |
|---|---|
| Copies | the six 200M copies the low-rate tail used: `v3_synergy_compact` s1, s2, s3 and `v3_anneal_200m` s7, s8, s9 |
| Change | the copier facts (`--copier-facts`): 25 extra numbers on shop and joker-move rows, through three new weight tables that start at zero |
| Unchanged | everything else, as in the tail: 200M to 250M steps, learning rate 3e-5, exploration bonus 0.005, all training aids |
| Comparison | each copy against its own tail run: same 200M start, same 50M more steps, same 1,000 scoring deals, no facts. Already finished |
| Scoring | V3_DEV, 1,000 deals per copy, once, at 250M, with the offer log |
| Command | `launch.sh smoke`, then `launch.sh run`, under launchd from a job copy |

Facts only: no score, no "best target" mark, no ranking, no reward for buying, no mask, no scripted action. The network makes every decision.

## Verdict rule

Change per copy = this test minus its tail run. Each number is the mean of six changes with a 95% t interval over the six copies.

| Measure | Tail | Passes if |
|---|---|---|
| A. Copiers taken: of those affordable in Antes 1 to 5, with a joker slot free and at least one joker held | 166 of 533, 31% | mean up at least 15 points, interval above 0 |
| B. Held copiers copying nothing at boss blinds | 148 of 723, 20% | interval below 0 |
| Guardrail: win rate | 45.2% | mean change better than -2 points |

| Result | Reading | Next |
|---|---|---|
| A and B pass, guardrail holds | the facts are used | propose them for the next full recipe, trained from the first step |
| one of A and B | partly used | report which; no recipe change without a second test |
| neither | not learned from these copies | the facts may still help fresh copies; ask before testing that |
| guardrail fails | harmful here, whatever A and B say | stop and look at the games |

`readout.py` prints the table, both measures and the verdict. Also reported, never used for the verdict: copiers sold, blinds skipped and
joker moves per game, and the two groups separately.

**What it cannot show.**
- A win-rate gain. An affordable copier appears by Ante 5 in about 14% of games, so even 10 more points in those games would be about 1.4
  points overall, and six copies resolve about 3.
- That buying more copiers is right. Measure A only says the facts changed the choice.
- That fresh copies would not learn it, if these do not. They already explore little, and their learning rate is small.
- Small changes. Without any treatment, one copy's share moved by 17 points between 200M and 250M, and the
  three champions differ by up to 20 points from each other. That is why A asks for 15 points.

A 250M score never counts towards the 50% bar. V3_CONF_1 and V3_CONF_2 are not touched.

## Stop rules

- The trainer stops a copy at the first non-finite value.
- A copy whose training win rate over its latest 5M steps falls below 30% is stopped by its checked process id, marked `STOPPED`, and reported
  as a failed copy. `watch.py` reports it; a person stops it. `launch.sh run` then scores its newest checkpoint in a panel of its own, and
  it stays in all three means.
- After a crash: `launch.sh resume SEED...`, then `launch.sh run`. Recovery files are written every 1M steps, so at most about a minute is
  lost. The tail wrote none; the control below shows that writing them does not change training. Every restart gets a log row.

## Before the launch

| Check | State |
|---|---|
| Copy rule against real plays on the engine, 72 boards | passed |
| The facts in C++ equal PyTorch, 3,000 random boards | passed |
| Training actor and evaluator equal PyTorch with non-zero tables, on 384 decisions with copiers held, sold, moved and for sale | passed; five deliberate faults each caught |
| With the flag off, actor values, actions and evaluator choices equal the old code's, bit for bit | passed |
| A converted copy keeps every parent weight and optimizer number | passed, six of six |
| A converted copy plays as its parent: 30 V3_SMOKE games per copy, evaluator, PyTorch and training actor | passed: 27,479 decisions, 0 differ; 1,001 of them had copier facts |
| GPU trainer equals PyTorch: gradients and updated weights, tables zero and non-zero | passed, four cases: within 1 part in a million at full precision, within 0.3% in the mixed precision that real runs use |
| `launch.sh control`: two tail forks with the flag off reprint the tail's own first million steps | passed for s1 and s7: 2,707 logged values, 0 differ (code `edc83883`) |
| `launch.sh smoke`: two short forks with the facts on, 20 smoke deals each | passed (code `f13b73ab`); all three new tables had moved away from zero |
| Crash recovery: s7's smoke killed on purpose and resumed from its recovery file | passed: all 55 weight tables equal an uninterrupted run's, bit for bit |
| Independent review (GPT-6.3-Astra, `notes/decisions/advisor/v3_copier_facts_prelaunch_astra.md`) | done: no blocker in the model or trainer code; three in recovery and the readout, all fixed |

## Cost

| Part | Estimate | Basis |
|---|---|---|
| Training, two batches of three | about 80 min | the tail took that; the new tables add under 3% more weights to the shop and move rows |
| Two panels | about 5 min | the tail |
| Smoke | about 10 min | the tail's smoke, twice |
| Memory, disk | under 5 GB, about 0.8 GB | the tail |
