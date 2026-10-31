"""slot01 (notes/decisions/slot01_preregistration.md, "Monitoring"): the per-slot scoring head must read the right cards
for every PlayHand and Discard slot, stay off where that map does not hold (outside hand play, hand-size setting above
8), leave an untrained network equal to the baseline, and survive save/load. Design checks:
notes/decisions/advisor/slot01_draft_review.md section 1."""
from __future__ import annotations

import inspect

import json
import subprocess
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pytest
import torch as th

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
PY = sys.executable

G_PHASE_HAND, G_HANDS, G_DISCARDS, G_HAND_SIZE = 1, 13, 14, 15


def _hand_obs(env, rng, steps: int = 400):
    """Hand-play observations (and their action tables) from a random legal walk on the recording env."""
    import scripted_shop as ss
    out = []
    for seed in range(3, 23):
        obs, _ = env.reset(seed=seed)
        ctrl = ss.ShopController("C")
        ctrl.start(seed)
        for _ in range(steps):
            raw, phase = env.raw_state, env._phase()  # noqa: SLF001
            ctrl.observe(raw, phase)
            mask, table = env.action_masks(), env.action_table
            decision = ctrl.act(raw, phase, mask, table)
            if decision is None:
                if phase == "selecting_hand":
                    out.append(({k: v.copy() for k, v in obs.items()}, list(table), [c.base.id for c in raw["hand"]],
                                [c.facing == "back" for c in raw["hand"]]))
                a = int(rng.choice(np.flatnonzero(mask)))
            else:
                a = decision[0]
            fa = table[a] if a < len(table) else None
            if fa is not None:
                ctrl.record_action(raw, phase, fa, decision[1] if decision is not None else "")
            obs, _, term, trunc, _ = env.step(a)
            if term or trunc:
                break
    return out


def _batch(obs_list: list[dict]) -> dict:
    return {k: th.as_tensor(np.stack([o[k] for o in obs_list])) for k in obs_list[0]}


def test_layout_matches_jackdaws_enumeration_for_every_hand_size():
    """For h cards (1 to 8), plays then discards, each block the combos of range(h) of sizes 1 to 5 in jackdaw's order;
    a block is absent when its counter is 0, and the next block moves up."""
    import jackdaw.env.gymnasium_wrapper as jw
    from slot_head import N_SLOTS, layout_tables
    sel, kind = layout_tables()
    for h in range(1, 9):
        if "stop" in inspect.signature(jw._card_combos).parameters:  # noqa: SLF001  jackdaw 42404f6+: (tuple, first, stop exclusive)
            combos = jw._card_combos(tuple(range(h)), 1, 6)  # noqa: SLF001
        else:                                                                     # ca0c061: (array, min, max inclusive)
            combos = jw._card_combos(np.arange(h), 1, 5)  # noqa: SLF001
        for hp in (0, 1):
            for hd in (0, 1):
                lay = h * 4 + hp * 2 + hd
                expect = [(1, c) for c in combos] * hp + [(2, c) for c in combos] * hd
                got = [(int(kind[lay, i]), tuple(np.flatnonzero(sel[lay, i].numpy()).tolist())) for i in range(N_SLOTS) if kind[lay, i] > 0]
                assert got == expect, (h, hp, hd)
                assert not sel[lay][kind[lay] == 0].any()


def test_slot_map_matches_the_live_action_table_and_card_rows():
    """Random legal play on the recording env (shop C in the shop): wherever the head is on, its play and discard slots
    are exactly the table's PlayHand and Discard entries, and the card rows it reads are the engine's hand in order.
    Random play discards often, so tables without a Discard block are covered."""
    from record_teacher import make_teacher_env
    from slot_head import slot_layout
    states = _hand_obs(make_teacher_env(), np.random.default_rng(0))
    assert len(states) > 50
    kind, sel, on = slot_layout(_batch([s[0] for s in states]))
    no_discard = 0
    for b, (obs, table, ids, down) in enumerate(states):
        assert bool(on[b]) == (round(float(obs["global"][G_HAND_SIZE]) * 15) <= 8)
        if not on[b]:
            continue
        no_discard += obs["global"][G_DISCARDS] == 0
        want = [(fa.action_type + 1, tuple(fa.card_target)) for fa in table if fa.action_type in (0, 1)]
        got = [(int(kind[b, i]), tuple(np.flatnonzero(sel[b, i].numpy()).tolist())) for i in range(kind.shape[1]) if kind[b, i] > 0]
        assert got == want, b
        for i, (rank, hidden) in enumerate(zip(ids, down)):
            if i < 8 and not hidden:
                assert round(float(obs["hand_card"][i, 0]) * 14) == rank
    assert no_discard > 0


