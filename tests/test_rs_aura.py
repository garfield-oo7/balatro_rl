"""Stage 1 step 4: Aura (plan section 4 gates A1-A4; plan draft step 4), jackdaw 0.2.3, py-rust023.

Edit (c) of `compat_env.CompatGymEnv` expands a usable Aura into one entry per editionless hand card. These tests
execute the expanded entries on Rust (the Stage 0 prototype only enumerated them):

* A1/A3 execution: every expanded entry of an Aura held in hand play, an Aura in a real Arcana pack and an Aura in a
  real Spectral pack (case families from `stage1/testdata/`, transferred states), on a fresh copy of the state. The
  target gains an edition; every other playing card is unchanged in every `CardView` field (found by `sort_id` in
  hand, deck and discard, because the hand goes back to the deck when a pack closes); the target changes only in
  `edition` and the derived `cost` / `sell_cost` (vanilla `Card:set_edition` calls `set_cost`, card.lua:461,
  card.lua:369-375); the Aura is consumed; the hand order is unchanged in hand play.
* A3 the edition rule, cross-engine: vanilla's Aura is `poll_edition('aura', nil, true, true)` (card.lua:1191-1198,
  `can_use` card.lua:1544-1545, center game.lua:575 `config = {}`), guaranteed and never Negative
  (common_events.lua:2055-2067). Rust: `consumables.rs:106-107` queues `hand::aura` (`consumables/hand.rs:197-201`:
  `poll_edition("aura", 1.0, true, true)` on the highlighted card), `can_use` `consumables.rs:241-249`, the targets
  from the entry's `card_target` (`jackdaw-env/src/action.rs:310-313`; pack picks :317-324). The oracle is 42404f6's
  `poll_edition` (`engine/card_utils.py:24-87`, Lua's guaranteed branch) on 42404f6's `PseudoRandom` restored from
  the pre-state snapshot's `rng` (one `py-42404f6` subprocess for all states): the edition and the `aura` stream
  value after the roll must equal Rust's.
* A2: every hand card editioned: no Aura entry of any shape; first card editioned: no entry for index 0.
* Capacity: every Aura state under budgets 218/200 and 500/640 slots: the table fits the slot count, the mask has the
  slot count, and every editionless card has its entry whenever the expanded table fits (else the whole-table cut,
  the `aura_budget` class of test_rs_tables).
* A4 table side (Q-R4): in pack opening the expanded entries sit in place of 42404f6's single entry; their positions
  against `shop_view.N_ROWS` = 32 and the change in tables over the cap are counted. Row content is Stage 3.

By default the sweep takes the first 2 states of every (case file, variant), every expanded entry of each (about
3,200 executions, 45 s on one core); `JRU_AURA_STATES=all` runs every state (11,420 executions, about 140 s),
`JRU_AURA_STATES=<n>` the first n. A summary goes to JRU_OUT (default /tmp/jru/stage1_build/aura.json)."""
from __future__ import annotations

import collections
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
import balatro_wrappers as bw  # noqa: E402
import compat_env as ce  # noqa: E402

OUT = os.environ.get("JRU_OUT", "/tmp/jru/stage1_build")
_LIMIT = os.environ.get("JRU_AURA_STATES", "2")          # states per (file, variant); "all" for the full sweep
PER_VARIANT = None if _LIMIT == "all" else int(_LIMIT)
PY42 = os.environ.get("JRU_PY42", os.path.expanduser("~/.cache/jdvenvs/py-42404f6/bin/python"))
from shop_view import N_ROWS  # noqa: E402  (32; the module imports cleanly on 0.2.3, only describe() reads raw_state)
USE, PICK = 11, 14
EDITIONS = {"foil", "holo", "polychrome"}


def _family(c) -> str | None:
    v, ph = c.get("variant", ""), c["phase"]
    if ph == "selecting_hand" and (v.startswith("held:c_aura") or v.startswith("held_aura_")):
        return "held"
    if ph == "pack_opening" and (v.startswith("arcana_pack_aura") or v == "packArcana:c_aura"):
        return "arcana"
    if ph == "pack_opening" and (v.startswith("spectral_pack_aura") or v == "packSpectral:c_aura"):
        return "spectral" if v.startswith("spectral_pack") else "spectral_relabelled"
    if ph == "pack_opening" and "pack_held:c_aura" in v:
        return "no_hand_pack"           # Buffoon / Celestial pack with an Aura held: no dealt hand
    if ph in ("shop", "blind_select") and v == "held:c_aura":
        return "no_hand"
    return None


