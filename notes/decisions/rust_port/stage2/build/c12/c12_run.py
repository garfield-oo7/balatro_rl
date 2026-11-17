"""Stage 2 step 12: C in play, Rust only (py-rust023, this worktree's scripts). Games through the ported wrapper stacks
with the score check on (HandSummaryWrapper's own `score_check`, as entry 19 and evaluate.run_panel count it).

Envs (this worktree's `evaluate.make_env`, seed_prefix "C2", every other argument at its default):
  lf  hand_features=True                       legacy hand features, 500 actions
  lm  scored_menu=True                         legacy scored menu, 500 actions
  ho  honest_menu=True                         run07's env, 500 actions
  dm  honest_menu=True, discard_menu=True, actions=640    run10's env
Drivers (decision 4):
  B  the test_score_check policy, per game np.random.default_rng(seed): `argmax(menu) if menu.any() and
     rng.random() < 0.5 else rng.choice(flatnonzero(mask))` (tests/test_rs_feat_ported.py:388). On lf, which has no
     menu key, "menu" is the legacy scored menu built from the same scoring pass (hand_features.compute_menu over
     score_structural), so the argmax is the best-scoring structural combo's slot; the observation is unchanged;
  D  a checkpoint, MaskablePPO.predict(obs, action_masks=mask, deterministic=True), torch 1 thread, CPU; inference
     only: run07_s1 on ho, run10_s1 on dm (copies in /tmp, loaded read-only).
Seeds 761001-761300 (never a panel or pilot seed: asserted).

Per game, one JSON line: seed, steps, end (terminated / truncated / refusal), ante, blinds beaten, won, dead end,
not_ported (this game's), the score check counters, the mismatch reasons seen, the class counters below, the sha256
of the action sequence, and (driver D) the actions themselves (so a Mac game can be replayed on Linux).
Class counters (pre-step state, cheap views first, `Game.to_dict()` only when a trigger fires):
  skip / skip_orbital     SkipBlind; the skipped blind's tag (round_resets.blind_tags[game.blind_on_deck]) is
                          tag_orbital (G40, decision 8's native case)
  g26_<key>               a use or pick of Wheel of Fortune, Aura, Ectoplasm or Hex that the engine accepted;
                          g26_wheel_hit when an edition appeared on a joker after a Wheel
  g23_wheel_oops          a Wheel use with Oops! All 6s held (G23)
  g27_second_ecto         the second and later Ectoplasm use in one game (G27: Rust's ecto_minus has grown to 2)
  dna_one_card_first      PlayHand of one card on the round's first hand with DNA held, not debuffed (dna_held_copy)
  held_red_seal_or_mime   PlayHand with a held (unplayed) Red-seal card or Mime held; ..._parking with Reserved
                          Parking held too (the only case where the class changes a value, notes_9_10.md)
  ox_most_played          PlayHand under The Ox (not disabled) whose scored hand type equals the round's most played
                          hand before the play; ..._money_joker with Matador, Bull or Bootstraps held (ox_matador)
  crimson_stencil         PlayHand under Crimson Heart with a debuffed joker and Stencil or Swashbuckler held
  boss_<key>              PlayHand under each boss blind (coverage)
Usage: c12_run.py ENV DRIVER SEED_LO SEED_HI OUT.jsonl.gz [MODEL.zip]"""
from __future__ import annotations

import collections
import gzip
import hashlib
import io
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[5]
sys.path.insert(0, str(PORT / "scripts"))
import hand_features as hf  # noqa: E402
from evaluate import make_env  # noqa: E402

STACKS = {"lf": dict(hand_features=True), "lm": dict(scored_menu=True), "ho": dict(honest_menu=True),
          "dm": dict(honest_menu=True, discard_menu=True, actions=640)}
PREFIX = "C2"
G26_KEYS = {"c_wheel_of_fortune": "wheel", "c_aura": "aura", "c_ectoplasm": "ectoplasm", "c_hex": "hex"}
MONEY = {"j_matador", "j_bull", "j_bootstraps"}


def forbidden(s: int) -> bool:
    return 100000 <= s <= 100299 or 200000 <= s <= 200029


def gz_writer(path):
    return io.TextIOWrapper(gzip.GzipFile(filename="", mode="wb", fileobj=open(path, "wb"), mtime=0), encoding="utf-8")


def menu_of(env, obs, stack):
    if stack != "lf":
        return np.asarray(obs["menu"])
    cache = env.cache
    scored = hf.score_structural(cache, cache.phase)
    return hf.compute_menu(env.action_table, scored, env.menu_size)


