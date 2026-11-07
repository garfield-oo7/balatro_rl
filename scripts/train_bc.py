"""Behaviour cloning: train the run10 network to copy a recorded teacher (record_teacher.py), then save it
as an ordinary MaskablePPO model that the panel tools load and that PPO can fine-tune (--resume).

The network is the run10 recipe's: ScoredMenuPolicy with the honest and discard menu weights, SB3's default
64x64 Tanh layers, built through train_ppo_baseline's make_env so the observation and action spaces are
the training ones. The actor is trained by cross-entropy on the teacher's label under the recorded mask
(the masked distribution SB3 samples from); the critic by mean squared error on the recorded discounted
returns, weighted by --vf-coef, so PPO fine-tuning starts from a critic that knows the teacher's values.
Games are split by seed into train and held-out sets, so the held-out accuracy is on unseen games.

Usage:
    .balatro/bin/python scripts/train_bc.py --data /tmp/teach_smoke --epochs 2 --out /tmp/bc_smoke        # smoke
    .balatro/bin/python scripts/train_bc.py --data runs/teacher_data --epochs 20 --seed 1 --out runs/bc_s1
    .balatro/bin/python scripts/train_bc.py --data runs/teacher01_data --policy slot --lr 3e-3 --epochs 70 --keep-best --seed 1 --out runs/slot01_s1

--policy slot (slot01) adds the per-slot scoring head of scripts/slot_head.py; it is built after the baseline's layers,
so a seed's trunk starts from the same weights as with --policy menu. Every run also logs, per epoch, held-out
agreement on searched non-tie hand decisions (the teacher's two values differ; logged, never used to select), and the
share of hand decisions with a hand-size setting above 8 (where the slot head is off).

--gap-weight LAMBDA (gapw01) adds LAMBDA * mean over the batch of gap * -log P(teacher's kind) on the eligible decisions
(kind_weights: searched, non-tie, hand play with the slot head on), where P(kind) is the masked distribution's total over
the play block or the discard block (kind_nll). 0, the default, trains exactly as slot01's frozen code did
(tests/test_gap_weight.py). Every run also logs, per epoch, the held-out share of the value gap lost on the kind.

--policy shop --init MODEL (shop01, scripts/shop_head.py): a ShopHeadPolicy whose every other parameter is copied from
MODEL (ft01) and stays frozen; only the shop head trains, on the shop and pack_opening decisions of
record_shop_labels.py folders, by cross-entropy on C's label under the recorded mask; the critic is not trained. With
the trunk frozen each decision's latent is computed once at load time and only the head's inputs are kept, so memory
and epochs scale with the head, not the 3,875-input trunk. Logged per epoch: agreement overall, per label type, and on
the hard set (BuyCard, SellJoker, OpenBooster, PickPackCard, UseConsumable). The flags the plan named --train-only
shop_head and --phases shop pack_opening are what --policy shop does; they are not separate flags. --val-frac F holds
a share of the training games out as validation games and saves the epoch with the lowest validation NLL; the held-out
games, which the readouts and gate G0 use, never choose anything (teacher01's keep-best chose on them and inflated them).
Also logged per epoch: the full-slot sell AUC (evaluate_shop). --offers (shop01b) builds the head with offers=True:
it also reads the offered items, obs["shop_item"].
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))


def load_games(dirs: list[str]) -> list[tuple[int, dict]]:
    games = []
    for d in dirs:
        cfg = Path(d) / "config.json"
        if cfg.exists() and json.loads(cfg.read_text()).get("prefix") == "EVAL":
            raise SystemExit(f"{d} was recorded on panel deals (prefix EVAL): evaluation only, never training data")
        for f in sorted(Path(d).glob("game_*.npz")):
            if f.name.endswith(".tmp.npz"):
                continue
            z = np.load(f)
            if len(z["label"]):
                games.append((int(f.stem.split("_")[1]), {k: z[k] for k in z.files}))
    return games


def stack(games: list[dict]) -> dict:
    return {k: np.concatenate([g[k] for g in games]) for k in games[0]}


def per_phase(policy, data: dict, keys: list[str], evaluate=None) -> dict:
    """evaluate() on each recorded phase's decisions (blind_select, selecting_hand, round_eval): agreement with the
    teacher per phase (teacher01 readout 2)."""
    evaluate = evaluate or globals()["evaluate"]
    return {ph: evaluate(policy, {k: v[data["phase"] == ph] for k, v in data.items()}, keys)
            for ph in dict.fromkeys(data["phase"].tolist())}


def non_tie(data: dict) -> np.ndarray:
    """Hand decisions the teacher searched (v_play and v_discard recorded) where its two options differ in value."""
    return (data["phase"] == "selecting_hand") & ~np.isnan(data["v_play"]) & ~np.isnan(data["v_discard"]) & (data["v_play"] != data["v_discard"])


def kind_weights(data: dict) -> np.ndarray:
    """gapw01: per decision, the teacher's value gap |v_discard - v_play| where the kind term applies (searched, non-tie,
    hand play with the slot head on: slot_head.slot_layout's `on`, where the play and discard blocks are known); else 0."""
    import torch as th
    from slot_head import slot_layout
    _, _, on = slot_layout({k: th.as_tensor(data["obs_" + k]) for k in ("global", "entity_counts")})
    gap = np.abs(np.nan_to_num(data["v_discard"] - data["v_play"])).astype(np.float32)
    return np.where(non_tie(data) & on.numpy(), gap, np.float32(0))


