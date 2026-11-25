"""SUPERSEDED by ao1_k_rerank.py (council r2, Sol objection 1: alt_sales are action-table rows, not held indices).
AO1-carry check 2 (council r1, Sol objection 1): would K pick the same sale if it ranked trades in AO1's order?

Read-only. For every sale-funded copier trade in the Kk side files (pair_valid sale labels), rebuild K's candidate
trades for the same copier offer from the saved pre-sale state (the recorded sale plus `alt_sales`), rank them with K's
own `choose` under "AO1" (AO v1's target at every ante; the recorded sale is K's AO2 choice by construction, so AO2
is not re-ranked: decide_v2 costs about 0.6 s per board), and report agreement, plus whether the bought copier is live under AO1 after each choice.
Usage: python -I ao1_sale_rerank.py <repo>/scripts <stage B out>
"""
import collections, glob, gzip, json, os, sys
sys.path.insert(0, sys.argv[1])
import copier_trade_rule as ctr
import joker_order_rule as jor
import replacement_rule as rr

root = sys.argv[2]
SANITY = int(sys.argv[3]) if len(sys.argv) > 3 else 0   # every SANITY-th file gets the AO2 re-rank


def ao1_order(post, family):
    if family == "AO1":
        return rr.ao_order(post)[0]
    return ORIG(post, family)


ORIG = ctr.family_order
ctr.family_order = ao1_order


def live_ao1(post, sid):
    jk = post["areas"]["jokers"]
    ctx = jor.board_ctx(post)
    board = [jor.classify(c, ctx) for c in jk]
    order = board if jor.noop_reason(board) else [board[i] for i in jor.target(board).perm]
    keys, sids = [j.key for j in order], [j.sid for j in order]
    t = jor.assignment(keys, sids).get(int(sid))
    return t is not None and dict(zip(sids, keys))[t] in jor.COMPAT


cnt = collections.Counter()


def _count(key, trades, t1, sold, l):
    cnt[key + ("n",)] += 1
    cnt[key + ("ao1_same_sale",)] += bool(t1 and t1.sale == sold)
    rec_live = live_ao1(next(t for t in trades if t.sale == sold).post, l["copier_sid"])
    cnt[key + ("recorded_live_ao1",)] += rec_live
    cnt[key + ("recorded_live_and_same",)] += bool(rec_live and t1 and t1.sale == sold)
    cnt[key + ("ao1_choice_live_ao1",)] += bool(t1 and live_ao1(t1.post, l["copier_sid"]))
    cnt[key + ("one_candidate",)] += len(trades) == 1

files = sorted(glob.glob(os.path.join(root, "KkAO2_*", "side", "*", "*.json.gz")))
for nf, f in enumerate(files):
    if nf % 200 == 0:
        print("progress", nf, len(files), file=sys.stderr, flush=True)
    x = json.load(gzip.open(f))
    lin = f.split("/")[-2].split("+")[0][-2:]
    split = "fit" if int(x["deal"]) <= 925499 else "probe"
    for l in x["labels"]:
        if l["kind"] != "sale" or not l.get("pair_valid"):
            continue
        d = l["d"]
        jk = d["areas"]["jokers"]
        sold = next(i for i, j in enumerate(jk) if int(j["sort_id"]) == int(l["sold_sid"]))
        dollars = int(d["game"]["dollars"])
        cost0 = next(ctr.ohr.cost_of(c) for c in d["areas"]["shop_jokers"] if int(c["sort_id"]) == int(l["copier_sid"]))
        cands = sorted(i for i in set(l["alt_sales"]) | {sold} if i < len(jk)
                       and rr.CLASS_OF.get(rr.key_of(jk[i])) in ctr.SALE_CLASSES and not ctr.ohr.is_eternal(jk[i])
                       and not ctr.ohr.is_negative(jk[i]) and rr.key_of(jk[i]) not in ctr.COPIERS
                       and dollars + ctr.ohr.sell_value(jk[i]) >= cost0)   # K's own sale filter (paths)
        cnt[(l["copier_key"], "sold_passes_filter")] += sold in cands
        cands = sorted(set(cands) | {sold})
        slot = next(k for k, c in enumerate(d["areas"]["shop_jokers"]) if int(c["sort_id"]) == int(l["copier_sid"]))
        cost = next(ctr.ohr.cost_of(c) for c in d["areas"]["shop_jokers"] if int(c["sort_id"]) == int(l["copier_sid"]))
        trades = []
        for i in cands:
            try:
                trades.append(ctr.Trade(slot, int(l["copier_sid"]), l["copier_key"], cost, i, int(jk[i]["sort_id"]),
                                        rr.key_of(jk[i]), ctr.ohr.sell_value(jk[i]), ctr._post(d, i, int(l["copier_sid"]))))
            except Exception:
                cnt[(l["copier_key"], "preflight_fail")] += 1
        t1, _ = ctr.choose(d, trades, "AO1")
        if SANITY and nf % SANITY == 0:                  # AO2 sanity on a sample: K's recorded choice reproduced?
            t2, _ = ctr.choose(d, trades, "AO2")
            cnt[(l["copier_key"], "sanity_n")] += 1
            cnt[(l["copier_key"], "sanity_ao2_reproduces")] += bool(t2 and t2.sale == sold)
        typ = "sale_full" if len(jk) >= 5 else "sale_free"
        for key in [(l["copier_key"], split), (l["copier_key"], lin, split, typ)]:
            _count(key, trades, t1, sold, l)
for k in sorted(cnt):
    print(k, cnt[k])
