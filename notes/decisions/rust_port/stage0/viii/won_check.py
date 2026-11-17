"""Stage 0 (viii): Rust 0.2.3 `won` at the Ante 8 boss: a loss (last hand fails) is not a win; a beat is.
Seeds S0VIII_* (non-panel). Usage: won_check.py"""
from jackdaw.core import GameBuilder
from jackdaw.env.game_interface import game_state
for label, chips in (("loss", 10 ** 12), ("loss_small_target", 10 ** 5), ("win", 1)):
    g = GameBuilder(seed=f"S0VIII_{label}").ante(8).boss("bl_final_acorn").hands(1).select_blind().build()
    # blind_on_deck must be the boss: select through Small and Big if needed
    d = g.to_dict(); print(label, "blind", d["blind"]["key"], "ante", d["round_resets"]["ante"], "hands", g.hands_left)
    if d["blind"]["key"] != "bl_final_acorn":
        print("  not at the boss; skipping"); continue
    dd = g.to_dict(); dd["blind"]["chips"] = chips; dd["current_round"]["hands_left"] = 1; g = g.from_dict(dd)
    g.step(["PlayHand", [0]])
    gst = game_state(g)
    print(f"  after play: phase={g.phase} Game.won={g.won} run.won={g.to_dict()['run']['won']} game_state().won={gst.won} .done={gst.done}")