_STATES: list | None = None


def aura_states() -> list[tuple[str, dict, str]]:
    """(file, case, family) for every Aura state in the case files (all of them, or JRU_AURA_STATES per variant)."""
    global _STATES
    if _STATES is None:
        files = S.case_files()
        if not files:
            pytest.skip(f"no case files: {S.GEN_HINT}")
        seen: collections.Counter = collections.Counter()
        _STATES = []
        for f in files:
            for c in S.lines(f):
                fam = _family(c)
                if fam is None:
                    continue
                assert c["seed"] not in S.PANEL and c["seed"] not in S.PILOT
                key = (Path(f).name, c["variant"])
                if PER_VARIANT is not None and seen[key] >= PER_VARIANT:
                    continue
                seen[key] += 1
                _STATES.append((Path(f).name, c, fam))
    return _STATES


def aura_entries(table, game) -> list[tuple[int, object]]:
    """(index, entry) of every table entry that uses or picks an Aura."""
    out = []
    for i, a in enumerate(table):
        t = int(a.action_type)
        if t not in (USE, PICK):
            continue
        cards = game.consumables if t == USE else game.pack_cards
        if a.entity_target is not None and a.entity_target < len(cards) and cards[a.entity_target].key == ce.AURA_KEY:
            out.append((i, a))
    return out


def card_fields(cv) -> dict:
    return {k: getattr(cv, k) for k in ("key", "front", "suit", "rank", "edition", "seal", "debuff", "face_down",
                                        "cost", "sell_cost", "eternal", "perishable", "perish_tally", "rental",
                                        "pinned")} | {"ability": dict(cv.ability)}


def playing_cards(game) -> dict[int, dict]:
    return {c.sort_id: card_fields(c) for area in (game.hand, game.deck, game.discard_pile) for c in area}


def phase_of(game) -> str:
    return ce.phase_str(game)


def oracle(snaps: list[dict]) -> list[dict]:
    """42404f6's poll_edition('aura', no_neg, guaranteed) on PseudoRandom restored from each snapshot's rng."""
    if not os.path.exists(PY42):
        pytest.skip(f"{PY42} missing (the frozen 42404f6 venv)")
    code = (
        "import json, sys\n"
        "from jackdaw.engine.rng import PseudoRandom\n"
        "from jackdaw.engine.card_utils import poll_edition\n"
        "out = []\n"
        "for r in json.load(sys.stdin):\n"
        "    p = PseudoRandom(r['seed'])\n"
        "    assert p.hashed_seed == r['hashed_seed'], (p.hashed_seed, r['hashed_seed'])\n"
        "    p.state.update(r['streams'])\n"
        "    e = poll_edition('aura', p, no_neg=True, guaranteed=True)\n"
        "    out.append({'edition': next(k for k, v in e.items() if v) if e else None, 'aura_after': p.state['aura']})\n"
        "print(json.dumps(out))\n")
    req = [{"seed": s["rng"]["seed"], "hashed_seed": s["rng"]["hashed_seed"], "streams": s["rng"]["streams"]}
           for s in snaps]
    env = dict(os.environ, OMP_NUM_THREADS="1")
    res = subprocess.run([PY42, "-I", "-c", code], input=json.dumps(req), capture_output=True, text=True, env=env,
                         timeout=600)
    assert res.returncode == 0, res.stderr[-2000:]
    return json.loads(res.stdout)


def _write(name: str, obj) -> None:
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w") as f:
        json.dump(obj, f, indent=1, default=str)


