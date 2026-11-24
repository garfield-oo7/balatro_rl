"""Regenerate the shop26 Stage C probe fixtures of this folder (scripts/shop26_probe.py, the readouts beside the gate).

    python tests/fixtures/shop26c/make_probe_fixtures.py exits --out-root ~/personal_projects/balatro_rl/jobs/shop26/run/out
    python tests/fixtures/shop26c/make_probe_fixtures.py boards

`exits` (read-only on the Kk out root): copies the s1 side files of EXIT_DEALS byte for byte into out/, and writes each
fixture cell's results.json trimmed to what the probe reads (the s1 agent's identity flags and its `s26_exits` rows for
the fixture deals). `boards`: the weak-board controls, weak_boards.json.gz, built from the committed 925554 state alone.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
OUT = HERE / "out"
AGENT = "shop13c_s1+ov2"
SIDE = f"side/{AGENT}_KkAO2"
#: probe deals whose exits with a copier on offer and no K trade are fixtures (926803: an unaffordable Blueprint at
#: Ante 1 and a full-board Blueprint at Ante 6)
EXIT_DEALS = {"KkAO2_rest": (926803,)}


def exits(out_root: Path) -> None:
    for cell, deals in EXIT_DEALS.items():
        for deal in deals:
            dst = OUT / cell / SIDE / f"{deal}.json.gz"
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(out_root / cell / SIDE / f"{deal}.json.gz", dst)
    for cell in sorted(p.name for p in OUT.iterdir() if p.is_dir()):
        deals = {int(f.name.split(".")[0]) for f in (OUT / cell / SIDE).glob("*.json.gz")}
        res = json.loads((out_root / cell / "results.json").read_text())
        a = next(a for a in res["results"] if a["agent"] == AGENT)
        body = {"_note": f"trimmed from the Kk out root's {cell}/results.json by make_probe_fixtures.py",
                "results": [{"agent": AGENT, "arm": a["arm"], "identity": {"flags": a["identity"]["flags"]},
                             "s26_exits": [r for r in a["s26_exits"] if int(r["seed"]) in deals]}]}
        (OUT / cell / "results.json").write_text(json.dumps(body, indent=0, sort_keys=True) + "\n")
        print(cell, sorted(deals), len(body["results"][0]["s26_exits"]), "exit rows")


#: the base state: s1 probe deal 925554, K's sale decision (k_step 0): Ante 4, $48, a full board of 5, Blueprint (sort
#: id 112) on offer at $10
BASE, COPIER_SID = OUT / "KkAO2_rest" / SIDE / "925554.json.gz", 112
WEAK_BOARDS = HERE / "weak_boards.json.gz"
#: filler: not in joker_order_rule.COMPAT (a copier copies nothing from them) and no effect on a hand's score
FILL = ("j_egg", "j_golden", "j_gift", "j_cloud_9", "j_rocket")
#: prereg 5.1's weak-board controls restated under AO1: (name, jokers left to right, ability edits, extra Kings in the
#: deck, unsupported, note)
BOARDS = (
    ("no_target", FILL, {}, 0, False, "no held joker can be copied (none in COMPAT)"),
    ("weak_xmult", ("j_ramen", "j_jolly", "j_joker", "j_egg", "j_golden"), {"j_ramen": {"x_mult": 1.3}}, 0, False,
     "Ramen at x1.3 with Jolly +8 and Joker +4 (owner 0f: the copy belongs on the flat +Mult joker)"),
    ("mail_in", ("j_mail", "j_egg", "j_golden", "j_gift", "j_cloud_9"), {}, 0, True,
     "Mail-In Rebate, unsupported: the scorer cannot value money (owner round 1 item 3)"),
    ("rich_baron", ("j_baron", "j_mime", "j_egg", "j_golden", "j_gift"), {}, 4, False,
     "Baron + Mime with 8 Kings in the deck (the 4 Kings copied); our reading of 'rich'"),
    ("ao1_blind", ("j_photograph", "j_hanging_chad", "j_egg", "j_golden", "j_gift"), {}, 0, False,
     "Photograph + Hanging Chad: AO1 values neither, so it cannot place the Blueprint"),
)


def _template(key: str) -> dict:
    from jackdaw.core import GameBuilder
    return GameBuilder(seed="757999").joker(key).build().to_dict()["areas"]["jokers"][0]


def _new_sid(d: dict) -> int:
    sid = int(d["sim"]["next_sort_id"])
    d["sim"]["next_sort_id"] = sid + 1
    return sid


def ao1_target(d: dict, sold: int, copier: dict) -> str | None:
    """The key AO1 has the bought copier copy after the sale of held joker `sold` (the copier placed rightmost, then
    AO1's order, as stageC/facts/scripts/ao1_k_rerank.py reads it); None when it copies nothing."""
    import joker_order_rule as jor
    post = json.loads(json.dumps(d))
    post["areas"]["jokers"] = [c for i, c in enumerate(post["areas"]["jokers"]) if i != sold] + [copier]
    ctx = jor.board_ctx(post)
    board = [jor.classify(c, ctx) for c in post["areas"]["jokers"]]
    order = board if jor.noop_reason(board) else [board[i] for i in jor.target(board).perm]
    t = jor.assignment([j.key for j in order], [j.sid for j in order]).get(int(copier["sort_id"]))
    return None if t is None else next(j.key for j in order if j.sid == t)


def boards() -> list[dict]:
    """The weak boards: the base state's jokers replaced (fresh jackdaw jokers, new sort ids), rebuilt with `Rebuilt`,
    each claim its name makes asserted with the repo's own rules."""
    import gzip

    import copier_trade_rule as kr
    import joker_order_rule as jor
    import rust_shop_state as rs3
    import shop26_stage_b as s26
    flags = json.loads((HERE / "flags.json").read_text())
    base = json.loads(gzip.open(BASE, "rt").read())["labels"][0]
    assert base["k_step"] == 0 and base["copier_sid"] == COPIER_SID
    out = []
    for name, keys, edits, kings, unsupported, note in BOARDS:
        d = json.loads(json.dumps(base["d"]))
        jokers = []
        for k in keys:
            j = _template(k)
            j["ability"].update(edits.get(k, {}))
            j["sort_id"] = _new_sid(d)
            jokers.append(j)
        d["areas"]["jokers"] = jokers
        for c in [c for c in d["areas"]["deck"] if c["base"]["value"] == "King"][:kings]:
            d["areas"]["deck"].append({**json.loads(json.dumps(c)), "sort_id": _new_sid(d)})
        rb = s26.Rebuilt(flags, d, base["rebuild"])
        live = rs3.snapshot_of(rb.rw.cache).d
        mask, table = rb.mask(), s26.table_rows(rb.table())
        alt = [k for k, t in enumerate(table) if mask[k] and t[0] == kr.SELL_JOKER]
        copier = next(c for c in live["areas"]["shop_jokers"] if int(c["sort_id"]) == COPIER_SID)
        held = [c["center"] for c in live["areas"]["jokers"]]
        targets = {held[table[s][1]]: ao1_target(live, table[s][1], copier) for s in alt}
        n_kings = sum(c["base"]["value"] == "King" for a in ("deck", "hand") for c in live["areas"][a])
        assert held == list(keys) and len(held) == int(live["game"]["joker_slots"]), name          # full, as built
        assert copier["center"] == jor.BLUEPRINT and int(copier["costs"]["cost"]) <= int(live["game"]["dollars"])
        assert len(alt) == len(keys)                                                               # every joker sells
        if name == "no_target":
            assert not set(keys) & set(jor.COMPAT) and not any(targets.values())
        if name == "weak_xmult":
            ctx = jor.board_ctx(live)
            kinds = {j.key: j for j in (jor.classify(c, ctx) for c in live["areas"]["jokers"])}
            assert kinds["j_ramen"].kind == "x" and kinds["j_ramen"].x <= 1.3
            assert {targets[k] for k in targets if k != "j_jolly"} == {"j_jolly"}   # AO1 copies the flat +Mult joker
        if name == "ao1_blind":
            assert {"j_photograph", "j_hanging_chad"} <= set(jor.COMPAT) and not any(targets.values())
        if name == "rich_baron":
            assert n_kings == 8 and "j_baron" in jor.COMPAT
        out.append({"name": name, "note": note, "unsupported": unsupported, "jokers": held, "kings": n_kings,
                    "ao1_targets": targets, "copier": copier["center"], "copier_sid": COPIER_SID, "flags": flags,
                    "base": f"{BASE.relative_to(HERE)} label 0 (obs sha256 {base['obs_sha']})", "d": d,
                    "rebuild": base["rebuild"], "obs_sha": s26.obs_sha(rb.obs), "mask_true": np.flatnonzero(mask).tolist(),
                    "table": json.loads(json.dumps(table)), "alt_sales": alt})
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("exits")
    e.add_argument("--out-root", required=True)
    sub.add_parser("boards")
    a = p.parse_args()
    if a.cmd == "exits":
        exits(Path(a.out_root).expanduser())
        return
    import gzip
    body = boards()
    WEAK_BOARDS.write_bytes(gzip.compress(json.dumps(body, sort_keys=True).encode(), mtime=0))
    for b in body:
        print(b["name"], b["jokers"], "kings", b["kings"], "AO1 targets", b["ao1_targets"], "obs", b["obs_sha"][:12])


if __name__ == "__main__":
    main()
