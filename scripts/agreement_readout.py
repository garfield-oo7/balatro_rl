"""slot01 readout 2: a clone's held-out hand-play agreement with the teacher, four ways (slot01 pre-registration):
exact; on searched non-tie decisions (v_play and v_discard recorded and different); on the teacher's plays and discards
that fall on slots with no menu feature (plays: menu and menu_high zero; discards: menu_discard and
menu_discard_ratio zero), beside those on scored slots; and the play-or-discard error weighted by the recorded value
gap |v_discard - v_play| (mean gap lost per searched decision, and the share of the total gap lost), also by gap bin and
teacher kind (gapw01 readout 1). Also the share of
hand decisions with the slot head off (hand-size setting above 8). The held-out games are those in the clone's
bc_log.json, so the figure is the kept epoch's (optimistic under --keep-best, as in teacher01 amendment 1).

Usage:
    .balatro/bin/python scripts/agreement_readout.py --run runs/teacher01bca_s1 --data runs/teacher01_data
    .balatro/bin/python scripts/agreement_readout.py --run runs/slot01_s1 --data runs/teacher01_data --out data/slot01/agreement_slot01_s1.json
    .balatro/bin/python scripts/agreement_readout.py --matched runs/slot01_matched_s1 --out data/slot01/matched_slot01_s1.json

--matched (readout 3): an EVAL recording (record_teacher.py --prefix EVAL --student M --beta 0), where the student acted
and the teacher labelled; the student's choice is the recorded `acted`, over every game in the folder.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))


def _acc(hit: np.ndarray, sel: np.ndarray) -> dict:
    return {"accuracy": float(hit[sel].mean()) if sel.any() else None, "n": int(sel.sum())}


def agreement_metrics(data: dict, pred: np.ndarray) -> dict:
    """data: stacked recorded decisions (train_bc.stack), hand decisions only; pred: the clone's argmax per decision."""
    import torch as th

    from slot_head import N_SLOTS, slot_layout
    kind, _, on = slot_layout({k: th.as_tensor(data["obs_" + k]) for k in ("global", "entity_counts")})
    kind, on = kind.numpy(), on.numpy()

    def kind_of(a: np.ndarray) -> np.ndarray:
        return np.where(a < N_SLOTS, kind[np.arange(len(a)), np.minimum(a, N_SLOTS - 1)], 0)

    lab = data["label"]
    hit = pred == lab
    rows = np.arange(len(lab))
    t_kind, s_kind = kind_of(lab), kind_of(pred)
    play_scored = (data["obs_menu"][rows, lab] != 0) | (data["obs_menu_high"][rows, lab] != 0)
    disc_scored = (data["obs_menu_discard"][rows, lab] != 0) | (data["obs_menu_discard_ratio"][rows, lab] != 0)
    searched = ~np.isnan(data["v_play"]) & ~np.isnan(data["v_discard"])
    gap = np.abs(np.nan_to_num(data["v_discard"] - data["v_play"]))
    wrong_kind = (t_kind != s_kind) & searched
    total_gap = gap[searched].sum()
    over_8 = np.round(data["obs_global"][:, 15] * 15) > 8
    nt = searched & (data["v_play"] != data["v_discard"])

    def kind_err(sel: np.ndarray) -> dict:
        return {"n": int(sel.sum()), "kind_error": float(wrong_kind[sel].mean()) if sel.any() else None}

    by_gap = []                                                                # gapw01 readout 1
    for name, lo, hi in (("0-0.1", 0, 0.1), ("0.1-0.2", 0.1, 0.2), ("0.2-0.4", 0.2, 0.4), ("0.4+", 0.4, np.inf)):
        m = nt & (gap >= lo) & (gap < hi)
        by_gap.append({"bin": name, **kind_err(m), "teacher_discards": kind_err(m & (t_kind == 2)), "teacher_plays": kind_err(m & (t_kind == 1)),
                       "share_of_gap_lost": float((gap * wrong_kind)[m].sum() / gap[searched].sum()) if gap[searched].sum() > 0 else None})
    return {"exact": _acc(hit, np.ones_like(hit)),
            "non_tie": _acc(hit, searched & (data["v_play"] != data["v_discard"])),
            "zero_menu_play": _acc(hit, (t_kind == 1) & ~play_scored), "scored_menu_play": _acc(hit, (t_kind == 1) & play_scored),
            "zero_menu_discard": _acc(hit, (t_kind == 2) & ~disc_scored), "scored_menu_discard": _acc(hit, (t_kind == 2) & disc_scored),
            "kind_right": _acc(t_kind == s_kind, np.ones_like(hit)),
            "student_discard_share": float((s_kind == 2).mean()) if len(lab) else None,
            "teacher_discard_share": float((t_kind == 2).mean()) if len(lab) else None,
            "value_weighted_kind_error": {"mean_gap_lost": float((gap * wrong_kind)[searched].mean()) if searched.any() else None,
                                          "share_of_gap": float((gap * wrong_kind).sum() / total_gap) if total_gap > 0 else None,
                                          "share_of_gap_head_on": float((gap * wrong_kind)[on].sum() / total_gap) if total_gap > 0 else None,
                                          "share_of_gap_head_off": float((gap * wrong_kind)[~on].sum() / total_gap) if total_gap > 0 else None,
                                          "n": int(searched.sum())},
            "kind_error_by_gap": by_gap,
            "head_off": {"n": int(over_8.sum()), "share": float(over_8.mean()) if len(lab) else None}}


