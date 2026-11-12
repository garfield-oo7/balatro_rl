"""Hand-play drift readout (shop03_plan.md secondary 5; first Rust campaign plan step 3): how far a checkpoint's hand
play has moved from its start, measured on a fixed set of hand-phase decisions.

    record --k K [--games 20] [--seed0 796301]     play shop02_sK greedy with its own shop on non-panel game seeds and
                                                   keep every selecting_hand decision: observation, mask, shop02's
                                                   action and its type, boss blind or not -> runs/jackdaw_0.2.3/drift_states/s{K}.npz
    --model ZIP --k K --out OUT.json               the model's greedy action on each kept decision; agreement with
                                                   shop02_sK's action overall, at boss blinds, and where shop02 chose
                                                   SellJoker or UseConsumable (the board-dump and Spectral cases)

shop02's trunk is ft01's (frozen through shop02), so agreement with shop02_sK is agreement with ft01_sK's hand play.
Monitoring only: it never stops a run. Game seeds 796301-796999 (the first campaign's probe block); never panel seeds.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

STATES = ROOT / "runs" / "jackdaw_0.2.3" / "drift_states"
SELL_JOKER, USE_CONSUMABLE = 9, 11          # jackdaw ActionType values (FactoredAction.action_type)
FLAGS = dict(honest_menu=True, discard_menu=True, actions=640, shop_actions=True)


def _model(path: str):
    import torch
    from sb3_contrib import MaskablePPO
    torch.set_num_threads(1)
    return MaskablePPO.load(path, device="cpu")


def record(k: int, games: int, seed0: int, out: Path | None = None) -> Path:
    from evaluate import make_env
    assert 796301 <= seed0 and seed0 + games <= 797000, "drift states use game seeds 796301-796999 only"
    env = make_env(seed_prefix="DRIFT", **FLAGS)
    model = _model(str(ROOT / "runs" / f"shop02_s{k}" / "final.zip"))
    obs_keep: dict[str, list] = {}
    masks, acts, types, boss = [], [], [], []
    for seed in range(seed0, seed0 + games):
        obs, _ = env.reset(seed=seed)
        done = False
        while not done:
            mask = env.action_masks()
            a = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
            if env._phase() == "selecting_hand":  # noqa: SLF001
                for key, v in obs.items():
                    obs_keep.setdefault(key, []).append(np.array(v))
                masks.append(mask.copy())
                acts.append(a)
                types.append(int(env.action_table[a].action_type))
                boss.append(bool(env.unwrapped.live_game.blind.boss))
            obs, _, term, trunc, _ = env.step(a)
            done = term or trunc
    out = out or STATES / f"s{k}.npz"
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, **{f"obs__{key}": np.stack(v) for key, v in obs_keep.items()}, mask=np.stack(masks),
                        action=np.array(acts), atype=np.array(types), boss=np.array(boss),
                        meta=np.array(json.dumps({"k": k, "games": games, "seed0": seed0, "prefix": "DRIFT"})))
    return out


def readout(model_path: str, k: int, states: Path | None = None) -> dict:
    d = np.load(states or STATES / f"s{k}.npz")
    obs = {key[5:]: d[key] for key in d.files if key.startswith("obs__")}
    model = _model(model_path)
    want = model.observation_space["shop_actions"].shape[1]
    have = obs["shop_actions"].shape[-1]
    if want > have:            # shop08r (63 columns): the kept decisions are hand-phase states, whose shop rows are all
        assert not obs["shop_actions"].any(), "drift states with nonzero shop rows"   # zero, so a zero SWAP column is exact
        obs["shop_actions"] = np.concatenate([obs["shop_actions"], np.zeros((*obs["shop_actions"].shape[:-1], want - have),
                                                                             dtype=obs["shop_actions"].dtype)], -1)
    pred = np.empty(len(d["action"]), dtype=np.int64)
    for i in range(0, len(pred), 256):           # batches: the policy takes a leading batch axis
        sl = slice(i, i + 256)
        pred[sl] = model.predict({key: v[sl] for key, v in obs.items()}, action_masks=d["mask"][sl], deterministic=True)[0]
    same = pred == d["action"]

    def rate(sel):
        n = int(sel.sum())
        return {"n": n, "agree": round(float(same[sel].mean()), 4) if n else None}
    return {"model": model_path, "k": k, "states": str(states or STATES / f"s{k}.npz"), "all": rate(np.ones_like(same)),
            "boss": rate(d["boss"]), "ref_sell_joker": rate(d["atype"] == SELL_JOKER),
            "ref_use_consumable": rate(d["atype"] == USE_CONSUMABLE)}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd")
    r = sub.add_parser("record")
    r.add_argument("--k", type=int, required=True)
    r.add_argument("--games", type=int, default=20)
    r.add_argument("--seed0", type=int, default=796301)
    p.add_argument("--model")
    p.add_argument("--k", type=int)
    p.add_argument("--out")
    a = p.parse_args()
    if a.cmd == "record":
        print(record(a.k, a.games, a.seed0))
        return
    if not (a.model and a.k and a.out):
        raise SystemExit("readout needs --model ZIP --k K --out OUT.json (or the record subcommand)")
    res = readout(a.model, a.k)
    Path(a.out).write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


if __name__ == "__main__":
    main()
