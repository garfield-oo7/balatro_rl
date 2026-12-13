"""Does copy v3_0_s3 reach a pack it cannot skip, and by which moves? (night-1 dead end, day-1 diagnosis)

    python stuck_pack_sampler.py ARGS.json MODEL.zip OUT_DIR TARGET_TRIALS OTHER_DEALS

Plays with the training env stack (NativeVecEnv with the RECIPE's flags, JokerOrderLayer AO1; VecNormalize only scales
rewards, so it is left out), one env, sampled actions (as in training) from MODEL:
- TARGET_TRIALS games of deal TRAIN3x1_40292 (the dead-end deal), each with torch seed = trial number;
- OTHER_DEALS games of the deals TRAIN3x1_40000.. (one each, seed 10_000 + k), for a frequency.

Per step it keeps the card accounting (deck, hand, discard, play, total playing cards), hand size, jokers, consumables,
dollars, the pack and the move taken (its table entry). A game is a hit when an Arcana or Spectral pack is open with
cards left and SkipPack is not in the legal table (the precursor of the dead end), or when the game ends in a dead end.
OUT_DIR/hits.jsonl holds each hit game's rows from the last blind before the pack to the end; OUT_DIR/summary.json
the counts.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, "scripts")

SKIP_PACK = 7


def main(args_path: str, model_path: str, out_dir: str, target_trials: str, other_deals: str) -> None:
    import torch
    from sb3_contrib import MaskablePPO

    import joker_order_layer as jol
    import train_ppo_baseline as T
    from native_vec_env import NativeVecEnv

    torch.set_num_threads(2)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    argv = json.loads(Path(args_path).read_text())
    args = T.build_parser().parse_args([*argv[:argv.index("--n-envs") + 1], "1", *argv[argv.index("--n-envs") + 2:]])
    vec = T.native_vec_env(args, "TRAIN3x1", cls=lambda _p, **kw: NativeVecEnv(["TRAIN3x1"], **kw))
    env = jol.JokerOrderLayer(vec, args.joker_layer, None, exposure=False)
    model = MaskablePPO.load(model_path, device="cpu")

    def row(n, entry, info=None):
        s = vec.snapshot_of(0)
        a = s["areas"]
        c = {k: len(a.get(k, [])) for k in ("deck", "hand", "discard", "play")}
        table = vec.table_of(0)
        return {"n": n, "entry": entry, "phase": vec._vec.phase(0), "ante": s.get("round_resets", {}).get("ante"),  # noqa: SLF001
                "blind_on_deck": s["game"].get("blind_on_deck"), "dollars": s["game"].get("dollars"),
                "hand_size": s["game"].get("hand_size"), "ecto_minus": s["game"].get("ecto_minus"),
                **c, "cards_total": sum(c.values()), "jokers": [j["center"] for j in a["jokers"]],
                "consumables": [j["center"] for j in a["consumables"]], "pack": s.get("pack"),
                "pack_cards": [j["center"] for j in a.get("pack_cards", [])], "table_len": len(table),
                "legal_types": sorted({t[0] for t in table}), "dead_end": (info or {}).get("run/dead_end")}

    def play(episode_count: int, seed: int) -> dict:
        torch.manual_seed(seed)
        vec.set_episode_count(0, episode_count)
        obs = env.reset()
        deal = vec.game_seed_of(0)
        rows, hit = [row(0, None)], None
        for n in range(1, 2000):
            masks = vec.action_masks()
            action, _ = model.predict(obs, action_masks=masks, deterministic=False)
            a = int(action[0])
            table = vec.table_of(0)
            entry = [str(x) for x in table[a]] if a < len(table) else f"index {a} past the table ({len(table)})"
            obs, _r, done, infos = env.step(action)
            if done[0]:
                rows.append({"n": n, "entry": entry, "end": True, "dead_end": infos[0].get("run/dead_end"),
                             "blinds": infos[0].get("run/blinds_beaten"), "won": infos[0].get("run/won")})
                if infos[0].get("run/dead_end") is not None:
                    hit = hit or n
                break
            r = row(n, entry)
            rows.append(r)
            pk = r["pack"] or {}
            if (r["phase"] == "pack_opening" and pk.get("kind") in ("Arcana", "Spectral") and r["pack_cards"]
                    and SKIP_PACK not in r["legal_types"] and hit is None):
                hit = n
        return {"deal": deal, "seed": seed, "steps": rows[-1]["n"], "hit_at": hit, "end": rows[-1], "rows": rows}

    games = [(40292 + 1, t) for t in range(int(target_trials))] + \
            [(40000 + k + 1, 10_000 + k) for k in range(int(other_deals))]
    summary = {"model": model_path, "games": 0, "hits": 0, "dead_ends": 0, "hit_deals": [], "all": []}
    with open(out / "hits.jsonl", "w") as f:
        for count, seed in games:
            g = play(count - 1, seed)
            summary["games"] += 1
            summary["all"].append([g["deal"], seed, g["steps"], g["end"].get("blinds"), g["end"].get("won")])
            if g["hit_at"] is not None:
                summary["hits"] += 1
                summary["dead_ends"] += int(g["end"].get("dead_end") is not None)
                summary["hit_deals"].append([g["deal"], seed, g["hit_at"], g["end"].get("dead_end") is not None])
                f.write(json.dumps(g, default=str) + "\n")
                f.flush()
            if summary["games"] % 25 == 0:
                print(json.dumps({k: summary[k] for k in ("games", "hits", "dead_ends")}), flush=True)
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print("done", json.dumps({k: summary[k] for k in ("games", "hits", "dead_ends")}))


if __name__ == "__main__":
    main(*sys.argv[1:])