def predict(policy, data: dict, keys: list[str], size: int = 2048) -> np.ndarray:
    import torch as th
    out = []
    with th.no_grad():
        for i in range(0, len(data["label"]), size):
            obs = {k: th.as_tensor(data["obs_" + k][i:i + size]) for k in keys}
            out.append(policy.get_distribution(obs, action_masks=data["mask"][i:i + size]).distribution.logits.argmax(1).numpy())
    return np.concatenate(out) if out else np.zeros(0, dtype=np.int64)


def matched_states(dirs: list[str]) -> dict:
    """Readout 3: agreement of a student's own actions with the teacher's labels on its own panel states."""
    import train_bc
    games = [np.load(f) for d in dirs for f in sorted(Path(d).glob("game_*.npz")) if not f.name.endswith(".tmp.npz")]
    data = train_bc.stack([{k: z[k] for k in z.files} for z in games])
    hand = data["phase"] == "selecting_hand"
    data = {k: v[hand] for k, v in data.items()}
    return {"games": len(games), **agreement_metrics(data, data["acted"])}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--run", help="a train_bc.py output folder (final.zip and bc_log.json)")
    p.add_argument("--data", nargs="+", help="the folders the clone was trained on (its held-out seeds are drawn from them)")
    p.add_argument("--eval-data", nargs="+", help="score the run on every game of these folders instead of its held-out games "
                   "(gapw01: batch 2, runs/teacher01_data2); refused if they hold any game the run trained on")
    p.add_argument("--model", help="score this zip instead of <run>/final.zip (ft01: a PPO checkpoint of the clone named by --run, "
                   "whose bc_log.json still gives the games it trained on)")
    p.add_argument("--matched", nargs="+", help="readout 3: EVAL recordings of a student's own panel states, instead of --run/--data")
    p.add_argument("--out")
    args = p.parse_args()
    if args.matched:
        res = {"matched": args.matched, **matched_states(args.matched)}
        print(json.dumps(res, indent=1))
        if args.out:
            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.out).write_text(json.dumps(res, indent=1))
        return
    import torch as th
    from sb3_contrib import MaskablePPO

    import train_bc
    th.set_num_threads(1)
    run = Path(args.run)
    log = json.loads((run / "bc_log.json").read_text())
    held = set(log["heldout_seeds"])
    if args.eval_data:
        trained = {s for s, _ in train_bc.load_games(log["args"]["data"])} - held
        games = train_bc.load_games(args.eval_data)
        overlap = sorted(trained & {s for s, _ in games})
        if overlap:
            raise SystemExit(f"--eval-data holds {len(overlap)} games the run trained on (e.g. seed {overlap[0]})")
        test, n_games = train_bc.stack([g for _, g in games]), len(games)
    else:
        test, n_games = train_bc.stack([g for s, g in train_bc.load_games(args.data) if s in held]), len(held)
    hand = test["phase"] == "selecting_hand"
    test = {k: v[hand] for k, v in test.items()}
    model_path = args.model or str(run / "final.zip")
    model = MaskablePPO.load(model_path, device="cpu")
    pred = predict(model.policy, test, sorted(model.observation_space.spaces))
    res = {"run": str(run), "model": model_path, "data": args.eval_data or args.data, **({"eval_games": n_games} if args.eval_data else {"heldout_games": n_games}), "policy": type(model.policy).__name__, **agreement_metrics(test, pred)}
    print(json.dumps(res, indent=1))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
