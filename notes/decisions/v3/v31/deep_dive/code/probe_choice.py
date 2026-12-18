"""Check 6: do the finals' hand decisions follow the menu scores, and how much does each lean on the menus?

On hand-play decisions with at most 8 cards (so A2's slot head is on) and at least one legal play with a menu score,
each final scores the same states (its own and the other's collected play). "Menu" is obs["menu"], the lower-bound
score of the play / chips still needed, clipped to 3; it is non-zero only on the few structural combos.

  greedy_play / greedy_discard   the greedy action's kind
  credited menu                  a play's own menu, or, for an unscored play (menu 0), the best menu of a scored play
                                 whose cards it contains (a "superset" play: the same scoring cards plus extras)
  top1                           greedy is a play whose credited menu equals the best legal menu
  regret                         1 - credited menu(greedy play) / best menu, over greedy plays
  clear_rate                     when some legal play clears the blind (best menu >= 1): greedy's credited menu >= 1
  p_clear                        the same, as probability mass on plays whose credited menu >= 1
  superset_cant_clear            when no play clears: share of greedy actions that are superset plays (free cycling)
  spearman                       per decision, rank correlation of logit and menu over legal plays with a menu score
  ablate_all                     zero the five menu channels everywhere: share of greedy actions that change, mean KL
  ablate_trunk (A2)              zero them only in the trunk input (bias and slot head keep them); _play and
                                 _discard zero only the three play channels or only the two discard channels

usage: python probe_choice.py [SEED]  -> data/choice_s<SEED>.json
"""
import json
import sys

import numpy as np
import torch as th

import common
from v3_policy import MENU_KEYS

PLAY, DISCARD = 0, 1


def masked_logp(L, M):
    return th.log_softmax(L.masked_fill(~M, -1e8), -1)


def logits_of(pol, obs, trunk_obs=None):
    """Unmasked logits; trunk_obs (A2) feeds the trunk while obs feeds the menu bias and the heads."""
    pol._menu = pol._bias_inputs(obs)
    latent = pol.mlp_extractor.forward_actor(pol.extract_features(obs if trunk_obs is None else trunk_obs)[0])
    return pol._logits_from_latent(latent)


def zero_menus(obs, keys=MENU_KEYS):
    return {k: (th.zeros_like(v) if k in keys else v) for k, v in obs.items()}


PLAY_CH, DISC_CH = MENU_KEYS[:3], MENU_KEYS[3:]


def credited(menu_row, tab, plays):
    """{play index: credited menu} over the legal plays (module docstring)."""
    scored = [(set(tab[b][2]), float(menu_row[b])) for b in plays if menu_row[b] > 0]
    out = {}
    for b in plays:
        m = float(menu_row[b])
        if m == 0:
            cards = set(tab[b][2])
            m = max([v for c, v in scored if c < cards], default=0.0)
        out[b] = m
    return out


def spearman(x, y):
    rx, ry = x.argsort().argsort().float(), y.argsort().argsort().float()
    rx, ry = rx - rx.mean(), ry - ry.mean()
    d = (rx.norm() * ry.norm())
    return float((rx * ry).sum() / d) if d > 0 else float("nan")


