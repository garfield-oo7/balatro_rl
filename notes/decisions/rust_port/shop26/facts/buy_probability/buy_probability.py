"""shop26 facts: sampled-policy probability that the shop13c finals acquire a copy joker (Blueprint / Brainstorm) at
Round 24's captured rule-R shop exits (shop21 R arm LH2RAOa4, deals 952000-952449 per copy, Antes 4-6).

Each exit is the state at which the copy's network greedily chose NextRound (R fires before AO, after the network's
choice; rust_scripted_shop._play_seed). The state is put into the evaluation env stack (evaluate.make_env with the
shop13c+ov2 flags, Python route): a new jackdaw Game built from the snapshot is swapped into the adapter (jackdaw refuses a
cross-phase `replace_state`), then the refresh of
notes/decisions/rust_port/native_obs/build/inject_steps.py `py_refresh`; obs_compat's last-round record is rebuilt from
the game's own BlindRecorder row (`ObsCompat.installed(record)`, `record_from_fields`). Probes: the masked policy at the
exit; then, on a fresh injection of the same state, each legal SellJoker stepped through the whole stack and the policy
read again. Nothing is played on.

Usage (2 cores):
    taskset -c 0,1 ~/.cache/jdvenvs/py-rust023/bin/python buy_probability.py OUT.jsonl [--validate N] [--extra]
"""
from __future__ import annotations

import argparse
import glob
import gzip
import hashlib
import json
import os
import random
import sys
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "2")
ROOT = Path(__file__).resolve().parents[6]
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np  # noqa: E402
import torch as th  # noqa: E402

th.set_num_threads(2)

import obs_compat as oc  # noqa: E402
import rust_score as rs  # noqa: E402
from balatro_wrappers import run_wrapper_of  # noqa: E402
from evaluate import make_env  # noqa: E402
from jackdaw.env.balatro_env import _action_mask_to_game, _rust_view  # noqa: E402
from sb3_contrib import MaskablePPO  # noqa: E402

R24 = "/home/lostcase/personal_projects/balatro_rl/archive/round24"
REPLAYS = {1: "replay_952000", 2: "replay_c2", 3: "replay_c3"}
M13 = "/home/lostcase/balatro_backup/from_mac/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{}/final.zip"
SHA = {1: "164f0d2c", 2: "e0a25f7e", 3: "68de30e4"}
M19 = "/home/lostcase/balatro_backup/from_mac/jru/shop19_work/run/runs/jackdaw_0.2.3+scoreapi.597d581/{}/final.zip"
FLAGS = {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True, "obs_version": "v2"}
REROLL, NEXT_ROUND, BUY, SELL = 5, 6, 8, 9
COPY = {"j_blueprint": "BP", "j_brainstorm": "BS"}


def blinds_table() -> dict:
    import jackdaw
    return json.load(open(Path(jackdaw.__file__).parent / "engine" / "data" / "blinds.json"))


BT = blinds_table()


def sha8(p: str) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()[:8]


class Stack:
    """One evaluation env stack; `inject(d, rec)` puts snapshot dict `d` in and returns the refreshed observation."""

    def __init__(self) -> None:
        self.py = make_env(**FLAGS)
        self.py.reset(seed=7)
        self.rw = run_wrapper_of(self.py)
        self.base = self.rw.env
        self.hs = self.py.env
        self.sw = self.py

    def inject(self, d: dict, rec: dict | None) -> dict:
        base, inner = self.base, self.base._inner
        inner._adapter._inner._game = rs.game_from_dict(d)     # a new Game object, as after a reset (facts F6)
        game = base.live_game
        base.obs_compat.installed(rec)
        obs_, mask_, state_, splits = _rust_view(game._g.env_view(inner._legality(), inner._free_moves_allowed()))
        inner._state = state_
        info = {"game": game, "state": state_, "shop_splits": splits, "observation": obs_, "action_mask": mask_}
        base._hand_memo = None
        base._action_table = base._enumerate_actions(_action_mask_to_game(mask_), info)
        obs = base._output(base._build_obs(obs_.to_game_observation()))
        base.obs_compat.apply(obs["global"], base.live_game)
        self.rw.cache.invalidate()
        self.rw._last_obs = obs
        obs = self.hs._augment(obs)
        return self.sw._augment(obs)

    def mask(self) -> np.ndarray:
        return np.asarray(self.py.action_masks(), dtype=bool)

    def table(self) -> list:
        return list(self.base._action_table)


