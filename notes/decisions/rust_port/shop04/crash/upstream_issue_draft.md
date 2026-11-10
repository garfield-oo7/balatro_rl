# DRAFT, not posted (owner round 5 Q4 (i): the owner sees this first; a Sol review before filing)

**Title:** Gym action mask offers a consumable target that `step` refuses under Cerulean Bell (IllegalActionError "the consumable can't be used now")

**Version:** jackdaw 0.2.3 (tree `score-api-023` at cb107f4, label 0.2.3+scoreapi.597d581); reproduced on the 0.2.3
official wheel and on a native build of the same tree.

**What happens.** Under The Cerulean Bell (one hand card has `ability.forced_selection`), the env action mask lists
`UseConsumable` on a 1-target consumable (The Tower, Justice, ...) aimed at a non-forced card. Taking it raises
`IllegalActionError: the consumable can't be used now`, which ends a vectorised training run.

**Why.** `Game::consumable_highlight` (jackdaw-core `action.rs:255-275`) puts the forced card first and then the
targets, so the highlight holds 2 cards and `can_use_consumeable` refuses a `max_highlighted = 1` card
(`action.rs:546-554`). The mask builder enumerates entity-and-card targets with `forced = None`
(jackdaw-env `gym.rs:448-452`, `self.card_actions(t, Some(e), lo, hi, None, rng)`), so it does not account for the
forced card. `Game::legal_actions()` agrees with `step` (it lists only the forced card as a target); the mask does not.

**Reproduction** (snapshot attached: `crash_20261110T132657.814700Z_69321_0.json`, field `detail[0].snapshot`,
Ante 8, boss `bl_final_bell`, forced 7 of Hearts at hand index 2, The Tower at consumable index 0):

```python
import json; from jackdaw._core import Game
snap = json.load(open("crash.json"))["detail"][0]["snapshot"]
g = Game.from_snapshot(json.dumps(snap))
json.loads(g.legal_actions())               # UseConsumable only with target [2]
g.step(json.dumps(["UseConsumable", 0, [1]]))  # IllegalActionError; the env mask had this action legal
```

**Suggested fix.** Pass the forced card into `card_actions` for consumable targets (the forced card must be one of the
targets and counts toward `max`), or mark such actions illegal in the mask when `forced` is set and the target set
excludes it. A test: the mask under Cerulean Bell equals `legal_actions()` for `UseConsumable`.
