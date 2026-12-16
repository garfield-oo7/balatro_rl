"""Check 2 (end to end): hand_refs against the live action table, hand_card row order, menu placement, the cards a
play actually removes from the hand, and the derived A2 observation against a real hand_cap=8 env in lockstep.

usage: python probe_align.py  -> data/align.json
"""
import json
from collections import Counter

import numpy as np

import common
import probe

PLAY, DISCARD = 0, 1          # table tuple action types (hand_refs kind = type + 1)


def refs_vs_table(store, masks, names, tabs) -> dict:
    c = Counter()
    for r, tab in tabs.items():
        refs = store["hand_refs"][r]
        n = int(round(store["entity_counts"][r, 0]))
        c["hand_states"] += 1
        c["hand_gt8"] += n > 8
        pos = np.round(store["hand_card"][r, :n, 12] * 20).astype(int)
        c["row_position_mismatch"] += int((pos != np.arange(n)).any())
        for i in range(436):
            t = tab[i] if i < len(tab) else None
            if t is not None and t[0] in (PLAY, DISCARD):
                cards = sorted(t[2])
                want = [t[0] + 1] + [k + 1 if k < 32 else 33 for k in cards] + [0] * (5 - len(cards))
                c["card_rows"] += 1
                c["card_row_mismatch"] += int(not np.array_equal(refs[i], np.array(want, np.float32)))
                c["menu_on_discard_row"] += int(t[0] == DISCARD and store["menu"][r, i] != 0)
                c["discard_menu_on_play_row"] += int(t[0] == PLAY and store["menu_discard"][r, i] != 0)
                c["play_rows_menu_zero"] += int(t[0] == PLAY and store["menu"][r, i] == 0 and store["menu_high"][r, i] == 0)
                c["play_rows"] += int(t[0] == PLAY)
            else:
                c["other_rows_nonzero"] += int(refs[i].any())
                c["menu_on_non_card_row"] += int(store["menu"][r, i] != 0 or store["menu_discard"][r, i] != 0)
        legal = np.flatnonzero(masks[r])
        c["legal_card_actions_without_ref"] += int(sum(1 for a in legal if a < len(tab) and tab[a][0] in (PLAY, DISCARD)
                                                       and refs[a, 0] == 0))
    return dict(c)


def removed_cards(steps: int = 600, seed: int = 7) -> dict:
    """Random legal plays and discards on a hand_cap=32 env: the (rank, suit, enhancement, edition, seal) multiset that
    leaves the hand must equal the rows hand_refs names (Red Deck: every (rank, suit) is unique)."""
    env, _ = probe.make_env("v31", f"AUDITRMx", seed, 1, common.SCRATCH, norm=False)
    base = env.venv
    rng = np.random.default_rng(seed)
    obs = env.reset()
    c = Counter()
    key = lambda row: tuple(np.round(row[[0, 1, 3, 4, 5]], 4))
    for _ in range(steps):
        m = base.action_masks()[0]
        legal = np.flatnonzero(m)
        refs = obs["hand_refs"][0]
        card = [a for a in legal if refs[a, 0] > 0]
        if base.phase_of(0) == "selecting_hand" and card and obs["hand_card"][0, :, 7].max() < 0.5:
            a = int(rng.choice(card))
            n = int(round(obs["entity_counts"][0, 0]))
            before = Counter(key(obs["hand_card"][0, k]) for k in range(n))
            sel = Counter(key(obs["hand_card"][0, int(k) - 1]) for k in refs[a, 1:] if k > 0)
            nxt, *_ = env.step(np.array([a]))
            if base.phase_of(0) == "selecting_hand" and nxt["hand_card"][0, :, 7].max() < 0.5:
                n2 = int(round(nxt["entity_counts"][0, 0]))
                after = Counter(key(nxt["hand_card"][0, k]) for k in range(n2))
                gone = before - after
                c["checked"] += 1
                c["kind_" + ("play" if refs[a, 0] == 1 else "discard")] += 1
                c["mismatch"] += int(gone != sel)
            obs = nxt
        else:
            obs, *_ = env.step(np.array([int(rng.choice(legal))]))
    env.close()
    return dict(c)


def lockstep(steps: int = 1500, seed: int = 3) -> dict:
    """The same random legal actions on a hand_cap=32 env and a hand_cap=8 env with the same deals: the derived A2
    observation must equal the real one, key by key, and the masks must agree."""
    e32, _ = probe.make_env("v31", "AUDITLSx", seed, 2, common.SCRATCH, norm=False)
    e8, _ = probe.make_env("v3", "AUDITLSx", seed, 2, common.SCRATCH, norm=False)
    o32, o8 = e32.reset(), e8.reset()
    rng = np.random.default_rng(seed)
    c = Counter()
    for _ in range(steps):
        m32, m8 = e32.venv.action_masks(), e8.venv.action_masks()
        d = common.a2_obs(o32)
        c["steps"] += 1
        c["mask_diff"] += int(not np.array_equal(m32, m8))
        for k in o8:
            if not np.array_equal(d[k], o8[k]):
                c[f"diff_{k}"] += 1
        c["hand_gt8"] += int((o32["entity_counts"][:, 0] > 8).any())
        a = np.array([int(rng.choice(np.flatnonzero(m32[i]))) for i in range(2)])
        o32, *_ = e32.step(a)
        o8, *_ = e8.step(a)
    e32.close()
    e8.close()
    return dict(c)


def main() -> None:
    out = {}
    for kind in ("v31", "v3"):
        store, masks, names, tabs = common.load_states(f"states_{kind}_s1")
        out[f"refs_vs_table_{kind}_states"] = refs_vs_table(store, masks, names, tabs)
    out["removed_cards"] = removed_cards()
    out["lockstep"] = lockstep()
    (common.DATA / "align.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
