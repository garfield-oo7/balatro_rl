"""Fix brief F item 1: which fields the Round 32 rules read are absent from the Rust capture. Over every accepted game
of the production copy (files checked against the sums), each field the rules or the driver read, from a decision
row, a card brief or a public state, is tallied by its distinct values. A field the snapshot does not carry shows as
one constant: blank, None or the capture's default (`.get(k, 0)`, `or ""`). The derived card set (`load_game`) is
tallied by location, `unknown` included.

Usage: field_audit.py OUT SUMS AUDIT.json"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[4] / "scripts"))

import preview  # noqa: E402
import round32_rules as R  # noqa: E402

ROW = ("kind", "phase", "visit", "step", "order", "ante", "blind_on_deck", "blinds_beaten", "dollars", "interest_cap",
       "interest_amount", "interest_now", "interest_next_cashout", "reroll_cost", "free_rerolls", "joker_slots",
       "jokers_held", "consumable_slots", "consumables_held", "next_blind", "next_cell", "scripted_exclusions",
       "wrapper_mask", "net_mask", "base_mask")
BRIEF = ("key", "set", "cost", "sell_cost", "edition", "seal", "stickers", "rank", "suit", "slot", "area")
TARGETING = ("type_mask", "entity_masks", "card_mask", "forced_card", "min_select", "max_select")
INFO = ("i", "key", "needs", "min", "max", "error")
RESOLVED = ("type", "rule", "entity_sid", "card_sids")
PACK = ("kind", "choices_remaining", "return_phase", "dealt")
STATE_CARD = ("center", "base.id", "base.suit", "base.value", "edition", "seal")


def _v(x):
    if isinstance(x, (dict, list)):
        return "<%s len %d>" % (type(x).__name__, len(x)) if x else repr(x)
    return repr(x)


def main(argv) -> int:
    out, sums, dest = Path(argv[0]).expanduser(), Path(argv[1]).expanduser(), Path(argv[2])
    acc = preview.accepted(out, sums)
    t: dict[str, Counter] = defaultdict(Counter)
    for k, g0 in sorted(acc.items()):
        g = R.load_game(g0.line, g0.capture_dir, {})
        rec = g["records"]
        for r in rec["decisions"]:
            for f in ROW:
                t[f"row.{f}"][_v(r.get(f, "<absent>"))] += 1
            for f in TARGETING:
                t[f"row.targeting.{f}"][_v((r.get("targeting") or {}).get(f, "<absent>"))] += 1
            for area in ("consumables", "pack_cards"):
                for x in (r.get("targeting") or {}).get(area) or []:
                    for f in INFO:
                        t[f"row.targeting.{area}[].{f}"][_v(x.get(f, "<absent>"))] += 1
            for f in RESOLVED:
                t[f"row.resolved.{f}"][_v((r.get("resolved") or {}).get(f, "<absent>")) if r.get("resolved") else "<no resolved>"] += 1
            if r.get("pack"):
                for f in PACK:
                    t[f"row.pack.{f}"][_v(r["pack"].get(f, "<absent>"))] += 1
            for loc, cards in (("board", r.get("board")), ("consumables", r.get("consumables")), ("shelf", r.get("shelf")),
                               ("pack.contents", (r.get("pack") or {}).get("contents")),
                               ("pack.dealt_hand", (r.get("pack") or {}).get("dealt_hand"))):
                for c in cards or []:
                    for f in BRIEF:
                        if f in ("slot", "area") and loc != "shelf":
                            continue
                        v = c.get(f, "<absent>")
                        t[f"brief.{loc}.{f}"][v if f in ("set",) else _v(v) if f != "key" else ("<blank>" if not v else "<key>")] += 1
            st = g["states"].get(r["row"]) or {}
            for h, d in (st.get("hands") or {}).items():
                t["state.hands.played"][_v(d.get("played", "<absent>")) if d.get("played") in (None, "<absent>") else "<int>"] += 1
                t["state.hands.level"][_v(d.get("level", "<absent>")) if d.get("level") is None else "<int>"] += 1
            for c in R.pool(st):
                b = c.get("base") or {}
                for f in STATE_CARD:
                    v = b.get(f[5:], "<absent>") if f.startswith("base.") else c.get(f, "<absent>")
                    t[f"state.pool.{f}"][_v(v) if f in ("edition", "seal") or v in (None, "", "<absent>") else "<value>"] += 1
        for s in rec.get("shelves") or []:
            for c in s.get("offers") or []:
                t["brief.shelves.offers.set"][c["set"]] += 1
        for o in rec.get("offers") or []:
            t["brief.offers.set"][o["set"]] += 1
            t["brief.offers.fate"][o.get("fate")] += 1
    res = {"games": len(acc), "fields": {f: dict(c.most_common(12)) | {"<distinct>": len(c), "<total>": sum(c.values())}
                                         for f, c in sorted(t.items())}}
    dest.write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({"written": str(dest), "games": len(acc)}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
