"""Compare two record_steps.py recordings step by step (plan.md 3.1, amendment 10; hardened in round 2 for Sol build r1
finding 4).

A is the reference (Python route), B the candidate (native, or the other wheel). Records are matched by (game k, step t).

PASS needs every check below; each failure is counted in `diff_fields` and named in `first_diff` or `integrity`:
* integrity, on each side separately: format 2 header; no duplicate (k,t) record, game-seed record or exception record;
  every game's steps contiguous from t=0; each game ends in a terminal record (term or trunc) or an exception record at
  T+1, and nothing follows it; one game-seed record per game; every record non-empty with every required field
  present; the footer `{"end": true, "games": N}` present and N equal to the number of games recorded; in chain mode
  N = ngames * chain from the header; in --seq mode one sequence record per sequence (ngames);
* headers: env, driver, seed0, ngames, chain, prefix, factory, index, max_steps, dead_prob, reuse, seq, search_max;
* per step: every observation key's hash (and the raw bytes where both have them), mask, table hash, action, reward repr,
  term, trunc, typed info, the reset seed (t=0), the carried state before (`ws_pre`) and after (`ws`) the step;
* per game: the resolved game seed; the exception (step, action, type and message, ws_pre, ws after it);
* per sequence (--seq): the sequence record (games, seeds, where the RNG was consumed).
One exclusion, by construction: three fields of `ws_pre` at the first reset of a recording (k=0, t=0), the constructor's
state before any reset, which no reset or step reads: `np_rng` (OS entropy on both routes), `game_seed` (no game yet:
Python raises "call reset() first", native ""), `rw[1]` only (RunWrapper.__init__ sets `_max_ante = 1`, the native
default is 0; `reset` overwrites it before any read). Their values are written into the result (`pre_first_excluded`). `--skip` fields and both headers' provenance are written into the result JSON.

--corrupt MODE applies one deliberate change in memory (negative control: the comparison must fail):
  obs_bit obs_key mask table info reward term seed exc rng (round 1), and round 2: reset_seed ws_pre oc trunc_both
  trunc_tail missing_both bool_int exc_action dup. `--inject-exc` (positive control) replaces one game's last step by
  the same exception record on both sides: that alone must PASS; exc_action adds a changed action on B.
Usage: compare_steps.py A.jsonl.gz B.jsonl.gz [--corrupt MODE] [--inject-exc] [--skip f1,f2] [--json OUT]"""
from __future__ import annotations

import argparse
import base64
import collections
import gzip
import hashlib
import json

import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("a")
ap.add_argument("b")
ap.add_argument("--corrupt", default=None)
ap.add_argument("--inject-exc", action="store_true")
ap.add_argument("--skip", default="", help="comma list of per-step fields not compared (written into the result)")
ap.add_argument("--json", default=None)
args = ap.parse_args()

REQUIRED = ("k", "t", "seed", "a", "obs", "mask", "table_h", "r", "term", "trunc", "info", "ws_pre", "ws")
FIELDS = ("seed", "a", "mask", "table_h", "r", "term", "trunc", "info", "ws_pre", "ws")
HEADER_KEYS = ("env", "driver", "seed0", "ngames", "chain", "prefix", "factory", "index", "max_steps", "dead_prob", "reuse",
               "seq", "search_max")


class Rec:
    def __init__(self, path, lines=None):
        self.path = path
        self.head = None
        self.steps: dict = {}
        self.seeds: dict = {}
        self.excs: dict = {}
        self.seqs: dict = {}
        self.footer = None
        self.problems: list = []
        self.after_footer = 0
        for line in (lines if lines is not None else gzip.open(path, "rt")):
            r = json.loads(line)
            if self.footer is not None:
                self.after_footer += 1
            if "header" in r:
                if self.head is not None:
                    self.problems.append("two headers")
                self.head = r
            elif "end" in r:
                self.footer = r
            elif "seq" in r:
                self._put(self.seqs, r["seq"], r, "duplicate seq record")
            elif "exc" in r:
                self._put(self.excs, r["k"], r, "duplicate exception record")
            elif "game_seed" in r:
                self._put(self.seeds, r["k"], r["game_seed"], "duplicate game_seed record")
            else:
                self._put(self.steps, (r.get("k"), r.get("t")), r, "duplicate (k,t) record")

    def _put(self, d, key, v, what):
        if key in d:
            self.problems.append(f"{what} {key}")
        else:
            d[key] = v


