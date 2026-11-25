"""Stage 1 r1 development probe (Round 24 states only, A3 item 1 firewall).

    python r1_synth_compute.py OUT_DIR N   (from the worktree root)

The r1 validators (archived_firing, bound_decision, selection_facts, the acceptance reader) must not refuse records the
capture writer produces. This probe builds a synthetic production OUT from the first N Round 24 copy-2 files in the
writer's shape (`round32_capture.Capture._row`, `before_rr`, `helper_step`, `after_rr`: the exit row at the firing
step, the kind (b) row of count k at step + k with rr_k, rr_firing and rr_next, helper i at step + i, scripted
exclusions with inel, public digests), accepts every game the way `round32_dispatch.publish` lays it out (ledger,
ckpt line, coverage receipt), and runs `round32_replay_gate.compute` on it. The archive comes from
`replacement_rule.evaluate` and engine steps (fire_rr's loop), not from the adapter. Every firing of the first N - 2
games is a replay row; the last two games feed the fresh population. Expect every comparison equal."""
import copy
import csv
import gzip
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, "scripts")
import public_view as pv  # noqa: E402
import replacement_rule as rr  # noqa: E402
import round32_capture as rc  # noqa: E402
import round32_check as C  # noqa: E402
import round32_replay_gate as gate  # noqa: E402
from jackdaw.core.game import Game, _from_json  # noqa: E402
from jackdaw.engine.actions import BuyCard, Reroll, SellCard  # noqa: E402

OUT, N = Path(sys.argv[1]), int(sys.argv[2])
DEV = sorted(Path.home().joinpath("personal_projects/balatro_rl/archive/round24/replay_c2/exits").glob("*.json.gz"))[:N]
COPY = 2


def gz(doc) -> bytes:
    return gzip.compress(json.dumps(doc, separators=(",", ":")).encode(), mtime=0)


