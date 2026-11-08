"""Test support for the Stage 1 port tests (jackdaw 0.2.3, py-rust023). No tests here.

* Case files (42404f6 side, built by `notes/decisions/rust_port/stage1/testdata/` and `stage0/vi/export_py.py`): paths
  from environment variables with the Linux defaults; a missing file skips the test with the command that makes it.
* `compare_case`: one transferred state's CompatGymEnv tables against 42404f6's, entry for entry (T1-T6, T8, M4).
* `install_game`: TEST-ONLY (Stage 1 decision 7). Installs a converted `Game` into upstream's adapter. Pinned to the
  official 0.2.3 wheel: it writes upstream's private attributes (`DirectAdapter._game`, `BalatroEnvironment._state` and
  `_free_moves`), which no production code does.
"""
from __future__ import annotations

import collections
import glob
import gzip
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
S0 = ROOT / "notes" / "decisions" / "rust_port" / "stage0"
sys.path.insert(0, str(S0 / "upstream_0ca1802"))   # canon: the snapshot JSON codec (Stage 0, pinned with convert.py)

import canon  # noqa: E402
import compat_env as ce  # noqa: E402
from jackdaw.core import Game  # noqa: E402

TESTDATA = os.environ.get("JRU_TESTDATA", "/tmp/jru/stage1_testdata")
CASES_GLOB = os.environ.get("JRU_CASES", f"{TESTDATA}/cases/p1_*.jsonl.gz:{TESTDATA}/cases/s0gap_*.jsonl.gz:"
                                         "/tmp/jru/stage1_build/cases_vi.jsonl.gz")
FIXTURES = os.environ.get("JRU_FIXTURES", f"{TESTDATA}/cases/fixtures.jsonl.gz")
TAPES = os.environ.get("JRU_TAPES", f"{TESTDATA}/tapes")
S0_TAPES = os.environ.get("JRU_S0_TAPES", "/tmp/jru/wb")       # Stage 0 walk tapes (unzipped from stage0/walks/tapes)
GEN_HINT = ("make it with notes/decisions/rust_port/stage1/testdata/ (report.md, Commands) or stage0/vi/export_py.py "
            "(py-42404f6) and point JRU_CASES / JRU_FIXTURES / JRU_TAPES at it")
CFGS = {"b218_a500": (True, 500), "b218_a640": (True, 640), "b200_a500": (False, 500), "b200_a640": (False, 640)}
PANEL = range(100000, 100300)
PILOT = range(200000, 200030)


def case_files() -> list[str]:
    files = sorted({f for pat in CASES_GLOB.split(":") if pat for f in glob.glob(pat)})
    return files


def require(path: str) -> str:
    if not os.path.exists(path):
        pytest.skip(f"{path} missing: {GEN_HINT}")
    return path


def lines(path: str):
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as f:
        for ln in f:
            yield json.loads(ln)


def fixtures() -> dict[str, dict]:
    return {r["id"]: r for r in lines(require(FIXTURES))}


_tape_cache: dict[str, dict[int, dict]] = {}


def tape_rows(path: str) -> dict[int, dict]:
    if path not in _tape_cache:
        _tape_cache.clear()
        _tape_cache[path] = {r["t"]: r for r in lines(path)}
    return _tape_cache[path]


def case_snap(c: dict) -> dict:
    if "snap" in c:
        return c["snap"]
    if "tape" in c:
        return tape_rows(os.path.join(TAPES, c["tape"]))[c["t"]]["snap"]
    return tape_rows(os.path.join(S0_TAPES, f"w{c['seed']}.jsonl"))[c["t"]]["snap"]


def game_from_snap(snap: dict) -> Game:
    return Game.from_dict(canon.from_json_compatible(snap))


def fa(a) -> list:
    return [int(a.action_type), a.entity_target, list(a.card_target) if a.card_target is not None else None]


def rng_word(rng: np.random.Generator) -> str:
    return str(rng.bit_generator.state["state"]["state"])


