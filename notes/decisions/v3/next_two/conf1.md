# Held-out check of the 0.997 recipe

Written 3 Jan 2027, before any of these games was played. The owner approved it the same night, to run after run B has finished
(they picked "Yes, but after B finishes" and wrote "do this"). The bar below was in the question they answered.

| | |
|---|---|
| Copies | `v3_gamma997` s25 to s30, `final.zip` at 200M, all six, the same files that played V3_DEV (sha256 checked against that panel's record) |
| Deals | `V3_CONF_1`, 1,000 per copy, once. No copy of this recipe has played them. `V3_CONF_2` stays untouched |
| Comparison | the champion `v3_gamma995` s19 to s24 on the same deals: 3,172 of 6,000, **52.87%** |
| Evaluator | the job's code copy (`cc261836`) and the flags of the V3_DEV panels. `scripts/` and `native/` are the same as in the champion's check (`43fbfda2`) |
| When | after B's two panels are scored and its job has ended. If B stops early, this waits until B is settled |
| Command | `conf1.sh` beside this file |

| Mean of the six copies minus 52.87% | Reading | Next |
|---|---|---|
| **+2.0 points or more** | the lead holds on fresh deals | 0.997 becomes the champion and the base recipe |
| 0 to +2.0 | the lead shrank | no champion change; back to the owner |
| below 0 | the lead did not hold | the same, and look for the cause first |

Why 2 points and not 3: the recipe already passed the 3-point bar on V3_DEV. This check asks whether a clear lead survives on deals that were not used
to pick it. Every copy counts. The 95% t interval and the gap to the same copies' V3_DEV score (56.78%) are reported and decide nothing.
It replays the same six networks, so it tests new deals, not new training luck.