# ---------------------------------------------------------------- A1, A3: every expanded entry executes
def test_a1_a3_every_expanded_entry_executes_and_follows_vanillas_rule():
    # b218_a500, the training default; no step cap: one env plays thousands of installed states (install_game does
    # not reset the base env's step count)
    env = bw.make_base_env(max_steps=10 ** 9)
    runs = []                                     # (family, snapshot, n entries, per-entry results)
    counts = collections.Counter()
    problems: list = []
    for fname, c, fam in aura_states():
        if fam not in ("held", "arcana", "spectral", "spectral_relabelled"):
            continue
        snap = S.case_snap(c)
        g0 = S.game_from_snap(snap)
        env._np_rng = np.random.default_rng(c["cfg"]["b218_a500"]["K"])  # noqa: SLF001 (same draws each install)
        S.install_game(env, g0)
        table = list(env._action_table)  # noqa: SLF001
        ents = aura_entries(table, g0)
        hand0 = list(g0.hand)
        editionless = [i for i, cv in enumerate(hand0) if cv.edition is None]
        counts[f"states/{fam}"] += 1
        if not editionless:
            assert not ents, (c["id"], c["variant"])
            counts["states_without_entry"] += 1
            continue
        groups: dict = collections.defaultdict(list)       # one group per Aura (a pack can hold two)
        for i, a in ents:
            groups[(int(a.action_type), a.entity_target)].append((i, a))
        counts[f"auras_per_state/{len(groups)}"] += 1
        for grp in groups.values():
            got = [tuple(a.card_target) for _, a in grp]
            if len(table) < 500:
                assert got == [(i,) for i in editionless], (c["id"], c["variant"])
                assert [i for i, _ in grp] == list(range(grp[0][0], grp[0][0] + len(grp)))  # in place, contiguous
            else:                                   # the whole-table cut kept a sorted subset (capacity test)
                assert set(got) <= {(i,) for i in editionless} and got == sorted(got), (c["id"], c["variant"])
        counts[f"cut_states/{fam}"] += len(table) >= 500
        res = []
        for idx, a in ents:
            g = S.game_from_snap(snap)                       # a fresh copy for every entry
            env._np_rng = np.random.default_rng(c["cfg"]["b218_a500"]["K"])  # noqa: SLF001
            S.install_game(env, g)
            assert [(int(b.action_type), b.entity_target, b.card_target) for b in env._action_table] == \
                [(int(b.action_type), b.entity_target, b.card_target) for b in table]  # noqa: SLF001
            pre = playing_cards(g)
            pre_order = [cv.sort_id for cv in g.hand]
            pre_cons_aura = sum(cv.key == ce.AURA_KEY for cv in g.consumables)
            n_pack = len(g.pack_cards)
            n_cons = len(g.consumables)
            target = pre_order[a.card_target[0]]
            _obs, _r, term, trunc, info = env.step(idx)
            live = env.live_game
            assert not trunc and "not_ported" not in info, (c["id"], idx, info)
            post = playing_cards(live)
            assert set(post) == set(pre), (c["id"], idx)                  # no card made or lost
            changed = {sid for sid in pre if pre[sid] != post[sid]}
            assert changed == {target}, (c["id"], idx, changed, target)    # only the target changed
            diff = {k for k in pre[target] if pre[target][k] != post[target][k]}
            assert diff <= {"edition", "cost", "sell_cost"} and "edition" in diff, (c["id"], idx, diff)
            assert post[target]["edition"] in EDITIONS, post[target]["edition"]
            cons_aura = sum(cv.key == ce.AURA_KEY for cv in live.consumables)
            if fam == "held":                                              # the Aura was used up
                assert cons_aura == pre_cons_aura - 1
            else:                                                          # picked and used, not kept
                assert cons_aura == pre_cons_aura
                assert (phase_of(live) != "pack_opening" or len(live.pack_cards) == n_pack - 1)
            if fam == "held":
                assert [cv.sort_id for cv in live.hand] == pre_order      # hand play: order unchanged
                assert len(live.consumables) == n_cons - 1
            aura_after = live.to_dict()["rng"]["streams"].get("aura")
            res.append({"edition": post[target]["edition"], "aura_after": aura_after,
                        "cost": (pre[target]["cost"], post[target]["cost"]),
                        "sell_cost": (pre[target]["sell_cost"], post[target]["sell_cost"]),
                        "phase_after": phase_of(live)})
            counts[f"executed/{fam}"] += 1
        runs.append((fam, snap, c["id"], c["variant"], res))
    want = oracle([r[1] for r in runs])
    editions = collections.Counter()
    phases = collections.Counter()
    for (fam, _snap, cid, var, res), w in zip(runs, want):
        for r in res:
            editions[r["edition"]] += 1
            phases[f"{fam}->{r['phase_after']}"] += 1
            if r["edition"] != w["edition"] or r["aura_after"] is None or abs(r["aura_after"] - w["aura_after"]) > 1e-12:
                problems.append({"id": cid, "variant": var, "rust": r, "py": w})
    costs = collections.Counter((r["edition"], r["cost"], r["sell_cost"]) for *_, res in runs for r in res)
    _write("aura.json", {"counts": dict(counts), "editions": dict(editions), "phase_after": dict(phases),
                         "cost_sell_cost": {str(k): v for k, v in costs.items()}, "oracle_mismatch": problems[:20],
                         "n_oracle_mismatch": len(problems), "per_variant_limit": PER_VARIANT})
    bw.make_base_env()
    assert not problems, problems[:5]
    for fam in ("held", "arcana", "spectral"):
        assert counts[f"executed/{fam}"] > 0, fam
    assert "negative" not in editions and set(editions) <= EDITIONS