def holds_aura(game: Game) -> bool:
    return any(c.key == ce.AURA_KEY for c in game.consumables) or any(c.key == ce.AURA_KEY for c in game.pack_cards)


def aura_expected(py_tab: list, game: Game) -> list:
    """42404f6's table with each untargeted Aura entry replaced by one entry per editionless hand card (edit (c))."""
    out = []
    hand = game.hand
    for e in py_tab:
        t, ent, card = e
        if t in (11, 14) and card is None:
            cards = game.consumables if t == 11 else game.pack_cards
            if ent < len(cards) and cards[ent].key == ce.AURA_KEY:
                out.extend([[t, ent, [i]] for i, c in enumerate(hand) if c.edition is None])
                continue
        out.append(e)
    return out


def compare_case(env: ce.CompatGymEnv, c: dict, tables: dict, game: Game) -> dict:
    """One state, every config. Result: {cfg: class} with class in equal / aura_exact / aura_budget / differ, plus
    the mask-part checks, consumable_target_info, types 21/22 in any table, and the raw Rust round-eval sells."""
    res: dict = {"cfg": {}, "examples": []}
    aura = holds_aura(game)
    gm = None
    for name, py in tables.items():
        full, slots = CFGS[name]
        ce.set_combo_budget(full)
        ce.set_action_space(slots)
        rng = np.random.default_rng(py["K"])
        tab, gm = ce.table_for_game(env, game, rng)
        rs = [fa(a) for a in tab]
        env._action_table = tab  # noqa: SLF001
        rs_mask = env.action_masks()
        py_mask = np.zeros(slots, dtype=bool)
        py_mask[:len(py["table"])] = True
        res.setdefault("types_21_22", 0)
        res["types_21_22"] += sum(1 for e in rs if e[0] in (21, 22))
        res.setdefault("entries", 0)
        res["entries"] += len(py["table"])
        if rs == py["table"] and rng_word(rng) == py["rng_after"] and np.array_equal(rs_mask, py_mask):
            res["cfg"][name] = "equal"
            continue
        cls = "differ"
        if aura:
            ce.AURA_EXPAND = False
            try:
                rng2 = np.random.default_rng(py["K"])
                tab2, _ = ce.table_for_game(env, game, rng2)
            finally:
                ce.AURA_EXPAND = True
            off_equal = [fa(a) for a in tab2] == py["table"] and rng_word(rng2) == py["rng_after"]
            if off_equal:
                exp = aura_expected(py["table"], game)
                if rs == exp:
                    cls = "aura_exact"            # later indices shift by n - 1, nothing else
                elif rs == _expanded_then_cut(env, game, py["K"], slots) and rng_word(rng) == _cut_rng:
                    cls = "aura_budget"           # expanded table over the slot count: the subsample draws differently
        res["cfg"][name] = cls
        if cls == "differ" and len(res["examples"]) < 2:
            first = next((i for i, (a, b) in enumerate(zip(rs, py["table"])) if a != b), min(len(rs), len(py["table"])))
            res["examples"].append({"cfg": name, "len_py": len(py["table"]), "len_rs": len(rs), "first": first,
                                    "py_at": py["table"][first] if first < len(py["table"]) else None,
                                    "rs_at": rs[first] if first < len(rs) else None})
    pm = c["mask"]
    res["mask_parts"] = {
        "card_mask": [bool(x) for x in gm.card_mask] == pm["card_mask"],
        "forced": gm.forced_card == pm["forced"],
        "min_max": (int(gm.min_card_select), int(gm.max_card_select)) == (pm["min"], pm["max"]),
        "type_mask_0_14": [bool(x) for x in gm.type_mask[:15]] == pm["type_mask"][:15]
        or _only_round_eval_sells(c, gm, pm),
        "entity_masks_0_14": {str(int(k)): [bool(x) for x in v] for k, v in gm.entity_masks.items()
                              if int(k) < 15 and not _sell_at_round_eval(c, int(k))}
        == {k: v for k, v in pm["entity_masks"].items() if int(k) < 15 and not _sell_at_round_eval(c, int(k))},
    }
    res["raw_round_eval_sell"] = c["phase"] == "round_eval" and bool(gm.type_mask[9] or gm.type_mask[10])
    res["cti"] = [(area, k, py, list(game._g.consumable_target_info(area, j)))  # noqa: SLF001
                  for area, j, k, py in c.get("cti", [])]
    return res


