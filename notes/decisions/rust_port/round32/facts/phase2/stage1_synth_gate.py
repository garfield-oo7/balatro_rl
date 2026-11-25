"""RETIRED at code review r1 (superseded by r1_synth_compute.py): its rows are not writer-shaped (every k at the firing
step, no proposal or rr_firing), its replay list is not the pinned one, and its OUT has no ledger, so the r1 gate refuses
or marks it unavailable. Kept for its .out, the stage 1 evidence at 0240da39c.

Stage 1 development probe (Round 24 states only, A3 item 1 firewall).

    python stage1_synth_gate.py OUT_DIR N   (from the worktree root; builds OUT_DIR/capture from N Round 24 games and runs the gate)

End-to-end rehearsal of round32_replay_gate.run on a synthetic capture in the real layout, built from Round 24
development states (copy 2 exits; firewall A3 item 1). The 'archive' is produced with replacement_rule.evaluate
directly and engine steps (fire_rr's loop), written with the capture writer's field names."""
import sys, gzip, json, glob, copy, os, subprocess, hashlib, csv
from pathlib import Path
sys.path.insert(0, 'scripts')
import round32_capture as rc, replacement_rule as rr, public_view as pv, round32_replay_gate as gate
from jackdaw.core.game import Game, _from_json
from jackdaw.engine.actions import Reroll, SellCard, BuyCard
OUT = Path(sys.argv[1]); N = int(sys.argv[2])
cap = OUT / "capture"
fs = sorted(glob.glob('/home/lostcase/personal_projects/balatro_rl/archive/round24/replay_c2/exits/*.json.gz'))[:N]

def write(part, copy_, deal, v):
    d = cap / part; d.mkdir(parents=True, exist_ok=True)
    (d / f"shop13c_s{copy_}+ov2_{deal}.json.gz").write_bytes(gzip.compress(json.dumps(v, separators=(",", ":")).encode(), mtime=0))

