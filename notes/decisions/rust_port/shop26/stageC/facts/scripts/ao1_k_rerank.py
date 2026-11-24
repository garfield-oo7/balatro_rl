"""AO1-carry check 3 (council r2, Sol objection 1; replaces ao1_sale_rerank.py, which read `alt_sales` action-table
rows as held-joker indices and restricted K to one offer).

Read-only. For every K firing in the Kk side files (its first label, k_step 0, holds the exit state), rebuild K's full
candidate set with K's own `paths` from the saved state, the saved action table and the saved agent mask (SellJoker rows
-> held index, BuyCard rows -> shop slot, by entity target), check the recorded trade is in it, and rank all candidates
with K's own `choose` in AO1's order (AO v1's target at every ante). Every SANITY-th file is also ranked in AO2's order
(must reproduce the recorded trade). Liveness under AO1 is tested on the trade's own post-buy snapshot. Full board =
held jokers >= the state's `joker_slots` (K's `pre_full`, copier_trade_rule.py:365).
Hard checks (council r2, Opus): the rebuilt candidate count equals K's logged `n_trades` for that firing (`k_log` in
the Kk results.json), and the recorded trade is in the set. Also reported (Opus r2 stricter A): whether AO1 gives the
bought copier the same target as the recorded AO2 exit target (`k_log.exit_target_sid`).
Usage: python -I ao1_k_rerank.py <repo>/scripts <stage B out> [SANITY]
"""
import collections, glob, gzip, json, os, sys
sys.path.insert(0, sys.argv[1])
import copier_trade_rule as ctr
import joker_order_rule as jor
import replacement_rule as rr

root = sys.argv[2]
SANITY = int(sys.argv[3]) if len(sys.argv) > 3 else 0
ORIG = ctr.family_order
ctr.family_order = lambda post, family: rr.ao_order(post)[0] if family == "AO1" else ORIG(post, family)


def target_ao1(post, sid):
    jk = post["areas"]["jokers"]
    ctx = jor.board_ctx(post)
    board = [jor.classify(c, ctx) for c in jk]
    order = board if jor.noop_reason(board) else [board[i] for i in jor.target(board).perm]
    keys, sids = [j.key for j in order], [j.sid for j in order]
    return jor.assignment(keys, sids).get(int(sid))


def live_ao1(post, sid):
    jk = post["areas"]["jokers"]
    ctx = jor.board_ctx(post)
    board = [jor.classify(c, ctx) for c in jk]
    order = board if jor.noop_reason(board) else [board[i] for i in jor.target(board).perm]
    keys, sids = [j.key for j in order], [j.sid for j in order]
    t = jor.assignment(keys, sids).get(int(sid))
    return t is not None and dict(zip(sids, keys))[t] in jor.COMPAT


def same(t, copier_sid, sold_sid):
    return t is not None and int(t.sid) == copier_sid and (t.sale_sid if t.sale is not None else None) == sold_sid


cnt = collections.Counter()
listing = []
klog = {}
for rf in glob.glob(os.path.join(root, "KkAO2_*", "results.json")):
    for a in json.load(open(rf))["results"]:
        lin_a = a["agent"].split("+")[0][-2:]
        for e in a["k_log"]:
            if e.get("outcome") == "trade":
                klog.setdefault((lin_a, int(e["seed"]), int(e["buy_sid"])), []).append(e)