_cut_rng = None


def _expanded_then_cut(env, game, K, slots):
    """The expanded table built without the whole-table cut, then cut to `slots` with 42404f6's subsampler on the
    same generator: what edit (c) must give when the expansion pushes the table past the slot count."""
    global _cut_rng
    import jackdaw.env.gymnasium_wrapper as jw
    rng = np.random.default_rng(K)
    saved = jw.MAX_ACTIONS
    jw.MAX_ACTIONS = 10 ** 9
    try:
        full, _ = ce.table_for_game(env, game, rng)
    finally:
        jw.MAX_ACTIONS = saved
    cut = ce._subsample(full, slots, rng)  # noqa: SLF001
    _cut_rng = rng_word(rng)
    return [fa(a) for a in cut]


def _sell_at_round_eval(c, t) -> bool:
    return c["phase"] == "round_eval" and t in (9, 10)


def _only_round_eval_sells(c, gm, pm) -> bool:
    """The raw Rust mask may offer SellJoker / SellConsumable at round eval (G203, removed by edit (e)); nothing else."""
    if c["phase"] != "round_eval":
        return False
    rs = [bool(x) for x in gm.type_mask[:15]]
    py = pm["type_mask"][:15]
    return all(a == b for i, (a, b) in enumerate(zip(rs, py)) if i not in (9, 10)) and not py[9] and not py[10]


def summarise(results: list[tuple[dict, dict]]) -> dict:
    out = {"cases": 0, "builds": collections.Counter(), "by_phase_variant": collections.defaultdict(collections.Counter),
           "mask_part_fail": collections.Counter(), "cti": collections.Counter(), "types_21_22": 0,
           "raw_round_eval_sell": 0, "entries": 0, "examples": []}
    for c, r in results:
        out["cases"] += 1
        out["entries"] += r.get("entries", 0)
        fam = c.get("variant", c.get("family", "?")).split(":")[0]
        for name, cls in r["cfg"].items():
            out["builds"][cls] += 1
            out["by_phase_variant"][f"{c['phase']}|{fam}"][cls] += 1
        for k, ok in r["mask_parts"].items():
            if not ok:
                out["mask_part_fail"][k] += 1
        for area, k, py, rs in r["cti"]:
            out["cti"]["compared"] += 1
            out["cti"]["differ"] += py != rs
        out["types_21_22"] += r["types_21_22"]
        out["raw_round_eval_sell"] += r["raw_round_eval_sell"]
        if r["examples"] and len(out["examples"]) < 10:
            out["examples"].append({"id": c["id"], "variant": c.get("variant", c.get("family")), **r["examples"][0]})
    out["by_phase_variant"] = {k: dict(v) for k, v in sorted(out["by_phase_variant"].items())}
    out["builds"] = dict(out["builds"])
    out["mask_part_fail"] = dict(out["mask_part_fail"])
    out["cti"] = dict(out["cti"])
    return out