replay_rows = []
for f in fs:
    D = json.load(gzip.open(f)); deal, copy_ = int(D['deal']), 2
    pub_store, hid_store = rc.BlobStore(), rc.BlobStore()
    pub_recs, hid_recs, rows, firings, pairs, fixtures = [], [], [], [], [], []
    def add_row(kind, step, visit, d):
        dj = rc.jsonable(d); p, h = rc.split(dj)
        assert not rc.public_schema_failures(p)
        key = [copy_, deal, step, len(rows), kind]
        pub_recs.append({"key": key, "parts": {k: pub_store.put(v) for k, v in p.items()}})
        hid_recs.append({"key": key, "parts": {"tree": {k: hid_store.put(v) for k, v in h["tree"].items()}, "perm": hid_store.put(h["perm"])}})
        rows.append({"copy": copy_, "deal": deal, "row": len(rows), "kind": kind, "phase": dj["phase"], "visit": visit,
                     "step": step, "order": len(rows), "ante": int(dj["round_resets"]["ante"]),
                     "board": [rc.card_brief(c) for c in dj["areas"]["jokers"]], "public_ref": len(pub_recs) - 1})
        return rows[-1]["row"]
    for ex in D['exits']:
        s = ex['snapshot']
        if not 4 <= s['round_resets']['ante'] <= 8 or {c['center'] for c in s['areas']['jokers']} & {'j_fortune_teller', 'j_satellite'}:
            continue
        visit, step = int(ex['visit']), int(ex['step'])
        key = f"{copy_}:{deal}:{visit}:{step}"
        g = Game.from_dict(_from_json(copy.deepcopy(s))); pre = g.state_hash()
        evals, helpers, k, stop, swap_k = [], [], 0, "", -1
        def helper(t, a, sid, d):
            g.step(a); helpers.append({"step": step, "index": 0, "type": t, "entity": None, "cards": None, "rule": "RR",
                                       "entity_sid": sid, "entity_key": "", "card_sids": None, "hash_after": g.state_hash(), "trace_index": 0})
        while True:
            d = g.to_dict(); r = add_row("a" if k == 0 else "b", step, visit, d)
            sell = sorted({int(a.card_index) for a in g.legal_actions() if type(a).__name__ == 'SellCard' and a.area == 'jokers'})
            hid_, st = pv.gate_j(g), pv.owns_stone(g, list(g.hand))
            rec = rr.evaluate(d, sellable=sell, hidden=hid_, owns_stone=st, deal=deal, visit=visit, cfg=rr.CONFIG)
            for p in rec.pairs:
                pairs.append({"firing": key, "k": k, **{c: p.get(c) for c in rc.R_PAIR_FIELDS}})
            erow = {c: v for c, v in rec.row.items() if (isinstance(v, (int, float, str, bool)) or v is None) and c != "seconds"}
            if rec.outcome == "swap":
                nxt, stop, swap_k = "trade", "swap", k
                p = rec.choice
                helper(rc.SELL_JOKER, SellCard(area="jokers", card_index=p["i"]), p["sell_sid"], d)
                kk = next(i for i, c in enumerate(g.to_dict()["areas"]["shop_jokers"]) if int(c["sort_id"]) == p["buy_sid"])
                helper(rc.BUY, BuyCard(shop_index=kk), p["buy_sid"], d)
            else:
                if rec.outcome not in ("no_pass", "no_offer"): stop = "outcome"
                elif rec.row["preflight_fail"] or rec.row["scorer_fail"]: stop = "failure"
                elif rec.outcome == "no_offer" and rr.no_offer_guard(d, hid_, st): stop = "guard"
                else: stop = rr.reroll_stop(d, k, any(type(a).__name__ == 'Reroll' for a in g.legal_actions()))
                nxt = f"stop:{stop}" if stop else "reroll"
            evals.append({"k": k, "rerolls_before": k, "outcome": rec.outcome, "next": nxt, "decision_row": r,
                          "pairs": len(rec.pairs), "eval": erow})
            if stop: break
            helper(rc.REROLL, Reroll(), None, d); k += 1
        firings.append({"key": key, "copy": copy_, "deal": deal, "visit": visit, "step": step, "stop": stop,
                        "evaluations": len(evals), "rerolls": k, "swap_k": swap_k, "spend": 0, "steps": len(helpers),
                        "evals": evals, "helpers": helpers})
        fixtures.append({"schema": rc.FIXTURE_SCHEMA, "copy": copy_, "deal": deal, "visit": visit, "step": step, "anchor": {},
                         "pre_hash": pre, "snapshot": rc.jsonable(s), "firing": key, "stop": stop, "rerolls": k, "helper_trace": helpers})
        replay_rows.append({"copy": copy_, "deal": deal, "visit": visit, "step": step, "rerolls": k})
    pubdoc = {"schema": rc.SCHEMA + "/public", "copy": copy_, "deal": deal, "records": pub_recs, "blobs": pub_store.blobs}
    assert not rc.public_doc_failures(rc.jsonable(pubdoc))
    write("public", copy_, deal, pubdoc)
    write("hidden", copy_, deal, {"schema": rc.SCHEMA + "/hidden", "copy": copy_, "deal": deal, "records": hid_recs, "blobs": hid_store.blobs})
    write("records", copy_, deal, {"schema": rc.RECORDS_SCHEMA, "copy": copy_, "deal": deal, "decisions": rows,
                                   "rr_firings": firings, "r_pairs": pairs})
    write("fixtures", copy_, deal, fixtures)
# replay list: firings of the first N-2 games; the last two games feed the fresh population
keep = {int(json.load(gzip.open(f))['deal']) for f in fs[:N - 2]}
rl = OUT / "replay.tsv"
with rl.open("w") as fh:
    w = csv.DictWriter(fh, fieldnames=["copy", "deal", "visit", "step", "rerolls"], delimiter="\t"); w.writeheader()
    for r in replay_rows:
        if r["deal"] in keep: w.writerow(r)
head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
msha = hashlib.sha256(gate.MAP_MD.read_bytes()).hexdigest()
log = OUT / "log.tsv"
log.write_text("ts\tphase\tdecision\twhy\tevidence\tresult\n" + f"t\tfreeze\tgate_head={head} map_sha256={msha}\tsynthetic\t\t\n")
v = gate.run(verdict=OUT / "verdict.json", capture=cap, replay_list=rl, campaign_log=log)
from collections import Counter
for c in ("check1", "check2", "fresh"):
    print(c, Counter(r["status"] for r in v["checks"][c]), "exceptions", sum(bool(r.get("exception")) for r in v["checks"][c]))
print("fresh population", v["fresh_set"]["population_size"], "members", len(v["fresh_set"]["members"]), "records_files", v["records_files"])
print("failures", v["failures"][:5]); print("incomplete kinds", Counter(i["status"] for i in v["incomplete"]))
bad = [r for c in ("check1","check2","fresh") for r in v["checks"][c] if r["status"] != "equal"]
print("non-equal", bad[:6])
