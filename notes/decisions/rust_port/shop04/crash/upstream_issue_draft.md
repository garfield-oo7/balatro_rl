# DRAFT, not posted (owner round 5 Q4 (i), round 6 Q6: Sol reviews this draft, then the owner posts it; no agent posts)

Revision 2, 11 Nov 2026 (shop05 build thread): the suggested fix and the test are corrected (shop05 facts H1; owner
round 6 "Correction found while planning"). Revision 1 said the forced card must be one of the targets; the engine
accepts some target sets without it. Evidence: `bell_rule_probe.py` and `bell_rule_probe_output.txt` in this folder.

---

**Title:** Gym action mask offers `UseConsumable` target sets that `step` refuses under The Cerulean Bell

**Version:** jackdaw 0.2.3 (tree `score-api-023` at cb107f4, label 0.2.3+scoreapi.597d581); reproduced on the 0.2.3
wheel and on a native build of the same tree.

**What happens.** Under The Cerulean Bell, one hand card has `ability.forced_selection`. The env action mask can list
`UseConsumable` with a target set that leaves out that card. For some of these sets `step` raises
`IllegalActionError: the consumable can't be used now`, which ends a vectorised training run. We hit it with The
Tower aimed at a non-forced card.

**Why.** `Game::consumable_highlight` (jackdaw-core `action.rs:255-278`) builds the highlight as the forced card first,
then the targets, skipping repeats. `can_use_consumeable` then accepts an ordinary targeted consumable only when
`min_highlighted <= highlight size <= mod_num` (`consumables.rs:276-287`, `mod_num = min(max_highlighted, 5)`).
A target set without the forced card therefore gives a highlight of `len(targets) + 1`, refused when that exceeds the
maximum. The mask builder enumerates entity-and-card targets with `forced = None` (jackdaw-env `gym.rs:448-452`,
`self.card_actions(t, Some(e), lo, hi, None, rng)`), so it lists sets of every size from `min` to `max` without the
forced card, including the ones `step` will refuse.

Which sets are refused (engine, the snapshot below, forced card at hand index 2; `bell_rule_probe_output.txt`):

| Consumable (min, max) | Targets | `step` |
|---|---|---|
| The Tower (1, 1) | [1] | refused |
| The Tower (1, 1) | [2] (the forced card) | accepted |
| Strength (1, 2) | [1] | **accepted** (acts on the forced card and card 1) |
| Strength (1, 2) | [1, 3] | refused |
| Strength (1, 2) | [2, 1] | accepted |
| Death (2, 2) | [1, 3] | refused |
| Death (2, 2) | [2, 1] | accepted |
| Mars (untargeted) | none | accepted |

So the refused sets are exactly those without the forced card and with `len(targets) + 1 > max`. A set without the
forced card and below the maximum is legal; it acts on the same cards as the set with the forced card added.

**Reproduction** (snapshot attached: `crash_20261110T132657.814700Z_69321_0.json`, field `detail[0].snapshot`, Ante 8,
boss `bl_final_bell`, forced 7 of Hearts at hand index 2, The Tower at consumable index 0):

```python
import json; from jackdaw._core import Game
snap = json.load(open("crash.json"))["detail"][0]["snapshot"]
g = Game.from_snapshot(json.dumps(snap))
g.step(json.dumps(["UseConsumable", 0, [1]]))  # IllegalActionError; the env mask had this action legal
```

**Suggested fix.** In the mask, for a card-targeted `UseConsumable` entry, treat it as illegal when a forced card exists,
the forced card is not among the targets, and `len(targets) + 1 > max_cards` (the `max_cards` of
`consumable_target_info`). Do not drop every set without the forced card: sets below the maximum are accepted by
`step`, and the table may have subsampled away the equivalent set that does include the forced card. (Equivalently,
pass the forced card to `card_actions` for consumables only if it then counts toward `max` and keeps the below-max sets;
whichever is simpler for the maintainers.) Untargeted consumables (The Hermit, Planets, Temperance, Black Hole) are not
affected.

**Suggested test.** Under a Cerulean Bell state, for every `UseConsumable` entry the mask marks legal, `step` on a copy
of the game (`Game.from_snapshot`) must accept it. A comparison with `legal_actions()` does not work:
`usable_consumables` lists one representative target set per consumable (jackdaw-core `legal.rs:224-231`); on the
snapshot above it lists only `["UseConsumable", 0, [2]]` and `["UseConsumable", 1, [2]]`. Cases worth covering: a
1-target consumable without the forced card (refused), a 2-target consumable with one non-forced target (accepted) and
with two (refused), sets that include the forced card (accepted), an untargeted consumable (accepted).

**Not part of this report.** Aura: `consumable_target_info` returns `(0, 0, false)` for it, so the gym mask offers it
with no targets. Under the Bell the forced card fills the highlight and the use is accepted when that card has no
edition (probe: Aura on [2] accepted, on [1] refused). How Aura should be targeted in general is a separate question.