def accept(copy_: int, deal: int, parts: dict) -> None:
    agent = f"shop13c_s{copy_}+ov2"
    meta = {}
    for part, doc in parts.items():
        raw = gz(doc)
        rel = f"{part}/{agent}_{deal}.json.gz"
        (OUT / "capture" / part).mkdir(parents=True, exist_ok=True)
        (OUT / "capture" / rel).write_bytes(raw)
        meta[part] = {"file": rel, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
    line = json.dumps({"row": {"seed": deal}, "round32": {"capture": True, "parts": meta}}).encode()
    (OUT / "ckpt").mkdir(parents=True, exist_ok=True)
    ckpt = OUT / "ckpt" / f"{agent}_LHF2RR78AOa4_{deal}.jsonl"
    ckpt.write_bytes(line)
    cov = json.dumps({"record_sha256": hashlib.sha256(line).hexdigest(), "copy": copy_, "deal": deal,
                      "fields": {f: [] for f in C.COVERAGE_FIELDS}}).encode()
    (OUT / "coverage").mkdir(parents=True, exist_ok=True)
    (OUT / "coverage" / f"{agent}_{deal}.json").write_bytes(cov)
    row = {"status": "pass", "cell": "census", "copy": copy_, "deal": deal, "file": str(ckpt),
           "sha256": hashlib.sha256(line).hexdigest(), "capture": True, "parts": meta,
           "coverage": {"file": f"coverage/{agent}_{deal}.json", "sha256": hashlib.sha256(cov).hexdigest()}}
    with (OUT / "ledger.jsonl").open("a") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")


replay_rows, n_evals = [], 0
for n, path in enumerate(DEV):
    D = json.load(gzip.open(path))
    deal = int(D["deal"])
    pub_store, hid_store = rc.BlobStore(), rc.BlobStore()
    pub_recs, hid_recs, rows, firings, pairs, fixtures = [], [], [], [], [], []
    orders: dict = {}

    def add_row(kind, step, visit, d, proposal):
        dj = rc.jsonable(d)
        p, h = rc.split(dj)
        order = orders.get(step, 0)
        orders[step] = order + 1
        key = [COPY, deal, step, order, kind]
        pparts = {k: pub_store.put(v) for k, v in p.items()}
        pub_recs.append({"key": key, "parts": pparts})
        hid_recs.append({"key": copy.deepcopy(key), "parts": {"tree": {k: hid_store.put(v) for k, v in h["tree"].items()},
                                                              "perm": hid_store.put(h["perm"])}})
        rows.append({"copy": COPY, "deal": deal, "row": len(rows), "kind": kind, "phase": dj["phase"], "visit": visit,
                     "step": step, "order": order, "ante": int(dj["round_resets"]["ante"]),
                     "board": [rc.card_brief(c) for c in dj["areas"]["jokers"]], "proposal": proposal,
                     "scripted_exclusions": None, "public_ref": len(pub_recs) - 1, "public_sha256": rc.public_sha(pparts)})
        return rows[-1]

    for ex in D["exits"]:
        s = ex["snapshot"]
        if not 4 <= s["round_resets"]["ante"] <= 8 or {c["center"] for c in s["areas"]["jokers"]} & set(gate.rb.PRIVATE):
            continue
        visit, step = int(ex["visit"]), int(ex["step"])
        key = f"{COPY}:{deal}:{visit}:{step}"
        g = Game.from_dict(_from_json(copy.deepcopy(s)))
        pre_hash = g.state_hash()
        evals, helpers, row_of, k, stop, swap_k = [], [], {}, 0, "", -1

        def helper(t, a, sid):
            g.step(a)
            helpers.append({"step": step + len(helpers), "index": 0, "type": t, "entity": None, "cards": None,
                            "rule": "RR" if t == rc.REROLL else "R", "entity_sid": sid, "entity_key": "",
                            "card_sids": None, "hash_after": g.state_hash(), "trace_index": 0})

        while True:
            d = g.to_dict()
            row = add_row("a" if k == 0 else "b", step + k, visit, d,
                          {"type": rc.NEXT_ROUND, "index": 0, "entity": None, "cards": None, "rule": "",
                           "entity_sid": None, "entity_key": "", "card_sids": None} if k == 0 else None)
            if k:
                row["rr_k"] = k
            row_of[k] = row["row"]
            sell = sorted({int(a.card_index) for a in g.legal_actions() if isinstance(a, SellCard) and a.area == "jokers"})
            hid_, st = pv.gate_j(g), pv.owns_stone(g, list(g.hand))
            rec = rr.evaluate(d, sellable=sell, hidden=hid_, owns_stone=st, deal=deal, visit=visit, cfg=rr.CONFIG)
            pairs += [{"firing": key, "k": k, **{c: p.get(c) for c in rc.R_PAIR_FIELDS}} for p in rec.pairs]
            erow = {c: v for c, v in rec.row.items() if (isinstance(v, (int, float, str, bool)) or v is None)
                    and c not in rc.EVAL_TIMING}
            if rec.outcome == "swap":
                nxt, stop, swap_k = "trade", "swap", k
                p = rec.choice
                helper(rc.SELL_JOKER, SellCard(area="jokers", card_index=p["i"]), p["sell_sid"])
                kk = next(i for i, c in enumerate(g.to_dict()["areas"]["shop_jokers"]) if int(c["sort_id"]) == p["buy_sid"])
                helper(rc.BUY, BuyCard(shop_index=kk), p["buy_sid"])
            else:
                if rec.outcome not in ("no_pass", "no_offer"):
                    stop = "outcome"
                elif rec.row["preflight_fail"] or rec.row["scorer_fail"]:
                    stop = "failure"
                elif rec.outcome == "no_offer" and rr.no_offer_guard(d, hid_, st):
                    stop = "guard"
                else:
                    stop = rr.reroll_stop(d, k, any(isinstance(a, Reroll) for a in g.legal_actions()), rr.RR_CONFIG)
                nxt = f"stop:{stop}" if stop else "reroll"
            evals.append({"k": k, "rerolls_before": k, "outcome": rec.outcome, "next": nxt, "decision_row": row["row"],
                          "pairs": len(rec.pairs), "eval": erow})
            row["scripted_exclusions"] = {"rule": "RR78", "firing": key, "k": k, "outcome": rec.outcome, "next": nxt,
                                          "inel": {c[len("inel_"):]: erow.get(c) for c in sorted(erow)
                                                   if c.startswith("inel_")}}
            if stop:
                break
            helper(rc.REROLL, Reroll(), None)
            k += 1
        for kk, r in row_of.items():
            rows[r]["rr_firing"] = key
            if kk:
                rows[r]["rr_next"] = evals[kk]["next"]
        firings.append({"key": key, "copy": COPY, "deal": deal, "visit": visit, "step": step, "stop": stop,
                        "evaluations": len(evals), "rerolls": k, "swap_k": swap_k, "spend": 0, "steps": len(helpers),
                        "evals": evals, "helpers": helpers})
        fixtures.append({"schema": rc.FIXTURE_SCHEMA, "copy": COPY, "deal": deal, "visit": visit, "step": step,
                         "anchor": {}, "pre_hash": pre_hash, "snapshot": rc.jsonable(s), "firing": key, "stop": stop,
                         "rerolls": k, "helper_trace": helpers})
        if n < N - 2:
            replay_rows.append({"copy": str(COPY), "deal": str(deal), "visit": str(visit), "step": str(step),
                                "firing_stop": stop, "rerolls": str(k)})
            n_evals += k + 1
    pubdoc = rc.jsonable({"schema": rc.SCHEMA + "/public", "copy": COPY, "deal": deal, "records": pub_recs,
                          "blobs": pub_store.blobs})
    assert not rc.public_doc_failures(pubdoc)
    accept(COPY, deal, {"records": rc.jsonable({"schema": rc.RECORDS_SCHEMA, "copy": COPY, "deal": deal,
                                                "decisions": rows, "rr_firings": firings, "r_pairs": pairs}),
                        "public": pubdoc,
                        "hidden": rc.jsonable({"schema": rc.SCHEMA + "/hidden", "copy": COPY, "deal": deal,
                                               "records": hid_recs, "blobs": hid_store.blobs}),
                        "fixtures": {"schema": rc.FIXTURE_SCHEMA, "fixtures": fixtures}})

assert set(C.accepted_games(OUT, "census")) == {(COPY, int(json.load(gzip.open(p))["deal"])) for p in DEV}
v = gate.compute(OUT / "capture", replay_rows)
print(f"{N} Round 24 games, {len(replay_rows)} replay firings, {n_evals} replay evaluations")
for c in ("check1", "check2", "fresh"):
    print(c, dict(Counter(r["status"] for r in v["checks"][c])), "exceptions",
          sum(bool(r.get("exception")) for r in v["checks"][c]))
print("fresh population", v["fresh_set"]["population_size"], "members", len(v["fresh_set"]["members"]),
      "incomplete", v["fresh_set"]["incomplete"], "accepted games", v["accepted_games"])
print("failures", v["failures"][:5])
print("incomplete kinds", dict(Counter(i["status"] for i in v["incomplete"])))
print("load errors", v["load_errors"][:5])
print("non-equal", [r for c in ("check1", "check2", "fresh") for r in v["checks"][c] if r["status"] != "equal"][:6])
