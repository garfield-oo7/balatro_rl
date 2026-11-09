"""Stage 3 step 1 on jackdaw 0.2.3 (py-rust023): the snapshot adapter and the reimplemented helpers
(`scripts/rust_shop_state.py`) against 42404f6.

Every 42404f6 answer comes from the recorded files (no 42404f6 import here; stage3/build/notes_123.md):
- JRU_S3DATA (default /tmp/jru): `stage3_visits/<tag>/s<seed>.jsonl.gz` (step 2.1, regen/shop_visits_py.py: decisions
  with the converted state, `sids`, `helpers`, `pyview`; cash-out records), `stage3_tables/tables_py.json`
  (regen/tables_py.py), `stage3_fixtures/identity_*.jsonl.gz` (regen/fixtures_py.py identity).
Each check has a negative control: a plausible wrong implementation that must fail on the same data.

Adapter classes (`ADAPTER_CLASSES`): the fields the converter itself writes differently from the 42404f6 object it
reads (tests/parity/convert.py: facing up in deck/discard, the per-frame ability values of Throwback / Joker Stencil /
Swashbuckler, the perish_tally mirror, mappings C and H out of a round, Stage 2's bare-edition `type` (E)). Any other
difference is unexplained and fails."""
from __future__ import annotations

import copy
import gzip
import json
import os
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "notes" / "decisions" / "rust_port" / "stage0" / "upstream_0ca1802"))

import canon  # noqa: E402
import rust_shop_state as rs3  # noqa: E402
import rust_view as rv  # noqa: E402
from jackdaw.core import Game  # noqa: E402
from jackdaw.env.action_space import FactoredAction, factored_to_engine_action  # noqa: E402

DATA = Path(os.environ.get("JRU_S3DATA", "/tmp/jru"))
VISITS = DATA / "stage3_visits"
TABLES = DATA / "stage3_tables" / "tables_py.json"
FIX = DATA / "stage3_fixtures"
need_visits = pytest.mark.skipif(not VISITS.is_dir() or not any(VISITS.glob("*/s*.jsonl.gz")),
                                 reason=f"step 2.1 data missing in {VISITS} (stage3/regen/run_mac.sh)")
need_tables = pytest.mark.skipif(not TABLES.exists(), reason=f"{TABLES} missing (stage3/regen/tables_py.py)")
need_identity = pytest.mark.skipif(not any(FIX.glob("identity_*.jsonl.gz")) if FIX.is_dir() else True,
                                   reason=f"identity fixtures missing in {FIX} (stage3/regen/fixtures_py.py)")

PY_AREAS = ("deck", "hand", "discard_pile", "played_cards_area", "jokers", "consumables", "shop_cards", "shop_vouchers",
            "shop_boosters", "pack_cards")
SCALARS = ("dollars", "hand_size", "joker_slots", "consumable_slots", "bankrupt_at", "interest_amount", "interest_cap",
           "chips", "skips", "inflation", "discount_percent", "rental_rate")
PER_FRAME = {"Throwback": ("x_mult",), "Joker Stencil": ("x_mult",), "Swashbuckler": ("mult",)}


def lines(p):
    with gzip.open(p, "rt") as f:
        for ln in f:
            yield json.loads(ln)


def visit_files():
    return sorted(VISITS.glob("*/s*.jsonl.gz"))


def records(kind):
    for p in visit_files():
        for r in lines(p):
            if r["kind"] == kind:
                r["_file"] = f"{p.parent.name}/{p.name}"
                yield r


def load(snap) -> Game:
    return Game.from_dict(canon.from_json_compatible(snap))


def tables():
    return json.loads(TABLES.read_text())