def dup_lines(path):
    """--corrupt dup: B's file with one step line repeated verbatim (round 1 silently kept the last copy)."""
    lines = list(gzip.open(path, "rt"))
    steps = [i for i, l in enumerate(lines) if l.startswith('{"k"') and '"obs"' in l]
    i = steps[len(steps) // 2]
    return lines[:i + 1] + [lines[i]] + lines[i + 1:]


A, B = Rec(args.a), Rec(args.b, dup_lines(args.b) if args.corrupt == "dup" else None)


# ---------------------------------------------------------------- controls
def corrupt(mode):
    keys = sorted(B.steps)
    tgt = B.steps[keys[len(keys) // 2]]
    if mode == "obs_bit":
        raw_keys = [k for k in keys if "raw" in B.steps[k]]
        tgt = B.steps[raw_keys[len(raw_keys) // 2]]
        key = "global"
        dt, shape, b64 = tgt["raw"][key]
        arr = bytearray(base64.b64decode(b64))
        arr[37] ^= 1
        tgt["raw"][key] = [dt, shape, base64.b64encode(bytes(arr)).decode()]
        a = np.frombuffer(bytes(arr), dtype=np.dtype(dt)).reshape(shape)
        tgt["obs"][key] = hashlib.sha256(f"{key}|{a.dtype.str}|{a.shape}|".encode() + a.tobytes()).hexdigest()
    elif mode == "obs_key":
        tgt["obs"][sorted(tgt["obs"])[3]] = "0" * 64
    elif mode == "mask":
        tgt["mask"] = "0" * 64
    elif mode == "table":
        tgt["table_h"] = "0" * 64
    elif mode == "info":
        tgt["info"]["__corrupt__"] = 1
    elif mode == "reward":
        tgt["r"] = repr(float(tgt["r"] or 0) + 1e-12)
    elif mode == "term":
        tgt["term"] = not tgt["term"]
    elif mode == "seed":
        k0 = sorted(B.seeds)[len(B.seeds) // 2]
        B.seeds[k0] = str(B.seeds[k0]) + "x"
    elif mode == "reset_seed":
        t0 = [k for k in keys if k[1] == 0 and isinstance(B.steps[k]["seed"], int)]
        B.steps[t0[len(t0) // 2]]["seed"] += 1
    elif mode == "rng":
        tgt["ws"]["np_rng"][3] = int(tgt["ws"]["np_rng"][3]) ^ 1
    elif mode == "ws_pre":
        tgt["ws_pre"]["ep_blinds"] = (tgt["ws_pre"]["ep_blinds"] or 0) + 1
    elif mode == "oc":
        tgt["ws"]["oc"]["rr_read"] = {"__bool__": not tgt["ws"]["oc"]["rr_read"]["__bool__"]}
    elif mode == "exc":
        B.excs[keys[0][0]] = {"k": keys[0][0], "t": 1, "a": 0, "exc": ["RuntimeError", "corrupt"], "ws_pre": {}, "ws": {}}
    elif mode == "trunc_both":         # the same game loses its last record on both sides
        k = keys[len(keys) // 2][0]
        for R in (A, B):
            last = max(t for kk, t in R.steps if kk == k)
            del R.steps[(k, last)]
    elif mode == "trunc_tail":         # both recordings stop early: the last game and the footer are gone
        k = max(kk for kk, _ in keys)
        for R in (A, B):
            for key in [x for x in R.steps if x[0] == k]:
                del R.steps[key]
            R.seeds.pop(k, None)
            R.excs.pop(k, None)
            R.footer = None
    elif mode == "missing_both":       # a required field absent on both sides
        key = keys[len(keys) // 2]
        for R in (A, B):
            del R.steps[key]["ws"]
    elif mode == "bool_int":           # a typed bool in info becomes the int 1 / 0
        for key in keys[len(keys) // 2:] + keys:
            info = B.steps[key]["info"]
            hit = [f for f, v in info.items() if isinstance(v, dict) and set(v) == {"__bool__"}]
            if hit:
                info[hit[0]] = int(info[hit[0]]["__bool__"])
                break
        else:
            raise SystemExit("no bool in info to swap")
    elif mode == "exc_action":
        inject_exc()
        k = sorted(B.excs)[0]
        B.excs[k]["a"] = int(B.excs[k]["a"]) + 1
    elif mode == "dup":
        pass                           # applied at load (dup_lines)
    else:
        raise SystemExit(f"unknown corruption {mode}")


def inject_exc():
    """Positive control helper: replace one game's terminal record by an exception record, identically on both sides."""
    keys = sorted(A.steps)
    k = keys[len(keys) // 3][0]
    for R in (A, B):
        last = max(t for kk, t in R.steps if kk == k)
        r = R.steps.pop((k, last))
        R.excs[k] = {"k": k, "t": last, "a": r["a"], "exc": ["IllegalActionError", "injected"], "ws_pre": r["ws_pre"],
                     "ws": r["ws_pre"]}


if args.inject_exc and args.corrupt != "exc_action":
    inject_exc()
if args.corrupt:
    corrupt(args.corrupt)


# ---------------------------------------------------------------- integrity (each side on its own)
def integrity(R: Rec) -> list:
    p = list(R.problems)
    h = R.head
    if h is None:
        return p + ["no header"]
    if h.get("format") != 2:
        p.append(f"format {h.get('format', 1)} (format-1 recordings must be re-recorded)")
    if R.after_footer:
        p.append(f"{R.after_footer} lines after the footer")
    if not R.steps:
        p.append("no step records")
    games = sorted({k for k, _ in R.steps} | set(R.excs) | set(R.seeds))
    if games != list(range(len(games))):
        p.append(f"games not contiguous from 0 ({len(games)} games, max {games[-1] if games else None})")
    for k in games:
        ts = sorted(t for kk, t in R.steps if kk == k)
        if not ts or ts != list(range(len(ts))):
            p.append(f"game {k}: steps not contiguous from 0")
            continue
        last = R.steps[(k, ts[-1])]
        exc = R.excs.get(k)
        if exc is not None:
            if exc.get("t") != ts[-1] + 1 or last.get("term") or last.get("trunc"):
                p.append(f"game {k}: exception record at t={exc.get('t')} after step {ts[-1]} (term/trunc {last.get('term')}/{last.get('trunc')})")
            for fld in ("a", "exc", "ws_pre", "ws"):
                if fld not in exc:
                    p.append(f"game {k}: exception record without {fld}")
        elif not (last.get("term") or last.get("trunc")):
            p.append(f"game {k}: ends at t={ts[-1]} without term/trunc or an exception")
        for t in ts[:-1]:
            if R.steps[(k, t)].get("term") or R.steps[(k, t)].get("trunc"):
                p.append(f"game {k}: record after the episode ended at t={t}")
                break
        if k not in R.seeds:
            p.append(f"game {k}: no game_seed record")
    for key, r in R.steps.items():
        miss = [f for f in REQUIRED if f not in r]
        if miss:
            p.append(f"record {key}: missing {miss}")
        elif not r["obs"] or not r["mask"] or not r["table_h"] or not isinstance(r["ws"], dict) or not r["ws"]:
            p.append(f"record {key}: empty obs/mask/table/ws")
    if R.footer is None:
        p.append("no footer (incomplete recording)")
    elif R.footer.get("games") != len(games):
        p.append(f"footer says {R.footer.get('games')} games, {len(games)} recorded")
    hd = h.get("header", {})
    if hd.get("seq"):
        if sorted(R.seqs) != list(range(hd.get("ngames", -1))):
            p.append(f"{len(R.seqs)} sequence records, header ngames {hd.get('ngames')}")
        covered = sorted(g for s in R.seqs.values() for g in s["games"])
        if covered != games:
            p.append("sequence records do not cover the games exactly")
    elif hd.get("ngames") is not None and len(games) != hd["ngames"] * hd.get("chain", 1):
        p.append(f"{len(games)} games, header expects {hd['ngames'] * hd.get('chain', 1)}")
    return p


integ = {"A": integrity(A), "B": integrity(B)}
diff_fields = collections.Counter()
for side, probs in integ.items():
    if probs:
        diff_fields["integrity_" + side] += len(probs)

hdr_diff = {}
ha, hb = (A.head or {}).get("header", {}), (B.head or {}).get("header", {})
for key in HEADER_KEYS:
    if ha.get(key) != hb.get(key):
        hdr_diff[key] = [ha.get(key), hb.get(key)]
if hdr_diff:
    diff_fields["header"] += len(hdr_diff)

SKIP = set(filter(None, args.skip.split(",")))
PRE_FIRST_EXCLUDED = ("np_rng", "game_seed")   # and rw[1] (RunWrapper._max_ante) only


def _drop_rw1(v):
    return v[:1] + v[2:] if isinstance(v, list) and len(v) == 6 else v
excluded_pre_first = None
first: dict = {}
n_cmp = 0
for key in sorted(set(A.steps) | set(B.steps), key=lambda x: (x[0] if x[0] is not None else -1, x[1] if x[1] is not None else -1)):
    k, t = key
    ra, rb = A.steps.get(key), B.steps.get(key)
    if ra is None or rb is None:
        fld = "missing_in_" + ("A" if ra is None else "B")
        diff_fields[fld] += 1
        first.setdefault(k, {"t": t, "field": fld})
        continue
    n_cmp += 1
    bad = []
    oa, ob = ra.get("obs") or {}, rb.get("obs") or {}
    for ok in sorted(set(oa) | set(ob)):
        if ok not in oa or ok not in ob or oa[ok] != ob[ok]:
            bad.append("obs." + ok)
    if "raw" in ra and "raw" in rb:
        for ok in sorted(set(ra["raw"]) | set(rb["raw"])):
            if ra["raw"].get(ok) != rb["raw"].get(ok):
                bad.append("raw." + ok)
    for fld in FIELDS:
        if fld in SKIP:
            continue
        if fld not in ra or fld not in rb:
            bad.append("missing." + fld)
            continue
        va, vb = ra[fld], rb[fld]
        if fld == "ws_pre" and key == (0, 0) and isinstance(va, dict) and isinstance(vb, dict):
            # the constructor's state, before any reset (PRE_FIRST_EXCLUDED); the values go into the result
            excluded_pre_first = {x: [va.get(x), vb.get(x)] for x in PRE_FIRST_EXCLUDED}
            excluded_pre_first["rw[1]"] = [(va.get("rw") or [None, None])[1], (vb.get("rw") or [None, None])[1]]
            va = {x: (_drop_rw1(y) if x == "rw" else y) for x, y in va.items() if x not in PRE_FIRST_EXCLUDED}
            vb = {x: (_drop_rw1(y) if x == "rw" else y) for x, y in vb.items() if x not in PRE_FIRST_EXCLUDED}
        if va != vb:
            bad.append(fld)
            if fld in ("ws", "ws_pre") and isinstance(va, dict) and isinstance(vb, dict):
                bad.extend(f"{fld}.{x}" for x in sorted(set(va) | set(vb)) if va.get(x) != vb.get(x))
    for b_ in bad:
        diff_fields[b_] += 1
    if bad and k not in first:
        d = {"t": t, "field": bad}
        for x in bad:
            if x.startswith(("ws.", "ws_pre.")):
                f0, f1 = x.split(".", 1)
                d.setdefault("values", {})[x] = [ra[f0].get(f1), rb[f0].get(f1)]
        first[k] = d
for k in sorted(set(A.seeds) | set(B.seeds)):
    if A.seeds.get(k) != B.seeds.get(k):
        diff_fields["game_seed"] += 1
        first.setdefault(k, {"t": 0, "field": "game_seed", "a": A.seeds.get(k), "b": B.seeds.get(k)})
for k in sorted(set(A.excs) | set(B.excs)):
    ea, eb = A.excs.get(k) or {}, B.excs.get(k) or {}
    bad = [f for f in ("t", "a", "exc", "ws_pre", "ws") if f not in ea or f not in eb or ea[f] != eb[f]]
    if bad:
        diff_fields["exception"] += 1
        first.setdefault(k, {"t": (ea or eb).get("t"), "field": ["exception." + f for f in bad],
                             "a": [ea.get("a"), ea.get("exc")], "b": [eb.get("a"), eb.get("exc")]})
for c in sorted(set(A.seqs) | set(B.seqs)):
    if A.seqs.get(c) != B.seqs.get(c):
        diff_fields["seq_record"] += 1

classes = collections.Counter()
for r in A.steps.values():
    f = r.get("flags") or {}
    if f.get("facedown"):
        classes["facedown_in_play"] += 1
    if f.get("det") is False:
        classes["nondeterministic_board"] += 1
    if f.get("discard_drawn"):
        classes["discard_menu_drawn"] += 1
    if f.get("subsample"):
        classes["subsample"] += 1
    if f.get("blind") in ("bl_hook", "bl_final_bell", "bl_tooth"):
        classes[f["blind"]] += 1
    if f.get("shop"):
        classes["shop_phase"] += 1
    info = r.get("info") or {}
    if "run/dead_end" in info:
        classes["dead_end"] += 1
    if "not_ported" in info:
        classes["not_ported"] += 1
    if r.get("term") and r.get("trunc"):
        classes["term_and_trunc"] += 1
    if r.get("t") == 0 and isinstance(r.get("seed"), int):
        classes["seeded_resets"] += 1
    elif r.get("t") == 0:
        classes["unseeded_resets"] += 1
    ws = r.get("ws") or {}
    if isinstance(ws.get("over_cap"), list) and (ws["over_cap"][0] or ws["over_cap"][1]):
        classes["over_cap_nonzero_steps"] += 1
classes["exceptions"] = len(A.excs)
seq_summary = None
if A.seqs:
    at = [s["consumed_at"] for s in A.seqs.values()]
    seq_summary = {"sequences": len(at), "rng_consumed": sum(x is not None for x in at),
                   "consumed_at": at, "not_consumed_within_cap": [c for c, s in sorted(A.seqs.items()) if s["consumed_at"] is None]}

ok = not first and not any(integ.values()) and not hdr_diff and not any(diff_fields.values())
res = {"a": args.a, "b": args.b, "route_a": (A.head or {}).get("route"), "route_b": (B.head or {}).get("route"),
       "corrupt": args.corrupt, "inject_exc": args.inject_exc, "skip": sorted(SKIP), "format": [(A.head or {}).get("format"), (B.head or {}).get("format")],
       "steps_compared": n_cmp, "games": [len({k for k, _ in A.steps}), len({k for k, _ in B.steps})],
       "games_differing": len(first), "integrity": {s: v[:30] for s, v in integ.items()}, "header_diff": hdr_diff,
       "diff_fields": dict(diff_fields), "first_diff": {str(k): v for k, v in sorted(first.items())[:50]},
       "classes": dict(classes), "sequences": seq_summary, "pre_first_excluded": excluded_pre_first,
       "header_a": ha, "header_b": hb,
       "provenance_a": (A.head or {}).get("provenance"), "provenance_b": (B.head or {}).get("provenance"),
       "PASS": ok}
print(json.dumps({k: v for k, v in res.items() if not k.startswith(("provenance", "header_"))}, indent=1))
if args.json:
    json.dump(res, open(args.json, "w"), indent=1)
raise SystemExit(0 if ok else 1)
