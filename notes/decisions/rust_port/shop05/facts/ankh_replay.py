"""Replay shop04s_s2 + shopAS on panel deal 100153 and dump the board around the Ankh pick (shop05 plan step 0, round 6 Q7).

    python ankh_replay.py <checkout> <out_dir>      # Mac: ~/jru/wt_launch at b1fe1a4, ~/jru/venvs/py-rust023

Builds the env exactly as rust_shop_panel.run_job does (agent_row -> make_env(**flags), CrashCaptureWrapper,
HandEventWrapper, MaskablePPO.load, ShopController("AS")), with one pass-through wrapper (`Dump`) between them that
saves `game.to_dict()` before and after every shop / pack_opening step. Checks first that the replay reproduces the
recorded row (runs.csv blinds, jokers_at_end) and the recorded shop events for this deal, then writes the dumps of the
steps around the Ankh pick to <out_dir>/ankh_dumps.json and a summary to stdout.
"""
from __future__ import annotations

import csv
import json
import os
import sys
from pathlib import Path

WT, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
SEED, AGENT, ARM = 100153, "shop04s_s2", "AS"
sys.path.insert(0, str(WT / "scripts"))
os.chdir(WT)

import gymnasium as gym  # noqa: E402

import rust_scripted_shop as rss  # noqa: E402
import rust_shop_panel as rsp  # noqa: E402
from balatro_wrappers import run_wrapper_of  # noqa: E402
from crash_capture import CrashCaptureWrapper  # noqa: E402
from evaluate import make_env  # noqa: E402
from sb3_contrib import MaskablePPO  # noqa: E402


class Dump(gym.Wrapper):
    """Saves game.to_dict() before and after each shop / pack_opening step; passes every call through unchanged."""

    def __init__(self, env):
        super().__init__(env)
        self.k, self.dumps = 0, []

    def action_masks(self):
        return self.env.action_masks()

    def reset(self, **kw):
        self.k, self.dumps = 0, []
        return self.env.reset(**kw)

    def step(self, action):
        rw = run_wrapper_of(self.env)
        phase = rw._phase()  # noqa: SLF001
        table = rw.action_table
        fa = table[int(action)] if int(action) < len(table) else None
        before = rw.cache.game.to_dict() if phase in rss.SHOP_PHASES else None
        out = self.env.step(action)
        if before is not None:
            self.dumps.append({"step": self.k, "phase": phase, "action": repr(fa), "before": before,
                               "after": rw.cache.game.to_dict()})
        self.k += 1
        return out


def recorded(name: str) -> list[dict]:
    p = WT / "data/jackdaw_0.2.3/shop_baseline" / f"{AGENT}+shop{ARM}" / name
    if not p.exists():  # restored checkout: the folders live in this branch, passed as RECORDED
        p = Path(os.environ["RECORDED"]) / f"{AGENT}+shop{ARM}" / name
    return [r for r in csv.DictReader(open(p)) if r["seed"] == str(SEED)]


def jokers(d: dict) -> list[dict]:
    return [{k: j.get(k) for k in ("key", "center_key", "edition", "sort_id", "sell_cost") if k in j} for j in d.get("jokers") or []]


def main() -> None:
    model_path, flags = rsp.agent_row(AGENT)
    model = MaskablePPO.load(str(WT / model_path), device="cpu")
    dump = Dump(CrashCaptureWrapper(make_env(**flags), source="shop05 ankh replay"))
    env = rsp.HandEventWrapper(dump)
    ctrl = rss.ShopController(ARM, rss.Thresholds(**json.loads((Path(os.environ["RECORDED"]) / f"{AGENT}+shop{ARM}" / "identity.json").read_text())["thresholds"]))
    events, decisions = [], []
    env.events = []
    row = rss.play_seed(env, model, ctrl, SEED, events, decisions=decisions)
    rec_row = recorded("runs.csv")[0]
    rec_ev = recorded("events.csv")
    got_ev = [{k: str(e.get(k, "")) for k in rsp.EVENT_COLUMNS} for e in events]
    want_ev = [{k: r.get(k, "") for k in rsp.EVENT_COLUMNS} for r in rec_ev]
    checks = {"blinds": (row["blinds"], int(rec_row["blinds"])),
              "jokers_at_end": (row["jokers_at_end"], rec_row["jokers_at_end"]),
              "shop_events": (len(got_ev), len(want_ev)), "shop_events_equal": (got_ev == want_ev, True),
              "hand_events": (len(env.events), len(recorded("hand_events.csv")) if (Path(os.environ["RECORDED"]) / f"{AGENT}+shop{ARM}" / "hand_events.csv").exists() else 0)}
    print("reproduction checks (got, recorded):")
    for k, (g, w) in checks.items():
        print(f"  {k}: {g!r} vs {w!r} -> {'OK' if g == w else 'DIFF'}")
    if got_ev != want_ev:
        for g, w in zip(got_ev, want_ev):
            if g != w:
                print("  first differing event:", g, w)
                break
    ankh = [d for d in dump.dumps if "c_ankh" in json.dumps(d["before"].get("pack_cards", d["before"]))
            and d["phase"] == "pack_opening"]
    OUT.mkdir(parents=True, exist_ok=True)
    keep = [d for d in dump.dumps if ankh and abs(d["step"] - ankh[-1]["step"]) <= 2]
    (OUT / "ankh_dumps.json").write_text(json.dumps({"seed": SEED, "agent": AGENT, "arm": ARM, "checks": {k: list(v) for k, v in checks.items()},
                                                    "decisions": decisions, "dumps": keep}, default=str))
    print("\nshop/pack steps around the Ankh pick:")
    for d in keep:
        b, a = d["before"], d["after"]
        print(f"step {d['step']} phase {d['phase']} action {d['action']}")
        print(f"  joker_slots before {b.get('joker_slots')} after {a.get('joker_slots')}; dollars {b.get('dollars')} -> {a.get('dollars')}")
        print(f"  jokers before {jokers(b)}")
        print(f"  jokers after  {jokers(a)}")
    print(f"\ntop-level keys of to_dict: {sorted(dump.dumps[0]['before'])[:80] if dump.dumps else None}")


if __name__ == "__main__":
    main()