def test_a3_negative_control_a_wrong_oracle_is_caught():
    """The edition comparison can fail: shift the stream by one roll and the oracle disagrees somewhere."""
    states = [(c, fam) for _f, c, fam in aura_states() if fam == "held"][:40]
    snaps = [S.case_snap(c) for c, _ in states]
    right = oracle(snaps)
    shifted = []
    for s, r in zip(snaps, right):
        s2 = json.loads(json.dumps(s))
        s2["rng"]["streams"]["aura"] = r["aura_after"]         # as if one Aura had already been used
        shifted.append(s2)
    wrong = oracle(shifted)
    assert any(a["edition"] != b["edition"] for a, b in zip(right, wrong))


def test_a1_negative_control_expansion_off_gives_one_untargeted_entry():
    """With edit (c) off the Aura is the single untargeted entry of 42404f6 (and of upstream)."""
    env = bw.make_base_env()
    _f, c, _fam = next(x for x in aura_states() if x[2] == "held" and x[1]["variant"] == "held:c_aura")  # 8 cards
    g = S.game_from_snap(S.case_snap(c))
    ce.AURA_EXPAND = False
    try:
        env._np_rng = np.random.default_rng(c["cfg"]["b218_a500"]["K"])  # noqa: SLF001
        S.install_game(env, g)
        ents = aura_entries(env._action_table, g)  # noqa: SLF001
    finally:
        ce.AURA_EXPAND = True
    assert len(ents) == 1 and ents[0][1].card_target is None


# ---------------------------------------------------------------- A2: no editionless card, editioned first card
def test_a2_all_editioned_no_entry_and_editioned_first_card_no_index_0():
    env = bw.make_base_env()
    seen = collections.Counter()
    for _f, c, fam in aura_states():
        v = c["variant"]
        if not ("all_editioned" in v or "first_editioned" in v or v.endswith("foil_first")):
            continue
        g = S.game_from_snap(S.case_snap(c))
        S.install_game(env, g)
        ents = aura_entries(env._action_table, g)  # noqa: SLF001
        hand = list(g.hand)
        if "all_editioned" in v:
            assert all(cv.edition is not None for cv in hand)
            assert ents == [], (c["id"], v)
            seen["all_editioned"] += 1
        else:
            assert hand[0].edition is not None
            assert ents and all(tuple(a.card_target) != (0,) for _, a in ents), (c["id"], v)
            assert all(a.card_target is not None for _, a in ents)
            seen["first_editioned"] += 1
    bw.make_base_env()
    assert seen["all_editioned"] > 0 and seen["first_editioned"] > 0, seen


def test_no_entry_without_a_dealt_hand():
    """Aura held in the shop, at blind select, or in a Buffoon / Celestial pack: no hand, no entry (Lua can_use
    needs G.hand with one highlighted card, card.lua:1544-1545)."""
    env = bw.make_base_env()
    n = 0
    for _f, c, fam in aura_states():
        if fam not in ("no_hand", "no_hand_pack"):
            continue
        g = S.game_from_snap(S.case_snap(c))
        S.install_game(env, g)
        assert len(g.hand) == 0
        assert aura_entries(env._action_table, g) == [], (c["id"], c["variant"])  # noqa: SLF001
        n += 1
    bw.make_base_env()
    assert n > 0


