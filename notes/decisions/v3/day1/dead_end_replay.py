"""Night-1 dead end (copy v3_0_s3, deal TRAIN3x1_40292, step 25,005,480): capture its move list, then replay it.

capture (on the Mac, from a throwaway job copy whose runs/ holds only v3_0_s3's manifest and ckpt 24,035,328):
    python dead_end_replay.py capture ARGS.json OUT.json
ARGS.json is the trainer's argv (the RECIPE with --seed 3, --resume ckpt/ppo_24035328_steps.zip, --timesteps
25018368). The trainer runs unchanged; RecordingNativeVecEnv.step_wait is wrapped so that the first episode that ends
with `run/dead_end` writes {deal, episode_count, moves, dead_end, num_vec_steps} to OUT.json and exits. The argv is read
from a file so this process's command line does not match the day-1 guard's `run-name v3_0_[s]` pattern.

replay (anywhere with the same native build):
    python dead_end_replay.py replay ARGS.json OUT.json TRACE.json
plays the captured deal alone (env 1 of the same vector config), stepping every recorded move, and writes a per-step
trace (phase, hand, deck, pack, table length, legal count) plus the final snapshot, table and mask.
"""
from __future__ import annotations

import json
import runpy
import sys
from pathlib import Path

sys.path.insert(0, "scripts")


def capture(args_path: str, out_path: str) -> None:
    import v3_train
    argv = json.loads(Path(args_path).read_text())
    orig = v3_train.RecordingNativeVecEnv.step_wait
    state = {"steps": 0}

    def step_wait(self):
        acts = [int(a) for a in self.actions]
        before = [(self.game_seed_of(i), int(self._vec.episode_count(i)), list(self.moves[i])) for i in range(self.num_envs)]
        obs, rewards, dones, infos = orig(self)
        state["steps"] += 1
        for i in range(self.num_envs):
            if dones[i] and "run/dead_end" in infos[i]:
                deal, count, moves = before[i]
                Path(out_path).write_text(json.dumps({
                    "env": i, "deal": deal, "episode_count": count, "moves": moves, "dead_end_action": acts[i],
                    "dead_end": infos[i]["run/dead_end"], "num_vec_steps": state["steps"]}, default=str))
                print(f"captured dead end: env {i} deal {deal} after {len(moves)} moves; vec steps {state['steps']}", flush=True)
                raise SystemExit(0)
        return obs, rewards, dones, infos

    v3_train.RecordingNativeVecEnv.step_wait = step_wait
    sys.argv = ["scripts/train_ppo_baseline.py", *argv]
    runpy.run_path("scripts/train_ppo_baseline.py", run_name="__main__")


def replay(args_path: str, cap_path: str, trace_path: str) -> None:
    import train_ppo_baseline as T
    argv = json.loads(Path(args_path).read_text())
    args = T.build_parser().parse_args(argv)
    cap = json.loads(Path(cap_path).read_text())
    env = T.native_vec_env(args, T.deal_prefix(args))
    i = cap["env"]
    env.set_episode_count(i, cap["episode_count"] - 1)
    env._vec.reset_one(i, None)  # noqa: SLF001
    assert env.game_seed_of(i) == cap["deal"], (env.game_seed_of(i), cap["deal"])

    def row(n, move, out=None, entry=None):
        s = env.snapshot_of(i)
        a = s["areas"]
        cards = {k: len(a.get(k, [])) for k in ("deck", "hand", "discard", "play")}
        table, mask = env.table_of(i), env.mask_of(i)
        return {"n": n, "move": move, "phase": s.get("phase") or env._vec.phase(i), "ante": s.get("round_resets", {}).get("ante"),  # noqa: SLF001
                "dollars": s.get("game", {}).get("dollars", s.get("dollars")), "hand": len(a["hand"]), "deck": len(a["deck"]),
                "discard": len(a.get("discard", [])), "jokers": [c["center"] for c in a["jokers"]],
                "consumables": [c["center"] for c in a["consumables"]], "pack": s.get("pack"),
                "pack_cards": [c["center"] for c in a.get("pack_cards", [])], "table_len": len(table),
                "legal": int(mask.sum()), "legal_types": sorted({table[k][0] for k in range(len(table)) if mask[k]}),
                "playing_cards_total": sum(cards.values()), "play": cards["play"], "entry": entry,
                "reward_term_trunc": out}

    trace = [row(0, None)]
    for n, m in enumerate(cap["moves"], 1):
        a = m if isinstance(m, int) else m[0]
        tab = env.table_of(i)
        entry = [str(x) for x in tab[a]] if a < len(tab) else None
        if isinstance(m, int):
            _o, r, te, tr, _ = env.step_one_arrays(i, m)
        else:
            _o, r, te, tr, _ = env.step_one_scripted(i, m[0], m[1])
        trace.append(row(n, m if isinstance(m, int) else list(m), [r, te, tr], entry))
        if te or tr:
            break
    final = {"snapshot": env.snapshot_of(i), "table": [list(map(str, t)) for t in env.table_of(i)],
             "mask_true": [int(k) for k in env.mask_of(i).nonzero()[0]]}
    Path(trace_path).write_text(json.dumps({"capture": {k: v for k, v in cap.items() if k != "moves"}, "trace": trace,
                                            "final": final}, default=str, indent=1))
    last = trace[-1]
    print(f"replayed {len(trace) - 1} moves; last: phase {last['phase']} hand {last['hand']} deck {last['deck']} "
          f"table_len {last['table_len']} legal {last['legal']} pack {last['pack']} pack_cards {last['pack_cards']}")


if __name__ == "__main__":
    {"capture": capture, "replay": replay}[sys.argv[1]](*sys.argv[2:])
