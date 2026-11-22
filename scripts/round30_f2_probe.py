"""Round 30 Stage F, F2: the RerollBoss path at engine level (facts_plan.md section 2, F2 items 1-5).

No production route can issue RerollBoss (the native table drops action type 21), so this runs on a jackdaw `Game`
for one probe deal outside every verdict and reserved block, no agent: the stepped no-play game of
round30_voucher_list.engine (each blind won by one played card after the round score is set past the target; every
shop entered and left), with cash written by `debug_set("money")` where an item needs a given amount (the snapshot
edit the plan allows). Every RerollBoss and RedeemVoucher is checked against jackdaw-env's own mask (`action_mask`,
the 23 type flags and the voucher entity mask) and stepped through `env_step`; a refusal must show in the mask, in
`legal_actions`, and as IllegalActionError from `env_step`.

1. No Retcon, bankrupt_at 0: RerollBoss refused without Director's Cut (cash $50, Boss on deck); refused with it and
   $9; legal with it and $10 at blind select with the Boss on deck.
2. The deal's own offered Director's Cut redeemed through RedeemVoucher: ownership set, $10 debited once.
3. The reroll debits $10 once and sets boss_rerolled; a second reroll in the same ante is refused (cash restored to
   $50 first, so the refusal is the flag's).
4. The new boss is get_new_boss's pick: among the eligible showdown bosses (Ante 8) with the least use, in key order,
   drawn from the shared 'boss' stream (the replica below, from the snapshot's stream state and bosses_used), and the
   boss shown at blind select changes to it.
5. Lua citations, checked against the vanilla 1.0.1o extraction (lines printed by --lua DIR).

    python scripts/round30_f2_probe.py --deal D [--lua DIR]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from boss_list import BOSSES, advance, tw223_random_n  # noqa: E402

OUT = ROOT / "notes" / "decisions" / "rust_port" / "round30" / "facts"
DC = "v_directors_cut"
REROLL, REDEEM = 21, 12
LUA = {  # file: (first, last, what) of each cited range, vanilla Balatro 1.0.1o
    "button_gate": ("functions/button_callbacks.lua", 2784, 2798, "G.FUNCS.reroll_boss_button"),
    "reroll_body": ("functions/button_callbacks.lua", 2800, 2853, "G.FUNCS.reroll_boss"),
    "get_new_boss": ("functions/common_events.lua", 2338, 2383, "get_new_boss"),
}


def snap(g) -> dict:
    return json.loads(g.snapshot())


def type_flag(g, t: int) -> bool:
    data = g.action_mask()[0]
    return bool(data[t])


def entity_mask(g, t: int) -> list[bool]:
    data, _n_hand, entities = g.action_mask()[:3]
    for at, off, ln in entities:
        if at == t:
            return [bool(x) for x in data[off:off + ln]]
    return []


def legal(g, name: str) -> bool:
    return any(a[0] == name for a in json.loads(g.legal_actions()))


def refused(g, t: int, entity=None) -> bool:
    """The step is refused (IllegalActionError or ValueError) and the run is unchanged."""
    import jackdaw._core as jd
    before = g.state_hash()
    try:
        g.env_step(t, entity)
    except (jd.IllegalActionError, ValueError):
        return g.state_hash() == before
    return False


def expected_boss(s: dict) -> str:
    """get_new_boss (common_events.lua:2338-2383) from the snapshot's state: the eligible bosses with the least use,
    in key order, picked by the next value of the 'boss' stream."""
    ante, win = s["round_resets"]["ante"], s["run"]["win_ante"]
    a = max(1, ante)
    used = s["sets"]["bosses_used"]
    elig = [k for k, (mn, sd) in BOSSES.items()
            if (sd and ante % win == 0 and ante >= 2) or (not sd and mn <= a and (a % win != 0 or ante < 2))]
    lo = min(used[k] for k in elig)
    elig = sorted(k for k in elig if used[k] <= lo)
    state = advance(s["rng"]["streams"]["boss"])
    return elig[tw223_random_n((state + s["rng"]["hashed_seed"]) / 2, len(elig)) - 1]


def win_blind(g) -> dict:
    g.step(json.dumps(["SelectBlind"]))
    g.debug_set("chips", 1e300)
    g.step(json.dumps(["PlayHand", [0]]))
    return snap(g)


def probe(deal: int) -> dict:
    import jackdaw._core as jd
    g = jd.Game.new("b_red", 1, str(deal))
    s = snap(g)
    items: dict[str, dict] = {}
    log: list[str] = []
    owned = False
    for ante in range(1, 9):
        for slot in ("Small", "Big", "Boss"):
            assert s["phase"] == "blind_select" and s["game"]["blind_on_deck"] == slot and \
                s["round_resets"]["ante"] == ante, (ante, slot, s["phase"])
            if slot == "Boss" and not owned and "1a_no_dc" not in items:
                g.debug_set("money", 50)
                s = snap(g)
                ok = (s["game"]["bankrupt_at"] == 0 and "v_retcon" not in s["sets"]["used_vouchers"] and
                      not type_flag(g, REROLL) and not legal(g, "RerollBoss") and refused(g, REROLL))
                items["1a_no_dc"] = {"pass": ok, "ante": ante, "dollars": s["game"]["dollars"],
                                     "owned": s["sets"]["used_vouchers"], "bankrupt_at": s["game"]["bankrupt_at"]}
            if ante == 8 and slot == "Boss":
                break
            s = win_blind(g)
            g.step(json.dumps(["CashOut"]))
            s = snap(g)
            vs = [c["center"] for c in s["areas"]["shop_vouchers"]]
            if vs == [DC] and not owned:
                g.debug_set("money", 30)
                m = entity_mask(g, REDEEM)
                flag = type_flag(g, REDEEM)
                before = snap(g)
                g.env_step(REDEEM, 0)
                after = snap(g)
                owned = DC in after["sets"]["used_vouchers"]
                items["2_redeem"] = {
                    "pass": bool(flag and m[:1] == [True] and owned and before["game"]["dollars"] - after["game"]["dollars"] == 10
                                 and DC not in before["sets"]["used_vouchers"] and not after["areas"]["shop_vouchers"]),
                    "shop_ante": after["round_resets"]["ante"], "after_blind": f"Ante {ante} {slot}", "mask_type_flag": flag, "voucher_entity_mask": m,
                    "dollars_before": before["game"]["dollars"], "dollars_after": after["game"]["dollars"],
                    "cost": [c["costs"]["cost"] for c in before["areas"]["shop_vouchers"]],
                    "owned_after": after["sets"]["used_vouchers"]}
                log.append(f"redeemed {DC} in the shop after Ante {ante} {slot} (round_resets.ante "
                           f"{after['round_resets']['ante']})")
            g.step(json.dumps(["NextRound"]))
            s = snap(g)
    if not owned:
        raise SystemExit(f"deal {deal}: no Director's Cut offered before Ante 8 (pick another probe deal)")
    # Ante 8, Boss on deck, at blind select
    g.debug_set("money", 9)
    s = snap(g)
    items["1b_dc_9"] = {"pass": not type_flag(g, REROLL) and not legal(g, "RerollBoss") and refused(g, REROLL),
                        "dollars": s["game"]["dollars"], "boss_rerolled": s["round_resets"]["boss_rerolled"]}
    g.debug_set("money", 10)
    s0 = snap(g)
    items["1c_dc_10"] = {"pass": bool(type_flag(g, REROLL) and legal(g, "RerollBoss") and s0["game"]["blind_on_deck"] == "Boss"
                                      and s0["phase"] == "blind_select" and s0["game"]["bankrupt_at"] == 0
                                      and "v_retcon" not in s0["sets"]["used_vouchers"]),
                         "dollars": s0["game"]["dollars"], "on_deck": s0["game"]["blind_on_deck"],
                         "owned": s0["sets"]["used_vouchers"]}
    want = expected_boss(s0)
    old = s0["round_resets"]["blind_choices"]["Boss"]
    g.env_step(REROLL)
    s1 = snap(g)
    items["3_reroll"] = {"pass": bool(s0["game"]["dollars"] - s1["game"]["dollars"] == 10 and s1["round_resets"]["boss_rerolled"]
                                      and not s0["round_resets"]["boss_rerolled"]),
                         "dollars_before": s0["game"]["dollars"], "dollars_after": s1["game"]["dollars"],
                         "boss_rerolled": s1["round_resets"]["boss_rerolled"]}
    g.debug_set("money", 50)
    s2 = snap(g)
    second = not type_flag(g, REROLL) and not legal(g, "RerollBoss") and refused(g, REROLL)
    items["3_reroll"]["second_refused_at_50"] = second
    items["3_reroll"]["dollars_after_second_attempt"] = snap(g)["game"]["dollars"]
    items["3_reroll"]["pass"] = items["3_reroll"]["pass"] and second and snap(g)["game"]["dollars"] == 50
    new = s1["round_resets"]["blind_choices"]["Boss"]
    used0, used1 = s0["sets"]["bosses_used"], s1["sets"]["bosses_used"]
    showdown = sorted(k for k, (_, sd) in BOSSES.items() if sd)
    items["4_new_boss"] = {
        "pass": bool(new == want and new != old and new in showdown and used1[new] == used0[new] + 1
                     and s1["round_resets"]["blind_states"]["Boss"] == "Select" and s1["game"]["blind_on_deck"] == "Boss"
                     and s1["phase"] == "blind_select" and s1["round_resets"]["ante"] == 8
                     and s1["rng"]["streams"]["boss"] != s0["rng"]["streams"]["boss"]),
        "old_boss": old, "new_boss": new, "replica_boss": want,
        "eligible_least_used": sorted(k for k in showdown if used0[k] == min(used0[x] for x in showdown)),
        "bosses_used_before": {k: used0[k] for k in showdown}, "bosses_used_after": {k: used1[k] for k in showdown},
        "shown_after": s1["round_resets"]["blind_choices"]["Boss"], "blind_state_after": s1["round_resets"]["blind_states"]}
    # descriptive: the engine also allows a reroll with Small or Big on deck (action.rs:474-479)
    return {"deal": deal, "items": items, "log": log}


def lua_lines(lua: Path) -> dict:
    out = {}
    for name, (f, a, b, what) in LUA.items():
        lines = (lua / f).read_text().splitlines()
        body = lines[a - 1:b]
        out[name] = {"file": f, "lines": f"{a}-{b}", "function": what, "first": body[0].strip(),
                     "last": body[-1].strip(), "names_function": what.split(".")[-1] in body[0] or what in body[0],
                     "sha256": hashlib.sha256("\n".join(body).encode()).hexdigest()}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--deal", type=int, required=True)
    ap.add_argument("--lua", default=None, help="the vanilla 1.0.1o extraction (unzip Balatro.exe '*.lua')")
    a = ap.parse_args()
    res = probe(a.deal)
    if a.lua:
        res["lua"] = lua_lines(Path(a.lua))
    res["pass_1_4"] = all(v["pass"] for v in res["items"].values())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "f2.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))
    return 0 if res["pass_1_4"] else 1


if __name__ == "__main__":
    sys.exit(main())
