"""Stage 2 step 10 COPY of stage1/testdata/fixtures_py.py: the same fixtures, `snap` from the Stage 2 converter
(tests/parity/convert.py) with the history of the base run up to the base state (exporter.Tracker; the fixtures'
own SelectBlind steps are not tracked: none reaches a round eval, a boss defeat, a cash out or a new playing card);
copy_diff_10.txt lists the changes.

Stage 1 step 1.3: hand-built fixtures on 42404f6 (py-42404f6, frozen checkout's scripts), converted with the
pinned stage0/convert.py. Each fixture: {id, family, base, snap (state before), table (42404f6, 4 configs),
actions (engine tape), py_result}. Base states come from the 1.1 sidecar of one P1 seed (replayed with py_step).
Families: Cerulean Bell on 8/10/12 cards (real Bell via Ante 8 SelectBlind); Ante 8 boss win (each showdown boss),
loss and low-target loss; Sixth Sense with a debuffed six as the round's first hand (The Club, The Pillar, Verdant
Leaf) and an undebuffed control; the cap tape (12 idle moves in a row on the base env, seed 710031); the refusal
(a Bell combo without the forced card, engine and base env, seed 710032).
Usage: fixtures_py.py OUT.jsonl.gz [BASE_SEED] [TAPEDIR]"""
import copy, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s1conv as S1
C = S1.common
HIST = [None]   # the base run's history at the base state


def snap_of(gs):
    return S1.snap(gs, HIST[0].copy())
import numpy as np
from jackdaw.engine.game import IllegalActionError

out_path = sys.argv[1]
base_seed = int(sys.argv[2]) if len(sys.argv) > 2 else 710002
tapedir = sys.argv[3] if len(sys.argv) > 3 else "/tmp/jru/stage1_testdata/tapes"
CAP_SEED, REFUSAL_SEED = 710031, 710032
for s in (base_seed, CAP_SEED, REFUSAL_SEED):
    assert not C.forbidden(s) and s >= 710001
out = C.gz_writer(out_path); n = 0; summary = {}


def emit(fid, family, gs, actions, py_result, base, extra=None):
    global n
    res, m, cti = C.tables(gs, base_seed * 100000 + 99000 + n)
    rec = {"id": fid, "family": family, "base": base, "phase": C.ph(gs), "n_hand": len(gs.get("hand") or []),
           "snap": snap_of(gs), "mask": m, "cti": cti, "table": res, "actions": actions, "py_result": py_result}
    if extra: rec.update(extra)
    out.write(json.dumps(rec) + "\n"); n += 1
    summary[family] = summary.get(family, 0) + 1
    print(fid, C.ph(gs), json.dumps(py_result)[:200], flush=True)


def outcome(g):
    return {"phase": C.ph(g), "won": bool(g.get("won")), "ante": g["round_resets"]["ante"], "chips": g.get("chips"),
            "blind_on_deck": g.get("blind_on_deck"), "consumables": [c.center_key for c in g.get("consumables") or []]}


# ---- base states from one P1 run (sort-id counter reset as in the tape writer)
rows = C.gz_lines(os.path.join(tapedir, f"w{base_seed}_b218_a500.jsonl.gz"))
C.card_module.reset_sort_id_counter()
env = C.bw.BalatroGymnasiumEnv(adapter_factory=C.bw.DirectAdapter, back_keys=["b_red"], stakes=[1])
env.reset(seed=base_seed); gs = env._inner._adapter._gs
tracker = S1.X.Tracker(); tracker.observe(gs)
bs = None
for r in rows:
    if C.ph(gs) == "blind_select" and bs is None:
        bs = copy.deepcopy(gs); bs_t = r["t"]; HIST[0] = tracker.hist.copy()
    if r["action"] is None: break
    gs = tracker.step(gs, C.act(r["action"])); tracker.observe(gs)
assert bs is not None
base = {"tape": f"w{base_seed}_b218_a500.jsonl.gz", "seed": base_seed, "t": bs_t}

# ---- Cerulean Bell on 8 / 10 / 12 cards (the engine sets the forced card at SelectBlind)
bell = C.py_step(C.at_ante8(bs, "bl_final_bell"), C.A.SelectBlind())
bells = {8: bell, 10: C.bigger_hand(bell, ["j_troubadour"], 2), 12: C.bigger_hand(bell, ["j_juggler", "j_troubadour", "j_turtle_bean"], 4)}
for k, g in bells.items():
    f = C.forced_card_index(g["hand"])
    idx = C.greedy_indices(g)
    after = C.play(g, idx)
    res, _, _ = C.tables(g, 1)
    plays = [e for e in res["b218_a500"]["table"] if e[0] in (0, 1)]
    emit(f"bell_{k}", "bell", g, [C.tape(C.A.PlayHand(card_indices=idx))],
         {"forced": f, "n_hand": len(g["hand"]), "card_entries_b218_a500": len(plays),
          "with_forced_b218_a500": sum(1 for e in plays if f in e[2]), "after": outcome(after)}, base)

# ---- Ante 8 boss win (each showdown boss), loss, low-target loss
for boss in C.SHOWDOWN:
    g = C.set_target(C.py_step(C.at_ante8(bs, boss), C.A.SelectBlind()), 1, hands_left=1)
    idx = C.greedy_indices(g); after = C.play(g, idx)
    emit(f"ante8_win_{boss}", "ante8_win", g, [C.tape(C.A.PlayHand(card_indices=idx))], {"after": outcome(after)}, base)