def kind_nll(logits, kind, label):
    """-log P(label's kind) per decision: logits (B, A) masked as SB3 masks them, kind (B, N_SLOTS) from slot_layout
    (1 play, 2 discard, 0 neither), label (B,). The label's kind must be play or discard."""
    import torch as th
    import torch.nn.functional as F
    kind = F.pad(kind, (0, logits.shape[1] - kind.shape[1]))
    want = kind.gather(1, label.unsqueeze(1))
    in_block = th.where(kind == want, logits, th.full_like(logits, -th.inf))
    return th.logsumexp(logits, 1) - th.logsumexp(in_block, 1)


def heldout_gap_lost(policy, data: dict, keys: list[str]) -> float | None:
    """Share of the held-out value gap lost on the play-or-discard choice (agreement_readout's value-weighted kind error,
    argmax), over hand decisions."""
    from agreement_readout import agreement_metrics, predict
    hand = {k: v[data["phase"] == "selecting_hand"] for k, v in data.items()}
    if not len(hand["label"]):
        return None
    return agreement_metrics(hand, predict(policy, hand, keys))["value_weighted_kind_error"]["share_of_gap"]


def hand_size_over_8(data: dict) -> dict:
    """Hand decisions with a hand-size setting above 8 (obs global[15] * 15): the slot head is off there."""
    hand = data["phase"] == "selecting_hand"
    over = int((np.round(data["obs_global"][hand, 15] * 15) > 8).sum())
    return {"n_hand": int(hand.sum()), "over_8": over, "share": over / max(int(hand.sum()), 1)}


def build_model(seed: int, ppo_lr: float = 3e-4, policy: str = "menu"):
    """A fresh run10-recipe MaskablePPO (one env; the env is only used for the spaces), with the run10 recipe's PPO
    settings (train_ppo_baseline defaults: n_steps 512, batch 1024, ent_coef 0.01, gamma 0.99, 10 epochs), so that
    `train_ppo_baseline.py --resume <bc>/final.zip` fine-tunes with the recipe's PPO, not SB3's defaults."""
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv
    from scored_menu import ScoredMenuPolicy
    from slot_head import SlotHeadPolicy
    from train_ppo_baseline import make_env
    env = DummyVecEnv([make_env(0, True, 600, wrapped=True, honest_menu=True, discard_menu=True, discard_draws=6, actions=640,
                                seed_prefix="TRAIN")])
    return MaskablePPO({"menu": ScoredMenuPolicy, "slot": SlotHeadPolicy}[policy], env, seed=seed, learning_rate=ppo_lr, n_steps=512, batch_size=1024, ent_coef=0.01, gamma=0.99,
                       n_epochs=10, device="cpu", verbose=0)


def batches(n: int, size: int, rng: np.random.Generator):
    idx = rng.permutation(n)
    for i in range(0, n, size):
        yield idx[i:i + size]