# ---------------------------------------------------------------- TEST-ONLY: install a converted Game (decision 7)
def install_game(env, game: Game) -> None:
    """Put `game` in place of the live run of `env` (a RunWrapper or a CompatGymEnv) and rebuild what `reset` builds
    from it: the engine summary, the free-move count, the action table, the stashed mask, the hand memo, the
    observation-compat record and RunWrapper's cache and counters (as if the episode had been reset into this state).
    TEST-ONLY, pinned to the jackdaw 0.2.3 wheel: writes upstream's private `DirectAdapter._game`,
    `BalatroEnvironment._state` and `_free_moves`. Returns the observation of the installed state."""
    from jackdaw.env.balatro_env import _action_mask_to_game, _rust_view
    import balatro_wrappers as bw
    rw = env if isinstance(env, bw.RunWrapper) else None
    base: ce.CompatGymEnv = env.unwrapped
    inner = base._inner  # noqa: SLF001
    inner._adapter._inner._game = game  # noqa: SLF001  (PyAdapter -> DirectAdapter._game)
    inner._free_moves = 0  # noqa: SLF001
    obs, mask, state, splits = _rust_view(game._g.env_view(inner._legality(), inner._free_moves_allowed()))  # noqa: SLF001
    inner._state = state  # noqa: SLF001
    inner.episode_ante = state.ante
    info = {"game": game, "state": state, "shop_splits": splits, "observation": obs, "action_mask": mask}
    gmask = _action_mask_to_game(mask)
    base._hand_memo = None  # noqa: SLF001
    base.obs_compat.installed()
    base._action_table = base._enumerate_actions(gmask, info)  # noqa: SLF001
    base._episode_max_ante = state.ante  # noqa: SLF001
    o = base._build_obs(obs.to_game_observation())  # noqa: SLF001
    base.obs_compat.apply(o["global"], game)
    if rw is not None:
        rw.cache.invalidate()
        rw._max_ante = rw._ante()  # noqa: SLF001
        rw._prev_phase = rw._phase()  # noqa: SLF001
        rw._last_obs = o  # noqa: SLF001
        rw._won = False  # noqa: SLF001
    return o


# ---------------------------------------------------------------- state comparison (copy of stage0/vi/native_rs.py)
import re  # noqa: E402

IGNORE = [r"\$\.areas\.(deck|hand|discard|play)\[\*\]\.costs\.(cost|sell_cost)", r"\$\.game\.orbital_choices.*",
          r"\$\.rng\.streams\.orbital"]                       # walk_rs.py: A6, A4 (field_audit.md)
BS_IGNORE = {"$.current_round.hands_left", "$.current_round.discards_left"}  # walk_rs.py: A7
# Known timing conventions between the engines (stage0/conv_classes/report.md classes A, B, C, D, H, J, L and the
# converter field audit): a state that differs only here is the same game. Anything else is a game-state divergence.
KNOWN_TIMING = re.compile(
    r"\$\.(blind\.|game\.chips|current_round\.(hands_left|discards_left|ancient_card|castle_card|idol_card|mail_card|"
    r"most_played_poker_hand|jokers_purchased)|game\.blind_on_deck|round_resets\.(blind_states|blind_ante|"
    r"blind_choices|blind_tags)|rng|sim\.last_blind_was_boss|game\.pack_size|sets\.(used_jokers|bosses_used))"
    r"|hands_played_at_create|original_value|added_to_deck|sort_id")


def norm_ids(d):
    d = json.loads(json.dumps(canon.to_json_compatible(d)))
    cards = [c for area in d["areas"].values() for c in area] + list(d.get("sim", {}).get("pending_deck_bottom", []))
    order = {sid: i for i, sid in enumerate(sorted({c["sort_id"] for c in cards}))}
    for c in cards:
        c["sort_id"] = order[c["sort_id"]]
    d.get("sim", {}).pop("next_sort_id", None)
    return d


def state_diff(py_snap, rs_dict) -> dict:
    a, b = norm_ids(py_snap), norm_ids(rs_dict)
    g: dict = {}
    for ln in canon.diff(a, b, limit=100000):
        path, _, vals = ln.partition(": ")
        k = re.sub(r"\[\d+\]", "[*]", path)
        if any(re.fullmatch(p, k) for p in IGNORE):
            continue
        if a.get("phase") == "blind_select" and b.get("phase") == "blind_select" and k in BS_IGNORE:
            continue
        g.setdefault(k, []).append(vals)
    return g


def divergence(py_snap, rs_dict) -> dict:
    """The state difference outside the known timing conventions."""
    return {k: v[:2] for k, v in state_diff(py_snap, rs_dict).items() if not KNOWN_TIMING.search(k)}
