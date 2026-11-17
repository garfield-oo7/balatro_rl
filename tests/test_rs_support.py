"""Test support for the Stage 1 port tests (jackdaw 0.2.3, py-rust023). No tests here.

* Case files (42404f6 side): paths from environment variables with the Linux defaults; a missing file skips the test
  with the command that makes it. Stage 2 step 10: every converted 42404f6 state comes from the Stage 2 converter
  (`tests/parity/convert.py`, every mapping, with the run history), not from the pinned Stage 0 prototype:
  - injected states (`snap` in a case or fixture record): the Stage 1 / Stage 0 case writers rerun with the converter
    call swapped (`notes/decisions/rust_port/stage2/build/s1cases_py.py`, `s0vi_py.py`, `s1fixtures_py.py`; every
    other field of every record equals the Stage 1 file, `regen_compare.py`), in JRU_S2REGEN;
  - walk states (a case pointing at a tape row, and the P1 replay's 42404f6 states): the Stage 2 re-export of the same
    tapes (`stage2/build/gen_classes.py` `p1plain` for the Stage 1 sidecars, `stage0` for the Stage 0 walks), in
    JRU_S2DATA `s1plain/` and `classes/`. The recorded P1 tapes themselves (tables, masks, observations: 42404f6's
    own outputs, no converter) stay in JRU_TESTDATA.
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
S2DATA = os.environ.get("JRU_S2DATA", "/tmp/jru/stage2_testdata")     # Stage 2 steps 1-2 data (s1plain/, classes/)
S2REGEN = os.environ.get("JRU_S2REGEN", "/tmp/jru/stage2_910/regen")   # Stage 2 step 10 re-exported case files
CASES_GLOB = os.environ.get("JRU_CASES", f"{S2REGEN}/p1_*.jsonl.gz:{S2REGEN}/s0gap_*.jsonl.gz:"
                                         f"{S2REGEN}/cases_vi.jsonl.gz")
FIXTURES = os.environ.get("JRU_FIXTURES", f"{S2REGEN}/fixtures.jsonl.gz")
TAPES = os.environ.get("JRU_TAPES", f"{TESTDATA}/tapes")
S0_WALKS = os.environ.get("JRU_S0_WALKS", f"{S2DATA}/classes")     # Stage 0 walks, Stage 2 converter (gen_classes stage0)
# The Stage 0 walk tapes with the prototype's snapshots (unzipped from stage0/walks/tapes). Not read here any more; kept
# for test_rs_obs_compat.py's OBS_CASES, which is outside step 10's list (notes_9_10.md, open issues).
S0_TAPES = os.environ.get("JRU_S0_TAPES", "/tmp/jru/wb")
# The Stage 2 re-export of each Stage 1 tape directory's walk sidecars (gen_classes.py p1plain), by directory name.
S1PLAIN = {"tapes": "tapes", "deep_tapes": "deep", "tapes3": "tapes3"}
GEN_HINT = ("make it with notes/decisions/rust_port/stage2/build/ (notes_9_10.md, Commands: s1cases_py.py, s0vi_py.py, "
            "s1fixtures_py.py; notes_12.md for s1plain/ and classes/) in py-42404f6 and point JRU_S2REGEN / JRU_S2DATA "
            "/ JRU_TAPES at it")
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
        _tape_cache[path] = {r["t"]: r for r in lines(require(path)) if "t" in r}   # the re-export has a header row
    return _tape_cache[path]


def walk_file(tapedir: str, name: str) -> str:
    """The Stage 2 re-export (s1plain) of the walk sidecar `name` recorded in the Stage 1 tape directory `tapedir`."""
    sub = S1PLAIN.get(Path(tapedir.rstrip("/")).name)
    if sub is None:
        pytest.fail(f"no Stage 2 re-export known for tape directory {tapedir} (S1PLAIN)")
    return os.path.join(S2DATA, "s1plain", sub, name)


def case_snap(c: dict) -> dict:
    if "snap" in c:
        return c["snap"]
    if "tape" in c:
        return tape_rows(walk_file(TAPES, c["tape"]))[c["t"]]["snap"]
    return tape_rows(os.path.join(S0_WALKS, f"w{c['seed']}.jsonl.gz"))[c["t"]]["snap"]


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
                exp_mask = np.zeros(slots, dtype=bool)
                exp_mask[:len(exp)] = True
                if rs == exp and rng_word(rng) == py["rng_after"] and np.array_equal(rs_mask, exp_mask):
                    cls = "aura_exact"            # later indices shift by n - 1, nothing else (same generator draws,
                    #                               every expanded entry legal in the MaskablePPO mask; Opus obj. 7a)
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
def install_game(env, game: Game, record: dict | None = None) -> None:
    """Put `game` in place of the live run of `env` (a RunWrapper or a CompatGymEnv) and rebuild what `reset` builds
    from it: the engine summary, the free-move count, the action table, the stashed mask, the hand memo, the
    observation-compat record and RunWrapper's cache and counters (as if the episode had been reset into this state).
    Every episode counter `reset` clears is cleared here too, so an env that has already played can be reused (Stage 1
    council round 1, Sol refinement 5): upstream's `_step_count` (the step cap), `episode_length`, `episode_won`,
    `episode_ante`; CompatGymEnv's `_episode_blinds_beaten` and `_episode_max_ante`; RunWrapper's `_blinds`,
    `_agent_steps`, `_action_counts`, `_max_ante`, `_won`. Not cleared, as `reset` does not clear them: the env-lifetime
    tallies `not_ported_count` and `hand_reads`, upstream's `_episode_count`, and the table generator `_np_rng` (an
    unseeded reset keeps it too). TEST-ONLY, pinned to the jackdaw 0.2.3 wheel: writes upstream's private
    `DirectAdapter._game`, `BalatroEnvironment._state`, `_free_moves` and `_step_count`. Returns the observation of the
    installed state as reset and step hand it out (through `_output`: with copy=False, the env's buffer views).
    `record`: the source 42404f6 state's fields (tests/parity/exporter.py `obs_record`, written beside the converted
    snapshot); with it the obs_compat layer's last-round record is seeded as the native path would have written it
    (`ObsCompat.installed(record)`, Stage 2 council round 1). Without it the layer passes the state through until its
    first native round end (Stage 1 behaviour)."""
    from jackdaw.env.balatro_env import _action_mask_to_game, _rust_view
    import balatro_wrappers as bw
    rw = env if isinstance(env, bw.RunWrapper) else None
    base: ce.CompatGymEnv = env.unwrapped
    inner = base._inner  # noqa: SLF001
    inner._adapter._inner._game = game  # noqa: SLF001  (PyAdapter -> DirectAdapter._game)
    inner._free_moves = 0  # noqa: SLF001
    inner._step_count = 0  # noqa: SLF001
    inner.episode_length = 0
    inner.episode_won = False
    obs, mask, state, splits = _rust_view(game._g.env_view(inner._legality(), inner._free_moves_allowed()))  # noqa: SLF001
    inner._state = state  # noqa: SLF001
    inner.episode_ante = state.ante
    info = {"game": game, "state": state, "shop_splits": splits, "observation": obs, "action_mask": mask}
    gmask = _action_mask_to_game(mask)
    base._hand_memo = None  # noqa: SLF001
    base.obs_compat.installed(None if record is None else canon.from_json_compatible(record))
    base._action_table = base._enumerate_actions(gmask, info)  # noqa: SLF001
    base._episode_max_ante = state.ante  # noqa: SLF001
    base._episode_blinds_beaten = 0  # noqa: SLF001
    o = base._output(base._build_obs(obs.to_game_observation()))  # noqa: SLF001  (as reset and step hand it out)
    base.obs_compat.apply(o["global"], game)
    if rw is not None:
        rw.cache.invalidate()
        rw._max_ante = rw._ante()  # noqa: SLF001
        rw._prev_phase = rw._phase()  # noqa: SLF001
        rw._last_obs = o  # noqa: SLF001
        rw._won = False  # noqa: SLF001
        rw._blinds = 0  # noqa: SLF001
        rw._agent_steps = 0  # noqa: SLF001
        rw._action_counts = collections.Counter()  # noqa: SLF001
    return o


# ---------------------------------------------------------------- state comparison (copy of stage0/vi/native_rs.py)
import re  # noqa: E402

IGNORE = [r"\$\.areas\.(deck|hand|discard|play)\[\*\]\.costs\.(cost|sell_cost)", r"\$\.game\.orbital_choices.*",
          r"\$\.rng\.streams\.orbital"]                       # walk_rs.py: A6, A4 (field_audit.md)
BS_IGNORE = {"$.current_round.hands_left", "$.current_round.discards_left"}  # walk_rs.py: A7
# Known timing conventions between the engines (stage0/conv_classes/report.md classes A, B, C, D, H, J, L and the
# converter field audit): a state that differs only here is the same game. Anything else is a game-state divergence.
# Class A's paths (the next ante's boss and tags) are not here: they are known timing only in class A's window
# (round eval after a boss: 42404f6 advances them at round end, Rust at cash out), see `known_timing` (step 7 change 2).
KNOWN_TIMING = re.compile(
    r"\$\.(blind\.|game\.chips|current_round\.(hands_left|discards_left|ancient_card|castle_card|idol_card|mail_card|"
    r"most_played_poker_hand|jokers_purchased)|game\.blind_on_deck|round_resets\.(blind_states|blind_ante)|rng|"
    r"sim\.last_blind_was_boss|game\.pack_size|sets\.used_jokers)"
    r"|hands_played_at_create|original_value|added_to_deck|sort_id")
# Conditional known timing (stage1/classify/report.md, proposed change 1; the class and its evidence in the comment):
CLASS_A_PATHS = re.compile(r"\$\.(round_resets\.(blind_choices|blind_tags)(\..*)?|sets\.bosses_used(\..*)?)")
# K / A6 (Stage 0 K, G122): a pack's playing card costs $1/$1 on Rust (card.rs:848-874, Lua card.lua:369-385) and
# $0/$0 on 42404f6 (packs.py:242, no set_cost); read only for jokers and consumables and in shop areas, so unread for a
# playing card. Only on a card with a `front` (a playing card), never on a joker or consumable.
K_COSTS = re.compile(r"\$\.areas\.(pack_cards|deck|hand|discard|play)\[\*\]\.costs\.(cost|sell_cost|extra_cost)")
# G53 / RR (timing convention): Rust clears the D6 Tag's `temp_reroll_cost` at round end (round.rs:211-213, Lua
# state_events.lua:271), 42404f6 at round start (run_init.py:414-417). Only while Rust's `temp_reroll_cost` is set;
# observation column [21] is rebuilt by obs_compat (the [21] rule).
G53_PATHS = re.compile(r"\$\.(current_round\.reroll_cost|round_resets\.temp_reroll_cost)")
# I (Stage 0 I): Investment Tag paid in evaluate_round on Rust (round.rs:349, tags.rs:120-133), at cash out on 42404f6
# (game.py:1180-1189). Only at round eval after a boss.
I_PATHS = re.compile(r"\$\.(sim\.pending_cashout|tags(\[\*\].*)?)")


def known_timing(k: str, ctx: dict, card: dict | None = None) -> bool:
    """`k` (a path with [*]) is a known timing convention in this state. ctx: phase_py, phase_rs, after_boss (42404f6 at
    round eval with a boss blind kept, class B), rs_temp_reroll (Rust's round_resets.temp_reroll_cost is not null)."""
    if KNOWN_TIMING.search(k):
        return True
    window_a = ctx["phase_py"] == "round_eval" and ctx["after_boss"]
    if CLASS_A_PATHS.fullmatch(k):
        return window_a
    if I_PATHS.fullmatch(k):
        return window_a
    if G53_PATHS.fullmatch(k):
        return ctx["rs_temp_reroll"]
    if K_COSTS.fullmatch(k):
        return card is not None and card.get("front") is not None
    return False


def norm_ids(d):
    d = json.loads(json.dumps(canon.to_json_compatible(d)))
    cards = [c for area in d["areas"].values() for c in area] + list(d.get("sim", {}).get("pending_deck_bottom", []))
    order = {sid: i for i, sid in enumerate(sorted({c["sort_id"] for c in cards}))}
    for c in cards:
        c["sort_id"] = order[c["sort_id"]]
    # Stage 2 (notes_11_13.md point 5, moved here from stage2/build/t11/t11_rs.py): `pack.dealt` holds the dealt cards'
    # absolute sort ids, so it is ranked with the same order (an id held by no card gets -1 - its position). Seen on
    # 760002 ho t=46: the same 8 Arcana cards on both sides, ids 19 vs 20. Stage 1's tapes never reached this path.
    pack = d.get("pack")
    if pack and pack.get("dealt"):
        pack["dealt"] = [order.get(x, -1 - i) for i, x in enumerate(pack["dealt"])]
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


CARD_AREAS = ("deck", "hand", "discard", "play", "jokers", "consumables", "shop_jokers", "shop_vouchers", "shop_booster",
              "pack_cards")


def diff_context(py_snap: dict, rs_dict: dict) -> dict:
    rs_rr = rs_dict.get("round_resets", {})
    return {"phase_py": py_snap.get("phase"), "phase_rs": canon.to_json_compatible(rs_dict).get("phase"),
            "after_boss": bool((py_snap.get("blind") or {}).get("boss")),
            "rs_temp_reroll": rs_rr.get("temp_reroll_cost") is not None}


def matched_diff(py_snap: dict, rs_dict: dict, skip: bool = True) -> dict[str, list]:
    """The state difference outside IGNORE and the known timing conventions, with cards matched by sort_id rank (Stage
    0 analyze.py), not by list position (step 7 change 4). Rust's `sim.pending_deck_bottom` (a Standard pick parked until
    the pack closes) is read as the deck's bottom. Keys: "$.areas.<area>[*].<field>" for a field of the same card,
    "MOVE:<py area>-><rs area>" for a card in another area, "ORDER:<area>" for the same cards in another order, and every
    non-card path (with [*] for list indices). Values: up to a few "card: py != rs" strings. skip=False: the raw
    transfer difference, nothing skipped (no IGNORE, BS_IGNORE or known timing): test_rs_convert's `tdiff`, so the
    suite has one comparison definition (Opus round 1, C3b)."""
    ctx = diff_context(py_snap, rs_dict)
    a, b = norm_ids(py_snap), norm_ids(rs_dict)
    for d in (a, b):
        pend = d.get("sim", {}).get("pending_deck_bottom") or []
        d["areas"]["deck"] = list(pend) + d["areas"]["deck"]     # bottom = index 0 (draws take the last card)
        d.get("sim", {}).pop("pending_deck_bottom", None)
    out: dict[str, list] = {}
    bs = ctx["phase_py"] == "blind_select" and ctx["phase_rs"] == "blind_select"

    def skip_key(k, card=None):
        if not skip:
            return False
        return (any(re.fullmatch(p, k) for p in IGNORE) or (bs and k in BS_IGNORE) or known_timing(k, ctx, card))

    loc_a = {c["sort_id"]: (ar, c) for ar in CARD_AREAS for c in a["areas"].get(ar, [])}
    loc_b = {c["sort_id"]: (ar, c) for ar in CARD_AREAS for c in b["areas"].get(ar, [])}
    for sid in sorted(set(loc_a) | set(loc_b)):
        ea, eb = loc_a.get(sid), loc_b.get(sid)
        if ea is None or eb is None or ea[0] != eb[0]:
            c = (ea or eb)[1]
            out.setdefault(f"MOVE:{ea and ea[0]}->{eb and eb[0]}", []).append(f"{c.get('front') or c.get('center')}")
            continue
        for ln in canon.diff(ea[1], eb[1], path=f"$.areas.{ea[0]}[*]", limit=1000):
            k, _, vals = ln.partition(": ")
            k = re.sub(r"\[\d+\]", "[*]", k)
            if not skip_key(k, ea[1]):
                out.setdefault(k, []).append(f"{ea[1].get('front') or ea[1].get('center')}: {vals}")
    for ar in CARD_AREAS:
        sa = [c["sort_id"] for c in a["areas"].get(ar, [])]
        sb = [c["sort_id"] for c in b["areas"].get(ar, [])]
        if sa != sb and sorted(sa) == sorted(sb):
            out[f"ORDER:{ar}"] = [len(sa)]
    a2 = {k: v for k, v in a.items() if k != "areas"}
    b2 = {k: v for k, v in b.items() if k != "areas"}
    for ln in canon.diff(a2, b2, limit=100000):
        k, _, vals = ln.partition(": ")
        k = re.sub(r"\[\d+\]", "[*]", k)
        if not skip_key(k):
            out.setdefault(k, []).append(vals)
    return out


# Path classes (stage1/classify/report.md "Classes"; the Rust, 42404f6 and Lua lines and the reproducers are there).
# kind: "unread" = the values differ but nothing reads the field before it is rewritten or the state reconverges, so
# the step stays gated (tables, masks, generator, rewards, observation all compared); "rule_obs" = a named rule fix
# whose only reachable effect is the listed observation columns, gated except those columns; "rule" = a named rule
# fix or a different deal, the games differ: the step is not gated (counted, reported, classified by the allowlist).
# A key matching no class (ORDER:, MOVE:, any other path) is kind "rule" and must be classified by the allowlist.
CLASSES = [
    ("G13_discard_debuff", "unread", r"\$\.areas\.discard\[\*\]\.debuff", None, ()),
    ("G41_boss_rerolled", "unread", r"\$\.round_resets\.boss_rerolled", None, ()),
    ("G42_shop_free", "unread", r"\$\.sim\.shop_free", None, ()),
    ("G59_loyalty", "unread", r"\$\.areas\.jokers\[\*\]\.ability\.loyalty_remaining", None, ()),
    # Stage 2 (notes_11_13.md point 5, moved here from t11_rs.py): `couponed` on an owned joker or consumable is never
    # read. Lua reads it only for a card in G.shop_jokers or G.shop_booster (card.lua:383, `Card:set_cost`); Rust 0.2.3
    # only in the shop (card.rs:871, `ctx.in_shop && self.ability.couponed`); 42404f6 pops it at a Gift Card or Egg
    # set_cost (engine/game.py:2025, 2042). Seen on 760029 dm t=11: equal costs, only the flag differed.
    ("couponed_owned_unread", "unread", r"\$\.areas\.(jokers|consumables)\[\*\]\.ability\.couponed", None, ()),
    ("G35_secret_visible", "rule_obs", r"\$\.hands\.(Five of a Kind|Flush Five|Flush House)\.visible", None,
     (34, 39, 44)),
    ("G265_lost_round_events", "rule_obs", r"\$\.game\.hand_size", "game_over", (15,)),
    ("G182_todo_hand", "rule_obs", r"\$\.areas\.\w+\[\*\]\.ability\.to_do_poker_hand", None, ()),
    ("G50_suit_tiebreak", "rule", r"\$\.areas\.\w+\[\*\]\.base\.suit_nominal_original", None, ()),
]


def classify_key(k: str, phase_py: str) -> tuple[str, str, tuple]:
    """(class name, kind, excused observation columns) of one matched_diff key."""
    for name, kind, rx, phase, cols in CLASSES:
        if re.fullmatch(rx, k) and (phase is None or phase == phase_py):
            return name, kind, cols
    return k, "rule", ()


def classify_diff(dv: dict, phase_py: str) -> dict:
    """{"sig": sorted class names, "gated": no "rule" key, "obs_cols": excused global columns}."""
    names, gated, cols = set(), True, set()
    for k in dv:
        name, kind, c = classify_key(k, phase_py)
        names.add(name)
        gated &= kind != "rule"
        cols.update(c)
    return {"sig": sorted(names), "gated": gated, "obs_cols": sorted(cols)}


def divergence(py_snap, rs_dict) -> dict:
    """The state difference outside the known timing conventions (cards matched by sort_id)."""
    return {k: v[:2] for k, v in matched_diff(py_snap, rs_dict).items()}
