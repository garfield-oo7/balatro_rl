# Two runs back to back: gamma 0.997, then the copier facts on the 0.995 recipe

Written 2 Jan 2027 (SGT). The owner approved both, in this order, to run without a stop between them ("so A first and then B back to back";
`../decisions.md`). The bars and details below are this thread's. Frozen by the `freeze` row in `launch_log.tsv`, which holds this file's
sha256 and commit. Any later change is a dated amendment below.

**Gate.** Nothing here trains unless the 0.995 recipe passes its held-out check (`../long_horizon/conf1.md`).

## Design

| | Run A, `v3_gamma997` | Run B, `v3_gamma995_cf` |
|---|---|---|
| Question | 0.99 to 0.995 gave 9 points. Does looking further ahead still give more? | Blueprint and Brainstorm copy another joker. Does a copy that is shown which one, from its first step, win more or use them better? |
| One change | `--gamma` 0.997 instead of 0.995 (the reward scaling uses the same number) | `--copier-facts`, the input tested on finished copies (`../copier_facts/design.md`): facts only, no score, no ranking, no reward |
| New copies | s25 to s30, from zero, 200M steps | s31 to s36, from zero, 200M steps |
| Comparison | `v3_gamma995` s19 to s24, 200M: 535 / 555 / 516 / 516 / 525 / 526 wins, 52.88% | the same six |
| Everything else | the same recipe and code, checked setting by setting | the same |

Scoring: V3_DEV, 1,000 deals per copy, once, at 200M. 50M, 100M and 150M checkpoints are kept and not scored.
B stays on 0.995 whatever A shows: that is what the owner approved, and its comparison copies already exist.
V3_CONF_1 is not used again here. V3_CONF_2 is not touched.

**A move inside a turn has its own discount, 0.997, in both runs.** At 0.995 a joker or hand-card move discounts the future less than a play
does; at 0.997 it discounts it the same. Nothing in the code needs one to be larger. So A also makes moves slightly dearer relative to plays.

## Verdict rule, the same for both runs

Mean of the six new copies minus mean of s19 to s24:

- **V3_DEV win rate**, comparison 52.88%. Bar: **3.0 points**.
- **Training win rate**, mean of the logged rows after 190M steps, comparison 51.49%. Bar: **2.0 points**.

| Result | Reading | Next |
|---|---|---|
| both up by the bar | better | propose it as the base recipe; the owner decides on a held-out check |
| exactly one up by the bar | unclear, no claim | the base stays as it is |
| neither, and not both down | no gain this test can see | the base stays as it is |
| both down by the bar | worse | the base stays as it is; for A, the best value is then below 0.997 |

Every copy counts, whatever it scores, and none is replaced. The rule reads the point values. 95% t intervals (10 degrees of freedom) stand
beside them.

**B, second question: are copiers used?** Reported as yes only if the 95% interval is above 0 for copiers taken (affordable in Antes 1 to 5,
slot free, a joker held), or below 0 for held copiers copying nothing at boss blinds. If the win rate does not pass but one of these does, the facts
are "used, no win-rate gain seen", and the owner chooses.

If either run averages 53% or more on V3_DEV, the standing gate for an attempt at the 50% bar is reached: tell the owner, start nothing.

Also reported, never used for a verdict: games won of those past Ante 6, Violet Vessel, skips, shops, packs, joker sales and moves, when
each copy learned to sell, the training curve, and **hand-card moves** per copy with the plays they changed and the scores they raised.

## What these tests can see

- **A gain of exactly 3 points meets that bar about half the time.** The six comparison copies spread by 1.5 points, little more than the luck of 1,000
  deals. If the new ones spread the same, the interval is about 2 points either way; at the older recipes' spread it is about 4.
- **Run B will probably not show a win-rate gain even if the facts help.** A copier is on offer by Ante 5 in about 14% of games, which caps
  the gain near 1.4 points.
- **Copier use differs hugely between copies.** s19 to s24 took 9%, 42%, 20%, 30%, 15% and 59% of them (177 of 609). At that spread, only a
  change of about 24 points is clear. For held copiers copying nothing (108 of 564) it is about 17 points.
- Both runs use one set of comparison copies. If those six were lucky, both runs look worse than they are.
- One value and one input are tested. A failure at 0.997 says nothing about 0.996.

## Stop rules

`watch.py`, as in the last run: a copy stops itself on a non-finite number. From 50M steps on, a copy whose 5M-step block falls under half of its own best
earlier block is stopped by its checked process id, marked `STOPPED`, scored at its newest checkpoint in a panel of its own, and stays in the means;
its training number is then its own last 10M steps. `watch.py` only reports: this thread stops the copy, marks it and runs `launch.sh run` again.
Memory over 16 GB: stop this thread's other work first. Mac on battery or under 30 GiB of free disk: tell the owner at once. A slow copy is not stopped.

After a crash: `RUN=NAME launch.sh resume SEED...`, then `launch.sh run`, which skips what is finished. Every restart gets a log row. B
starts by itself when A's panels are valid. A's result does not stop B, unless it shows a fault in the trainer, the evaluator or the comparison.

## Before the launch

| Check | State |
|---|---|
| Held-out check of 0.995 | passed: 3,172 of 6,000 on V3_CONF_1, 52.87% against 44.53%, +8.33 points (bar +4) |
| `launch.sh smoke`: (1) s19's recipe and seed print s19's first million steps again; (2) 1M steps from zero with each change, settings equal to s19's but for that change; (3) the three copier tables have moved from zero; (4) 20 smoke deals each | passed (code `89a9eb4d`): 1,281 logged values, 0 differ; 0 unexpected settings in all three; all three tables moved |
| Readout on a stand-in job made of the archived copier-facts copies | passed: reprints their 131 of 525, 133 of 670 and all twelve win counts |
| One fresh read-only blocker review of plan, launcher, checks and readout (GPT-6.3-Astra, `../../advisor/v3_next_two_prelaunch_astra.md`) | done: no blocker; four small remarks, all acted on |

Copier-facts code: its own test checked it against real plays, PyTorch, the GPU trainer and crash recovery (`../copier_facts/prereg.md`). That code is unchanged.

## Cost

| Part | Expected | Basis |
|---|---|---|
| Training, four batches of three | about 9 h | the last run took 4 h 29 min for two |
| Four panels | 6 min | the last run |
| Memory, disk | under 5 GB, about 5 GB | the last run |
