"""Probe jackdaw 42404f6's Spectral handlers against vanilla 1.0.1o (notes/research/spectral_cards.md, section 2).

Each check builds a real run (Red Deck, White Stake, non-panel seed), selects the first blind, then edits the
state (adds the Spectral and jokers) and uses the card through jackdaw's own step(). Prints one block per check.
Usage: .balatro/bin/python notes/research/spectral_probe/probe_mismatches.py
"""
from jackdaw.engine.actions import SelectBlind, UseConsumable
from jackdaw.engine.card_factory import create_consumable, create_joker
from jackdaw.engine.consumables import consumable_block_reason
from jackdaw.engine.game import step
from jackdaw.engine.run_init import initialize_run


def fresh(seed="PROBE6001"):
    gs = initialize_run("b_red", 1, seed)
    step(gs, SelectBlind())
    return gs


def use(gs, key, targets=None):
    gs["consumables"] = [create_consumable(key)]
    reason = consumable_block_reason(gs["consumables"][0], gs)
    try:
        step(gs, UseConsumable(card_index=0, target_indices=targets))
        return reason, "used"
    except Exception as e:  # noqa: BLE001
        return reason, f"raised {type(e).__name__}: {e}"


def jok(gs):
    return [(j.center_key, (j.edition or None)) for j in gs["jokers"]]


print("== 1. Ectoplasm twice (vanilla: hand size -1 then -2, card.lua 1495-1497) ==")
gs = fresh()
gs["jokers"] = [create_joker("j_joker"), create_joker("j_greedy_joker")]
print("hand_size start", gs["hand_size"], "ecto_minus", gs.get("ecto_minus"))
for i in (1, 2, 3):
    gs["jokers"].append(create_joker("j_lusty_joker"))
    print(f"use {i}:", use(gs, "c_ectoplasm"), "-> hand_size", gs["hand_size"], "ecto_minus", gs.get("ecto_minus"))

print("\n== 2. Ankh with 5/5 jokers (vanilla Card:check_use refuses: card.lua 1581-1588) ==")
gs = fresh()
gs["jokers"] = [create_joker(k) for k in ("j_joker", "j_greedy_joker", "j_lusty_joker", "j_wrathful_joker", "j_gluttenous_joker")]
print("before", gs["joker_slots"], jok(gs))
print("mask reason (None = offered):", use(gs, "c_ankh"))
print("after ", gs["joker_slots"], jok(gs))

print("\n== 3. Ankh with 2/5 jokers, the only joker Negative (vanilla strips Negative from the copy, card.lua 1445-1449) ==")
gs = fresh()
neg = create_joker("j_joker", edition={"negative": True})
gs["jokers"] = [neg]
gs["joker_slots"] = 6  # a Negative joker raises the cap by one (as add_to_deck would)
print("before slots", gs["joker_slots"], jok(gs))
print(use(gs, "c_ankh"))
print("after  slots", gs["joker_slots"], jok(gs))

print("\n== 4. Ankh with 3/5 jokers, plain (control) ==")
gs = fresh()
gs["jokers"] = [create_joker(k) for k in ("j_joker", "j_greedy_joker", "j_lusty_joker")]
print(use(gs, "c_ankh")); print("after", jok(gs))

print("\n== 5. Hex / Ectoplasm with only a debuffed editionless joker (vanilla does not exclude debuffed, card.lua 4218-4222) ==")
gs = fresh()
j = create_joker("j_joker"); j.debuff = True
gs["jokers"] = [j]
print("Hex:", use(gs, "c_hex"))
gs["jokers"] = [j]
print("Ectoplasm:", use(gs, "c_ectoplasm"))

print("\n== 6. Familiar with Hologram held (vanilla: playing_card_joker_effects -> Hologram +X0.25 per card, card.lua 1336) ==")
gs = fresh()
h = create_joker("j_hologram"); gs["jokers"] = [h]
before = dict(h.ability)
deck_n = len(gs["deck"]) + len(gs["hand"])
print(use(gs, "c_familiar"))
print("cards (deck+hand) before", deck_n, "after", len(gs["deck"]) + len(gs["hand"]), "hand", len(gs["hand"]))
print("hologram x_mult before", before.get("x_mult"), "after", h.ability.get("x_mult"))
print("new cards:", [(c.base.rank.value, c.base.suit.value, c.center_key) for c in gs["hand"] if c.center_key != "c_base"][:6])

print("\n== 7. Cryptid on hand card 0 with Hologram ==")
gs = fresh(); h = create_joker("j_hologram"); gs["jokers"] = [h]
n0 = len(gs["hand"])
print(use(gs, "c_cryptid", (0,)), "hand", n0, "->", len(gs["hand"]), "hologram x_mult", h.ability.get("x_mult"))

print("\n== 8. Immolate: money and hand ==")
gs = fresh(); d0 = gs["dollars"]; n0 = len(gs["hand"])
print(use(gs, "c_immolate"), "dollars", d0, "->", gs["dollars"], "hand", n0, "->", len(gs["hand"]))

print("\n== 9. Wraith at $25: money and joker rarity ==")
gs = fresh(); gs["dollars"] = 25; gs["jokers"] = []
print(use(gs, "c_wraith"), "dollars ->", gs["dollars"], [(j.center_key, j.ability.get("rarity", j.config.get("rarity") if hasattr(j, "config") else None)) for j in gs["jokers"]])

print("\n== 10. The Soul x5 on different seeds: which Legendary ==")
for s in range(5):
    gs = fresh(f"PROBESOUL{s}"); gs["jokers"] = []
    use(gs, "c_soul"); print(s, jok(gs))

print("\n== 11. Black Hole: hand levels ==")
gs = fresh(); hl = gs["hand_levels"]
print(use(gs, "c_black_hole"))
print({ht.value: st.level for ht, st in list(hl._hands.items())[:12]})

print("\n== 12. Sigil / Ouija ==")
gs = fresh(); hs = gs["hand_size"]
print("Sigil", use(gs, "c_sigil"), sorted({c.base.suit.value for c in gs["hand"]}))
print("Ouija", use(gs, "c_ouija"), sorted({c.base.rank.value for c in gs["hand"]}), "hand_size", hs, "->", gs["hand_size"])

print("\n== 13. Seal spectrals and Aura on hand card 0 ==")
for key in ("c_talisman", "c_deja_vu", "c_trance", "c_medium", "c_aura"):
    gs = fresh(); c = gs["hand"][0]
    print(key, use(gs, key, (0,)), "seal", c.seal, "edition", c.edition)

print("\n== 14. Mask on an empty consumable use outside a hand (SHOP-like: hand empty) for hand spectrals ==")
gs = initialize_run("b_red", 1, "PROBE6001")
for key in ("c_familiar", "c_immolate", "c_cryptid", "c_deja_vu", "c_black_hole", "c_soul", "c_wraith"):
    print(key, consumable_block_reason(create_consumable(key), gs))