def evaluate(policy, data: dict, keys: list[str], size: int = 2048) -> dict:
    import torch
    hits, nll, n = 0, 0.0, len(data["label"])
    with torch.no_grad():
        for i in range(0, n, size):
            sl = slice(i, i + size)
            obs = {k: torch.as_tensor(data["obs_" + k][sl]) for k in keys}
            dist = policy.get_distribution(obs, action_masks=data["mask"][sl])
            logits = dist.distribution.logits
            lab = torch.as_tensor(data["label"][sl])
            hits += int((logits.argmax(1) == lab).sum())
            nll += float(-dist.log_prob(lab).sum())
    return {"accuracy": hits / max(n, 1), "nll": nll / max(n, 1), "n": n}


HARD_TYPES = (8, 9, 13, 14, 11)       # BuyCard, SellJoker, OpenBooster, PickPackCard, UseConsumable (shop01 plan section B)


def load_shop_games(dirs: list[str], policy, batch: int = 1024) -> list[tuple[int, dict]]:
    """record_shop_labels.py games reduced to the shop head's inputs: the frozen latent (computed here, once), the
    context keys, the mask's first n_rows entries, and the label fields. Refuses EVAL folders and labels past the cap."""
    import torch
    from shop_head import HEAD_OBS
    keys, n = sorted(policy.observation_space.spaces), policy.n_rows
    games = []
    for d in dirs:
        cfg = Path(d) / "config.json"
        if cfg.exists() and json.loads(cfg.read_text()).get("prefix") == "EVAL":
            raise SystemExit(f"{d} was recorded on panel deals (prefix EVAL): evaluation only, never training data")
        for f in sorted(Path(d).glob("game_*.npz")):
            if f.name.endswith(".tmp.npz"):
                continue
            z = np.load(f)
            if "label" not in z.files or not len(z["label"]):
                continue
            if (z["label"] >= n).any():
                raise SystemExit(f"{f}: a label at or past the cap {n}")
            lat = []
            with torch.no_grad():
                for i in range(0, len(z["label"]), batch):
                    lat.append(policy.extract_latent({k: torch.as_tensor(z["obs_" + k][i:i + batch]) for k in keys}).numpy())
            g = {"latent": np.concatenate(lat), "mask": z["mask"][:, :n], **{k: z["obs_" + k] for k in HEAD_OBS}}
            g.update({k: z[k] for k in ("label", "label_type", "acted", "student", "phase", "ante", "rule", "c_value")})
            games.append((int(f.stem.split("_")[1]), g))
    return games


def shop_logits(policy, data: dict, sl) -> "torch.Tensor":
    import torch
    from shop_head import HEAD_OBS
    obs = {k: torch.as_tensor(data[k][sl]) for k in HEAD_OBS}
    logits = policy.shop_logits(obs, torch.as_tensor(data["latent"][sl]))
    return logits.masked_fill(~torch.as_tensor(data["mask"][sl]), -torch.inf)


def roc_auc(y: np.ndarray, score: np.ndarray) -> float | None:
    """Rank AUC of score for the boolean y (ties get their mean rank); None when a class is empty."""
    y, score = np.asarray(y, bool), np.asarray(score, float)
    n1, n0 = int(y.sum()), int((~y).sum())
    if not n1 or not n0:
        return None
    order = np.argsort(score, kind="mergesort")
    r = np.empty(len(score))
    r[order] = np.arange(1, len(score) + 1)
    _, inv, cnt = np.unique(score, return_inverse=True, return_counts=True)
    r = (np.bincount(inv, weights=r) / cnt)[inv]
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def full_slot_sells(data: dict) -> np.ndarray:
    """The swap states (shop01 offer probe, logs/shop01_offer_check*.py): shop phase, five or more jokers held, a SellJoker
    row present in shop_actions."""
    import shop_view as sv
    sell = sv.TYPE.start + sv.SHOP_TYPES.index(sv.SELL_JOKER)
    return ((data["phase"] == "shop") & (np.round(data["entity_counts"][:, 1]) >= 5)
            & (data["shop_actions"][:, :, sell] > 0).any(1))