def detect(env, a: int, counts: collections.Counter, game_state: dict) -> dict | None:
    """Pre-step class triggers for action `a`; returns what the post-step check needs."""
    tab = env.action_table
    if a >= len(tab):
        return None
    fa = tab[a]
    t = int(fa.action_type)
    game = env.cache.game
    if t == 3:                                               # SkipBlind
        counts["skip"] += 1
        d = game.to_dict()
        bod = d["game"].get("blind_on_deck")
        if (d["round_resets"].get("blind_tags") or {}).get(bod) == "tag_orbital":
            counts["skip_orbital"] += 1
        return None
    if t in (11, 14):                                        # UseConsumable / PickPackCard
        area = game.consumables if t == 11 else game.pack_cards
        e = fa.entity_target
        if e is None or e >= len(area) or area[e].key not in G26_KEYS:
            return None
        key = area[e].key
        jk = [j.key for j in game.jokers]
        return {"kind": "g26", "key": key, "oops": "j_oops" in jk,
                "editions": [j.edition for j in game.jokers], "n_jokers": len(jk)}
    if t != 0:                                               # PlayHand below
        return None
    jokers = list(game.jokers)
    keys = {j.key for j in jokers}
    blind = game.blind
    combo = tuple(fa.card_target or ())
    hand = list(game.hand)
    out = {"kind": "play"}
    if blind is not None and blind.boss:
        counts[f"boss_{blind.key}"] += 1
    if "j_dna" in keys and len(combo) == 1 and not any(j.debuff for j in jokers if j.key == "j_dna"):
        d = game.to_dict()
        if int(d["current_round"]["hands_played"]) == 0:
            counts["dna_one_card_first"] += 1
    held = [c for i, c in enumerate(hand) if i not in combo]
    if "j_mime" in keys or any(c.seal == "Red" for c in held):
        counts["held_red_seal_or_mime"] += 1
        if "j_reserved_parking" in keys:
            counts["held_red_seal_or_mime_parking"] += 1
    if blind is not None and blind.key == "bl_ox" and not blind.disabled:
        d = game.to_dict()
        out["ox_most"] = d["current_round"].get("most_played_poker_hand")
        out["ox_money"] = bool(keys & MONEY)
    if blind is not None and blind.key == "bl_final_heart" and any(j.debuff for j in jokers) \
            and keys & {"j_stencil", "j_swashbuckler"}:
        counts["crimson_stencil"] += 1
    return out


def after(env, pre: dict | None, counts: collections.Counter, game_state: dict) -> None:
    if pre is None:
        return
    game = env.cache.game
    if pre["kind"] == "g26":
        k = G26_KEYS[pre["key"]]
        counts[f"g26_{k}"] += 1
        if k == "wheel":
            if pre["oops"]:
                counts["g23_wheel_oops"] += 1
            if [j.edition for j in game.jokers][:pre["n_jokers"]] != pre["editions"]:
                counts["g26_wheel_hit"] += 1
        if k == "ectoplasm":
            game_state["ecto"] = game_state.get("ecto", 0) + 1
            if game_state["ecto"] >= 2:
                counts["g27_second_ecto"] += 1
        return
    if "ox_most" in pre:
        r = game.last_score
        if r is not None and str(r.hand_type) == str(pre["ox_most"]):
            counts["ox_most_played"] += 1
            if pre["ox_money"]:
                counts["ox_most_played_money_joker"] += 1


def play(env, stack, driver, seed, model):
    counts: collections.Counter = collections.Counter()
    reasons: collections.Counter = collections.Counter()
    game_state: dict = {}
    rng = np.random.default_rng(seed)
    np0 = env.unwrapped.not_ported_count
    obs, info = env.reset(seed=seed)
    h = hashlib.sha256()
    actions = []
    steps, end, done = 0, None, False
    info = {}
    while not done:
        mask = env.action_masks()
        if driver == "B":
            menu = menu_of(env, obs, stack)
            a = int(np.argmax(menu)) if menu.any() and rng.random() < 0.5 else int(rng.choice(np.flatnonzero(mask)))
        else:
            act, _ = model.predict(obs, action_masks=mask, deterministic=True)
            a = int(act)
        h.update(a.to_bytes(2, "little"))
        actions.append(a)
        pre = detect(env, a, counts, game_state)
        try:
            obs, _, term, trunc, info = env.step(a)
        except Exception as e:                               # on_refusal="raise": the engine refused the action
            end = f"refusal:{type(e).__name__}:{str(e)[:200]}"
            break
        after(env, pre, counts, game_state)
        if "score/last" in info:
            r = info["score/last"][2]
            if r:
                reasons[r] += 1
        steps += 1
        done = term or trunc
        if done:
            end = "terminated" if term else "truncated"
    sc = dict(env.score_check)
    rec = {"seed": seed, "env": stack, "driver": driver, "steps": steps, "end": end,
           "ante": int(info.get("run/ante", env._ante())), "blinds": int(info.get("run/blinds_beaten", 0)),  # noqa: SLF001
           "won": bool(info.get("run/won", False)), "dead_end": "run/dead_end" in info,
           "dead_end_record": info.get("run/dead_end"), "not_ported": env.unwrapped.not_ported_count - np0,
           "score_check": sc, "reasons": dict(sorted(reasons.items())), "classes": dict(sorted(counts.items())),
           "actions_sha256": h.hexdigest()}
    if driver == "D":
        rec["actions"] = actions
    return rec


def main():
    stack, driver, lo, hi, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    model = None
    if driver == "D":
        import torch
        from sb3_contrib import MaskablePPO
        torch.set_num_threads(1)
        model = MaskablePPO.load(sys.argv[6], device="cpu")
    env = make_env(seed_prefix=PREFIX, **STACKS[stack])
    if model is not None:
        assert model.observation_space.spaces.keys() == env.observation_space.spaces.keys(), "env flags differ from training"
        for k, sp in model.observation_space.spaces.items():
            assert sp.shape == env.observation_space.spaces[k].shape, k
        assert model.action_space.n == env.action_space.n
    t0 = time.time()
    with gz_writer(out) as f:
        for seed in range(lo, hi + 1):
            assert not forbidden(seed) and 761001 <= seed <= 761300, seed
            rec = play(env, stack, driver, seed, model)
            f.write(json.dumps(rec, default=str) + "\n")
            f.flush()
            print(json.dumps({k: rec[k] for k in ("seed", "steps", "end", "ante", "blinds", "score_check")}
                             | {"t": round(time.time() - t0, 1)}), flush=True)


if __name__ == "__main__":
    main()