acorn = C.py_step(C.at_ante8(bs, "bl_final_acorn"), C.A.SelectBlind())
for fid, chips in (("ante8_loss", 10 ** 12), ("ante8_loss_low_target", 10 ** 5)):
    g = C.set_target(acorn, chips, hands_left=1)
    idx = C.greedy_indices(g); after = C.play(g, idx)
    emit(fid, "ante8_loss", g, [C.tape(C.A.PlayHand(card_indices=idx))], {"target": chips, "after": outcome(after)}, base)


# ---- Sixth Sense, a six as the round's first hand
def sixth(boss):
    g = C.holding(bs, C.create_joker("j_sixth_sense")); g["consumables"] = []
    if boss is not None:
        rr = g["round_resets"]; rr["blind_choices"]["Boss"] = boss
        rr["blind_states"] = {"Small": "Defeated", "Big": "Defeated", "Boss": "Select"}; g["blind_on_deck"] = "Boss"
    g = C.py_step(g, C.A.SelectBlind())
    want = lambda c: c.base is not None and c.base.id == 6 and c.base.suit.value == "Clubs"
    hi = [i for i, c in enumerate(g["hand"]) if want(c)]
    if hi:
        i = hi[0]
    else:
        di = [j for j, c in enumerate(g["deck"]) if want(c)][0]
        g["deck"][di], g["hand"][0] = g["hand"][0], g["deck"][di]; i = 0
    six = g["hand"][i]
    if boss == "bl_pillar":
        six.ability["played_this_ante"] = True
    g["blind"].debuff_card(six)
    return g, i


for boss in ("bl_club", "bl_pillar", "bl_final_leaf", None):
    g, i = sixth(boss)
    six = g["hand"][i]; sid = six.sort_id
    after = C.play(g, (i,))
    alive = sum(1 for a in ("deck", "hand", "discard_pile", "played_cards_area") for c in (after.get(a) or []) if c.sort_id == sid)
    tag = boss or "no_boss_control"
    emit(f"sixth_sense_{tag}", "sixth_sense", g, [C.tape(C.A.PlayHand(card_indices=(i,)))],
         {"six_index": i, "six_debuffed": bool(six.debuff), "hands_played": g["current_round"].get("hands_played"),
          "six_alive_after": alive, "after": outcome(after)}, base)


# ---- cap tape: 12 idle moves in a row on the base env, then a play (seed 710031, b218_a500)
def env_tape(seed, plan):
    C.card_module.reset_sort_id_counter()
    e = C.bw.make_base_env(full_combos=True, actions=500); e.reset(seed=seed)
    start = S1.snap(e._inner._adapter._gs, S1.CV.History()); steps = []   # a fresh run: empty history
    for want in plan:
        tab = e._action_table
        cand = [i for i, a in enumerate(tab) if int(a.action_type) == want]
        idx = cand[len(steps) % len(cand)] if cand else None
        rec = {"table": [C.fa(a) for a in tab], "want_type": want, "action": idx}
        if idx is None:
            rec["error"] = "type not in table"; steps.append(rec); break
        try:
            _o, rwd, term, trunc, _i = e.step(idx); rec.update({"terminated": term, "truncated": trunc})
        except Exception as ex:
            rec["error"] = f"{type(ex).__name__}: {ex}"; steps.append(rec); break
        steps.append(rec)
    return start, steps, e


plan = [2] + [19, 20, 17, 18] * 3 + [0]          # SelectBlind, 12 idle moves (sort rank/suit, swap left/right), PlayHand
start, steps, e = env_tape(CAP_SEED, plan)
out.write(json.dumps({"id": "cap_tape", "family": "cap", "seed": CAP_SEED, "cfg": "b218_a500", "snap": start,
                      "steps": steps, "py_result": {"steps_ok": sum(1 for s in steps if "error" not in s),
                                                     "idle_in_a_row": sum(1 for s in steps if s["want_type"] >= 15 and "error" not in s),
                                                     "any_truncated": any(s.get("truncated") for s in steps)}}) + "\n")
n += 1; summary["cap"] = 1
print("cap_tape", [s.get("error") for s in steps if "error" in s], "steps", len(steps), flush=True)

# ---- refusal: a Bell combo without the forced card, on the unfiltered table
g = bells[8]; f = C.forced_card_index(g["hand"])
bad = tuple(i for i in range(len(g["hand"])) if i != f)[:2]
try:
    C.py_step(copy.deepcopy(g), C.A.PlayHand(card_indices=bad)); eng = "accepted"
except IllegalActionError as ex:
    eng = f"IllegalActionError: {ex}"
C.card_module.reset_sort_id_counter()
e = C.bw.make_base_env(full_combos=True, actions=500); e.reset(seed=REFUSAL_SEED)
e._inner._adapter._gs = copy.deepcopy(g); live = e._inner._adapter._gs
gm = C._action_mask_to_game(e._inner._action_mask(live)); e._rng = np.random.default_rng(REFUSAL_SEED)
e._action_table = e._enumerate_actions(gm, {"raw_state": live})
bidx = [i for i, a in enumerate(e._action_table) if int(a.action_type) == 0 and tuple(a.card_target) == bad][0]
before = snap_of(live)
try:
    e.step(bidx); envres = "accepted"
except Exception as ex:
    envres = f"{type(ex).__module__}.{type(ex).__name__}: {ex}"
unchanged = C.canon.diff(before, snap_of(e._inner._adapter._gs), limit=50)
emit("refusal_bell_unfiltered", "refusal", g, [C.tape(C.A.PlayHand(card_indices=bad))],
     {"forced": f, "bad_combo": list(bad), "table_index_b218_a500_seed710032": bidx, "engine": eng, "base_env": envres,
      "state_unchanged_after_refusal": not unchanged, "diff_after_refusal": unchanged[:5]}, base)
out.close()
json.dump(summary, open(out_path + ".summary.json", "w"), indent=1, sort_keys=True)
print("DONE fixtures", n, json.dumps(summary))
