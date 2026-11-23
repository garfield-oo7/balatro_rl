"""Scratch prototype (Round 30 build stop): a scripted RerollBoss through the panel's own wrapper stack, with no change
to native/ or any V2_SOURCES file. Probe deal 988006 only; blinds are won by debug_set("chips") as round30_f2_probe.py
does; money is set by debug_set at round_eval (before CashOut) so Director's Cut is affordable when offered."""
import json
import sys
from pathlib import Path

ROOT = Path("/home/lostcase/.t3/worktrees/balatro_rl/t3-437c7532-4a9418a3cfa723ea")
sys.path.insert(0, str(ROOT / "scripts"))
import numpy as np  # noqa: E402
from jackdaw.env.game_spec import FactoredAction  # noqa: E402

import rust_shop_panel as p  # noqa: E402
from balatro_wrappers import run_wrapper_of  # noqa: E402
from blind_recorder import BlindRecorder  # noqa: E402
from crash_capture import CrashCaptureWrapper  # noqa: E402
from evaluate import make_env  # noqa: E402
from obs_exposure import ExposureWrapper  # noqa: E402

DEAL = 988006
_, flags = p.agent_row("shop13c_s1+ov2")
base = ExposureWrapper(make_env(**flags))
rec = BlindRecorder(CrashCaptureWrapper(base, source="proto"))
env = p.HandEventWrapper(rec)
env.record_step = True
rw = run_wrapper_of(env)
ce = rw.env
inner = ce._inner
obs, info = env.reset(seed=DEAL)


def g():
    return ce.live_game


def d():
    return g().to_dict()


def idx(t, e=None):
    for i, fa in enumerate(rw.action_table):
        if int(fa.action_type) == t and (e is None or fa.entity_target == e):
            return i
    raise KeyError((t, e, [(int(f.action_type), f.entity_target) for f in rw.action_table]))


def step(i):
    global obs
    obs, _, t, tr, inf = env.step(i)
    assert not (t or tr), inf
    return inf


owned = False
for _ in range(400):
    s = d()
    ph = rw._phase()
    ante, on_deck = s["round_resets"]["ante"], s["game"]["blind_on_deck"] if "game" in s else None
    if ph == "blind_select":
        if ante == 8 and str(rw.cache.state.blind_on_deck) in ("Boss", "BlindOnDeck.Boss") or (ante == 8 and "Boss" in str(rw.cache.state.blind_on_deck)):
            break
        step(idx(2))
    elif ph == "selecting_hand":
        g()._g.debug_set("chips", 1e300)
        rw.cache.invalidate()
        step(idx(0))
    elif ph == "round_eval":
        g()._g.debug_set("money", 60)
        rw.cache.invalidate()
        step(idx(4))
    elif ph == "shop":
        vs = [c["center"] if isinstance(c, dict) else c for c in [v.get("center") for v in s["areas"]["shop_vouchers"]]] if "areas" in s else []
        if not owned and "v_directors_cut" in vs:
            step(idx(12, vs.index("v_directors_cut")))
            owned = "v_directors_cut" in d()["sets"]["used_vouchers"] if "sets" in d() else True
            print("redeemed DC at ante", ante, "owned", owned)
        else:
            step(idx(6))
    else:
        raise SystemExit(f"unexpected phase {ph}")

s0 = d()
print("at", rw._phase(), "ante", s0["round_resets"]["ante"], "on deck", rw.cache.state.blind_on_deck,
      "boss shown", s0["round_resets"]["blind_choices"]["Boss"], "dollars", s0["game"]["dollars"] if "game" in s0 else "?",
      "owned DC", "v_directors_cut" in s0.get("sets", {}).get("used_vouchers", {}))
tm = ce.last_mask.type_mask
print("engine type flag 21:", bool(tm[21]), "table has 21:", any(int(fa.action_type) == 21 for fa in rw.action_table))
table0 = [(int(f.action_type), f.entity_target, f.card_target) for f in rw.action_table]
mask0 = np.asarray(env.action_masks()).copy()
counters0 = dict(step_count=inner._step_count, max_steps=inner._max_steps, agent_steps=rw._agent_steps,
                 he_steps=env.n_steps, blinds=rw._blinds)
print("before:", counters0)

# the scripted step: one appended entry, outside the network's table/mask, through the job's whole stack
ce._action_table = list(ce._action_table) + [FactoredAction(action_type=21)]
a = len(ce._action_table) - 1
inner._max_steps += 1
rw.scripted = True
try:
    obs, r, term, trunc, inf = env.step(a)
finally:
    rw.scripted = False
s1 = d()
counters1 = dict(step_count=inner._step_count, max_steps=inner._max_steps, agent_steps=rw._agent_steps,
                 he_steps=env.n_steps, blinds=rw._blinds)
print("after:", counters1, "reward", r, "term", term, "trunc", trunc)
print("boss shown", s0["round_resets"]["blind_choices"]["Boss"], "->", s1["round_resets"]["blind_choices"]["Boss"],
      "dollars", s0["game"]["dollars"], "->", s1["game"]["dollars"], "boss_rerolled",
      s0["round_resets"].get("boss_rerolled"), "->", s1["round_resets"].get("boss_rerolled"))
table1 = [(int(f.action_type), f.entity_target, f.card_target) for f in rw.action_table]
mask1 = np.asarray(env.action_masks())
print("table after has 21:", any(t == 21 for t, _, _ in table1), "table equal to before (blind select):", table1 == table0,
      "mask equal:", bool((mask1 == mask0).all()), "engine flag 21 now:", bool(ce.last_mask.type_mask[21]))
# fresh enumeration on a saved RNG state
st = ce._np_rng.bit_generator.state
fresh = [(int(f.action_type), f.entity_target, f.card_target) for f in ce._enumerate_actions(ce.last_mask, {"game": g()})]
ce._np_rng.bit_generator.state = st
print("live table == fresh enumeration:", fresh == table1)
n_blinds_before = len(rec.blinds)
step(idx(2))
print("after SelectBlind: recorder blind row", {k: rec.blinds[-1].get(k) for k in ("ante", "slot", "blind_key", "target", "chips_target") if k in rec.blinds[-1]} if len(rec.blinds) > n_blinds_before else rec.blinds[-1:] , "live blind", g().blind.key if g().blind else None)
print("obs global keys", list(obs.keys()))