# ---------------------------------------------------------------- capacity under each budget and slot count
def test_capacity_under_each_budget_and_slot_count():
    env = bw.make_base_env()
    stats = collections.Counter()
    over = collections.Counter()
    for _f, c, fam in aura_states():
        if fam in ("no_hand", "no_hand_pack"):
            continue
        g = S.game_from_snap(S.case_snap(c))
        editionless = [i for i, cv in enumerate(g.hand) if cv.edition is None]
        for name, py in c["cfg"].items():
            full, slots = S.CFGS[name]
            ce.set_combo_budget(full)
            ce.set_action_space(slots)
            tab, _ = ce.table_for_game(env, g, np.random.default_rng(py["K"]))
            env._action_table = tab  # noqa: SLF001
            mask = env.action_masks()
            assert len(tab) <= slots and len(mask) == slots and mask.sum() == len(tab)
            uncut = S._expanded_then_cut(env, g, py["K"], 10 ** 9)  # noqa: SLF001  (no cut: the whole expansion)
            ents = aura_entries(tab, g)
            if len(uncut) <= slots:
                for ent in {a.entity_target for _, a in ents}:      # each Aura (a pack can hold two)
                    assert [tuple(a.card_target) for _, a in ents if a.entity_target == ent] == \
                        [(i,) for i in editionless], (c["id"], name)
                stats[f"{name}/fits"] += 1
            else:
                assert len(tab) == slots                       # the whole-table cut (42404f6's subsampler)
                stats[f"{name}/cut"] += 1
                over[f"{name}|{c['variant']}"] += 1
            stats[f"{name}/max_len"] = max(stats[f"{name}/max_len"], len(tab))
    bw.make_base_env()
    _write("aura_capacity.json", {"stats": dict(stats), "cut_by_variant": dict(over)})
    assert sum(v for k, v in stats.items() if k.endswith("/fits")) > 0


# ---------------------------------------------------------------- A4 table side: positions against N_ROWS
def test_a4_pack_table_positions_against_n_rows():
    """Pack opening, b218_a500: the expanded PickPackCard entries replace 42404f6's single entry in place; count the
    states where an expanded index reaches N_ROWS = 32 and the tables that go over the cap only because of it."""
    env = bw.make_base_env()
    s = collections.Counter()
    max_pos = 0
    for _f, c, fam in aura_states():
        if fam not in ("arcana", "spectral", "spectral_relabelled"):
            continue
        py = c["cfg"]["b218_a500"]
        g = S.game_from_snap(S.case_snap(c))
        tab, _ = ce.table_for_game(env, g, np.random.default_rng(py["K"]))
        rs = [S.fa(a) for a in tab]
        ents = aura_entries(tab, g)
        pos = [i for i, _ in ents]
        n = len(pos)
        py_aura = [i for i, e in enumerate(py["table"]) if e[0] == PICK and e[2] is None
                   and e[1] < len(g.pack_cards) and g.pack_cards[e[1]].key == ce.AURA_KEY]
        s["states"] += 1
        if n == 0:
            assert py_aura == [] or all(cv.edition is not None for cv in g.hand)
            s["no_entry"] += 1
            continue
        k = n // len(py_aura)                                                 # editionless cards per Aura
        assert pos[0] == py_aura[0]                                           # in place of 42404f6's first entry
        assert rs == S.aura_expected(py["table"], g) or len(rs) == 500        # exact shift, or the whole-table cut
        assert len(rs) == len(py["table"]) + len(py_aura) * (k - 1) or len(rs) == 500
        s[f"auras_in_pack/{len(py_aura)}"] += 1
        max_pos = max(max_pos, pos[-1])
        s["some_entry_past_n_rows"] += pos[-1] >= N_ROWS
        s["all_entries_within_n_rows"] += pos[-1] < N_ROWS
        s["over_cap_py"] += len(py["table"]) > N_ROWS
        s["over_cap_rs"] += len(rs) > N_ROWS
        s["over_cap_only_with_expansion"] += len(rs) > N_ROWS >= len(py["table"])
        s["entries_expanded"] += n
    bw.make_base_env()
    s["max_last_aura_index"] = max_pos
    _write("aura_shop_view_rows.json", dict(s))
    assert s["states"] > 0 and s["all_entries_within_n_rows"] + s["some_entry_past_n_rows"] > 0
