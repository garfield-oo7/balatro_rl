# POSTED 11 Nov 2026 on the owner's instruction: https://github.com/TylerFlar/jackdaw-balatro/issues/49 (snapshot gist https://gist.github.com/garfield-oo7/2331a205c81d6aea8b78d4a220a862e7; version line changed to "tag v0.2.3, also current main")

Sol review r2 AGREE (`notes/decisions/advisor/rust_port/shop05_bugdraft_sol_r2.md`); its optional Death test line added.
Ready for the owner to post.

Revision 3, 11 Nov 2026 (shop05 build thread), after Sol review r1 (`notes/decisions/advisor/rust_port/shop05_bugdraft_sol_r1.md`):
the fix now points at the engine's own check (`Game::usable_with`) and states the effective maximum as
`min(max_highlighted, 5)`; the reproduction shows the upstream action table; the test requires the legal entries to
survive; citations corrected. Revision 2 had corrected revision 1's fix and test (shop05 facts H1). Evidence:
`bell_rule_probe.py`, `bell_rule_probe_output.txt` in this folder.

**To post:** copy everything below the line. Attach `crash_20261110T132657.814700Z_69321_0.json` (this folder) to the
issue.

---

**Title:** Gym action table offers `UseConsumable` target sets that `step` refuses under The Cerulean Bell

**Version:** jackdaw 0.2.3 (commit cb107f4); reproduced with the 0.2.3 wheel.

**What happens.** Under The Cerulean Bell, one hand card has `ability.forced_selection`. The env's action table and
mask can offer `UseConsumable` with a target set that leaves out that card. For some of these sets `step` raises
`IllegalActionError: the consumable can't be used now`, which ends a vectorised training run. We hit it with The
Tower aimed at a non-forced card. Expected: no action the mask offers raises `IllegalActionError`.

**Why.** `Game::consumable_highlight` (jackdaw-core `action.rs:255-278`) builds the highlight as the forced card first,
then the targets, skipping repeats, and refuses more than five cards. `can_use_consumeable_with` then accepts an
ordinary targeted consumable when `min_highlighted <= highlight size <= min(max_highlighted, 5)`
(`consumables.rs:276-287`). A target set without the forced card therefore gives a highlight of `len(targets) + 1`.
The table builder enumerates entity-and-card targets with `forced = None` (jackdaw-env `gym.rs:455-460`,
`self.card_actions(t, Some(e), lo, hi, None, rng)`), so it offers combinations in the `[min, max]` size range (subject
to hand size and subsampling) without regard to the forced card, including ones `step` refuses.

Engine results on the attached snapshot, forced card at hand index 2, consumable 0 swapped to each card (our probe
script, available on request):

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

Among the target sets the table already enumerates for these ordinary targeted consumables (in an otherwise usable
state), the refused ones are those without the forced card and with `len(targets) + 1 > min(max_highlighted, 5)`.
Adding the forced card cannot break the minimum, because the enumerated sets already meet it. A set without the forced
card and below the maximum is legal; it acts on the same cards as the set with the forced card added.

**Reproduction** (the attached snapshot, saved as `crash.json`: Ante 8, boss `bl_final_bell`, forced 7 of Hearts at
hand index 2, The Tower at consumable index 0):

```python
import json; from jackdaw._core import Game
snap = json.load(open("crash.json"))["detail"][0]["snapshot"]
g = Game.from_snapshot(json.dumps(snap))
table, _ = g.action_table([1, 2, 3, 4])
assert (11, 0, [1]) in table                     # 11 = UseConsumable: The Tower on hand card 1 is offered
g.step(json.dumps(["UseConsumable", 0, [1]]))    # IllegalActionError: the consumable can't be used now
```

**Suggested fix.** When a card is forced, check each offered card-targeted `UseConsumable` with the engine's own
predicate, `Game::usable_with(id, targets, true)` (`legal.rs:246-255`): it builds the forced-first, deduplicated
highlight, enforces the five-card limit and runs the consumable's own check. A size-only rule (drop sets without the
forced card when `len(targets) + 1 > min(max_highlighted, 5)`) gives the same answer for the stock targeted cards, but
note that `consumable_target_info` returns `mod_num` (falling back to `max_highlighted`) without the cap at 5, so it is
not the engine's maximum in general. Do not drop every set without the forced card: sets below the maximum are
accepted, and subsampling may have removed the equivalent set that includes the forced card. Untargeted consumables
(The Hermit, Planets, Temperance, Black Hole) are not affected.

**Suggested test.** On a Cerulean Bell state, for every `UseConsumable` entry the mask offers, `step` on a fresh copy
(`Game.from_snapshot`) must accept it. Comparing with `legal_actions()` does not work: it lists one representative
target set per consumable (`legal.rs:227-232`; on this snapshot only `["UseConsumable", 0, [2]]` and
`["UseConsumable", 1, [2]]`). Since that check alone passes if every consumable entry were removed, also assert what
must stay: The Tower on the forced card and Strength on one non-forced card are offered; The Tower on a non-forced card,
Strength on two non-forced cards and Death on two non-forced cards are not; Death on the forced card plus one other
card stays offered, and no Death entry with fewer than two effective highlighted cards is offered; an untargeted
consumable stays offered.

Aura is outside this report: its target info is `(0, 0, false)`, so it is offered without targets, and under the Bell
the forced card alone fills the highlight (accepted when that card has no edition, `consumables.rs:241-249`).