def evaluate_shop(policy, data: dict, size: int = 4096) -> dict:
    """Agreement with the label (argmax under the mask), overall, per label type, on the hard set; mean NLL; and the
    full-slot sell AUC: on full_slot_sells states, the AUC of the masked probability on SellJoker rows for C's
    swap_sell (shop01b gate)."""
    import torch
    import shop_view as sv
    from jackdaw.env import ActionType
    n = len(data["label"])
    pred, nll = np.empty(n, dtype=np.int64), 0.0
    sell = data["shop_actions"][:, :, sv.TYPE.start + sv.SHOP_TYPES.index(sv.SELL_JOKER)] > 0
    psell = np.empty(n)
    with torch.no_grad():
        for i in range(0, n, size):
            sl = slice(i, i + size)
            lg = shop_logits(policy, data, sl)
            pred[sl] = lg.argmax(1).numpy()
            psell[sl] = (torch.softmax(lg, 1).numpy() * sell[sl]).sum(1)
            nll += float(torch.nn.functional.cross_entropy(lg, torch.as_tensor(data["label"][sl]), reduction="sum"))
    hit = pred == data["label"]
    hard = np.isin(data["label_type"], HARD_TYPES)
    out = {"accuracy": float(hit.mean()) if n else None, "nll": nll / max(n, 1), "n": n,
           "hard": {"accuracy": float(hit[hard].mean()) if hard.any() else None, "n": int(hard.sum())}, "by_type": {}}
    for t in sorted(set(data["label_type"].tolist())):
        m = data["label_type"] == t
        out["by_type"][ActionType(t).name] = {"accuracy": float(hit[m].mean()), "n": int(m.sum())}
    fs = full_slot_sells(data)
    swap = fs & (data["rule"] == "swap_sell")
    out["full_slot"] = {"auc": roc_auc(swap[fs], psell[fs]), "n": int(fs.sum()), "swap_sell": int(swap.sum())}
    return out