def dist(model, obs: dict, mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    o, _ = model.policy.obs_to_tensor(obs)
    with th.no_grad():
        d = model.policy.get_distribution(o, action_masks=mask[None])
        lp = d.distribution.logits[0].double()
        lp = lp - th.logsumexp(lp, 0)
    lp = lp.numpy()
    p = np.exp(lp)
    p[~mask[: len(p)]] = 0.0
    return p, lp


def last_round_record(snap: dict, blinds_rows: list, blinds_done: int) -> tuple[dict, str]:
    """obs_compat record fields of the round that ended before this shop, from the game's BlindRecorder rows."""
    rows = blinds_rows[:blinds_done]
    played = [r for r in rows if r.get("outcome") == "beaten"]
    r = played[-1]
    ante = int(snap["round_resets"]["ante"])
    st = snap["round_resets"]["blind_states"]
    want = (ante - 1, "Boss") if all(v == "Upcoming" for v in st.values()) else \
        (ante, [k for k in ("Small", "Big", "Boss") if st.get(k) == "Defeated"][-1])
    check = "ok" if (int(r["ante"]), r["slot"]) == want else f"mismatch row {(r['ante'], r['slot'])} want {want}"
    bt = BT[r["blind_key"]]
    deb = bt.get("debuff") or {}
    keys = [j.get("key") for j in json.loads(r.get("end_board") or "[]")] if r.get("end_board") else []
    blind = {"key": r["blind_key"], "chips": float(r["target"]), "boss": bool(r["boss"]),
             "disabled": bool(r["boss"]) and "j_chicot" in keys, "mult": float(bt["mult"]),
             "debuff_suit": deb.get("suit") if isinstance(deb, dict) else None,
             "debuff_face": isinstance(deb, dict) and "is_face" in deb}
    return {"blind": blind, "chips": float(r["chips"]), "hands_left": int(r["hands_left"]),
            "discards_left": int(r["discards_left"]), "phase": "shop"}, check


def offer_rows(table: list, mask: np.ndarray) -> dict:
    return {int(fa.entity_target): i for i, fa in enumerate(table) if int(fa.action_type) == BUY and mask[i]}


def probe(st: Stack, models: dict, x: dict, rec: dict | None, sells: bool) -> dict:
    """The masked policy at the exit and, with `sells`, after each legal SellJoker."""
    snap = x["snapshot"]
    dollars = int(snap["game"]["dollars"])
    offers = [{"k": k, "key": c["center"], "cost": int(c["costs"]["cost"]), "aff": int(c["costs"]["cost"]) <= dollars,
               "set": c.get("set") or c.get("ability", {}).get("set")} for k, c in enumerate(snap["areas"]["shop_jokers"])]
    obs = st.inject(snap, rec)
    mask, table = st.mask(), st.table()
    types = [int(fa.action_type) for fa in table]
    held = [j["center"] for j in snap["areas"]["jokers"]]
    out = {"deal": x["deal"], "step": x["step"], "visit": x["visit"], "ante": int(snap["round_resets"]["ante"]),
           "dollars": dollars, "held": held, "slots": int(snap["game"]["joker_slots"]), "offers": offers, "m": {}}
    sell_idx = [i for i, t in enumerate(types) if t == SELL and mask[i]]
    buy0 = offer_rows(table, mask)
    pre = {}
    for name, model in models.items():
        p, lp = dist(model, obs, mask)
        a_pred = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
        pre[name] = (p, lp)
        out["m"][name] = {"argmax_type": types[int(np.argmax(p))], "pred_type": types[a_pred],
                          "p_next": float(sum(p[i] for i, t in enumerate(types) if t == NEXT_ROUND)),
                          "p_reroll": float(sum(p[i] for i, t in enumerate(types) if t == REROLL)),
                          "p_sell": float(sum(p[i] for i in sell_idx)),
                          "p_buy_direct": {str(k): float(p[i]) for k, i in buy0.items()},
                          "lp_best": float(lp[mask[: len(lp)]].max()), "after": {}}
    if not sells:
        return out
    for i in sell_idx:
        j = int(table[i].entity_target)
        st.inject(snap, rec)
        assert st.mask()[i] and int(st.table()[i].action_type) == SELL and int(st.table()[i].entity_target) == j
        obs2, *_ = st.py.step(i)
        m2, t2 = st.mask(), st.table()
        ty2 = [int(fa.action_type) for fa in t2]
        b2 = offer_rows(t2, m2)
        for name, model in models.items():
            p2, lp2 = dist(model, obs2, m2)
            ok = m2[: len(lp2)]
            best = int(np.argmax(np.where(ok, lp2, -np.inf)))
            out["m"][name]["after"][str(j)] = {
                "sold": held[j], "p_sell_j": float(pre[name][0][i]),
                "p_buy": {str(k): float(p2[r]) for k, r in b2.items()},
                "lp_buy": {str(k): float(lp2[r]) for k, r in b2.items()},
                "best_type": ty2[best], "lp_best": float(lp2[best]),
                "p_next": float(sum(p2[r] for r, t in enumerate(ty2) if t == NEXT_ROUND)),
                "p_reroll": float(sum(p2[r] for r, t in enumerate(ty2) if t == REROLL))}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--validate", type=int, default=0, help="also N random other exits per copy: greedy check only")
    ap.add_argument("--extra", action="store_true", help="also read shop19fa_s1 / shop19fb_s3 on copy 1 / 3 states")
    ap.add_argument("--norecord", action="store_true", help="sensitivity: inject without the last-round record")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    for c in (1, 2, 3):
        assert sha8(M13.format(c)) == SHA[c], c
    st = Stack()
    rng = random.Random(26)
    fo = open(a.out, "w")
    for c, rp in REPLAYS.items():
        models = {f"shop13c_s{c}": MaskablePPO.load(M13.format(c), device="cpu")}
        if a.extra and c in (1, 3):
            nm = {1: "shop19fa_s1", 3: "shop19fb_s3"}[c]
            models[nm] = MaskablePPO.load(M19.format(nm), device="cpu")
        games = {}
        for f in glob.glob(f"{R24}/{rp}/ckpt/*.jsonl.gz"):
            for line in gzip.open(f, "rt"):
                g = json.loads(line)
                games[int(g["row"]["seed"])] = g["blinds"]
        targets, others = [], []
        for f in sorted(glob.glob(f"{R24}/{rp}/exits/*.json.gz")):
            for x in json.load(gzip.open(f, "rt"))["exits"]:
                s = x["snapshot"]
                d = int(s["game"]["dollars"])
                hit = any(o["center"] in COPY and int(o["costs"]["cost"]) <= d for o in s["areas"]["shop_jokers"])
                (targets if hit else others).append(x)
        sample = rng.sample(others, min(a.validate, len(others)))
        if a.limit:
            targets = targets[: a.limit]
        print(f"copy {c}: {len(targets)} copy-joker exits, {len(sample)} validation exits", flush=True)
        for kind, xs in (("target", targets), ("validate", sample)):
            for x in xs:
                rec, chk = last_round_record(x["snapshot"], games[int(x["deal"])], int(x["blinds_done"]))
                r = probe(st, models, x, None if a.norecord else rec, sells=(kind == "target"))
                r.update(copy=c, kind=kind, record_check=chk, record=None if a.norecord else rec)
                fo.write(json.dumps(r) + "\n")
                fo.flush()
    fo.close()


if __name__ == "__main__":
    main()