def test_head_is_zero_outside_hand_play_above_hand_size_8_and_off_card_slots():
    from train_bc import build_model
    from record_teacher import make_teacher_env
    states = _hand_obs(make_teacher_env(), np.random.default_rng(1), steps=60)
    obs = _batch([s[0] for s in states[:8]])
    policy = build_model(1, policy="slot").policy
    with th.no_grad():
        for p in policy.slot_head.parameters():
            p.normal_(0, 0.5)
    term = policy.slot_term(obs, policy.extract_latent(obs))
    kind, _, on = slot_layout_of(obs)
    assert on.all()
    assert (term[:, :kind.shape[1]][kind > 0] != 0).all()                     # every play and discard slot gets a term
    assert (term[:, :kind.shape[1]][kind == 0] == 0).all() and (term[:, kind.shape[1]:] == 0).all()
    big = {k: v.clone() for k, v in obs.items()}
    big["global"][:, G_HAND_SIZE] = 9 / 15
    assert (policy.slot_term(big, policy.extract_latent(big)) == 0).all()
    other = {k: v.clone() for k, v in obs.items()}
    other["global"][:, :6] = 0
    other["global"][:, 0] = 1                                                  # blind_select
    assert (policy.slot_term(other, policy.extract_latent(other)) == 0).all()


def slot_layout_of(obs):
    from slot_head import slot_layout
    return slot_layout(obs)


def test_histograms_tell_rank_multisets_apart_and_skip_face_down_cards():
    """Sum and max of the ordinal rank column pool {2, 7, 9} and {3, 6, 9} to the same values (advisor review item 2);
    the one-hot histograms do not. A face-down card (row blank but for flags) adds nothing to any histogram."""
    from slot_head import slot_features
    hc = th.zeros(2, 8, 15)
    for b, ranks in enumerate(((2, 7, 9), (3, 6, 9))):
        for i, r in enumerate(ranks):
            hc[b, i, 0], hc[b, i, 1] = r / 14, 1 / 3
    hc[:, 3, 7], hc[:, 3, 12] = 1.0, 3 / 20                                   # a face-down fourth card
    sel = th.zeros(2, 1, 8)
    sel[:, 0, :4] = 1                                                          # select all four
    in_hand = th.zeros(2, 8)
    in_hand[:, :4] = 1
    f = slot_features(hc, sel, in_hand)
    assert th.equal(f[0, 0, :30], f[1, 0, :30]) and not th.equal(f[0], f[1])
    rank_sel, suit_sel = f[:, 0, 30:43], f[:, 0, 43:47]
    assert rank_sel.sum(-1).tolist() == [3, 3] and suit_sel[:, 1].tolist() == [3, 3]
    assert f[:, 0, 47:64].sum().item() == 0                                    # nothing kept


def test_untrained_slot_policy_equals_the_baseline_and_shares_its_trunk_init():
    """The head is built after the baseline's layers (same seed, same draws) and its last layer starts at zero."""
    from train_bc import build_model
    from record_teacher import make_teacher_env
    base, slot = build_model(1).policy, build_model(1, policy="slot").policy
    bs, ss_ = base.state_dict(), slot.state_dict()
    assert set(ss_) - set(bs) and all(k.startswith("slot_head.") for k in set(ss_) - set(bs)) and set(bs) <= set(ss_)
    assert all(th.equal(bs[k], ss_[k]) for k in bs)
    states = _hand_obs(make_teacher_env(), np.random.default_rng(2), steps=60)
    obs = _batch([s[0] for s in states[:16]])
    with th.no_grad():
        a = base.get_distribution(obs).distribution.logits
        b = slot.get_distribution(obs).distribution.logits
    assert th.equal(a, b)