files = sorted(glob.glob(os.path.join(root, "KkAO2_*", "side", "*", "*.json.gz")))
for nf, f in enumerate(files):
    if nf % 200 == 0:
        print("progress", nf, len(files), file=sys.stderr, flush=True)
    x = json.load(gzip.open(f))
    lin = f.split("/")[-2].split("+")[0][-2:]
    deal = int(x["deal"])
    split = "fit" if deal <= 925499 else "probe"
    labs = x["labels"]
    for j, l in enumerate(labs):
        if l["k_step"] != 0:
            continue
        d = l["d"]
        jk = d["areas"]["jokers"]
        mask = set(l["mask_true"])
        table = l["table"]
        sellable = sorted({int(r[1]) for k, r in enumerate(table) if int(r[0]) == ctr.SELL_JOKER and k in mask})
        buyable = {int(r[1]): k in mask for k, r in enumerate(table) if int(r[0]) == ctr.BUY and r[1] is not None}
        copier_sid, copier_key = int(l["copier_sid"]), l["copier_key"]
        sold_sid = None if l["direct"] else int(l["sold_sid"])
        pair_ok = bool(l.get("pair_valid", 1))
        full = len(jk) >= int(d["game"].get("joker_slots", 5))
        typ = "direct" if sold_sid is None else ("sale_full" if full else "sale_free")
        p = ctr.paths(d, sellable, buyable, False, False)
        for o in p.offers:
            if str(o.get("reason", "")).startswith("preflight"):
                cnt[(copier_key, "preflight_refusal")] += 1
        rec = [t for t in p.trades if same(t, copier_sid, sold_sid)]
        t1, info = ctr.choose(d, p.trades, "AO1")
        cnt[(copier_key, "scorer_fail")] += int(info.get("k_scorer_fail", 0))
        if SANITY and nf % SANITY == 0:
            t2, _ = ctr.choose(d, p.trades, "AO2")
            cnt[(copier_key, "sanity_n")] += 1
            cnt[(copier_key, "sanity_ao2_reproduces")] += same(t2, copier_sid, sold_sid)
        ks = klog.get((lin, deal, copier_sid), [])
        ke = ks[0] if len(ks) == 1 else None
        cnt[(copier_key, "klog_matched")] += ke is not None
        ntr_ok = ke is not None and int(ke["n_trades"]) == len(p.trades)
        cnt[(copier_key, "n_trades_equal")] += ntr_ok
        live = bool(rec) and live_ao1(rec[0].post, copier_sid)
        ets = None if ke is None else str(ke.get("exit_target_sid", "-"))   # "-": no AO2 target at the exit
        same_tgt = bool(rec) and ets not in (None, "-", "") and target_ao1(rec[0].post, copier_sid) == int(ets)
        s1 = same(t1, copier_sid, sold_sid)
        for key in [(copier_key, split, "pair_valid" if pair_ok else "pair_invalid"),
                    (copier_key, lin, split, typ, "pair_valid" if pair_ok else "pair_invalid")]:
            cnt[key + ("n",)] += 1
            cnt[key + ("recorded_in_candidates",)] += bool(rec)
            cnt[key + ("ao1_same_trade",)] += s1
            cnt[key + ("recorded_live_ao1",)] += live
            cnt[key + ("live_and_same",)] += bool(live and s1)
            cnt[key + ("live_same_trade_same_target",)] += bool(live and s1 and same_tgt)
            cnt[key + ("single_candidate",)] += len(p.trades) == 1
        listing.append({"file": os.path.relpath(f, root), "label_index": j, "lineage": lin, "deal": deal,
                        "split": split, "type": typ, "copier": copier_key, "pair_valid": pair_ok,
                        "n_candidates": len(p.trades), "recorded_in": bool(rec), "ao1_same": s1, "live": live,
                        "same_target": same_tgt, "n_trades_equal": ntr_ok})
for k in sorted(cnt):
    print(k, cnt[k])
n_all = sum(v for k, v in cnt.items() if len(k) == 4 and k[3] == "n")
assert cnt[("j_blueprint", "n_trades_equal")] + cnt[("j_brainstorm", "n_trades_equal")] == n_all, "candidate count != k_log n_trades"
assert sum(v for k, v in cnt.items() if len(k) == 4 and k[3] == "recorded_in_candidates") == n_all, "recorded trade missing"
print("HARD CHECKS PASSED", n_all)
json.dump(listing, open(os.environ.get("AO1_LIST", os.devnull), "w"), indent=0)