def evaluate(kind, pol, store, masks, tabs, rows) -> dict:
    obs = common.tens(common.obs_for(kind, {k: v[rows] for k, v in store.items()}))
    M = th.as_tensor(masks[rows])
    with th.no_grad():
        L = logits_of(pol, obs)
        L0 = logits_of(pol, zero_menus(obs))
        Lt = logits_of(pol, obs, zero_menus(obs)) if kind == "v3" else None
        Ltp = logits_of(pol, obs, zero_menus(obs, PLAY_CH)) if kind == "v3" else None
        Ltd = logits_of(pol, obs, zero_menus(obs, DISC_CH)) if kind == "v3" else None
    lp, lp0 = masked_logp(L, M), masked_logp(L0, M)
    g, g0 = lp.argmax(1), lp0.argmax(1)
    menu = obs["menu"]
    acc = {k: [] for k in ("greedy_play", "greedy_discard", "top1", "regret", "clear_rate", "p_clear", "spearman",
                           "p_play", "p_discard", "superset_cant_clear", "superset_any")}
    for j, r in enumerate(rows):
        tab = tabs[int(r)]
        legal = th.nonzero(M[j]).squeeze(1)
        kinds = th.tensor([tab[a][0] if a < len(tab) else -1 for a in legal.tolist()])
        plays = legal[kinds == PLAY]
        disc = legal[kinds == DISCARD]
        p = lp[j].exp()
        acc["p_play"].append(float(p[plays].sum()))
        acc["p_discard"].append(float(p[disc].sum()))
        gk = tab[int(g[j])][0] if int(g[j]) < len(tab) else -1
        acc["greedy_play"].append(gk == PLAY)
        acc["greedy_discard"].append(gk == DISCARD)
        best = float(menu[j, plays].max())
        cred = credited(menu[j], tab, plays.tolist())
        sup = gk == PLAY and float(menu[j, g[j]]) == 0 and cred[int(g[j])] > 0
        acc["superset_any"].append(sup)
        if gk == PLAY:
            mine = cred[int(g[j])]
            acc["top1"].append(mine >= best - 1e-6)
            acc["regret"].append(1 - mine / best)
        else:
            acc["top1"].append(False)
        if best >= 1:
            clearing = th.tensor([b for b in plays.tolist() if cred[b] >= 1])
            acc["clear_rate"].append(bool((clearing == g[j]).any()))
            acc["p_clear"].append(float(p[clearing].sum()))
        else:
            acc["superset_cant_clear"].append(sup)
        scored = plays[menu[j, plays] > 0]
        if len(scored) >= 3:
            acc["spearman"].append(spearman(L[j, scored], menu[j, scored]))
    out = {k: (float(np.nanmean(v)) if len(v) else None) for k, v in acc.items()}
    out["n"] = len(rows)
    out["n_can_clear"] = len(acc["clear_rate"])
    out["n_cant_clear"] = len(acc["superset_cant_clear"])
    kl = (lp.exp() * (lp - lp0)).masked_fill(~M, 0).sum(1)
    out["ablate_all"] = {"greedy_changed": float((g != g0).float().mean()), "kl_mean": float(kl.mean())}
    for name, Lx in (("ablate_trunk", Lt), ("ablate_trunk_play", Ltp), ("ablate_trunk_discard", Ltd)):
        if Lx is not None:
            lpt = masked_logp(Lx, M)
            klt = (lp.exp() * (lp - lpt)).masked_fill(~M, 0).sum(1)
            out[name] = {"greedy_changed": float((g != lpt.argmax(1)).float().mean()), "kl_mean": float(klt.mean())}
    return out


def main() -> None:
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    models = {"v31": common.load("v31", seed).policy, "v3": common.load("v3", seed).policy}
    res = {}
    for src in ("v31", "v3"):
        store, masks, names, tabs = common.load_states(f"states_{src}_s{seed}")
        ph = store["global"][:, :6].argmax(1)
        rows = []
        for r in np.flatnonzero((ph == 1) & (store["entity_counts"][:, 0] <= 8)):
            tab = tabs.get(int(r))
            if tab is None:
                continue
            legal = np.flatnonzero(masks[r])
            plays = [a for a in legal if a < len(tab) and tab[a][0] == PLAY]
            if plays and store["menu"][r, plays].max() > 0:
                rows.append(r)
        rows = np.array(rows)
        for kind, pol in models.items():
            out = {}
            for s in range(0, len(rows), 256):
                part = evaluate(kind, pol, store, masks, tabs, rows[s:s + 256])
                out.setdefault("_parts", []).append(part)
            parts = out.pop("_parts")
            w = np.array([p["n"] for p in parts], float)
            wc = np.array([p["n_can_clear"] for p in parts], float)
            wn = np.array([p["n_cant_clear"] for p in parts], float)
            agg = {}
            for k in parts[0]:
                if isinstance(parts[0][k], dict):
                    agg[k] = {kk: float(np.average([p[k][kk] for p in parts], weights=w)) for kk in parts[0][k]}
                elif k in ("n", "n_can_clear", "n_cant_clear"):
                    agg[k] = int(sum(p[k] for p in parts))
                else:
                    wt = wc if k in ("clear_rate", "p_clear") else (wn if k == "superset_cant_clear" else w)
                    vals = [(p[k], wt[i]) for i, p in enumerate(parts) if p[k] is not None]
                    agg[k] = float(np.average([v for v, _ in vals], weights=[x for _, x in vals])) if vals else None
            res[f"{kind}_on_{src}_states"] = agg
            print(kind, "on", src, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in agg.items()}, flush=True)
    (common.DATA / f"choice_s{seed}.json").write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