def test_head_is_trained_and_survives_save_load(tmp_path):
    from train_bc import build_model
    model = build_model(1, policy="slot")
    params = {id(p) for g in model.policy.optimizer.param_groups for p in g["params"]}
    assert all(id(p) in params for p in model.policy.slot_head.parameters())
    from record_teacher import make_teacher_env
    states = _hand_obs(make_teacher_env(), np.random.default_rng(3), steps=60)
    obs = _batch([s[0] for s in states[:16]])
    masks = np.stack([np.isin(np.arange(640), [i for i, fa in enumerate(s[1]) if fa.action_type in (0, 1)]) for s in states[:16]])
    label = th.as_tensor(masks.argmax(1))
    last = model.policy.slot_head[-1].weight
    opt = th.optim.Adam(model.policy.parameters(), lr=1e-2)
    for _ in range(2):
        loss = -model.policy.get_distribution(obs, action_masks=masks).log_prob(label).mean()
        opt.zero_grad()
        loss.backward()
        opt.step()
    assert last.abs().sum() > 0                                                # the zero layer moved
    path = tmp_path / "slot.zip"
    model.save(str(path))
    np.savez(tmp_path / "obs.npz", **{k: v.numpy() for k, v in obs.items()}, mask=masks)
    script = ("import sys, numpy as np, torch as th; sys.path.insert(0, sys.argv[1]); from sb3_contrib import MaskablePPO\n"
              "m = MaskablePPO.load(sys.argv[2], device='cpu'); z = np.load(sys.argv[3])\n"
              "obs = {k: th.as_tensor(z[k]) for k in z.files if k != 'mask'}\n"
              "with th.no_grad(): lg = m.policy.get_distribution(obs, action_masks=z['mask']).distribution.logits\n"
              "print(type(m.policy).__name__, lg.argmax(1).tolist(), float(lg[lg > -1e7].sum()))")
    out = subprocess.run([PY, "-c", script, str(ROOT / "scripts"), str(path), str(tmp_path / "obs.npz")],
                         capture_output=True, text=True, check=True).stdout.split(" ", 1)
    with th.no_grad():
        lg = model.policy.get_distribution(obs, action_masks=masks).distribution.logits
    assert out[0] == "SlotHeadPolicy"
    assert out[1].strip() == f"{lg.argmax(1).tolist()} {float(lg[lg > -1e7].sum())}"


def test_train_bc_slot_policy_logs_head_off_share_and_the_non_tie_curve(tmp_path):
    data, bc = tmp_path / "data", tmp_path / "bc"
    subprocess.run([PY, str(ROOT / "scripts/record_teacher.py"), "--teacher", "greedy", "--games", "3", "--out", str(data)],
                   capture_output=True, text=True, check=True, cwd=ROOT)
    subprocess.run([PY, str(ROOT / "scripts/train_bc.py"), "--data", str(data), "--epochs", "2", "--holdout", "0.34", "--policy", "slot",
                    "--keep-best", "--out", str(bc)], capture_output=True, text=True, check=True, cwd=ROOT)
    log = json.loads((bc / "bc_log.json").read_text())
    assert log["args"]["policy"] == "slot"
    for part in ("train", "heldout"):
        share = log["hand_size_over_8"][part]
        assert share["n_hand"] > 0 and 0 <= share["share"] <= 1
    assert all("heldout_hand_nontie" in e and "n" in e["heldout_hand_nontie"] for e in log["epochs"])
    from sb3_contrib import MaskablePPO
    assert type(MaskablePPO.load(str(bc / "final.zip"), device="cpu").policy).__name__ == "SlotHeadPolicy"


def test_non_tie_selection_is_searched_hand_decisions_whose_two_values_differ():
    import train_bc
    nan = float("nan")
    data = {"phase": np.array(["selecting_hand"] * 4 + ["blind_select"]),
            "v_play": np.array([1.0, 2.0, nan, 1.0, 1.0], dtype=np.float32),
            "v_discard": np.array([1.0, 3.0, 2.0, 0.5, 2.0], dtype=np.float32)}
    assert train_bc.non_tie(data).tolist() == [False, True, False, True, False]


def test_slot01_is_registered_with_the_run10_encoding():
    import reevaluate
    import scripted_shop as ss
    for agent in ("slot01_s1", "slot01_s3", "slot01both_s1"):
        assert ss.recipe_flags(agent) == {"discard_menu": True, "actions": 640}
    rows = {(r[0], r[2]) for r in reevaluate.ROWS}
    assert {(f"slot01_s{k}", m) for k in (1, 2, 3) for m in ("greedy", "sampled")} <= rows
    assert ("slot01both_s1", "greedy") in rows