# ---------------------------------------------------------------------------------------------- one pass over 2.1
def _num_eq(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return float(a) == float(b)
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_num_eq(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_num_eq(x, y) for x, y in zip(a, b))
    return a == b


def _edition_kinds(e) -> tuple:
    if not e:
        return ()
    return tuple(sorted(k for k in ("foil", "holo", "polychrome", "negative") if e.get(k) or e.get("type") == k))


def card_diffs(area: str, pyc: dict, c: rv.RsCard, view: dict | None) -> list[tuple[str, str]]:
    """(field, class) per difference between 42404f6's card and the adapter's card; class "unexplained" fails."""
    out = []
    for f in ("center_key", "card_key", "cost", "sell_cost", "base_cost", "extra_cost", "seal", "debuff", "eternal",
              "perishable", "rental"):
        if not _num_eq(pyc[f], getattr(c, f)):
            out.append((f, "unexplained"))
    if pyc["perishable"] and pyc["perish_tally"] != c.perish_tally:
        out.append(("perish_tally", "unexplained"))
    if _edition_kinds(pyc["edition"]) != _edition_kinds(c.edition):
        out.append(("edition", "unexplained"))
    pb, cb = pyc["base"], c.base
    if (pb is None) != (cb is None) or (pb and (pb["id"], pb["suit"], pb["nominal"], pb["value"]) !=
                                        (cb.id, cb.suit, cb.nominal, cb.value)):
        out.append(("base", "unexplained"))
    if pyc["facing"] != c.facing:
        out.append(("facing", "facing up in deck/discard (converter FACE_DOWN_AREAS)" if area in ("deck", "discard_pile")
                    else "unexplained"))
    pa, ca = dict(pyc["ability"]), dict(c.ability)
    for k in sorted(set(pa) | set(ca)):
        if _num_eq(pa.get(k, "<absent>"), ca.get(k, "<absent>")):
            continue
        name = pa.get("name")
        if k in PER_FRAME.get(name, ()):
            out.append((f"ability.{k}", f"per-frame value of {name} (converter _per_frame)"))
        elif k == "perish_tally" and pyc["perishable"] and pa.get(k) == pyc["perish_tally"]:
            out.append((f"ability.{k}", "perish_tally mirror (converter export_ability)"))
        elif k == "hands_played_at_create" and area in ("shop_vouchers", "shop_boosters", "pack_cards") and view \
                and ca.get(k) == view.get("hands_played") and pa.get("set") != "Joker":
            out.append((f"ability.{k}", "hands_played_at_create on non-joker shop cards (mapping P)"))
        else:
            out.append((f"ability.{k}", "unexplained"))
    return out


def state_diffs(rec: dict, view: dict) -> list[tuple[str, str]]:
    pv = rec["pyview"]
    out = []
    in_round = rec["phase"] == "pack_opening" and rec["snap"]["pack"] and rec["snap"]["pack"].get("return_phase") != "shop"
    for k in SCALARS:
        if not _num_eq(pv["scalars"][k], view.get(k)):
            out.append((k, "chips reset out of round (mapping C)" if k == "chips" and not in_round else "unexplained"))
    if not _num_eq(pv["probabilities"], view["probabilities"]):
        out.append(("probabilities", "unexplained"))
    for k, v in pv["round_resets"].items():
        if not _num_eq(v, view["round_resets"].get(k)):
            out.append((f"round_resets.{k}", "unexplained"))
    for k, v in pv["current_round"].items():
        if not _num_eq(v, view["current_round"].get(k)):
            cls = "hands/discards refilled out of round (mapping H)" if k in ("hands_left", "discards_left") and not in_round \
                else "unexplained"
            out.append((f"current_round.{k}", cls))
    for k in ("modifiers", "starting_params"):
        if not _num_eq(pv[k] or {}, {kk: vv for kk, vv in (view[k] or {}).items() if kk in (pv[k] or {})}):
            out.append((k, "unexplained"))
    hl = view["hand_levels"]
    for ht, (lvl, chips, mult, played) in pv["hand_levels"].items():
        st = hl.get_state(ht)
        if (st.level, st.chips, st.mult, st.played) != (lvl, chips, mult, played):
            out.append((f"hand_levels.{ht}", "unexplained"))
    sid = {py: i + 1 for i, py in enumerate(rec["sids"])}
    for a in PY_AREAS:
        pcs, rcs = pv["areas"][a], view[a]
        if len(pcs) != len(rcs):
            out.append((f"{a}.len", "unexplained"))
            continue
        for pyc, c in zip(pcs, rcs):          # list order is the identity check: deck order bottom = index 0
            if sid[pyc["sort_id"]] != c.sort_id:
                out.append((f"{a}.sort_id", "unexplained"))
            out += [(f"{a}.{f}", cls) for f, cls in card_diffs(a, pyc, c, view)]
    return out


class Pass:
    """Everything the 2.1 decisions are checked for, computed in one streaming pass (module fixture)."""

    def __init__(self):
        self.n = Counter()
        self.classes = Counter()
        self.unexplained: list = []
        self.helper_bad: dict[str, list] = {k: [] for k in ("boss", "small", "most_played", "spendable", "can_afford",
                                                            "boosters", "targets")}
        self.controls = Counter()
        self.reexport_bad: list = []
        self.cashout_bad: list = []
        self.cashout_rental = 0
        self.swaps: list = []
        prev = None
        for p in visit_files():
            prev = None
            for r in lines(p):
                r["_file"] = f"{p.parent.name}/{p.name}"
                if r["kind"] == "decision":
                    self.decision(r)
                    if prev is not None and prev.get("rule") == "swap_sell" and prev.get("pending"):
                        self.swaps.append((prev, r))
                    prev = r
                elif r["kind"] == "cashout":
                    self.cashout(r)
                    prev = None

    def decision(self, r):
        self.n["decisions"] += 1
        g = load(r["snap"])
        snap = rs3.ShopSnapshot(g)
        if canon.from_json_compatible(r["snap"]) != g.to_dict():
            self.reexport_bad.append(r["_file"])           # every record re-exports as read (Rust from_dict / to_dict)
        view = snap.raw
        for f, cls in state_diffs(r, view):
            self.classes[cls] += 1
            if cls == "unexplained":
                self.unexplained.append((r["_file"], r["step"], f))
        # control: Stage 2's adapter alone (no set / consumeable / effect / type / order restored)
        plain = [rv.adapt(d) for d in snap.d["areas"]["jokers"] + snap.d["areas"]["shop_jokers"]]
        pyc = r["pyview"]["areas"]["jokers"] + r["pyview"]["areas"]["shop_cards"]
        if any(card_diffs("jokers", a, b, None) for a, b in zip(pyc, plain) if a["ability"].get("set")):
            self.controls["adapter_plain_fails"] += 1
        if len(r["pyview"]["areas"]["deck"]) > 1:
            self.n["deck_states"] += 1
            rev = list(reversed(view["deck"]))
            sid = {py: i + 1 for i, py in enumerate(r["sids"])}
            if [sid[c["sort_id"]] for c in r["pyview"]["areas"]["deck"]] != [c.sort_id for c in rev]:
                self.controls["deck_reversed_fails"] += 1
        h = r["helpers"]
        if "boss_target" in h:
            if rs3.boss_target(view) != h["boss_target"]:
                self.helper_bad["boss"].append(r["_file"])
            if rs3.small_blind_chips(view) != h["bl_small"]:
                self.helper_bad["small"].append(r["_file"])
            # control: the boss target computed at the Small Blind's mult (the boss key ignored)
            if rs3.blind_chips("bl_small", view["round_resets"]["ante"]) != h["boss_target"]:
                self.controls["boss_as_small_fails"] += 1
        if rs3.most_played(view["hand_levels"]) != h["most_played"]:
            self.helper_bad["most_played"].append(r["_file"])
        if rs3.spendable_dollars(view) != h["spendable"]:
            self.helper_bad["spendable"].append(r["_file"])
        self.n["bankrupt_nonzero"] += int(view.get("bankrupt_at", 0) != 0)
        if view["dollars"] != h["spendable"]:                  # control: Credit Card's floor ignored
            self.controls["spendable_without_floor_fails"] += 1
        for a, rows in h["can_afford"].items():
            for (cost, ok) in rows:
                self.n["can_afford"] += 1
                if rs3.can_afford(view, cost) != ok:
                    self.helper_bad["can_afford"].append(r["_file"])
                if (cost <= 0 or cost < rs3.spendable_dollars(view)) != ok:
                    self.controls["can_afford_strict_fails"] += 1
        for key, cfg in h["boosters"].items():
            self.n["boosters"] += 1
            if rs3.booster_config(key) != cfg:
                self.helper_bad["boosters"].append((r["_file"], key))
        for key, info in h["targets"].items():
            lo, hi, needs = info
            self.n["targets"] += 1
            if rs3.target_size(key) != ((max(hi, lo, 1) if needs else 0), bool(needs)):
                self.helper_bad["targets"].append((r["_file"], key))

    def cashout(self, r):
        self.n["cashouts"] += 1
        view = rs3.ShopSnapshot(load(r["snap"])).raw
        self.cashout_rental += sum(r["rental"])
        got = rs3.round_interest(view, rental_paid=False)
        if got != r["interest"]:
            self.cashout_bad.append((r["_file"], r["step"], got, r["interest"]))
        # control: interest on the money after the round's payout
        after = dict(view, dollars=view["dollars"] + int(load(r["snap"]).to_dict()["sim"]["pending_cashout"]))
        if rs3.round_interest(after, rental_paid=False) != r["interest"]:
            self.controls["interest_after_payout_fails"] += 1


@pytest.fixture(scope="module")
def p21():
    if not VISITS.is_dir() or not visit_files():
        pytest.skip(f"step 2.1 data missing in {VISITS}")
    return Pass()


# ---------------------------------------------------------------------------------------------- the adapter
@need_visits
def test_every_21_record_loads_and_reexports(p21):
    assert p21.n["decisions"] >= 1000
    assert p21.reexport_bad == []


@need_visits
def test_adapter_fields_equal_42404f6_state_on_every_21_decision(p21):
    """Top-level keys under 42404f6's names and every card's attributes (all ten areas, in list order) equal the
    42404f6 object's, apart from the converter's own rewrites (named classes)."""
    print("adapter classes:", dict(p21.classes))
    assert p21.unexplained == [], p21.unexplained[:20]


@need_visits
def test_adapter_controls_fail(p21):
    """Stage 2's adapter alone (no `set` / `consumeable` restored) and a reversed deck must fail."""
    assert p21.controls["adapter_plain_fails"] > 0
    assert p21.controls["deck_reversed_fails"] == p21.n["deck_states"] > 0


def test_snapshot_read_once_per_cache_state():
    """Decision 3: one `to_dict` per decision through StateCache: the memo is keyed on the cache's state object, which
    StateCache.invalidate() drops at every step and reset."""
    class Cache:
        def __init__(self, game):
            self.game, self._state = game, None

        def invalidate(self):
            self._state = None

        @property
        def state(self):
            if self._state is None:
                self._state = object()
            return self._state

    calls = Counter()
    g = Game.new(seed="795001")

    class Counting:
        def __init__(self, g):
            self.g = g

        def to_dict(self):
            calls["to_dict"] += 1
            return self.g.to_dict()

    cache = Cache(Counting(g))
    a = rs3.snapshot_of(cache)
    b = rs3.snapshot_of(cache)
    assert a is b and calls["to_dict"] == 1
    cache.invalidate()
    c = rs3.snapshot_of(cache)
    assert c is not a and calls["to_dict"] == 2


# ---------------------------------------------------------------------------------------------- helpers vs tables
@need_tables
def test_blind_chips_every_key_ante_scaling():
    t = tables()
    bad = [r for r in t["blind_chips"] if rs3.blind_chips(r[0], r[1], r[2], r[3]) != r[4]]
    assert bad == [] and len(t["blind_chips"]) >= 2000
    # control: the stake's scaling ignored
    assert sum(rs3.blind_chips(k, a, 1, asc) != c for k, a, s, asc, c in t["blind_chips"]) > 0


@need_tables
def test_hand_type_order_and_most_played_cases():
    t = tables()
    assert list(rs3.HAND_TYPE_ORDER) == t["hand_types"]
    import hand_features
    assert [str(getattr(h, "value", h)) for h in hand_features.HAND_TYPES] == t["hand_features_HAND_TYPES"]
    base = rs3.fresh_hands()
    bad, alpha_fail, ge_fail = [], 0, 0
    for case, want in t["most_played"]:
        hands = copy.deepcopy(base)
        for n, k in case.items():
            hands[n]["played"] = k
        if rs3.most_played(hands) != want:
            bad.append((case, want))
        # controls: the snapshot's alphabetical order; ties to the last (>=)
        alpha = max(sorted(hands), key=lambda h: hands[h]["played"]) if any(v["played"] for v in hands.values()) else "High Card"
        alpha_fail += alpha != want
        best, n = "High Card", 0
        for h in rs3.HAND_TYPE_ORDER:
            if hands[h]["played"] >= n and hands[h]["played"] > 0:
                best, n = h, hands[h]["played"]
        ge_fail += best != want
    assert bad == []
    assert alpha_fail > 0 and ge_fail > 0


@need_tables
def test_level_up_every_hand_type_levels_1_to_10():
    t = tables()
    bad = []
    for ht, start, before, after in t["level_up"]:
        hands = rs3.fresh_hands()
        for _ in range(start - 1):
            hands = rs3.level_up(hands, ht)
        h = hands[ht]
        if [h["level"], h["chips"], h["mult"]] != before:
            bad.append(("before", ht, start))
        h2 = rs3.level_up(hands, ht)[ht]
        if [h2["level"], h2["chips"], h2["mult"], h2["visible"]] != after:
            bad.append(("after", ht, start))
        assert hands[ht]["level"] == start          # level_up returns a copy; the input is unchanged
    assert bad == [] and len(t["level_up"]) == 120
    # control: chips from the level instead of level - 1
    h = rs3.fresh_hands()["Pair"]
    assert h["s_chips"] + h["l_chips"] * 2 != next(a for ht, s, b, a in t["level_up"] if ht == "Pair" and s == 1)[1]


@need_tables
def test_tarot_keys_boosters_targets():
    t = tables()
    assert rs3.tarot_keys() == t["tarots"] and len(t["tarots"]) == 22
    assert {k: rs3.booster_config(k) for k in t["boosters"]} == t["boosters"]
    bad = {}
    for k, v in t["targets"].items():
        lo, hi, needs = v["info"]
        if k in t["tarots"] and rs3.target_size(k) != tuple(v["target_size"]):
            bad[k] = (rs3.target_size(k), v["target_size"])
    assert bad == {}
    # controls: choose / extra swapped; the minimum target count instead of 42404f6's max(hi, lo, 1)
    assert any({"choose": c["extra"], "extra": c["choose"]} != c for c in t["boosters"].values())
    assert any(rs3.target_spec(k)[0] != tuple(v["target_size"])[0] for k, v in t["targets"].items()
               if k in t["tarots"] and v["target_size"][1])


@need_visits
def test_helpers_equal_42404f6_on_every_21_decision(p21):
    """boss_target, the Small Blind's chips, most_played, spendable_dollars, can_afford per costed item, booster config
    per offered pack and consumable target size per Tarot, equal 42404f6's answers on every decision state."""
    print("helper counts:", dict(p21.n), "controls:", dict(p21.controls))
    assert {k: v[:5] for k, v in p21.helper_bad.items() if v} == {}
    assert p21.n["can_afford"] > 1000 and p21.n["boosters"] > 100
    assert p21.controls["boss_as_small_fails"] > 0 and p21.controls["can_afford_strict_fails"] > 0
    assert p21.controls["spendable_without_floor_fails"] == p21.n["bankrupt_nonzero"] > 0     # Credit Card states


@need_visits
def test_round_interest_equals_42404f6_round_earnings(p21):
    """42404f6's `round_earnings.interest` at every recorded CashOut, from the round_eval state (sim.pending_cashout
    holds only the total)."""
    assert p21.n["cashouts"] >= 300
    assert p21.cashout_bad == [], p21.cashout_bad[:10]
    assert p21.controls["interest_after_payout_fails"] > 0


# ---------------------------------------------------------------------------------------------- identity by sort_id
def _rust_action(game: Game, step: dict, sid_of: dict[int, int]):
    """A recorded 42404f6 action on the Rust game: card arguments found again by sort_id (native sort_ids are stable)."""
    name, *vals = step["action"]
    d = game.to_dict()
    if name == "BuyCard":
        i = rs3.find(d["areas"]["shop_jokers"], sid_of[step["sids"][0]])
        return ["BuyCard", i]
    if name == "SellCard":
        i = rs3.find(d["areas"]["jokers"], sid_of[step["sids"][0]])
        return ["SellCard", "jokers", i]
    if name == "PlayHand":
        hand = d["areas"]["hand"]
        return ["PlayHand", sorted(rs3.find(hand, sid_of[s]) for s in step["sids"])]
    return [name]


@need_identity
def test_seen_joker_carries_its_scaled_fields_after_sale():
    """Decision 3 (required): Egg and Ice Cream offered, bought, scaled in play (Egg's sell value, Ice Cream's chips)
    and sold re-enter the Buffoon-pack estimate with their changed fields, as 42404f6's live objects do. The game is
    transferred once and stepped natively on Rust (sort_ids are stable in native play; the converter renumbers them per
    state). Control: a copy taken when first offered differs."""
    n = 0
    for p in sorted(FIX.glob("identity_*.jsonl.gz")):
        rec = next(lines(p))
        sid_of = {py: i + 1 for i, py in enumerate(rec["sids"])}
        g = load(rec["start"])
        seen = rs3.SeenJokers()
        first = {}
        snap = rs3.ShopSnapshot(g)
        for c in snap.raw["shop_cards"]:
            if c.ability.get("set") == "Joker":
                seen.offer(c)
        for name in ("egg", "ice"):
            first[name] = copy.deepcopy(seen.get(sid_of[rec[name]]))
        for step in rec["tape"]:
            g.step(_rust_action(g, step, sid_of))
            seen.refresh(rs3.ShopSnapshot(g))
        for name in ("egg", "ice"):
            py = rec["after_sale"][name]
            got = seen.get(sid_of[rec[name]])
            assert got is not None and rs3.find(g.to_dict()["areas"]["jokers"], got.sort_id) is None   # sold
            assert (got.sell_cost, got.cost) == (py["costs"]["sell_cost"], py["costs"]["cost"]), (name, p.name)
            assert _num_eq({k: v for k, v in got.ability.items() if k in py["ability"]}, py["ability"]), (name, p.name)
            assert _edition_kinds(got.edition) == _edition_kinds(py["edition"])
            # control: the copy taken when it was first offered
            assert (first[name].sell_cost, first[name].ability.get("extra")) != (py["costs"]["sell_cost"], py["ability"].get("extra")) \
                or first[name].ability != got.ability
            n += 1
        # the seen list as _pack_estimate would take it: the held jokers excluded, both sold jokers in it
        held = {c.sort_id for c in rs3.ShopSnapshot(g).raw["jokers"]}
        ids = [c.sort_id for c in seen.cards(exclude=held)]
        assert sid_of[rec["egg"]] in ids and sid_of[rec["ice"]] in ids
    assert n >= 4


@need_visits
def test_pending_card_found_by_sort_id_after_the_sale(p21):
    """`_pending`: after a swap's sale, the card to buy (or pick) is found again by sort_id on the Rust game stepped
    natively through the sale, at the index 42404f6's next decision takes. Control: looking the pre-sale sort_id up in
    a renumbered (converter-style) snapshot of the post-sale state misses or finds another card."""
    if not p21.swaps:
        pytest.skip("no swap_sell decision in the 2.1 data (a fixture is needed; notes_123.md)")
    ctrl_fail = taken = 0
    for prev, nxt in p21.swaps:
        kind, py_sid, rule = prev["pending"]
        sid_of = {py: i + 1 for i, py in enumerate(prev["sids"])}
        g = load(prev["snap"])
        t = prev["table"][prev["decision"]]
        g.step(factored_to_engine_action(FactoredAction(t[0], tuple(t[2]) if t[2] else None, t[1]), g))
        area = "pack_cards" if kind == "pick" else "shop_jokers"
        d = g.to_dict()
        got = rs3.find(d["areas"][area], sid_of[py_sid])
        # 42404f6's `c is obj` lookup on its next decision state: the 42404f6 sort_id's index in that state's area
        py_area = [c["sort_id"] for c in nxt["pyview"]["areas"]["pack_cards" if kind == "pick" else "shop_cards"]]
        want = py_area.index(py_sid) if py_sid in py_area else None
        assert got == want, (prev["_file"], prev["step"], got, want)
        if nxt.get("rule") == rule:                       # the plan was carried out: 42404f6 took that index
            assert nxt["table"][nxt["decision"]][1] == got
            taken += 1
        ren = rs3.renumbered(d)
        ctrl_fail += rs3.find(ren["areas"][area], sid_of[py_sid]) != want
    print("swap sales:", len(p21.swaps), "plans carried out:", taken, "renumbered control misses:", ctrl_fail)
    assert taken > 0 and ctrl_fail > 0
