# Round 30 Track S: declared candidates (written before any candidate count)

Written 23 Nov 2026 by the Track S worker, after the joined readout (`trackS.json` `readout`, the group-level
descriptives of the Ante 7 Big and Ante 8 losses and clears) and **before any trigger below was counted**. This file is
committed on its own; the counts, E and the power check come in a later commit from `scripts/round30_tracks.py
candidates`. The plan is `round30/facts_plan.md` section 3 (frozen, sha256 a3a4c773...). Nothing here changes after
the counts are read; any change would be a dated row below this list, with its reason.

Each candidate names one blind, one world (LHF: the played LHF game, else the control fill), one public trigger read
at decision time, one action, the decision point, and what in the records would support f_save and f_risk. The
counting is plan rule 2: per copy over all 3,000 LHF-world games, each game once, at its first qualifying decision;
losses and clears of the named blind separately; trigger games that end before the blind separately; games the
records cannot classify separately.

| Id | Blind, world | Trigger (readable at decision time) | Action | Records basis for f_save, f_risk |
|---|---|---|---|---|
| S1 | Ante 7 Big, LHF | At an Ante 6 or Ante 7 shop visit before the Ante 7 Big, a Planet for the game's most played hand type so far is on offer, and the game keeps at least $25 after buying it | Buy and use the Planet | None possible: the offer menu is not recorded (`offers` empty in every job), so the trigger cannot be read in any game that visited such a shop |
| S2 | Ante 7 Big, LHF | An RR evaluation at an Ante 6 or Ante 7 shop visit before the Ante 7 Big with outcome `no_pass` whose recorded best pair has `r` >= 0.05 and `a` >= 25 (RR's own estimate, computed at that decision) | Execute that pair's trade (sell `sell_key`, buy `buy_key`) | One observed contrast: the Ante 7 Big clear rate of games whose first Ante 6-7 RR swap (outcome `swap`) had `r` in [0.15, 0.30) against trigger games with no Ante 6-7 RR swap. It is a net difference between selected groups; it cannot give f_save and f_risk separately |
| S3 | Ante 7 Big, LHF | The first LH decision of the Ante 7 Big has `best_value` < 0.5 (LH's own search estimate) | Rerun LH for that blind with a deeper search (32 draws, depth 3) | None: no recorded game ran a deeper search |
| S4 | Ante 8 Boss, LHF | The Ante 8 Boss at blind entry is `bl_final_acorn` (public) | LH plays the fight from the public pre-flip roster instead of stepping aside at gate J | Acorn fights where LH logged a decision against those where it stepped aside, if both groups exist; otherwise none |

Reported for every candidate, labelled as arithmetic and never as E: the bound E_max with f_save = 1 and f_risk = 0,
and the break-even f_save (f_risk = 0) that would reach the binding floor E = +0.363 points (rule 4 at the 0.041
spread). w is the named blind's own downstream win rate in the LHF world (wins over clears), with the trigger subset's
w beside it. The power check is reported at the 0.041 spread and at the 0.073 sensitivity.

Not a Track S candidate: rerolling the Ante 8 boss (Track D's DC lever).

## Amendments

(none)