def train_shop(args) -> None:
    """--policy shop: train the shop head of a ShopHeadPolicy copied from --init; nothing else moves."""
    import resource
    import torch
    from shop_head import build_from
    torch.set_num_threads(args.torch_threads)
    torch.manual_seed(args.seed)
    t0 = time.perf_counter()
    model, report = build_from(args.init, seed=args.seed, offers=args.offers)
    policy = model.policy
    policy.eval()                                           # no dropout or batch norm in the policy; eval for clarity
    for prm in policy.parameters():
        prm.requires_grad_(False)
    head = policy.head_parameters()
    for prm in head:
        prm.requires_grad_(True)
    games = load_shop_games(args.data, policy)
    t_load = time.perf_counter() - t0
    rng = np.random.default_rng(args.seed)
    seeds = sorted({s for s, _ in games})
    held = set(rng.choice(seeds, size=max(1, int(round(len(seeds) * args.holdout))), replace=False).tolist()) if len(seeds) > 1 else set()
    rest = [s for s in seeds if s not in held]
    val = set(rng.choice(rest, size=max(1, int(round(len(rest) * args.val_frac))), replace=False).tolist()) if args.val_frac > 0 else set()
    dropped: set = set()
    if args.train_frac < 1.0:    # learning curve (shop01c): drop training games after the split, from their own rng
        pool = [s for s in rest if s not in val]
        keep = np.random.default_rng([args.seed, 1]).choice(pool, size=max(1, int(round(len(pool) * args.train_frac))), replace=False)
        dropped = set(pool) - set(keep.tolist())
    train = stack([g for s, g in games if s not in held and s not in val and s not in dropped])
    test = stack([g for s, g in games if s in held]) if held else None
    vdata = stack([g for s, g in games if s in val]) if val else None
    opt = torch.optim.Adam(head, lr=args.lr)
    log, best = [], None
    for epoch in range(1, args.epochs + 1):
        tot, nb = 0.0, 0
        for b in batches(len(train["label"]), args.batch, rng):
            loss = torch.nn.functional.cross_entropy(shop_logits(policy, train, b), torch.as_tensor(train["label"][b]))
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(head, 0.5)
            opt.step()
            tot, nb = tot + float(loss), nb + 1
        row = {"epoch": epoch, "loss": tot / max(nb, 1), "train": evaluate_shop(policy, train)}
        if test is not None:
            row["heldout"] = evaluate_shop(policy, test)
        if vdata is not None:
            row["val"] = evaluate_shop(policy, vdata)
            if best is None or row["val"]["nll"] < best[1]:
                import copy
                best = (epoch, row["val"]["nll"], copy.deepcopy(policy.state_dict()))
        log.append(row)
        held_txt = (f", held-out {row['heldout']['accuracy']:.3f} (hard {row['heldout']['hard']['accuracy'] or 0:.3f})"
                    if test is not None else "")
        print(f"epoch {epoch}: loss {row['loss']:.4f}, train {row['train']['accuracy']:.3f}{held_txt}", flush=True)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if best is not None:
        policy.load_state_dict(best[2])
        print(f"epoch chosen on validation games: {best[0]} (NLL {best[1]:.4f})", flush=True)
    model.save(str(out / "final"))
    (out / "bc_log.json").write_text(json.dumps({
        "args": vars(args), "games": len(games), "heldout_seeds": sorted(held), "val_seeds": sorted(val), "train_games_dropped": len(dropped),
        "best_epoch": best[0] if best else len(log),
        "final_heldout": log[(best[0] if best else len(log)) - 1].get("heldout") if log else None, "train_decisions": int(len(train["label"])),
        "heldout_decisions": int(len(test["label"])) if test is not None else 0, "head_parameters": int(sum(x.numel() for x in head)),
        "init_missing_keys": report["missing"], "seconds": round(time.perf_counter() - t0, 1), "load_seconds": round(t_load, 1),
        "max_rss_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1), "epochs": log}, indent=2))
    print(f"saved {out / 'final.zip'}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--data", nargs="+", required=True, help="record_teacher.py output directories (DAgger rounds add more)")
    p.add_argument("--out", required=True)
    p.add_argument("--epochs", type=int, default=20)
    p.add_argument("--batch", type=int, default=256)
    p.add_argument("--lr", type=float, default=3e-4, help="Adam step for cloning")
    p.add_argument("--ppo-lr", type=float, default=3e-4, help="learning rate saved in the model for PPO fine-tuning")
    p.add_argument("--vf-coef", type=float, default=0.5)
    p.add_argument("--holdout", type=float, default=0.1, help="share of games held out (by seed)")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--torch-threads", type=int, default=1)
    p.add_argument("--policy", choices=("menu", "slot", "shop"), default="menu",
                   help="menu: ScoredMenuPolicy (run10); slot: SlotHeadPolicy (slot01); shop: the shop head on a frozen --init (shop01)")
    p.add_argument("--val-frac", type=float, default=0.0,
                   help="--policy shop: share of the training games (by seed) that chooses the epoch by its NLL; the held-out games are never used to choose")
    p.add_argument("--offers", action="store_true", help="--policy shop: the head also reads the offered items, obs shop_item (shop01b)")
    p.add_argument("--train-frac", type=float, default=1.0,
                   help="--policy shop: keep this share of the training games (by seed) after the held-out and validation split; "
                        "those two sets do not change (shop01c learning curve)")
    p.add_argument("--init", default=None, help="--policy shop: the SlotHeadPolicy model (ft01) the frozen network is copied from")
    p.add_argument("--gap-weight", type=float, default=0.0,
                   help="gapw01: weight of the gap-weighted kind term (0: slot01's loss exactly); needs --policy slot")
    p.add_argument("--keep-best", action="store_true",
                   help="save the epoch with the best held-out selecting_hand agreement (teacher01 amendment 1); that figure is then optimistic")
    args = p.parse_args()
    if args.gap_weight and args.policy != "slot":
        p.error("--gap-weight needs --policy slot (the slot layout gives the play and discard blocks)")
    if (args.policy == "shop") != (args.init is not None):
        p.error("--policy shop needs --init, and --init is only for --policy shop")
    if args.offers and args.policy != "shop":
        p.error("--offers is only for --policy shop")
    if not 0.0 < args.train_frac <= 1.0 or (args.train_frac < 1.0 and args.policy != "shop"):
        p.error("--train-frac is a share in (0, 1], for --policy shop")
    if args.policy == "shop":
        if args.gap_weight or args.keep_best:
            p.error("--policy shop takes neither --gap-weight nor --keep-best")
        return train_shop(args)
    import torch
    torch.set_num_threads(args.torch_threads)
    torch.manual_seed(args.seed)

    games = load_games(args.data)
    rng = np.random.default_rng(args.seed)
    seeds = sorted({s for s, _ in games})
    held = set(rng.choice(seeds, size=max(1, int(round(len(seeds) * args.holdout))), replace=False).tolist()) if len(seeds) > 1 else set()
    train = stack([g for s, g in games if s not in held])
    test = stack([g for s, g in games if s in held]) if held else None
    model = build_model(args.seed, args.ppo_lr, args.policy)
    policy = model.policy
    keys = sorted(model.observation_space.spaces)
    missing = [k for k in keys if "obs_" + k not in train]
    if missing:
        raise SystemExit(f"recorded data lacks observation keys {missing}: record with the run10 encoding")
    w_train = kind_weights(train)
    opt = torch.optim.Adam(policy.parameters(), lr=args.lr)
    log = []
    best, best_state = None, None
    t0 = time.perf_counter()
    for epoch in range(1, args.epochs + 1):
        policy.train()
        tot, nb, kterm = 0.0, 0, 0.0
        for b in batches(len(train["label"]), args.batch, rng):
            obs = {k: torch.as_tensor(train["obs_" + k][b]) for k in keys}
            dist = policy.get_distribution(obs, action_masks=train["mask"][b])
            pi_loss = -dist.log_prob(torch.as_tensor(train["label"][b])).mean()
            v = policy.predict_values(obs).flatten()
            v_loss = torch.nn.functional.mse_loss(v, torch.as_tensor(train["return_"][b]))
            loss = pi_loss + args.vf_coef * v_loss
            if args.gap_weight:
                from slot_head import slot_layout
                e = np.flatnonzero(w_train[b] > 0)
                if len(e):
                    kind, _, _ = slot_layout({k: obs[k][e] for k in ("global", "entity_counts")})
                    nll = kind_nll(dist.distribution.logits[e], kind, torch.as_tensor(train["label"][b][e]))
                    term = (torch.as_tensor(w_train[b][e]) * nll).sum() / len(b)
                    loss = loss + args.gap_weight * term
                    kterm += float(term)
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(policy.parameters(), 0.5)
            opt.step()
            tot, nb = tot + float(loss), nb + 1
        policy.eval()
        row = {"epoch": epoch, "loss": tot / max(nb, 1), "train": evaluate(policy, train, keys)}
        if args.gap_weight:
            row["kind_term"] = kterm / max(nb, 1)
        if test is not None:
            row["heldout"] = evaluate(policy, test, keys)
            if "selecting_hand" in test["phase"]:
                row["heldout_hand"] = per_phase(policy, {k: v[test["phase"] == "selecting_hand"] for k, v in test.items()}, keys)["selecting_hand"]
                nt = non_tie(test)
                row["heldout_hand_nontie"] = evaluate(policy, {k: v[nt] for k, v in test.items()}, keys) if nt.any() else {"accuracy": None, "n": 0}
                row["heldout_gap_lost"] = heldout_gap_lost(policy, test, keys)
                if args.keep_best and (best is None or row["heldout_hand"]["accuracy"] > best[1]):
                    import copy
                    best, best_state = (epoch, row["heldout_hand"]["accuracy"]), copy.deepcopy(policy.state_dict())
        log.append(row)
        held_txt = f", held-out accuracy {row['heldout']['accuracy']:.3f}" if test is not None else ""
        print(f"epoch {epoch}: loss {row['loss']:.4f}, train accuracy {row['train']['accuracy']:.3f}{held_txt}", flush=True)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if best_state is not None:
        policy.load_state_dict(best_state)
        policy.eval()
        print(f"keep-best: epoch {best[0]}, held-out hand-play agreement {best[1]:.3f}", flush=True)
    model.save(str(out / "final"))
    phases = per_phase(policy, test, keys) if test is not None else {}
    for ph, r in phases.items():
        print(f"held-out {ph}: accuracy {r['accuracy']:.3f} on {r['n']} decisions", flush=True)
    w = getattr(policy, "menu_weights", None)
    (out / "bc_log.json").write_text(json.dumps({"args": vars(args), "games": len(games), "heldout_seeds": sorted(held),
                                                  "train_decisions": int(len(train["label"])),
                                                  "hand_size_over_8": {"train": hand_size_over_8(train),
                                                                       **({"heldout": hand_size_over_8(test)} if test is not None else {})},
                                                  "kind_eligible": {"train": int((w_train > 0).sum()),
                                                                    **({"heldout": int((kind_weights(test) > 0).sum())} if test is not None else {})},
                                                  "seconds": round(time.perf_counter() - t0, 1),
                                                  "menu_w": w.detach().tolist() if w is not None else None, "heldout_per_phase": phases,
                                                  "best_epoch": best[0] if best else None, "epochs": log}, indent=2))
    print(f"saved {out / 'final.zip'}")


if __name__ == "__main__":
    main()