@pytest.mark.skipif(not (ROOT / "runs/run07_s1/final.zip").exists(), reason="run07_s1 model not present (runs/ is git-ignored)")
def test_panel_rows_count_hand_decisions_above_hand_size_8():
    """Pre-registration: the share of decisions with the head off is reported on the panel. play_seed counts the model's
    hand-play decisions and those with a hand-size setting above 8, for any model."""
    import scripted_shop as ss
    from sb3_contrib import MaskablePPO
    from evaluate import make_env
    row = ss.play_seed(make_env(honest_menu=True), MaskablePPO.load(str(ROOT / "runs/run07_s1/final.zip"), device="cpu"),
                       ss.ShopController("C"), 100000)
    assert row["hand_decisions"] > 0 and 0 <= row["hand_size_over_8"] <= row["hand_decisions"]
    assert 0 <= row["hand_cards_over_8"] <= row["hand_decisions"] and 0 <= row["hand_table_full"] <= row["hand_decisions"]   # the two residuals


def test_agreement_readout_splits_hand_decisions_four_ways():
    """Readout 2: exact; searched non-tie; teacher plays and discards on slots with no menu feature; the play-or-discard
    error weighted by the recorded value gap. Kinds come from the slot layout (plays first, then discards)."""
    import agreement_readout as ar
    nan = float("nan")
    n = 4
    g = np.zeros((n, 235), np.float32)
    g[:, 1], g[:, 13], g[:, 14], g[:, 15] = 1, 0.4, 0.3, 8 / 15
    g[3, 15] = 10 / 15                                                         # head off on decision 3
    data = {"phase": np.array(["selecting_hand"] * n), "obs_global": g, "obs_entity_counts": np.tile([8, 0, 0, 0, 0], (n, 1)).astype(np.float32),
            "label": np.array([0, 5, 218, 219]), "v_play": np.array([1.0, nan, 1.0, 2.0], np.float32),
            "v_discard": np.array([2.0, nan, 1.0, 3.0], np.float32)}
    for k in ("menu", "menu_high", "menu_hidden", "menu_discard", "menu_discard_ratio"):
        data["obs_" + k] = np.zeros((n, 640), np.float32)
    data["obs_menu"][0, 0] = 0.5                                               # decision 0's label is a scored play
    pred = np.array([0, 218, 218, 3])                                          # right, wrong kind, right, wrong kind
    r = ar.agreement_metrics(data, pred)
    assert r["exact"] == {"accuracy": 0.5, "n": 4}
    assert r["non_tie"] == {"accuracy": 0.5, "n": 2}                           # decisions 0 and 3
    assert r["zero_menu_play"] == {"accuracy": 0.0, "n": 1} and r["scored_menu_play"] == {"accuracy": 1.0, "n": 1}
    assert r["zero_menu_discard"] == {"accuracy": 0.5, "n": 2}
    assert r["kind_right"] == {"accuracy": 0.5, "n": 4}
    vw = r["value_weighted_kind_error"]                                        # searched gaps 1, 0, 1 (decisions 0, 2, 3); 3 is wrong
    assert vw["n"] == 3 and abs(vw["mean_gap_lost"] - 1 / 3) < 1e-6 and vw["share_of_gap"] == 0.5
    assert r["head_off"] == {"n": 1, "share": 0.25}


def test_agreement_readout_on_matched_panel_states_uses_the_students_own_actions(tmp_path):
    """Readout 3: on an EVAL recording the student acted (beta 0) and the teacher labelled, so the student's choice is
    `acted`; the readout reads the folder directly (train_bc refuses EVAL folders by design)."""
    import agreement_readout as ar
    n = 3
    g = np.zeros((n, 235), np.float32)
    g[:, 1], g[:, 13], g[:, 14], g[:, 15] = 1, 0.4, 0.3, 8 / 15
    z = {"phase": np.array(["selecting_hand", "selecting_hand", "blind_select"]), "obs_global": g,
         "obs_entity_counts": np.tile([8, 0, 0, 0, 0], (n, 1)).astype(np.float32), "label": np.array([0, 5, 0]),
         "acted": np.array([0, 218, 0]), "v_play": np.full(n, np.nan, np.float32), "v_discard": np.full(n, np.nan, np.float32)}
    for k in ("menu", "menu_high", "menu_hidden", "menu_discard", "menu_discard_ratio"):
        z["obs_" + k] = np.zeros((n, 640), np.float32)
    np.savez(tmp_path / "game_100000.npz", **z)
    (tmp_path / "config.json").write_text(json.dumps({"prefix": "EVAL"}))
    r = ar.matched_states([str(tmp_path)])
    assert r["games"] == 1 and r["exact"] == {"accuracy": 0.5, "n": 2} and r["kind_right"] == {"accuracy": 0.5, "n": 2}
