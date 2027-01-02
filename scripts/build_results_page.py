"""Build site/results_dashboard.html, a self-contained results page, from the CSVs in data/.

Re-run after every experiment:
    .balatro/bin/python scripts/build_results_page.py
The page embeds the data and draws its own SVG charts, so it works as a local file.
"""
from __future__ import annotations

import csv
import json
from collections.abc import Iterable
from datetime import date
from itertools import zip_longest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA, OUT = ROOT / "data", ROOT / "site" / "results_dashboard.html"


def read(name: str) -> list[dict]:
    with open(DATA / name, newline="") as f:
        return list(csv.DictReader(f))


RECORD = "ca0c061"      # jackdaw version the cards after the upgrade cards were measured on (entries 22-36)
UPGRADES = [("e66de78", "ca0c061"), ("ca0c061", "42404f6")]   # simulator moves, each replayed by scripts/reevaluate.py


def version_summary(version: str) -> str:
    """eval_summary.csv of a version, relative to data/: e66de78's is the top-level file."""
    return "eval_summary.csv" if version == "e66de78" else f"jackdaw_{version}/eval_summary.csv"


def upgrade_table(old_version: str, new_version: str) -> str:
    """Rows of one simulator-upgrade card: each agent on the old version and on the new one, paired by agent and mode."""
    if not (DATA / version_summary(new_version)).exists():
        return "<tr><td colspan=5>not re-evaluated yet</td></tr>"
    old = {(r["agent"], r["mode"]): r for r in read(version_summary(old_version))}
    rows = []
    for r in read(version_summary(new_version)):
        o = old.get((r["agent"], r["mode"]))
        if o is None:
            continue
        d = float(r["mean_blinds"]) - float(o["mean_blinds"])
        label = r["agent"] + ("" if r["mode"] in ("greedy", "n/a") else f" ({r['mode']})")
        rows.append(f"<tr><td>{label}</td><td class=num>{float(o['mean_blinds']):.2f} ± {float(o['blinds_ci95']):.2f}</td>"
                    f"<td class=num>{float(r['mean_blinds']):.2f} ± {float(r['blinds_ci95']):.2f}</td><td class=num>{d:+.2f}</td>"
                    f"<td class=num>{r['max_blinds']}</td></tr>")
    return "\n".join(rows)


def paired_vs_run07() -> list[dict]:
    """Each model + shop C minus its run07_sJ + shop C partner per panel seed (J = ((K - 1) mod 3) + 1, the
    pre-registered pairing of entries 27, 31 and 32), mean and 95% CI, from jackdaw_<RECORD>/per_seed.csv (measured there)."""
    import math
    import re
    import statistics as st
    path = DATA / f"jackdaw_{RECORD}" / "per_seed.csv"
    if not path.exists():
        return []
    blinds: dict[str, dict[int, int]] = {}
    for r in csv.DictReader(open(path)):
        blinds.setdefault(r["agent"], {})[int(r["seed"])] = int(r["blinds"])
    groups = (("run08", "run08: shop C in training", "other"), ("run09m", "run09 arm B: menu starts at 6", "other"),
              ("run09", "run09 arm A: 256x256 ReLU, lr 1e-4", "other"), ("run10", "run10: scored discards", "run10"),
              ("teacher01bc", "teacher01: cloned from the lookahead (20 epochs)", "clone"),
              ("teacher01bca", "teacher01 amendment 1: lr 3e-3, best epoch", "clone"),
              ("slot01", "slot01: per-slot scoring head, cloned", "clone"),
              ("slot01both", "slot01 readout 6: both recorded batches", "clone"),
              ("gapw01", "gapw01: slot01 plus a gap-weighted kind loss, cloned", "clone"),
              ("ft01", "ft01: PPO fine-tune of the gapw01 clones, 1M steps", "other", "@1M"))
    out = []
    for run, recipe, role, *tag in groups:          # tag: the checkpoint a recipe is judged at (ft01: @1M)
        tag = re.escape(tag[0]) if tag else ""
        for agent in sorted(a for a in blinds if re.fullmatch(rf"{run}_s\d+{tag}\+shopC", a)):
            k = int(agent.split("_s")[1].split("+")[0].split("@")[0])
            out.append(dict(recipe=recipe, role=role, model=agent.split("+")[0], partner=f"run07_s{(k - 1) % 3 + 1}"))
    out += [dict(recipe="lookahead player (scripted, entry 30)", role="lookahead", model="lookahead", partner=f"run07_s{j}") for j in (1, 2, 3)]
    rows = []
    for o in out:
        a = blinds.get("lookahead+shopC scripted" if o["model"] == "lookahead" else o["model"] + "+shopC", {})
        b = blinds.get(o["partner"] + "+shopC", {})
        seeds = sorted(set(a) & set(b))
        if len(seeds) < 2:
            continue
        d = [a[x] - b[x] for x in seeds]
        rows.append({**o, "n": len(d), "mean": round(st.mean(d), 3), "ci": round(1.96 * st.stdev(d) / math.sqrt(len(d)), 3),
                     "blinds": round(st.mean(a[x] for x in seeds), 2)})
    return rows


def paired_table(rows: list[dict]) -> str:
    return "\n".join(f"<tr><td>{r['recipe']}</td><td>{r['model']}</td><td>{r['partner']} + C</td><td class=num>{r['blinds']:.2f}</td>"
                     f"<td class=num>{r['mean']:+.2f} ± {r['ci']:.2f}</td></tr>" for r in rows)


def paired_read(rows: list[dict]) -> str:
    ppo = [r for r in rows if r["role"] not in ("lookahead", "clone")]
    clones = [r for r in rows if r["role"] == "clone"]
    look = [r for r in rows if r["role"] == "lookahead"]
    if not ppo:
        return ""
    above = sum(r["mean"] - r["ci"] > 0 for r in ppo)
    below = sum(r["mean"] + r["ci"] < 0 for r in ppo)
    t = (f"Each row is one trained copy with shop C, minus the run07 copy it is paired with, on the same 300 panel seeds. "
         f"The PPO copies range from {min(r['mean'] for r in ppo):+.2f} to {max(r['mean'] for r in ppo):+.2f} blinds per run. "
         f"{above} of {len(ppo)} intervals lie wholly above zero and {below} wholly below. ")
    if look:
        t += (f"The scripted lookahead player, against the same partners, is {min(r['mean'] for r in look):+.2f} to "
              f"{max(r['mean'] for r in look):+.2f}. ")
    if clones:
        c_below = sum(r["mean"] + r["ci"] < 0 for r in clones)
        c_above = sum(r["mean"] - r["ci"] > 0 for r in clones)
        t += (f"The networks cloned from the lookahead (teacher01, entry 33; slot01, entry 34; gapw01, entry 35) are "
              f"{min(r['mean'] for r in clones):+.2f} to {max(r['mean'] for r in clones):+.2f}; {c_below} of {len(clones)} intervals lie "
              f"wholly below zero and {c_above} wholly above. ")
    return t + ("No change to the PPO recipe so far has moved hand play with shop C out of run07's band, and copying the lookahead's "
                "decisions into the same network landed below it.")


SHOP_VERSION = "42404f6"     # jackdaw version the shop recipes (entries 39-42) trained and were measured on
SHOP_RECIPES = (("shop01", "shop01: shop head cloned from shop C", "entry 39", "primary"),
                ("shop01b", "shop01b: the shop head also reads the offered items", "entry 40", "primary"),
                ("shop01c", "shop01c: shop01b plus a greedy sell rule, no training", "entry 41", "primary"),
                ("shop01c3", "shop01c3: the same sell rule with ln 3 added to the sell scores", "entry 41", "primary"),
                ("shop02", "shop02: PPO on shop01b's shop head, 1M steps, hand play frozen", "entry 42", "primary"),
                ("shop02c", "shop02c: shop02 with shop01c's sell rule", "entry 42, secondary", "secondary"),
                ("shop02c3", "shop02c3: shop02 with shop01c3's sell rule", "entry 42, secondary", "secondary"))


def own_shop_vs_C() -> list[dict]:
    """Each shop recipe's copy shop0x_sK playing its own shop, minus ft01_sK@1M + shop C (the same hand player with shop C),
    paired per panel seed, from the greedy rows of jackdaw_<SHOP_VERSION>/per_seed.csv. The rule of logs/shop01_primary.py:
    mean and 1.96 sd (ddof 1) / sqrt(n) per copy; the copies-mean row averages the three copies game by game first, then
    takes the same interval over the panel seeds. A win is 24 blinds beaten."""
    import math
    import statistics as st
    path = DATA / f"jackdaw_{SHOP_VERSION}" / "per_seed.csv"
    if not path.exists():
        return []
    blinds: dict[str, dict[int, int]] = {}
    for r in csv.DictReader(open(path)):
        if r["mode"] == "greedy":
            blinds.setdefault(r["agent"], {})[int(r["seed"])] = int(r["blinds"])

    def ci(xs: list[float]) -> tuple[float, float]:
        return st.mean(xs), 1.96 * st.stdev(xs) / math.sqrt(len(xs))

    rows = []
    for run, recipe, entry, role in SHOP_RECIPES:
        copies = []
        for k in (1, 2, 3):
            own, base = blinds.get(f"{run}_s{k}"), blinds.get(f"ft01_s{k}@1M+shopC")
            if not own or not base:
                continue
            seeds = sorted(set(own) & set(base))
            if len(seeds) < 2:
                continue
            copies.append((k, seeds, own, base))
        for k, seeds, own, base in copies:
            m, h = ci([own[s] for s in seeds])
            dm, dh = ci([own[s] - base[s] for s in seeds])
            rows.append(dict(run=run, recipe=recipe, entry=entry, role=role, model=f"{run}_s{k}", partner=f"ft01_s{k}@1M",
                             n=len(seeds), blinds=round(m, 6), blinds_ci=round(h, 6), wins=sum(own[s] >= 24 for s in seeds),
                             c_wins=sum(base[s] >= 24 for s in seeds), mean=round(dm, 6), ci=round(dh, 6)))
        if len(copies) == 3 and all(c[1] == copies[0][1] for c in copies):
            seeds = copies[0][1]
            m, h = ci([st.mean(c[2][s] for c in copies) for s in seeds])
            dm, dh = ci([st.mean(c[2][s] - c[3][s] for c in copies) for s in seeds])
            rows.append(dict(run=run, recipe=recipe, entry=entry, role=role, model=f"{run} copies-mean", partner="ft01 copies-mean",
                             n=len(seeds) * 3, blinds=round(m, 6), blinds_ci=round(h, 6),
                             wins=sum(c[2][s] >= 24 for c in copies for s in seeds),
                             c_wins=sum(c[3][s] >= 24 for c in copies for s in seeds), mean=round(dm, 6), ci=round(dh, 6), copies=True))
    return rows


def own_shop_table(rows: list[dict]) -> str:
    out = []
    for r in rows:
        games = r["n"]
        cls = " class=best" if r.get("copies") else ""
        out.append(f"<tr{cls}><td>{r['recipe']} ({r['entry']})</td><td>{r['model']}</td><td class=num>{r['blinds']:.2f} ± {r['blinds_ci']:.2f}</td>"
                   f"<td class=num>{r['wins']} of {games} ({100 * r['wins'] / games:.1f}%)</td>"
                   f"<td class=num>{r['c_wins']} of {games}</td><td class=num>{r['mean']:+.2f} ± {r['ci']:.2f}</td></tr>")
    return "\n".join(out)


def own_shop_read(rows: list[dict]) -> str:
    cm = {r["run"]: r for r in rows if r.get("copies")}
    if not all(k in cm for k in ("shop01", "shop01b", "shop02")):
        return ""
    s1, s1b, s2 = cm["shop01"], cm["shop01b"], cm["shop02"]
    t = (f"Each row is one recipe&#39;s copy playing its own shop, minus the same hand player with shop C, game by game on the "
         f"same 300 panel seeds. Zero means the learned shop does as well as C. shop01 copied C&#39;s decisions and ends "
         f"{s1['mean']:+.2f} ± {s1['ci']:.2f} blinds per run against C. Reading the offered items (shop01b) brings it to "
         f"{s1b['mean']:+.2f} ± {s1b['ci']:.2f}")
    if "shop01c" in cm and "shop01c3" in cm:
        t += (f", and the sell rules to {cm['shop01c']['mean']:+.2f} (shop01c) and {cm['shop01c3']['mean']:+.2f} (shop01c3)")
    above = s2["mean"] - s2["ci"] > 0 and all(r["mean"] - r["ci"] <= 0 for k, r in cm.items() if k.startswith("shop01"))
    t += (f". PPO on the shop head (shop02){' is the first learned shop above C' if above else ' reads'}: "
          f"{s2['mean']:+.2f} ± {s2['ci']:.2f}, {s2['blinds']:.2f} blinds per run. ")
    sec = [cm[k] for k in ("shop02c", "shop02c3") if k in cm]
    if sec:
        small = all(abs(r["mean"] - s2["mean"]) < 0.1 for r in sec)
        t += ("Adding the sell rules to shop02 " + ("changes little: " if small else "gives ") +
              " and ".join(f"{r['run']} {r['mean']:+.2f} ± {r['ci']:.2f}" for r in sec) + ". ")
    t += (f"Wins are still rare. shop02 won {s2['wins']} of {s2['n']} games ({100 * s2['wins'] / s2['n']:.1f}%); "
          f"the same hand player with C won {s2['c_wins']}. ")
    if s2["wins"] < s2["c_wins"]:
        t += "The learned shop gets further on average, but it wins fewer games than C."
    return t


def round31_table() -> str:
    """Round 31's card table (entry 71), from data/round31_ld_980000/pairs.csv: per copy, the trigger games, LD's
    discards, saves, blinds and wins gained over the 1,000 spent deals (pairs not played are a difference of 0)."""
    rows = read("round31_ld_980000/pairs.csv")
    def line(label: str, rs: list[dict]) -> str:
        n = lambda f: sum(int(r[f]) for r in rs)                                       # noqa: E731
        trig = sum(r["kind"] == "trigger" for r in rs)
        return (f'<tr><td>{label}</td><td class=num>{trig:,}</td><td class=num>{n("ld_discards"):,}</td>'
                f'<td class=num>{n("saved")}</td><td class=num>{n("blinds_diff"):+d}</td><td class=num>{n("win_diff")}</td></tr>')
    by_deal: dict[str, int] = {}
    for r in rows:
        by_deal[r["deal"]] = by_deal.get(r["deal"], 0) + int(r["blinds_diff"])
    mean = sum(by_deal.values()) / 3 / 1000
    return ('<div class="tablewrap"><table>'
            '<tr><th>Round 31 (no training), PILOT STOP (go rule): the shop13c copies with LHF2RR78LDAOa4 (LHF2RR78AOa4 '
            'plus LD: on the last hand, when all searched plays have value zero and a score bound on the control&rsquo;s chosen '
            'play is below the chips still needed, LD can discard first and search again) against the Round 29 record of LHF2RR78AOa4 (the '
            'baseline), every cell played on obs v2, on the Mac; spent deals 980000&ndash;980999, 1,305 games replayed, '
            'the other pairs a difference of 0 by design</th>'
            '<th class=num>Trigger games</th><th class=num>LD discards</th><th class=num>Saves</th>'
            '<th class=num>Blinds gained</th><th class=num>Wins gained</th></tr>'
            + "".join(line(f"Training seed {k}", [r for r in rows if r["copy"] == str(k)]) for k in (1, 2, 3))
            + line(f"<b>All copies</b> (per deal: {mean:+.4f} blinds)", rows) +
            '</table></div>'
            '<p class="read"><b>How to read it (entry 71).</b> The first LD discard in each affected replay replaced a play '
            'that lost in its matched control. No replay lost a blind or win relative to its control. LD saved the trigger '
            'blind in 9 of 1,245 trigger games, with no Ante 8 Boss save and no extra win. A fresh test able to see a gain '
            'this small would need about 25 Mac hours (limit 16) and the go rule also needed 9 net wins, so LD is not '
            'adopted and LHF2RR78AOa4 stays the baseline. Across the 152 Ante 8 Boss trigger games, the median bound on the '
            'control&rsquo;s chosen last play was 23% of the chips still needed. The next facts pass will look for missed '
            'opportunities in the shops before the late bosses.</p>')


ROUND32_CLASSES = {"K1": "Top-hand Planet", "K2": "Celestial pack, left", "K4": "Deck-fixing Tarot",
                   "K5": "Arcana pack, left", "K7": "Standard pack, left", "K9": "Spectral pack, left",
                   "K11": "Voucher", "K12": "$25 threshold"}   # plan v4 section 4.3, the Phase 2 roster's classes


def round32_table() -> str:
    """Round 32's card table (entry 73), from data/round32_phase2_rule_table.tsv: the status and the primary reason of
    each late rule Phase 2 scored, and a count of the other rows by window and status. The effect, E and W columns stay
    out: no target cell validated, so they are unvalidated diagnostics (Sol's result review)."""
    from html import escape
    with open(DATA / "round32_phase2_rule_table.tsv", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    roster = [r for r in rows if r["window"] == "late" and r["rule"] in ROUND32_CLASSES]
    primary = lambda r: r["reason"].split(" (coverage")[0]                       # noqa: E731
    lines = "".join(f'<tr><td>{r["rule"]} ({escape(ROUND32_CLASSES[r["rule"]])})</td><td>{escape(r["status"])}</td>'
                    f'<td>{escape(primary(r))}</td></tr>' for r in roster)
    rest: dict[tuple, list[str]] = {}
    for r in rows:
        if r not in roster:
            rest.setdefault((r["window"], r["status"], primary(r)), []).append(r["rule"])
    order = {"late": 0, "mid": 1, "early": 2}
    other = "; ".join(f"{w}, {', '.join(ks)}: {escape(s)}, {escape(why)}"
                      for (w, s, why), ks in sorted(rest.items(), key=lambda kv: (order[kv[0][0]], kv[0][1])))
    return ('<div class="tablewrap"><table>'
            '<tr><th>Round 32 (no training, no agent change), a facts pass on the shop records: Phase 2 replayed the '
            'shop state where each late-window rule (next blind in Ante 7 or 8) would first have acted, with and '
            'without the rule, from the 1,655 recorded LHF2RR78AOa4 games on spent deals 980000&ndash;980999 '
            '(1,075 states, 128 draws per arm, on the Mac)</th><th>Status</th><th>Reason</th></tr>'
            + lines +
            f'<tr><td colspan=3>Other rows, inherited from Phase 1 and given no Phase 2 slots (E_max is the Phase 1 exposure ceiling): {other}.</td></tr>'
            '</table></div>'
            '<p class="read"><b>How to read it (entry 73).</b> Before Phase 2 could credit a rule with an effect in a '
            'target blind cell, the replays had to pass a validation test in that cell: the replayed clear chances had '
            'to rank the games that cleared the blind above the games that lost it (an AUC lower bound of 0.70, with '
            'missing draws counted at their worst). No cell passed. Five cells could not pass at the frozen allocation, '
            'and at the Ante 8 Boss the lower bound was 0.640. So all eight late rules scored in Phase 2 are unresolved, reason '
            '&ldquo;unvalidated horizon&rdquo;. Round 32 gives no win-rate estimate, no ranking of the rules and no '
            'eligible pilot. The rule table keeps its effect and W columns as unvalidated diagnostics, and this page '
            'leaves them out. Next: the Round 33 lever council.</p>')


def shop26c_table() -> str:
    """shop26 Stage C's card table (entry 72): the C1 contrasts from c1_readout.json (three trained copies per arm,
    descriptive) and the C2-O verdict from c2o_endpoint.json (30 copies, the pre-registered test)."""
    base = ROOT / "notes/decisions/rust_port/shop26/stageC"
    c1 = json.loads((base / "c1/readout/c1_readout.json").read_text())["blinds"]
    c2 = json.loads((base / "c2o/endpoint/c2o_endpoint.json").read_text())
    p, wins = c2["primary"], c2["descriptive"]["wins"]
    def x(v: float) -> str:
        return f"{v:+.3f}".replace("-", "&minus;")
    def c1_row(key: str, label: str) -> str:
        b = c1[key]
        lo, hi = b["ci95"]
        return (f'<tr><td>{label}</td>' + "".join(f'<td class=num>{x(b["per_lineage"][k])}</td>' for k in ("s1", "s2", "s3"))
                + f'<td class=num>{x(b["equal_lineage_mean"])} ({x(lo)} to {x(hi)})</td><td>descriptive: 3 copies, deal-only interval</td></tr>')
    lo, hi = p["ci95"]
    c2_row = ('<tr><td><b>C2-O: O &minus; P, 15 new copies per arm</b></td>'
              + "".join(f'<td class=num>{x(p["d_K"][k])}</td>' for k in ("s1", "s2", "s3"))
              + f'<td class=num><b>{x(p["B_O"])}</b> ({x(lo)} to {x(hi)}), p {p["p"]:.2f}</td>'
              f'<td><b>UNRESOLVED</b> (pre-registered; copies as the unit, t({p["df"]}))</td></tr>')
    return ('<div class="tablewrap"><table>'
            '<tr><th>shop26 Stage C (trained), Rust 0.2.3: the shop13c copies trained 1M more steps in three arms, P (plain), '
            'O (the joker reorder AO1 at every shop exit from Ante 1, inside training) and OT (O plus a teacher that shows '
            'rule K&rsquo;s copier sale and buy); every copy played greedy with its own shop and hand play and AO1 at the shop exit '
            '(arm AO1C), obs v2, on the Mac; C1 on 2,000 fresh deals 971000&ndash;971999 and 973000&ndash;973999, C2-O on 2,000 '
            'fresh deals 939000&ndash;939999 and 974000&ndash;974999</th>'
            '<th class=num>Lineage 1</th><th class=num>Lineage 2</th><th class=num>Lineage 3</th>'
            '<th class=num>Mean (95% CI)</th><th>Reading</th></tr>'
            + c1_row("O-P", "C1: O &minus; P") + c1_row("OT-P", "C1: OT &minus; P") + c2_row +
            '</table></div>'
            '<p class="read"><b>How to read it (entry 72).</b> Blinds per game. C1 trained one copy per arm and lineage; its '
            'intervals cover deal luck for those copies only. C2-O trained 15 new P and 15 new O copies, and its test treats '
            'the copy as the unit, so it answers whether the recipe moves blinds. It did not show a difference: C1&rsquo;s '
            f'+0.434 for O did not repeat. The test could detect about {p["mdd80"]:.2f} blinds at 80% power. Wins in C2-O, '
            f'descriptive: P {wins["P"]["wins"]} and O {wins["O"]["wins"]} of {wins["O"]["games"]:,}. In C1, OT bought more '
            'Blueprints than P in every lineage, but the teacher &ldquo;did not take&rdquo;: on held-out shop states the sale '
            'before the buy stayed unlikely, and those probabilities fell further after the teacher stopped. These copies play with their own '
            'shop and hand play, so about 14.6 blinds is not comparable to the LHF2RR78AOa4 baseline rows below.</p>')


#: The v3 evaluation rows (data/v3/v3_dev_eval.csv's columns, written by notes/decisions/v3/ablation_a/export_rows.py)
#: by the jackdaw version they were played on: one file per engine, so each row carries its version by where it lives.
#: Every row before the 1.3.0 upgrade (v3.0, Ablation A, A2) is 0.2.3 and stays in data/v3/.
V3_ROW_FILES = {"0.2.3": "v3/v3_dev_eval.csv", "1.3.0": "jackdaw_1.3.0/v3_dev_eval.csv"}


def v3_table() -> str:
    """The v3 card's table: every row of V3_ROW_FILES that exists, with its engine version."""
    out = []
    for engine, name in V3_ROW_FILES.items():
        if not (DATA / name).exists():
            continue
        for r in read(name):
            pct = lambda k: f"{100 * float(r[k]):.1f}"   # noqa: E731
            who = "<b>all copies</b>" if r["copy"] == "pooled" else r["copy"]
            out.append(f"<tr><td>{r['recipe']}</td><td>{who}</td><td>jackdaw {engine}</td><td>{r['arm']}</td>"
                       f"<td class=num>{int(r['train_steps']) / 1e6:.0f}M</td><td>{r['block']}</td>"
                       f"<td class=num>{r['wins']} / {r['n']} ({pct('win_rate')}%, {pct('win_lo95')}&ndash;{pct('win_hi95')}%)</td>"
                       f"<td class=num>{float(r['mean_blinds']):.2f}</td><td class=num>{pct('boss_beaten_a5')}%</td></tr>")
    return ('<div class="tablewrap"><table><tr><th>Recipe</th><th>Copy</th><th>Engine</th><th>Arm</th>'
            '<th class=num>Steps</th><th>Deals</th><th class=num>Wins (Wilson 95%)</th><th class=num>Mean blinds</th>'
            '<th class=num>Ante 5 Boss beaten</th></tr>' + "\n".join(out) + '</table></div>'
            '<p class="read"><b>How to read it.</b> Greedy play on the V3_DEV deals, 1,000 per copy. Arm V3AO1 is the '
            'network with the scripted joker reorder AO1 at the shop exits; arm V3 is the network alone, joker order '
            'included. A row on another engine version plays a changed game, so rows on different engines are a '
            'descriptive comparison, not a paired one.</p>')


PAGE_METRICS = ("mean_blinds_beaten", "entropy_loss", "explained_variance")


def read_curves() -> Iterable[dict]:
    """Filter the export before building dictionaries. Finish parsing before converting any numbers."""
    with open(DATA / "training_curves.csv", newline="") as f:
        rows = csv.reader(f)
        header = next(rows, [])
        if header != ["run", "step", "metric", "value"]:
            return list(csv.DictReader(f, fieldnames=header))
        kept = [row for row in rows if len(row) > 2 and row[2] in PAGE_METRICS]
    return (dict(zip_longest(header, row)) for row in kept)


def main() -> None:
    curves = read_curves()
    summary = read("eval_summary.csv")
    hist = read("eval_histogram.csv")
    runs = read("runs.csv")
    series: dict[str, dict[str, list]] = {}
    for r in curves:
        if r["metric"] in PAGE_METRICS:                # the page draws these; the CSV keeps every exported scalar
            series.setdefault(r["metric"], {}).setdefault(r["run"], []).append([int(r["step"]), float(r["value"])])
    up = DATA / f"jackdaw_{RECORD}"
    summary2 = read(f"jackdaw_{RECORD}/eval_summary.csv") if (up / "eval_summary.csv").exists() else []
    hist2 = read(f"jackdaw_{RECORD}/eval_histogram.csv") if (up / "eval_histogram.csv").exists() else []
    paired = paired_vs_run07()
    own = own_shop_vs_C()
    payload = json.dumps({"series": series, "summary": summary, "hist": hist, "runs": runs, "summary2": summary2, "hist2": hist2, "paired": paired,
                          "ownshop": [r for r in own if not r.get("copies")]},
                         separators=(",", ":"))
    html = TEMPLATE
    for old, new in UPGRADES:
        html = html.replace(f"__UPGRADE_ROWS_{old}_{new}__", upgrade_table(old, new))
    html = html.replace("__V3_TABLE__", v3_table())
    html = html.replace("__RUST_CARD__", RUST_CARD.replace("__SHOP26C_TABLE__", shop26c_table())
                                                 .replace("__ROUND31_TABLE__", round31_table())
                                                 .replace("__ROUND32_TABLE__", round32_table()))
    html = html.replace("__UPGRADE_NOTE_42404f6__", UPGRADE_NOTE_42404f6).replace("__UPGRADE_READ_42404f6__", UPGRADE_READ_42404f6)
    html = (html.replace("__DATA__", payload).replace("__DATE__", date.today().strftime("%-d %b %Y"))

            .replace("__PAIRED_ROWS__", paired_table(paired)).replace("__PAIRED_READ__", paired_read(paired))
            .replace("__OWN_SHOP_ROWS__", own_shop_table(own)).replace("__OWN_SHOP_READ__", own_shop_read(own)))
    OUT.write_text(html)
    print(f"wrote {OUT} ({len(html)//1024} KB)")


# The Rust card (notebook entry 43; branch jackdaw-rust-upgrade, notes/decisions/rust_port/first_campaign/). Static text
# until the first Rust panel rows exist (data/jackdaw_0.2.3/ on the branch); then its table comes from those rows.
RUST_CARD = (
    '<p class="note">jackdaw rebuilt the game in Rust (0.2.3). A compatibility layer, checked number for number against '
    '42404f6 on thousands of recorded states, lets the existing networks play it unchanged, so the first Rust training '
    'continues shop02 (shop03, hand play unfrozen, and the control shop02x) instead of starting from scratch. '
    'shop03 is the first agent trained on Rust (10 Nov, entry 43), shop04 the second (10 Nov, entry 44), shop05 step 1 a test-time shop rule on shop04c (11 Nov, entry 45), shop06 a test-time ban on two jokers plus a per-blind recorder (11 Nov, entry 46), shop07 a test-time joker-order rule (11 Nov, entry 47), shop08 the first training with joker moves unmasked, evaluated with that rule on (12 Nov, entry 48), shop09 the shop04c copies replayed on obs v2, the observation fixed to show only what a player can see (13 Nov, entry 49), shop10 the shop04c copies trained 1M more steps on obs v2 (14 Nov, entry 50), shop11 those copies (shop10v) with the lookahead hand player and the joker-order rule at test time, a 2&times;2 (14 Nov, entry 51), shop12 the shop10v copies trained 1M more steps with LH v2 as a hand-play teacher against a plain continuation (14 Nov, entry 52), shop13 the shop12c copies trained 1M more steps with half the training games started from a saved Ante 4+ state against a plain continuation (14 Nov, entry 53), shop14 the owner&rsquo;s shop habits as a test-time shop rule (OH) on the shop13c copies, with no training (14 Nov, entry 54), shop15 the parts of OH measured one at a time on the same copies (14 Nov, entry 55), shop16 the owner&rsquo;s xMult joker picks as a test-time buy filter on the same copies (14 Nov, entry 56), shop17 the lookahead hand player (LH v2) with AO on the same copies, confirmed on fresh deals (15 Nov, entry 57), shop18 the same copies trained 1M more steps with teacher v2, a hand-play teacher with targets the network can see, against two plain continuations (15 Nov, entry 58), shop19 eighteen new plain continuations of the same copies, half replaying their lineage&rsquo;s training deals and half on fresh ones, plus a test-time voucher rule (15 Nov, entry 59), shop20 the lookahead hand player started at Ante 4 instead of Ante 5 on the same copies, with no training (16 Nov, entry 60), shop21 a test-time rule that replaces one joker at the shop exit in Antes 4&ndash;6 when a whole-board score check says the new board is clearly stronger, on the same copies with that hand player, with no training (17 Nov, entry 61), shop22 the same rule scored against the coming boss instead of a neutral Small Blind, stopped before its main test because too few games changed (18 Nov, entry 62), shop25 a test-time rule that rerolls the shop at the exit in Antes 4&ndash;6 when R finds no passing trade and runs R&rsquo;s score check on the new offers, spending only money above the interest cap, with no training (20 Nov, entry 64), shop26 Stage B what a copy joker (Blueprint, Brainstorm) is worth to the same copies when a scripted rule buys one, with no training, an interim result before shop26&rsquo;s training stage (20 Nov, entry 65), Round 27 the same rule RR also at the Ante 7&ndash;8 shops (RR78), with no training (20 Nov, entry 66), Round 28 a pilot of B1, RR78 spending down to $0 at the last shop before the Ante 8 Boss, stopped by its go rule, with no training (21 Nov, entry 67); Round 29 LHF, the lookahead hand player also at the four face-down-card bosses, from public information, with no training (23 Nov, entry 68); Round 30 DC, a scripted rule that buys the Director&rsquo;s Cut voucher and rerolls three deadly Ante 8 Bosses, stopped at Stage A by its harm rule, with no training (23 Nov, entry 70); Round 31 LD, a last-hand discard when every searched play has a value of zero, a pilot on spent deals stopped by its go rule, with no training (24 Nov, entry 71); shop26 Stage C the shop13c copies trained 1M more steps with the joker reorder inside training (O) and with a copier teacher (OT), against a plain continuation, with a 30-copy test of O (25 Nov, entry 72); Round 32 a facts pass on the shop records that replayed late-game shop rules from the same states with and without each rule, where no rule could be judged because no target blind passed the validation test, with no training (26 Nov, entry 73); every row below this card is still 42404f6 or older. '
    'The Round 32, shop26 Stage C, Round 31, Round 30, Round 29, Round 28, Round 27, shop26, shop25, shop22, shop21, shop20, shop19, shop18, shop17, shop16, shop15, shop14, shop13, shop12, shop11, shop10 and shop09 tables are played on obs v2. Every table below them is obs v1: the observation those copies trained on, which leaked some hidden information (entry 49).</p>'
    '__SHOP26C_TABLE__'
    '__ROUND31_TABLE__'
    '__ROUND32_TABLE__'
    '<div class="tablewrap"><table>'
    '<tr><th>Round 30 (no training), STOPPED AT STAGE A (harm rule S2): the shop13c copies with LHF2RR78DCAOa4 (LHF2RR78AOa4 plus DC: buy Director&rsquo;s Cut at the first shop visit where it is available with $35 or more on entry (a later shop in the same ante can qualify), then pay $10 to reroll Violet Vessel, Amber Acorn or Crimson Heart at the Ante 8 Boss) against LHF2RR78AOa4 (the baseline), every cell played on obs v2, on the Mac; the 533 purchase games on spent deals 980000&ndash;980999 against the Round 29 record (1,000 deals, zero-filled)</th>'
    '<th class=num>Purchases</th><th class=num>Boss rerolls (floor)</th><th class=num>H_A: blinds before the Ante 8 Boss, DC &minus; baseline</th><th class=num>Wins gained / lost (in-sample)</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>186</td><td class=num>14 (6.5)</td><td class=num>&minus;0.003</td><td class=num>4 / 3</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>177</td><td class=num>16 (6.5)</td><td class=num>&minus;0.040</td><td class=num>6 / 5</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>170</td><td class=num>22 (12.5)</td><td class=num>&minus;0.064</td><td class=num>4 / 2</td></tr>'
    '<tr><td><b>All three copies (1,000 deals; H_A is the mean of the copies, the counts are totals)</b></td><td class=num>533</td><td class=num>52</td><td class=num><b>&minus;0.036</b> (CI &minus;0.066 to &minus;0.005)</td><td class=num>14 / 10: 109 / 105 wins of 3,000; win difference +0.0013 (CI &minus;0.0024 to +0.0050)</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 70).</b> Each DC game is paired with the same copy&rsquo;s Round 29 game on the same deal; the 2,467 games where the rule never buys are a difference of 0 by design; the checker verified the purchase predicate and prefix and matched 30 sampled non-buy games and 36 control replays to the archived control. The deals were spent before, so everything here is descriptive except the stop rule. '
    'The harm rule looks only at blinds before the Ante 8 Boss, which the reroll cannot touch, and its whole interval is below 0, so Round 30 stopped before its fresh-deal test: DC is not adopted and LHF2RR78AOa4 stays the baseline. The harm came before any reroll: purchases at Antes 3&ndash;5 lost 116 blinds, Antes 6&ndash;8 gained 6 and the two Ante 2 purchases gained 3. Rerolled games gained 12 wins and lost 1; games that bought but kept the boss gained 2 and lost 9. All 52 logged rerolls matched a replica of the game&rsquo;s boss draw. Next: a council on the choice of lever for Round 31.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>Round 29 (no training), Rust 0.2.3, the shop13c copies with LHF2RR78AOa4 (LH2RR78AOa4 with LH v2 also deciding at The Wheel, The House, The Mark and The Fish at Antes 4&ndash;7 from public information) against LH2RR78AOa4 (Round 27&rsquo;s reference), every cell played on obs v2, all on the Mac; 1,000 fresh deals 980000&ndash;980999</th>'
    '<th class=num>LH2RR78AOa4</th><th class=num>LHF2RR78AOa4 (zero-filled)</th><th class=num>P: LHF &minus; LH2RR78AOa4 (95%)</th><th class=num>Exposed games (floor 181)</th><th class=num>Wins LHF / LH2RR78AOa4</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>15.80</td><td class=num>15.94</td><td class=num>+0.144 &plusmn; 0.073</td><td class=num>391</td><td class=num>28 / 30</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>15.70</td><td class=num>15.87</td><td class=num>+0.167 &plusmn; 0.076</td><td class=num>376</td><td class=num>31 / 29</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>15.68</td><td class=num>15.82</td><td class=num>+0.147 &plusmn; 0.071</td><td class=num>373</td><td class=num>46 / 45</td></tr>'
    '<tr><td><b>Mean of the copies (1,000 deals)</b></td><td class=num></td><td class=num></td><td class=num><b>+0.153 &plusmn; 0.044</b> (CI +0.108 to +0.197)</td><td class=num>1,140 of 3,000</td><td class=num>105 / 104 of 3,000; win difference +0.0003 (CI &minus;0.0022 to +0.0029)</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 68).</b> Blinds per game, paired deal by deal; the deal is the unit after averaging the three copies. The treatment played only the 1,282 games that meet a face-down-card boss at Antes 4&ndash;7 or were sampled as a check; every other game is the control game, a difference of 0 by design. No network was trained, so the interval covers deal luck for these three fixed copies. HELPS on blinds: LHF2RR78AOa4 is the next baseline. '
    'The effect on the win rate is unresolved: 105 against 104 wins, 8 gained and 7 lost, a win difference of +0.0003 per game (CI &minus;0.0022 to +0.0029). From the same state LHF saved 114 first boss fights and newly lost 33 (The House 23 saves, 13 new losses); the saved games mostly died at Antes 7&ndash;8. Panel rows (300 seeds, descriptive): LHF2RR78AOa4 15.95 / 15.82 / 16.25 blinds, 28 wins of 900 (3.1%); LH2RR78AOa4 15.82 / 15.72 / 16.09, 28 of 900; paired +0.126 (CI +0.022 to +0.230), wins 2 gained, 2 lost, a win difference of 0.000 (CI &minus;0.004 to +0.004).</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>Round 28 (no training), PILOT STOP: Stage 1 only, the shop13c copies with LH2RR78B1AOa4 (LH2RR78AOa4 plus B1: where RR78 stops on its $25 floor at the last shop before the Ante 8 Boss, trade with a $0 reserve, then reroll while cash stays at $0 or more) against LH2RR78AOa4 (Round 27&rsquo;s reference), every cell played on obs v2, on Linux; the 353 recorded floor stops and 35 check pairs on spent deals 964000&ndash;965249 and 966000&ndash;966599 (1,850 deals, zero-filled)</th>'
    '<th class=num>Pairs played</th><th class=num>Wins gained / lost (net)</th><th class=num>P1: wins per deal (95%)</th><th class=num>B1 trades</th><th class=num>Wins B1 / LH2RR78AOa4 (played pairs)</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>130</td><td class=num>1 / 1 (0)</td><td class=num>0.00000 (&minus;0.00150 to +0.00150)</td><td class=num>7</td><td class=num>37 / 37</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>116</td><td class=num>1 / 0 (+1)</td><td class=num>+0.00054 (&minus;0.00052 to +0.00160)</td><td class=num>6</td><td class=num>37 / 36</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>142</td><td class=num>0 / 0 (0)</td><td class=num>no deal changed</td><td class=num>8</td><td class=num>36 / 36</td></tr>'
    '<tr><td><b>Pooled (1,850 deals)</b></td><td class=num>388</td><td class=num><b>2 / 1 (+1)</b></td><td class=num><b>+0.00018</b> (&minus;0.00043 to +0.00079)</td><td class=num>21</td><td class=num>110 / 109</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 67).</b> Each B1 game is paired with a rerun of the same deal by the same copy without B1; the reruns equal Round 27&rsquo;s Mac record on all 388 pairs. Every other pair of the 1,850 deals has a difference of 0 by design. Both deal blocks were spent before, so the pilot is descriptive and adopts nothing. '
    'The go rule needed a net of 10 wins and got +1, so the round stopped at the pilot: B1 is not adopted, LH2RR78AOa4 stays the baseline, and no fresh Stage 2 runs. B1 acted in all 353 trigger pairs: 1,028 rerolls costing $7,908, 21 trades, and median cash at the Ante 8 Boss down from $27 to $3. Boss chips changed in 96 of the 353 games and the result in 3. Next: Round 29, LHF (the hand player at four bosses).</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>Round 27 (no training), Rust 0.2.3, the shop13c copies with LH2RR78AOa4 (LH2RRAOa4 with RR also at the agent&rsquo;s shop exits in Antes 7 and 8: same score check, cap of 5 rerolls, floor max($25, the interest cap)) against LH2RRAOa4 (shop25&rsquo;s reference), every cell played on obs v2, all on the Mac; 600 fresh deals 966000&ndash;966599</th>'
    '<th class=num>LH2RRAOa4</th><th class=num>LH2RR78AOa4 (zero-filled)</th><th class=num>P: LH2RR78AOa4 &minus; LH2RRAOa4 (95%)</th><th class=num>Games with an Ante 7&ndash;8 swap (of 600)</th><th class=num>Wins RR78 / LH2RRAOa4</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>15.67</td><td class=num>15.71</td><td class=num>+0.042 &plusmn; 0.044</td><td class=num>40</td><td class=num>18 / 14</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>15.45</td><td class=num>15.51</td><td class=num>+0.062 &plusmn; 0.037</td><td class=num>30</td><td class=num>20 / 14</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>15.96</td><td class=num>16.00</td><td class=num>+0.045 &plusmn; 0.038</td><td class=num>34</td><td class=num>28 / 23</td></tr>'
    '<tr><td><b>Mean of the copies (600 deals)</b></td><td class=num></td><td class=num></td><td class=num><b>+0.049 &plusmn; 0.024</b> (CI +0.026 to +0.073)</td><td class=num>104 of 1,800</td><td class=num>66 / 51 of 1,800</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 66).</b> Blinds per game, paired deal by deal; the deal is the unit after averaging the three copies. The treatment played only the 625 games that reach an Ante 7&ndash;8 shop exit or were sampled as a check; every other game is the control game, a difference of 0 by design. No network was trained, so the interval covers deal luck for these three fixed copies. The block is 600 fresh deals, not the 300-seed panel. P reads HELPS: RR78 replaces RR in the reference shop rule, so LH2RR78AOa4 is the next baseline. '
    'The claim is the pooled P: copy 1&rsquo;s own interval includes 0. The gain was observed in the 104 games with an Ante 7&ndash;8 swap (descriptive). Stage A (spent deals 964000&ndash;965249) only sized this test. Wins are descriptive, more wins on these 600 deals, not a measured win rate. Panel rows (300 seeds, descriptive): LH2RR78AOa4 15.82 / 15.72 / 16.09 blinds, 28 wins of 900 (3.1%); LH2RRAOa4 15.78 / 15.70 / 16.05, 22 wins of 900.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop26 Stage B (no training; Stage C trained afterwards, entry 72), Rust 0.2.3, the shop13c copies under AO2 (joker_order_rule VERSION 2) with rule K: at the first shop exit with an affordable Blueprint or Brainstorm, buy it once, from cash or after one sale; Kk bars the sale of that copier, Kf leaves the agent free to resell; every cell played on obs v2; 15,000 fresh games, deals 922000&ndash;926999</th>'
    '<th class=num>Eligible games / deals</th><th class=num>Share of the 15,000 games</th><th class=num>V = Kk &minus; AO2 (95% CI)</th><th class=num>Kf &minus; AO2 (95% CI)</th><th class=num>Kk &minus; Kf (95% CI)</th></tr>'
    '<tr><td><b>Blueprint only (decides the gate)</b></td><td class=num>572 / 324</td><td class=num>3.8%</td><td class=num><b>+0.832</b> (+0.553 to +1.111)</td><td class=num>+0.131 (&minus;0.141 to +0.403)</td><td class=num>+0.701 (+0.529 to +0.873)</td></tr>'
    '<tr><td>Brainstorm only</td><td class=num>410 / 259</td><td class=num>2.7%</td><td class=num>+0.634 (+0.319 to +0.949)</td><td class=num>+0.563 (+0.264 to +0.863)</td><td class=num>+0.071 (&minus;0.037 to +0.178)</td></tr>'
    '<tr><td>Pooled</td><td class=num>982 / 571</td><td class=num>6.5%</td><td class=num>+0.749 (+0.541 to +0.958)</td><td class=num>+0.312 (+0.109 to +0.514)</td><td class=num>+0.438 (+0.325 to +0.550)</td></tr>'
    '<tr><td>All 15,000 scanned games</td><td class=num>15,000 / 5,000</td><td class=num>100%</td><td class=num>+0.049 (+0.035 to +0.063)</td><td class=num></td><td class=num></td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 65).</b> Blinds beaten per eligible game, each rule game paired with its AO2 game on the same deal and copy. The interval clusters by deal. Route: C1: value confirmed (the Blueprint lower end is above 0, and coverage was met in every copy). '
    'Kk &minus; Kf measures the sale bar and every later change in play, not a count of sales. V is a scripted trade plus a sale bar on fixed agents and does not bound what teaching can do. The all-scan +0.049 is below the 0.11 half-width of an ordinary-deal comparison, so there is no win-rate or panel claim. '
    'AO2 replaced AO by the frozen rule (O2 +0.107, CI &minus;0.116 to +0.331, idle copiers 158 to 41), not by a shown gain. Stage C (training) followed: entry 72.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop25 (no training), Rust 0.2.3, the shop13c copies with LH2RRAOa4 (LH2RAOa4 plus RR: at the shop exit in Antes 4&ndash;6, when R finds no passing trade, reroll the shop up to 5 times and run R&rsquo;s unchanged score check on the new offers, only while the money after the reroll stays at or above max($25, the interest cap)) against LH2RAOa4 (shop21&rsquo;s reference), every cell played on obs v2; 1,250 fresh deals 964000&ndash;965249</th>'
    '<th class=num>LH2RAOa4</th><th class=num>LH2RRAOa4</th><th class=num>P: LH2RRAOa4 &minus; LH2RAOa4 (95%)</th><th class=num>Games with an RR-only swap (of 1,250)</th><th class=num>Wins RR / LH2RAOa4</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>15.18</td><td class=num>15.69</td><td class=num>+0.517 &plusmn; 0.145</td><td class=num>594</td><td class=num>34 / 26</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>15.39</td><td class=num>15.71</td><td class=num>+0.326 &plusmn; 0.150</td><td class=num>487</td><td class=num>30 / 23</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>15.29</td><td class=num>15.54</td><td class=num>+0.257 &plusmn; 0.133</td><td class=num>383</td><td class=num>54 / 50</td></tr>'
    '<tr><td><b>Mean of the copies (1,250 deals)</b></td><td class=num></td><td class=num></td><td class=num><b>+0.366 &plusmn; 0.092</b> (CI +0.274 to +0.459)</td><td class=num>1,464 of 3,750</td><td class=num>118 / 99 of 3,750</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 64).</b> Blinds per game, paired deal by deal; the deal is the unit after averaging the three copies. No network was trained, so the interval covers deal luck for these three fixed copies, not new training copies. The block is 1,250 fresh deals, not the 300-seed panel. P reads HELPS: RR replaces R in the reference shop rule for these agents, so LH2RRAOa4 is the next baseline. '
    'Exposure met (an RR-only swap, a trade after a reroll, in at least 125 games per copy); validity, pins, prefix identity and the loophole review passed; every reroll paid its price and none took the money below the floor. Stage A (deals 963100&ndash;963249, the AO diagnostic that sized this test) is not in the result. Do not add this +0.366 to shop21&rsquo;s +0.340: different deal blocks. Wins are descriptive, not a shown change in win rate.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop22 (no training), STOPPED before Stage B: Stage A only, the shop13c copies with RBAO (RAO plus RB: R scores each board against the boss of the current ante, its one-hand rules, instead of a neutral Small Blind) against RAO, AO hand player, every cell played on obs v2; 150 fresh deals 961100&ndash;961249</th>'
    '<th class=num>Games where RB decided differently from R (of 150)</th><th class=num>Needed to continue</th><th class=num>Decisions that differed</th><th class=num>Wins RBAO / RAO</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>4</td><td class=num>8</td><td class=num>4</td><td class=num>0 / 0</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>11</td><td class=num>8</td><td class=num>13</td><td class=num>1 / 1</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>9</td><td class=num>8</td><td class=num>10</td><td class=num>6 / 6</td></tr>'
    '<tr><td><b>Pooled (450 games per arm)</b></td><td class=num><b>24 of 450</b></td><td class=num>45</td><td class=num>27</td><td class=num>7 / 7</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 62).</b> No verdict: shop22 is neither HELPS nor HURTS. The pre-registered exposure rule stopped it, because the boss-aware score changed a decision in too few games to measure an effect: 24 of 450 pooled (need 45) and 4 of 150 for copy 1 (need 8). Every evidence gate passed and the scorer failed 0 times in 25,075 attempts. '
    'Blinds RBAO &minus; RAO +0.011 &plusmn; 0.058 is descriptive only: 426 of the 450 game pairs are identical, and AO is not the reference player. The boss changed a score at 606 of 1,439 scored firings, but in most of them both boards moved together and stayed on the same side of the 15% test.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop21 (no training), Rust 0.2.3, the shop13c copies with LH2RAOa4 (LH2AOa4 plus R: at the shop exit in Antes 4&ndash;6, sell one joker and buy one on offer when the whole board after the trade scores at least 15% higher and $25 stays) against LH2AOa4 (shop20&rsquo;s reference), every cell played on obs v2; 450 fresh deals 952000&ndash;952449</th>'
    '<th class=num>LH2AOa4</th><th class=num>LH2RAOa4</th><th class=num>P: LH2RAOa4 &minus; LH2AOa4 (95%)</th><th class=num>Games with a swap (of 450)</th><th class=num>Wins R / LH2AOa4</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>15.08</td><td class=num>15.36</td><td class=num>+0.280 &plusmn; 0.127</td><td class=num>132</td><td class=num>13 / 13</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>14.71</td><td class=num>15.09</td><td class=num>+0.380 &plusmn; 0.144</td><td class=num>120</td><td class=num>11 / 8</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.95</td><td class=num>15.31</td><td class=num>+0.360 &plusmn; 0.130</td><td class=num>123</td><td class=num>20 / 10</td></tr>'
    '<tr><td><b>Mean of the copies (450 deals)</b></td><td class=num></td><td class=num></td><td class=num><b>+0.340 &plusmn; 0.086</b> (CI +0.254 to +0.426)</td><td class=num>375 of 1,350</td><td class=num>44 / 31 of 1,350</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 61).</b> Blinds per game, paired deal by deal; the deal is the unit after averaging the three copies. No network was trained, so the interval covers deal luck for these three fixed copies, not new training copies. P reads HELPS: R joins the reference shop rule for these agents, so LH2RAOa4 is the new reference. '
    'Exposure met (a swap in at least 45 games per copy); prefix identity, validity and the loophole review passed; 0 scoring failures in 27,209 attempts. Stage A (deals 933150&ndash;933299, the AO diagnostic that sized this test) is not in the result. Wins are descriptive, not a shown change in win rate.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop20 (no training), Rust 0.2.3, the shop13c copies with LH2AOa4 (LH v2, the scripted lookahead, plays the hands from Ante 4, plus AO) against LH2AO (the same player from Ante 5), every cell played on obs v2; 800 fresh deals 951000&ndash;951799</th>'
    '<th class=num>LH2AO</th><th class=num>LH2AOa4</th><th class=num>P: LH2AOa4 &minus; LH2AO (95%)</th><th class=num>Ante 4 Boss cleared, a4 / LH2AO</th><th class=num>Wins a4 / LH2AO</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>14.71</td><td class=num>14.86</td><td class=num>+0.140 &plusmn; 0.142</td><td class=num>637 / 607</td><td class=num>10 / 10</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>14.87</td><td class=num>15.10</td><td class=num>+0.224 &plusmn; 0.123</td><td class=num>648 / 616</td><td class=num>10 / 8</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.97</td><td class=num>15.09</td><td class=num>+0.117 &plusmn; 0.123</td><td class=num>631 / 620</td><td class=num>22 / 22</td></tr>'
    '<tr><td><b>Mean of the copies (800 deals)</b></td><td class=num></td><td class=num></td><td class=num><b>+0.160 &plusmn; 0.077</b> (CI +0.084 to +0.237)</td><td class=num></td><td class=num>42 / 40 of 2,400</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 60).</b> Blinds per game, paired deal by deal; the deal is the unit after averaging the three copies. No network was trained, so the interval covers deal luck for these three fixed copies, not new training copies. P reads HELPS: LH from Ante 4 becomes the reference hand player for these agents. The upper end, +0.237, is not below +0.15, so the rule that would set earlier-ante work aside did not fire. The forecast was a heuristic +0.23, which lies inside the interval. '
    'Exposure met (LH changed an Ante 4 choice in 705 / 700 / 700 of 800 games); prefix identity, validity and the loophole review passed. Deals 933000&ndash;933149 chose the question and are not in the result. Wins are descriptive.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop19 (trained), Rust 0.2.3, the shop13c finals trained 1M more steps, plain, each copy with its own PPO seed: R = three copies per lineage replaying the lineage&rsquo;s training deals, F = three on fresh training deals; arm AO, every cell played on obs v2; 1,000 fresh deals 950000&ndash;950999. V: the shop13c copies with AOV (AO plus a rule that redeems a whitelisted voucher when $25 stays after paying) against AO, 1,000 fresh deals 970000&ndash;970999</th>'
    '<th class=num>R copies (mean of 3)</th><th class=num>F copies (mean of 3)</th><th class=num>F &minus; R</th><th class=num>Wins R / F</th><th class=num>V: AOV &minus; AO (95%)</th><th class=num>Wins AOV / AO</th></tr>'
    '<tr><td>Lineage / copy 1</td><td class=num>14.86</td><td class=num>14.91</td><td class=num>+0.047</td><td class=num>53 / 49</td><td class=num>&minus;0.115 &plusmn; 0.144</td><td class=num>15 / 12</td></tr>'
    '<tr><td>Lineage / copy 2</td><td class=num>14.76</td><td class=num>14.60</td><td class=num>&minus;0.155</td><td class=num>53 / 49</td><td class=num>+0.087 &plusmn; 0.131</td><td class=num>15 / 12</td></tr>'
    '<tr><td>Lineage / copy 3</td><td class=num>14.50</td><td class=num>14.73</td><td class=num>+0.224</td><td class=num>70 / 87</td><td class=num>&minus;0.002 &plusmn; 0.141</td><td class=num>18 / 23</td></tr>'
    '<tr><td><b>S (training copy as the unit, t 12) and V (mean of the copies)</b></td><td class=num>14.71</td><td class=num>14.75</td><td class=num><b>+0.039 (CI &minus;0.109 to +0.187)</b></td><td class=num>176 / 185 of 9,000</td><td class=num><b>&minus;0.010 &plusmn; 0.088</b></td><td class=num>48 / 47 of 3,000</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 59).</b> Blinds per game. S, fresh minus replayed training deals, reads NO MEASURED READING; it does not show replay harmless, and later continuations use fresh deals as a convention. '
    'The spread between copies trained from the same recipe is 0.144 (95% CI 0.103 to 0.237): detecting a +0.15 recipe effect at 80% power needs about 15 trained copies per arm (40 at the upper end; normal approximation), so the next passes favour large effects or tests that need no training. These numbers hold for these parents and this block. '
    'Correction to the shop18 table: a continuation keeps its parent&rsquo;s PPO seed, so shop18d differed from shop18c in its training deals only, not in its seed. '
    'V reads NO MEASURED READING with the rule used in 66&ndash;74% of games; vouchers are set aside for these fixed agents. Wins are descriptive.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop18 (trained), Rust 0.2.3, the shop13c copies trained 1M more steps: shop18t with teacher v2 (an imitation step toward LH v2&rsquo;s exact plays and discards where the network can see them), shop18c plain (same training seed and training deals), shop18d plain (seed K+10, fresh training deals; descriptive); arm AO, every cell played on obs v2; 2,000 fresh deals 920000&ndash;921999</th>'
    '<th class=num>shop18t</th><th class=num>shop18c</th><th class=num>shop18d</th><th class=num>P: t &minus; c (95%)</th><th class=num>d &minus; c (descriptive)</th><th class=num>Wins t / c / d</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>14.38</td><td class=num>14.70</td><td class=num>15.01</td><td class=num>&minus;0.314 &plusmn; 0.213</td><td class=num>+0.312 &plusmn; 0.203</td><td class=num>26 / 44 / 34</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>14.70</td><td class=num>14.32</td><td class=num>14.86</td><td class=num>+0.385 &plusmn; 0.218</td><td class=num>+0.544 &plusmn; 0.222</td><td class=num>20 / 20 / 36</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.63</td><td class=num>14.51</td><td class=num>14.41</td><td class=num>+0.120 &plusmn; 0.244</td><td class=num>&minus;0.101 &plusmn; 0.229</td><td class=num>49 / 51 / 46</td></tr>'
    '<tr><td><b>Mean of the copies (2,000 deals each)</b></td><td class=num></td><td class=num></td><td class=num></td><td class=num><b>+0.064 &plusmn; 0.135</b></td><td class=num>+0.252 &plusmn; 0.129</td><td class=num>95 / 115 / 116 of 6,000</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 58).</b> Blinds per game, paired deal by deal. The teacher took: on held-out labels the taught copies picked LH&rsquo;s exact discard +0.179 / +0.143 / +0.097 more often than the plain ones (gate 0.05) and LH&rsquo;s exact play 0.79&ndash;0.83 of the time against 0.53&ndash;0.65. '
    'P (95% CI &minus;0.071 to +0.199, one copy below zero) reads NO MEASURED READING; by the rule fixed before the data another teacher round needs a new reason, and shop18t is not promoted. '
    'The interval covers deal luck for these three fixed trained pairs, not the luck of training new copies. The two plain continuations differ by +0.252 (CI +0.123 to +0.381); shop18d changed both the seed and the training deals, so that is training luck, a benefit of fresh training deals, or both. Either way, three trained pairs cannot be relied on to detect a +0.15 recipe effect. '
    'Wins are descriptive. Next: Round 20 asks whether fresh training deals help (more plain continuations), then weighs the late-game money as a test-time rule.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop17 (no training), Rust 0.2.3, the shop13c copies with LH2AO (LH v2, the scripted lookahead that plays the hands from Ante 5, plus AO) and AO (the joker-order rule), every cell played on obs v2; panel 100000&ndash;100299 (exploratory, AO from shop13&rsquo;s record) and confirmation on 300 fresh deals 910000&ndash;910299 (AO rerun)</th>'
    '<th class=num>Panel AO</th><th class=num>Panel LH2AO</th><th class=num>P: LH2AO &minus; AO (95%)</th><th class=num>Confirmation AO</th><th class=num>Confirmation LH2AO</th><th class=num>C: LH2AO &minus; AO (95%)</th><th class=num>Wins LH2AO / AO (panel; confirmation)</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>14.62</td><td class=num>14.89</td><td class=num>+0.273 &plusmn; 0.195</td><td class=num>14.64</td><td class=num>15.06</td><td class=num>+0.417 &plusmn; 0.217</td><td class=num>1 / 2; 7 / 6</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>14.82</td><td class=num>15.13</td><td class=num>+0.317 &plusmn; 0.189</td><td class=num>14.51</td><td class=num>14.89</td><td class=num>+0.383 &plusmn; 0.198</td><td class=num>5 / 1; 6 / 4</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.66</td><td class=num>15.21</td><td class=num>+0.550 &plusmn; 0.207</td><td class=num>14.13</td><td class=num>14.48</td><td class=num>+0.347 &plusmn; 0.179</td><td class=num>7 / 5; 10 / 6</td></tr>'
    '<tr><td><b>Mean of the copies (300 deals each)</b></td><td class=num></td><td class=num></td><td class=num><b>+0.380 &plusmn; 0.119</b></td><td class=num></td><td class=num></td><td class=num><b>+0.382 &plusmn; 0.122</b></td><td class=num>13 / 8; 23 / 16</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 57).</b> Blinds per game, paired game seed by game seed. No network was trained. LH v2 is entry 51&rsquo;s honest lookahead: from Ante 5 it tries each play and discard on sampled draws and picks the best, seeing only what a player sees. '
    'P (panel, 95% CI +0.261 to +0.499) and C (fresh deals, CI +0.260 to +0.504) are each judged alone and never pooled: both read HELPS, with the gate met (LH changed a choice in 239 / 237 / 225 and 239 / 237 / 213 games, minimum 30) and clean loophole reviews. The panel is exploratory because shop11 first read LH&rsquo;s gain on these deals. '
    'By the rule fixed before the data (panel lower end at least 0.17, confirmation lower end above 0), a hand-play teacher pass is eligible. This is a scripted player at test time (an LH game takes 62&ndash;74 s), not a better network: shop12&rsquo;s teacher pass read +0.097 &plusmn; 0.310, so moving the gain into the network is the open problem. '
    'Wins are descriptive. Next: a stronger hand-play teacher against matched plain continuations, evaluated on about 1,000 unseen deals (proposal).</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop16 (no training), Rust 0.2.3, the shop13c copies with OSAO (xMult buys that pass the owner&rsquo;s filter, with shop14&rsquo;s sale step, then AO) and AO (the joker-order rule), every cell played on obs v2, 300 panel seeds</th>'
    '<th class=num>AO</th><th class=num>OSAO</th><th class=num>P: OSAO &minus; AO (95%)</th><th class=num>Wins OSAO / AO</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>14.62</td><td class=num>14.71</td><td class=num>+0.097 &plusmn; 0.226</td><td class=num>3 / 2</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>14.82</td><td class=num>14.59</td><td class=num>&minus;0.227 &plusmn; 0.260</td><td class=num>2 / 1</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.66</td><td class=num>14.65</td><td class=num>&minus;0.007 &plusmn; 0.212</td><td class=num>8 / 5</td></tr>'
    '<tr><td><b>Mean of the copies (300 deals)</b></td><td class=num></td><td class=num></td><td class=num><b>&minus;0.046 &plusmn; 0.140</b></td><td class=num>13 / 8</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 56).</b> Blinds per game, paired game seed by game seed. No network was trained. The owner said they never take Flower Pot, take Baron only with a deck under 52 cards or 5 or more Kings, and do not count Trio, Family or Tribe on Pair or Two Pair games. OSAO is shop15&rsquo;s FSAO with those words as its buy filter. '
    'P is the one test fixed in the plan before the data. Its interval (&minus;0.186 to +0.095) contains zero: NO MEASURED READING, the outcome forecast before the data, and the gate was met (149 / 158 / 154 games with a rule step, minimum 30). '
    'In the panel the deck was never under 52 cards and never held 5 Kings, so Baron never fit (0 of 46 checks): on Red Deck in this pass the filter amounted to "never buy Flower Pot or Baron". Descriptive only: OSAO &minus; FSAO +0.022 &plusmn; 0.052, stated uninformative before the data; OSAO &minus; shop14&rsquo;s OHAO +0.123 &plusmn; 0.133, which cannot rescue P. '
    'Wins of 900: OSAO 13, AO 8, and shop15&rsquo;s FSAO also 13, so no claim. Next (Round 18): Sol advises against promoting OSAO and suggests framing the next pass from the component counts and the failure modes.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop15 (no training), Rust 0.2.3, the shop13c copies with one part of OH at a time, each followed by AO: PAO (Planets only), XAO (xMult buys from the list of 23), FAO (xMult buys that fit the most-played hand), FSAO (fitting buys with the sale step), every cell played on obs v2, 300 panel seeds</th>'
    '<th class=num>AO</th><th class=num>PAO</th><th class=num>XAO</th><th class=num>FAO</th><th class=num>FSAO</th>'
    '<th class=num>PAO &minus; AO</th><th class=num>XAO &minus; AO</th><th class=num>FAO &minus; AO</th><th class=num>FSAO &minus; AO</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>14.62</td><td class=num>14.44</td><td class=num>14.59</td><td class=num>14.59</td><td class=num>14.60</td><td class=num>&minus;0.173</td><td class=num>&minus;0.030</td><td class=num>&minus;0.027</td><td class=num>&minus;0.017</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>14.82</td><td class=num>14.82</td><td class=num>14.75</td><td class=num>14.75</td><td class=num>14.65</td><td class=num>+0.003</td><td class=num>&minus;0.070</td><td class=num>&minus;0.067</td><td class=num>&minus;0.170</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.66</td><td class=num>14.76</td><td class=num>14.53</td><td class=num>14.58</td><td class=num>14.64</td><td class=num>+0.100</td><td class=num>&minus;0.127</td><td class=num>&minus;0.073</td><td class=num>&minus;0.017</td></tr>'
    '<tr><td><b>Mean of the copies</b></td><td class=num>14.70</td><td class=num>14.67</td><td class=num>14.62</td><td class=num>14.64</td><td class=num>14.63</td><td class=num><b>&minus;0.023 &plusmn; 0.134</b></td><td class=num><b>&minus;0.076 &plusmn; 0.103</b></td><td class=num><b>&minus;0.056 &plusmn; 0.107</b></td><td class=num><b>&minus;0.068 &plusmn; 0.186</b></td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 55).</b> Blinds per game, paired game seed by game seed. No network was trained. shop14 found its rule OH, three parts in one, at &minus;0.169 against AO with no measured reading. This pass switched on one part at a time. '
    'Each arm minus AO is one of four tests fixed in the plan before the data. Because there are four, each interval in the bottom row is widened (Bonferroni, 2.4977 standard errors instead of 1.96) so that the four together keep a 5% chance of a false reading. The per-copy rows are point estimates. '
    'All four intervals contain zero: NO MEASURED READING for every part. That does not clear any part: the XAO and FSAO intervals still contain &minus;0.169. Every arm met its exposure gate (at least 30 of 300 games per copy). '
    'Wins of 900, descriptive only: PAO 9, XAO 8, FAO 9, FSAO 13, AO 8. Next (Round 17): a buy filter built from the joker picks the owner described, as a new test-time rule.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop14 (no training), Rust 0.2.3, the shop13c copies with OH (the owner&rsquo;s shop habits as a scripted rule at the agent&rsquo;s own shop exit) and AO (the joker-order rule), every cell played on obs v2, 300 panel seeds</th>'
    '<th class=num>A</th><th class=num>AO</th><th class=num>OH</th><th class=num>OHAO</th>'
    '<th class=num>P: OHAO &minus; AO (the rule)</th><th class=num>OH &minus; A</th><th class=num>OHAO &minus; OH</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>14.19</td><td class=num>14.62</td><td class=num>14.11</td><td class=num>14.52</td><td class=num>&minus;0.10 &plusmn; 0.29</td><td class=num>&minus;0.08 &plusmn; 0.25</td><td class=num>+0.41 &plusmn; 0.17</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>14.50</td><td class=num>14.82</td><td class=num>14.33</td><td class=num>14.59</td><td class=num>&minus;0.23 &plusmn; 0.29</td><td class=num>&minus;0.17 &plusmn; 0.28</td><td class=num>+0.26 &plusmn; 0.19</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.51</td><td class=num>14.66</td><td class=num>14.27</td><td class=num>14.48</td><td class=num>&minus;0.18 &plusmn; 0.28</td><td class=num>&minus;0.24 &plusmn; 0.27</td><td class=num>+0.21 &plusmn; 0.16</td></tr>'
    '<tr><td><b>Mean of the copies</b></td><td class=num>14.40</td><td class=num>14.70</td><td class=num>14.23</td><td class=num>14.53</td><td class=num><b>&minus;0.169 &plusmn; 0.169</b></td><td class=num>&minus;0.16 &plusmn; 0.16</td><td class=num>+0.29 &plusmn; 0.10</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 54).</b> Blinds per game, paired game seed by game seed, &plusmn; the 95% interval. '
    'No network was trained. OH is a scripted shop rule built from the owner&rsquo;s habits: buy and use a Planet for the most-played hand type, buy an xMult joker from a fixed list of 23, and on a full board sell a decaying or the weakest joker to make room. It acts only when the agent itself chooses to leave the shop, before AO, so it never interrupts the agent. '
    'P is the rule fixed in the plan before the data. Its interval runs from &minus;0.338 to +0.000294, so its upper end sits just above zero and P reads NO MEASURED READING, narrowly. All three copies point down. It is not evidence of no effect, and it does not show the rule is harmless. '
    'The other columns are descriptive. OH &minus; A lies below zero (CI &minus;0.321 to &minus;0.008), but it was not the pre-registered test. OH changed 194 / 213 / 214 of 300 games per copy (the gate was 30). '
    'Blinds in Antes 1&ndash;4, OHAO &minus; AO: &minus;0.01 (CI &minus;0.08 to +0.05). Wins: OHAO 13, AO 8 of 900 (OH 8, A 7), descriptive only, not a win-rate claim.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop13, Rust 0.2.3, the shop12c copies trained 1M more steps on obs v2, with half the training games started from a saved Ante 4+ state (shop13l) or all from Ante 1 (shop13c), every panel game played from Ante 1 on obs v2, 300 panel seeds</th>'
    '<th class=num>shop13c, A</th><th class=num>shop13c, AO</th><th class=num>shop13l, A</th><th class=num>shop13l, AO</th>'
    '<th class=num>P: shop13l &minus; shop13c, AO</th><th class=num>shop13l &minus; shop13c, A</th><th class=num>shop13l &minus; shop12c, AO (+1M more training)</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>14.19</td><td class=num>14.62</td><td class=num>13.97</td><td class=num>14.24</td><td class=num>&minus;0.37 &plusmn; 0.62</td><td class=num>&minus;0.22 &plusmn; 0.59</td><td class=num>&minus;0.19 &plusmn; 0.61</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>14.50</td><td class=num>14.82</td><td class=num>14.70</td><td class=num>15.08</td><td class=num>+0.26 &plusmn; 0.52</td><td class=num>+0.20 &plusmn; 0.49</td><td class=num>+0.97 &plusmn; 0.52</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.51</td><td class=num>14.66</td><td class=num>14.74</td><td class=num>15.02</td><td class=num>+0.37 &plusmn; 0.59</td><td class=num>+0.23 &plusmn; 0.55</td><td class=num>+0.27 &plusmn; 0.54</td></tr>'
    '<tr><td><b>Mean of the copies</b></td><td class=num>14.40</td><td class=num>14.70</td><td class=num>14.47</td><td class=num>14.78</td><td class=num><b>+0.08 &plusmn; 0.33</b></td><td class=num>+0.07 &plusmn; 0.31</td><td class=num>+0.35 &plusmn; 0.33</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 53).</b> Blinds per game, paired game seed by game seed, &plusmn; the 95% interval. '
    'Both arms start from the same shop12c copy and train the same 1M steps with the same reward. In shop13l, half the training games start from a saved Ante 4+ state of a training-only deal, never a panel deal, restored by exact replay of that deal&rsquo;s moves with a state-hash check on every restore. Late games are short (about 33 policy steps against 104), so half the games were about a quarter of the training steps (0.245 in every copy). '
    'P is the rule fixed in the plan before the data. Its interval spans zero, so it reads NO MEASURED READING, the outcome forecast before the data: two trained arms read only to about &plusmn;0.3. It is not evidence of no effect. The other columns are descriptive. The last column mixes late starts with 1M more training steps, so its interval above zero does not measure the late starts. '
    'Blinds in Antes 1&ndash;4 with AO: &minus;0.08 (CI &minus;0.25 to +0.10). Blinds from Ante 5 on, among games that reach Ante 5, AO: +0.26 per reaching game, unpaired, no interval, not a causal gain. '
    'Wins with AO: shop13l 21, shop13c 8 of 900 (arm A 17 and 7), descriptive only, not a win-rate claim.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop12, Rust 0.2.3, the shop10v copies trained 1M more steps on obs v2, with LH v2 as a hand-play teacher (shop12t) or without it (shop12c), every cell played on obs v2, 300 panel seeds</th>'
    '<th class=num>shop12c, A</th><th class=num>shop12c, AO</th><th class=num>shop12t, A</th><th class=num>shop12t, AO</th>'
    '<th class=num>P: shop12t &minus; shop12c, AO</th><th class=num>shop12t &minus; shop12c, A</th><th class=num>shop12t &minus; shop10v, AO</th><th class=num>shop12t, AO &minus; shop10v, LH2AO</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>14.09</td><td class=num>14.43</td><td class=num>14.13</td><td class=num>14.45</td><td class=num>+0.02 &plusmn; 0.54</td><td class=num>+0.04 &plusmn; 0.50</td><td class=num>+0.15 &plusmn; 0.50</td><td class=num>&minus;0.32 &plusmn; 0.51</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>13.83</td><td class=num>14.11</td><td class=num>14.14</td><td class=num>14.28</td><td class=num>+0.17 &plusmn; 0.53</td><td class=num>+0.31 &plusmn; 0.52</td><td class=num>+0.19 &plusmn; 0.55</td><td class=num>&minus;0.29 &plusmn; 0.57</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.47</td><td class=num>14.75</td><td class=num>14.61</td><td class=num>14.85</td><td class=num>+0.10 &plusmn; 0.57</td><td class=num>+0.13 &plusmn; 0.55</td><td class=num>+0.37 &plusmn; 0.57</td><td class=num>+0.06 &plusmn; 0.58</td></tr>'
    '<tr><td><b>Mean of the copies</b></td><td class=num>14.13</td><td class=num>14.43</td><td class=num>14.29</td><td class=num>14.53</td><td class=num><b>+0.10 &plusmn; 0.31</b></td><td class=num>+0.16 &plusmn; 0.30</td><td class=num>+0.23 &plusmn; 0.33</td><td class=num>&minus;0.19 &plusmn; 0.34</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 52).</b> Blinds per game, paired game seed by game seed, &plusmn; the 95% interval. '
    'Both arms start from the same shop10v copy and train the same 1M steps with the same reward. shop12t also takes one imitation step toward LH&rsquo;s hand choices from Ante 5 after every PPO update, on labels from 600 LH games per copy on fresh deals; plays are copied exactly, discards only as discard or not. '
    'P is the rule fixed in the plan before the data. The teaching took hold. On held-out decisions shop12t agreed with LH 0.65, 0.60 and 0.63 of the time against 0.47, 0.44 and 0.46 for shop12c (the gate is +0.05). P&rsquo;s interval spans zero, so it reads NO MEASURED READING, the outcome forecast before the data, because two trained arms read only to about &plusmn;0.3. It is not evidence of no effect. The other columns are descriptive; LH2AO (LH playing at test time, entry 51) is a reference, not a ceiling. '
    'Blinds in Antes 1&ndash;4 with AO: +0.05 (CI &minus;0.12 to +0.22), no measured early-play loss. '
    'Wins with AO: shop12t 14, shop12c 10 of 900 (arm A 11 and 11), too few to claim a change in win rate. '
    'The taught copies also changed their shop play, with more rerolls per shop visit in copies 1 and 2 and fewer in copy 3. The mechanism was not measured.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop11 (no training), Rust 0.2.3, the shop10v copies with LH v2 (a scripted lookahead plays the hands from Ante 5) and AO (the joker-order rule), every cell played on obs v2, 300 panel seeds</th>'
    '<th class=num>A</th><th class=num>AO</th><th class=num>LH2</th><th class=num>LH2AO</th>'
    '<th class=num>P: LH2AO &minus; AO (the rule)</th><th class=num>LH2 &minus; A</th><th class=num>LH2AO &minus; LH2</th><th class=num>Interaction</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>14.06</td><td class=num>14.30</td><td class=num>14.45</td><td class=num>14.77</td><td class=num>+0.47 &plusmn; 0.18</td><td class=num>+0.40 &plusmn; 0.18</td><td class=num>+0.32 &plusmn; 0.18</td><td class=num>+0.07 &plusmn; 0.12</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>13.79</td><td class=num>14.09</td><td class=num>14.24</td><td class=num>14.57</td><td class=num>+0.48 &plusmn; 0.20</td><td class=num>+0.46 &plusmn; 0.18</td><td class=num>+0.33 &plusmn; 0.16</td><td class=num>+0.02 &plusmn; 0.14</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.23</td><td class=num>14.48</td><td class=num>14.43</td><td class=num>14.79</td><td class=num>+0.31 &plusmn; 0.17</td><td class=num>+0.20 &plusmn; 0.15</td><td class=num>+0.36 &plusmn; 0.18</td><td class=num>+0.11 &plusmn; 0.11</td></tr>'
    '<tr><td><b>Mean of the copies</b></td><td class=num>14.02</td><td class=num>14.29</td><td class=num>14.38</td><td class=num>14.71</td><td class=num><b>+0.42 &plusmn; 0.12</b></td><td class=num>+0.35 &plusmn; 0.11</td><td class=num>+0.34 &plusmn; 0.12</td><td class=num>+0.07 &plusmn; 0.09</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 51).</b> Blinds per game, paired game seed by game seed, &plusmn; the 95% interval. '
    'A and AO are shop10&rsquo;s recorded cells; LH2 and LH2AO are new. LH v2 replaces the network&rsquo;s hands and discards from Ante 5 on an honest view: it steps aside when cards are face down or the joker order is hidden, never reads the draw-pile order and uses its own random numbers. '
    'P is the owner&rsquo;s rule, fixed before the data. The lower end of its interval is above zero, LH changed the network&rsquo;s choice in 229, 225 and 227 games of 300 (the gate is 30), and the loophole review is clean, so P reads HELPS. The other columns are descriptive. '
    'The interaction spans zero. The two gains roughly add, and nothing shows they reinforce each other. '
    'Wins: A 7, AO 9, LH2 11, LH2AO 12 of 900, too few to claim a change in win rate. '
    'HELPS is about blinds beaten by these three copies with a scripted hand player at test time, which took about 50 s a game in the smoke against about 2 s without it; it shows room for better late hand play, not that a trained network will reach it.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop10, Rust 0.2.3, the shop04c copies trained 1M more steps on obs v2 (shop10v), every cell played on obs v2, 300 panel seeds</th><th class=num>shop10v, AO</th>'
    '<th class=num>shop08c on obs v2, AO</th><th class=num>R1: shop10v &minus; shop04c on obs v2, AO</th><th class=num>R2: shop10v &minus; shop08c on obs v2, AO</th>'
    '<th class=num>R1 on arm A</th><th class=num>R2 on arm A</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>14.30</td><td class=num>14.46</td><td class=num>+0.33 &plusmn; 0.54</td><td class=num>&minus;0.16 &plusmn; 0.55</td><td class=num>+0.28 &plusmn; 0.53</td><td class=num>+0.05 &plusmn; 0.52</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>14.09</td><td class=num>14.34</td><td class=num>&minus;0.46 &plusmn; 0.53</td><td class=num>&minus;0.24 &plusmn; 0.56</td><td class=num>&minus;0.36 &plusmn; 0.50</td><td class=num>&minus;0.31 &plusmn; 0.51</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.48</td><td class=num>14.63</td><td class=num>&minus;0.07 &plusmn; 0.60</td><td class=num>&minus;0.15 &plusmn; 0.59</td><td class=num>+0.04 &plusmn; 0.58</td><td class=num>&minus;0.16 &plusmn; 0.57</td></tr>'
    '<tr><td><b>Mean of the copies</b></td><td class=num>14.29</td><td class=num>14.48</td><td class=num><b>&minus;0.07 &plusmn; 0.31</b></td><td class=num><b>&minus;0.18 &plusmn; 0.34</b></td><td class=num>&minus;0.02 &plusmn; 0.30</td><td class=num>&minus;0.14 &plusmn; 0.32</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 50).</b> Blinds per game, paired game seed by game seed, &plusmn; the 95% interval; descriptive, with no decision rule. '
    'The three shop04c networks trained 1M more steps on obs v2, so from now on they train and play on what a player can see. '
    'R1 compares them with their own starting point on obs v2 (the shop09 table below) and mixes the extra training with getting used to obs v2. '
    'R2 compares them with shop08c, the same copies trained 1M more steps on the old observation, both played on obs v2; that removes the extra training but still holds every obs v2 change and a different training build. '
    'Neither measures how much the old copies used hidden information. AO is the same fixed rule on both sides but acts on different shops, so the AO columns compare whole systems; the arm A columns compare the networks alone. '
    'Every interval spans zero; the expected gain in R1 did not show. Wins: 9 of 900 with AO, against 9 for shop04c and 13 for shop08c on obs v2, too few to compare. '
    'These copies are the base for the next measurement whatever these numbers show, as fixed before training.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop09 (no training), Rust 0.2.3, the shop04c copies (trained on obs v1) replayed on obs v2, 300 panel seeds</th><th class=num>AO on obs v2</th>'
    '<th class=num>AO on obs v1 (recorded, shop07)</th><th class=num>v2 &minus; v1 with AO (the frozen rule)</th>'
    '<th class=num>A: v2 &minus; v1 (descriptive)</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>13.97</td><td class=num>14.26</td><td class=num>&minus;0.29 &plusmn; 0.42</td><td class=num>&minus;0.14 &plusmn; 0.39</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>14.55</td><td class=num>14.45</td><td class=num>+0.11 &plusmn; 0.47</td><td class=num>&minus;0.02 &plusmn; 0.42</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.55</td><td class=num>14.69</td><td class=num>&minus;0.13 &plusmn; 0.49</td><td class=num>&minus;0.18 &plusmn; 0.49</td></tr>'
    '<tr><td><b>Mean of the copies</b></td><td class=num>14.36</td><td class=num>14.46</td><td class=num><b>&minus;0.11 &plusmn; 0.26 ESCALATE_TO_OWNER</b></td><td class=num>&minus;0.11 &plusmn; 0.24</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 49).</b> Blinds per game, paired game seed by game seed, &plusmn; the 95% interval. '
    'No training: the three shop04c networks play the panel again on obs v2, which removes what the old observation showed about the deck order, face-down cards, Amber Acorn&rsquo;s shuffled jokers, Stone cards and play counts, and switches some channels off during the four face-down bosses&rsquo; blinds. '
    'The frozen rule sent the result back to the owner if the lower end of the AO interval fell below &minus;0.3; it fell to &minus;0.37. '
    'The interval spans zero, so a drop is not resolved, and it does not show that nothing changed either. At this width any estimate below about &minus;0.04 fires the rule. '
    'The difference is not a measure of how much the copies used the hidden information: it also holds the public information obs v2 withholds, a different discard sample, on oversized action tables a different subset of offered actions (the action space and mask rules are unchanged), and inputs these networks never trained on. '
    'Wins: 9 against 10 of 900 with AO, too few to compare. The owner chose to retrain on obs v2 first (round 11).</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop08, Rust 0.2.3, the shop04c copies trained 1M more steps, 300 panel seeds, AO on</th><th class=num>shop08c (plain continuation)</th>'
    '<th class=num>shop08r (joker moves unmasked)</th><th class=num>shop08r &minus; shop08c (primary)</th>'
    '<th class=num>The same, AO off (descriptive)</th><th class=num>Games with an agent swap</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>14.58</td><td class=num>14.99</td><td class=num>+0.41 &plusmn; 0.52</td><td class=num>+0.34 &plusmn; 0.49</td><td class=num>169 of 300</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>14.40</td><td class=num>14.04</td><td class=num>&minus;0.35 &plusmn; 0.56</td><td class=num>&minus;0.35 &plusmn; 0.54</td><td class=num>122 of 300</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.92</td><td class=num>14.74</td><td class=num>&minus;0.18 &plusmn; 0.55</td><td class=num>&minus;0.07 &plusmn; 0.51</td><td class=num>45 of 300</td></tr>'
    '<tr><td><b>Mean of the copies</b></td><td class=num>14.63</td><td class=num>14.59</td><td class=num><b>&minus;0.04 &plusmn; 0.31 no measured reading</b></td><td class=num>&minus;0.03 &plusmn; 0.29</td><td class=num>above the frozen minimum of 30</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 48).</b> Blinds per game, paired game seed by game seed, &plusmn; the 95% interval. '
    'Both arms continue the shop04c copies for 1M steps with the same settings; in shop08r the agent may also move a joker one place left in the shop (at most 10 moves a visit), and each move is described to its shop head. '
    'The treatment is the whole amended recipe (AM1): its shop head starts with a learnable offset on the move scores, calibrated before training so that moves start rare (on average 2% of the probability at non-panel shop states with a move). '
    'Three trained copies on the panel every earlier agent played, with the legacy observation (it sees some hidden information); see <a href="lab_notebook.html#shop08-learned-order">entry 48</a> for what this does and does not test. '
    '<b>Correction (13 Nov 2026):</b> &ldquo;legacy observation&rdquo; was wrong. These copies use the honest observation, which still leaked hidden information in other places (<a href="lab_notebook.html#shop09-obs-v2">entry 49</a>). '
    'Both are scored with the shop07 joker-order rule (AO) firing as they leave the shop. '
    'The agent used the moves (exposure met), but a third or more of its swaps (33&ndash;41%) undid the swap just before, and the visits that reached the cap of 10 (12&ndash;21% of visits with a swap) held 44&ndash;59% of all swaps. '
    'The interval (&minus;0.35 to +0.27) cannot tell a small gain from a small loss; it is not evidence that learned reordering does nothing. '
    'AO added +0.30 to the treatment and +0.31 to the control (their difference, &minus;0.01, is unresolved), and without AO the arms differ by &minus;0.03, also unresolved. Wins: 16 against 12 of 900, too few to say anything about win rate.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop07 (no training), Rust 0.2.3, the shop04c copies, 300 panel seeds</th><th class=num>A (as trained)</th>'
    '<th class=num>AO (jokers reordered at shop exit, Antes 3&ndash;8)</th><th class=num>AO &minus; A (primary)</th><th class=num>LH &minus; A (lookahead hands, Ante 5+; descriptive)</th>'
    '<th class=num>Games AO changed</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>13.92</td><td class=num>14.26</td><td class=num>+0.34 &plusmn; 0.13</td><td class=num>+0.35 &plusmn; 0.17</td><td class=num>96 of 300</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>14.17</td><td class=num>14.45</td><td class=num>+0.28 &plusmn; 0.18</td><td class=num>+0.38 &plusmn; 0.16</td><td class=num>91 of 300</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.37</td><td class=num>14.69</td><td class=num>+0.32 &plusmn; 0.16</td><td class=num>+0.30 &plusmn; 0.19</td><td class=num>98 of 300</td></tr>'
    '<tr><td><b>Mean of the copies</b></td><td class=num>14.15</td><td class=num>14.47</td><td class=num><b>+0.31 &plusmn; 0.11 HELPS</b></td><td class=num>+0.35 &plusmn; 0.11 (LH &minus; AO +0.03 &plusmn; 0.15)</td><td class=num>above the frozen minimum of 30</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 47).</b> Blinds per game, paired game seed by game seed, &plusmn; the 95% interval. '
    'No training: each time the three shop04c networks leave the shop in Antes 3&ndash;8, a fixed rule swaps their jokers into the order with the highest exact Mult score for a plain hand. '
    'The order changed at 486 of 8,608 shop exits, in about a third of the games, and the agents cleared more blinds in Antes 4&ndash;7. '
    'The gain includes how the agent played on after the swap, not only the extra score; wins 10 against 8 say nothing about win rate. '
    'LH, a second arm, let a lookahead search (honest view: no peeking at face-down cards or the deck order) choose plays and discards from Ante 5: about the same gain as AO; the paired LH &minus; AO comparison (not pre-registered) cannot say which is better. LH ran on the owner&rsquo;s decision past its 4-hour timing limit (projected 4.26 h) and was paused once and resumed. '
    '<b>Correction (13 Nov 2026):</b> &ldquo;honest view&rdquo; was too strong. LH did not see face-down hand cards, but it read the exact draw pile, Stone bases and the real joker order under Amber Acorn, and seeded its draws from the deal number; the LH rows are not certified as using only what a player sees (<a href="lab_notebook.html#shop09-obs-v2">entry 49</a>).</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop06 (no training), Rust 0.2.3, the shop04c copies, 300 panel seeds</th><th class=num>A (as trained)</th>'
    '<th class=num>AF (no Popcorn / Ice Cream, Antes 4&ndash;7)</th><th class=num>AF &minus; A (primary)</th>'
    '<th class=num>Games the ban changed</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>13.92</td><td class=num>13.64</td><td class=num>&minus;0.29 &plusmn; 0.15</td><td class=num>74 of 300</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>14.17</td><td class=num>13.85</td><td class=num>&minus;0.32 &plusmn; 0.15</td><td class=num>74 of 300</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.37</td><td class=num>14.10</td><td class=num>&minus;0.27 &plusmn; 0.14</td><td class=num>84 of 300</td></tr>'
    '<tr><td><b>Mean of the copies</b></td><td class=num>14.15</td><td class=num>13.86</td><td class=num><b>&minus;0.29 &plusmn; 0.10 HURTS</b></td><td class=num>above the frozen minimum of 30</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 46).</b> Blinds per game, paired game seed by game seed, &plusmn; the 95% interval. '
    'No training: the three shop04c networks play the panel with buying or picking Popcorn and Ice Cream blocked in Antes 4&ndash;7 (Gros Michel and selling still allowed). '
    'The ban made them worse. In most affected games the first decision it changed came right after the agent sold a joker from a full board, consistent with interrupting a sell-then-buy swap; in copy 1 the agent often entered the next blind with fewer jokers. '
    'This rejects the restriction; it does not show that the two jokers are good buys. '
    'A new per-blind recorder (copy 1) shows late games lost on the last hand at a median 0.70&ndash;0.86 of the target, with five jokers and some discards unused.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop05 step 1 (no training), Rust 0.2.3, the shop04c copies, 300 panel seeds</th><th class=num>A (as trained)</th>'
    '<th class=num>AM (leave blocked while rich)</th><th class=num>AR (leave swapped for a reroll)</th>'
    '<th class=num>AM &minus; A (primary)</th><th class=num>AR &minus; A (descriptive)</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>13.92</td><td class=num>13.89</td><td class=num>14.41</td><td class=num>&minus;0.04 &plusmn; 0.29</td><td class=num>+0.49 &plusmn; 0.27</td></tr>'
    '<tr><td>Training seed 2</td><td class=num>14.17</td><td class=num>14.23</td><td class=num>14.18</td><td class=num>+0.06 &plusmn; 0.25</td><td class=num>+0.01 &plusmn; 0.21</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.37</td><td class=num>14.44</td><td class=num>14.47</td><td class=num>+0.07 &plusmn; 0.29</td><td class=num>+0.11 &plusmn; 0.27</td></tr>'
    '<tr><td><b>Mean of the copies</b></td><td class=num>14.15</td><td class=num>14.18</td><td class=num>14.35</td><td class=num><b>+0.03 &plusmn; 0.17 no measured reading</b></td><td class=num>+0.20 &plusmn; 0.17 (decides nothing)</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it (entry 45).</b> Blinds per game, paired game seed by game seed, &plusmn; the 95% interval. '
    'No training: the three shop04c networks play the panel three ways. In Antes 4&ndash;7, while the agent would still hold at least $25 '
    'after paying for a reroll, AM blocks leaving the shop for up to 5 actions per visit; AR replaces the agent\'s "leave" with a reroll '
    'under the same test. AM made the agent spend (money at the Ante 5 shop fell from about $63 to $39, joker buys per visit at Ante 4 '
    'doubled), with no measured change in blinds for these three copies on this panel (interval &minus;0.14 to +0.20): the pre-registered primary gives no measured reading, so no training step follows. '
    'A fifth of AM\'s forced actions were joker sales; 86% were followed by a new joker in the same visit, and no same-visit sell/buy trade made money. AR\'s +0.20 was a secondary readout, '
    'carried by copy 1, measured on the same deals; it decides nothing. Wins in 900 games: A 8, AM 4, AR 9.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop04 pass, Rust 0.2.3, 300 panel seeds, own shop</th><th class=num>shop03</th><th class=num>shop04c (control)</th>'
    '<th class=num>shop04s (Spectral nudge)</th><th class=num>shop04s &minus; shop04c</th><th class=num>shop04c &minus; shop03</th>'
    '<th class=num>Win panel, 3,000 deals: shop03 / 04c / 04s</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>13.55</td><td class=num>13.92</td><td class=num>14.66</td><td class=num>+0.74 &plusmn; 0.50</td><td class=num>+0.37 &plusmn; 0.50</td><td class=num>0.53% / 0.97% / 1.20%</td></tr>'
    '<tr><td>Training seed 2 (control crashed once, resumed)</td><td class=num>13.60</td><td class=num>14.17</td><td class=num>14.05</td><td class=num>&minus;0.12 &plusmn; 0.50</td><td class=num>+0.57 &plusmn; 0.50</td><td class=num>0.60% / 1.20% / 0.67%</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>14.22</td><td class=num>14.37</td><td class=num>14.06</td><td class=num>&minus;0.30 &plusmn; 0.47</td><td class=num>+0.15 &plusmn; 0.56</td><td class=num>1.10% / 0.87% / 1.53%</td></tr>'
    '<tr><td><b>Mean of the copies</b></td><td class=num>13.79</td><td class=num>14.15</td><td class=num>14.26</td><td class=num><b>+0.10 &plusmn; 0.28 no measured reading</b></td><td class=num><b>+0.37 &plusmn; 0.32 HELPS</b></td><td class=num>67 / 91 / 102 wins in 9,000 (descriptive)</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it.</b> Blinds per game, paired game seed by game seed, &plusmn; the 95% interval. '
    'shop04c continues shop03 for another 1M steps with the same recipe; shop04s does the same with a training-only '
    'Spectral nudge (in a quarter of training games a Spectral pack is opened for the agent) and two pack rules (always '
    'take The Soul, always take Black Hole from a Celestial pack). The Spectral recipe (nudge plus pack rules in training) gives no measured reading (+0.10, interval '
    '&minus;0.17 to +0.38), and the agent still almost never buys a Spectral pack itself in test games (1, 6 and 0 in '
    '300 per copy), so the Spectral idea did not take. The pack rules never fired in a test game. Continuing the control '
    'raised blinds on this panel for these three copies (HELPS), with no win-rate claim: 8 of 900 panel games won for '
    'each recipe. The win-panel percentages are per copy (Wilson intervals for all three recipes in entry 44); the spread between copies of one '
    'recipe is wider than the gap between recipes, and every copy is far below the 5% interim milestone.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>shop03 pass 1, Rust 0.2.3, 300 panel seeds, own shop</th><th class=num>shop02</th><th class=num>shop02x (control)</th>'
    '<th class=num>shop03</th><th class=num>shop03 &minus; shop02</th><th class=num>shop03 &minus; shop02x</th></tr>'
    '<tr><td>Training seed 1</td><td class=num>13.08</td><td class=num>13.48</td><td class=num>13.55</td><td class=num>+0.47 &plusmn; 0.51</td><td class=num>+0.07 &plusmn; 0.50</td></tr>'
    '<tr><td>Training seed 2 (control restarted after a crash)</td><td class=num>13.08</td><td class=num>13.12</td><td class=num>13.60</td><td class=num>+0.51 &plusmn; 0.55</td><td class=num>+0.48 &plusmn; 0.53</td></tr>'
    '<tr><td>Training seed 3</td><td class=num>13.59</td><td class=num>14.11</td><td class=num>14.22</td><td class=num>+0.62 &plusmn; 0.52</td><td class=num>+0.11 &plusmn; 0.53</td></tr>'
    '<tr><td><b>Mean of the copies</b></td><td class=num>13.25</td><td class=num>13.57</td><td class=num>13.79</td><td class=num><b>+0.54 &plusmn; 0.33 HELPS</b></td><td class=num><b>+0.22 &plusmn; 0.31 no measured reading</b></td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it.</b> Blinds per game, paired game seed by game seed, &plusmn; the 95% interval. '
    'Another 1M steps on Rust raises shop02 by about half a blind (the pre-registered HELPS), but the control, trained the '
    'same steps with hand play frozen, gets most of that too; what unfreezing hand play adds (+0.22) is unresolved. '
    'Wins: 8 of 900 games for shop03, 5 for shop02 and for the control. The control of seed 2 crashed once and restarted '
    'from its last checkpoint; the restart replayed training deals it had already seen, with an effect nobody can measure '
    'from these games. Against ft01 with shop C, shop03 REACHES C (+2.58 blinds); its gain comes late (Ante 7 cleared in 27% '
    'of the games that reach it, against 13% for shop02), while it enters the Ante 5 shop holding $69, far above the $25 '
    'where interest stops growing (entry 43). The intervals describe these three trained copies over the 300 panel games, '
    'not what new training seeds of the same recipe would score.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>Same network, 300 panel seeds, own shop</th><th class=num>42404f6</th><th class=num>Rust 0.2.3</th>'
    '<th class=num>Games that changed</th><th class=num>Wins</th></tr>'
    '<tr><td>shop02_s1</td><td class=num>13.07</td><td class=num>13.08</td><td class=num>1 / 300</td><td class=num>2 &rarr; 2</td></tr>'
    '<tr><td>shop02_s2</td><td class=num>13.06</td><td class=num>13.08</td><td class=num>3 / 300</td><td class=num>1 &rarr; 1</td></tr>'
    '<tr><td>shop02_s3</td><td class=num>13.60</td><td class=num>13.59</td><td class=num>7 / 300</td><td class=num>2 &rarr; 2</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it.</b> The engine change barely moves a trained network: 889 of 900 games end '
    'after the same number of blinds. These Rust rows (<code>data/jackdaw_0.2.3/</code>) are the baseline shop03 is '
    'compared with, game seed by game seed.</p>'
    '<div class="tablewrap"><table>'
    '<tr><th>Training speed, MacBook, warm start from shop02</th><th class=num>Steps/s per copy</th></tr>'
    '<tr><td>42404f6 (Python engine), 1 copy, 5 game workers</td><td class=num>251</td></tr>'
    '<tr><td>Rust 0.2.3, 1 copy, 5 game workers</td><td class=num>62</td></tr>'
    '<tr><td>Rust 0.2.3, 2 copies side by side, 5 workers each</td><td class=num>58, 63</td></tr>'
    '<tr><td>Rust 0.2.3, 3 copies side by side, 3 workers each</td><td class=num>49, 56, 50</td></tr>'
    '<tr><td>Rust 0.2.3, native route, 1 copy, 5 game environments</td><td class=num>673</td></tr>'
    '<tr><td>Rust 0.2.3, native route, 3 copies side by side, 5 each</td><td class=num>456, 459, 457</td></tr>'
    '<tr><td>shop03 pass 1 (native route, 3 copies side by side, whole run incl. checks)</td><td class=num>about 555</td></tr>'
    '</table></div>'
    '<p class="read"><b>How to read it.</b> On the official release Rust trains 4.0&times; slower than the Python engine '
    'for this recipe; every copy is above the 30 steps/s floor the owner set. The native route, which builds the '
    'observation inside Rust, trains 2.7&times; faster than the Python engine and gave the same first 12 updates as the '
    'official route; shop03 trained on it (owner decision A12), and every panel game is played on the official release.</p>')

# Text of the 42404f6 upgrade card; written from the replay (notebook entry "The simulator moves to jackdaw 42404f6").
UPGRADE_NOTE_42404f6 = ("On 31 Oct 2026 the project moves from jackdaw ca0c061 to 42404f6, upstream main's last Python-engine "
                        "commit: faster action enumeration and scoring, face-down cards hidden from jackdaw's hand features and "
                        "face-down jokers blanked, and Cerulean Bell's stale forced flag cleared. The same models are replayed on "
                        "the same 300 panel seeds with the same flags (<code>scripts/reevaluate.py</code>, "
                        "<code>data/jackdaw_42404f6/</code>). Mean blinds per run &plusmn; 95% CI across panel seeds.")
UPGRADE_READ_42404f6 = ("<b>How to read it.</b> From run07 on, every agent scores the same blinds on every panel seed on both "
                        "versions, with one exception: gapw01_s2 + C wins one more game (seed 100276, 23 &rarr; 24 blinds, at the "
                        "Amber Acorn boss, whose face-down jokers 42404f6 now hides). run01 to run06 read jackdaw&#39;s own hand "
                        "features, which now ignore face-down cards, so 1 to 12 games per row change and the means move by at most "
                        "0.04 blinds. run02&#39;s sampled row moves more (+0.20 &plusmn; 0.23) because one random stream feeds all 300 "
                        "games, so one changed game can shift the games after it. No conclusion changes; "
                        "<code>notes/decisions/reevaluate_42404f6_paired.txt</code> has every row.")

TEMPLATE = r"""<title>Balatro RL Results</title>
<meta name="claude:search" content="Results page of a reinforcement-learning project that trains agents to play the card game Balatro. It shows training curves, diagnostics and win rates on a fixed evaluation panel as charts and tables. Also called the results dashboard.">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@500;600;700&family=IBM+Plex+Sans:ital,wght@0,400;0,500;0,600;1,400&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
/* Layout: takeaway, headline tiles, then chart cards two-up; same tokens as the other pages.
   Generated by scripts/build_results_page.py; data is embedded at the bottom. */
:root {
  --bg: #f4f0e6; --fg: #1c221e; --muted: #5f6a63; --panel: #fffdf8; --line: #d8d1c0;
  --felt: #1e6b45; --felt-soft: #e2efe6; --chip: #bf3a3a; --chip-soft: #f6e3e1;
  --gold: #a97b1f; --gold-soft: #f3ead0; --ink-code: #22302a; --grid: #e6e0d2;
  --s1: #1e6b45; --s2: #bf3a3a; --s3: #a97b1f; --s4: #4f6fa8; --pr-run10: #2f66c4; --pr-look: #a97b1f; --pr-clone: #8a4fb0;
  --font-display: "Chakra Petch", "Avenir Next Condensed", "Helvetica Neue", Arial, sans-serif;
  --font-body: "IBM Plex Sans", "Helvetica Neue", Arial, sans-serif;
  --font-mono: "IBM Plex Mono", "SFMono-Regular", Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --bg: #0f1a14; --fg: #e9e6dc; --muted: #9ba79f; --panel: #16251d; --line: #2a3d32;
    --felt: #45b67f; --felt-soft: #173427; --chip: #e2645c; --chip-soft: #3a1f1f;
    --gold: #d9ab45; --gold-soft: #332a14; --ink-code: #0b120e; --grid: #22352b;
    --s1: #45b67f; --s2: #e2645c; --s3: #d9ab45; --s4: #7f9fd6; --pr-run10: #5b8ee6; --pr-look: #b88a22; --pr-clone: #b07fd6; color-scheme: dark;
  }
}
:root[data-theme="dark"] {
  --bg: #0f1a14; --fg: #e9e6dc; --muted: #9ba79f; --panel: #16251d; --line: #2a3d32;
  --felt: #45b67f; --felt-soft: #173427; --chip: #e2645c; --chip-soft: #3a1f1f;
  --gold: #d9ab45; --gold-soft: #332a14; --ink-code: #0b120e; --grid: #22352b;
  --s1: #45b67f; --s2: #e2645c; --s3: #d9ab45; --s4: #7f9fd6; --pr-run10: #5b8ee6; --pr-look: #b88a22; --pr-clone: #b07fd6; color-scheme: dark;
}
* { box-sizing: border-box; }
body { background: var(--bg); color: var(--fg); font-family: var(--font-body); font-size: 16px; line-height: 1.5; margin: 0; }
.wrap { max-width: 1100px; margin: 0 auto; padding-block: 0 70px; padding-inline: 20px; }
h1, h2, h3 { font-family: var(--font-display); line-height: 1.15; text-wrap: balance; margin: 0; }
h1 { font-size: clamp(1.8rem, 5vw, 2.8rem); font-weight: 700; }
h2 { font-size: 1.05rem; font-weight: 600; }
a { color: var(--felt); }
code { font-family: var(--font-mono); font-size: 0.88em; background: var(--felt-soft); padding: 1px 5px; border-radius: 4px; }
.eyebrow { font-family: var(--font-display); font-size: 0.76rem; letter-spacing: 0.14em; text-transform: uppercase; color: var(--muted); font-weight: 600; }
header { padding-block: 40px 14px; display: grid; gap: 10px; }
.take { font-size: 1.08rem; max-width: 70ch; }
.crumbs { font-size: 0.88rem; color: var(--muted); }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 12rem), 1fr)); gap: 12px; margin: 14px 0; }
.tile { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px; min-width: 0; }
.tile.best { border-color: var(--felt); background: var(--felt-soft); }
.tile .k { font-family: var(--font-display); font-size: 0.72rem; letter-spacing: 0.1em; text-transform: uppercase; color: var(--muted); }
.tile .v { font-family: var(--font-display); font-size: 2rem; font-weight: 700; line-height: 1.1; font-variant-numeric: tabular-nums; margin: 4px 0 2px; }
.tile .s { font-size: 0.84rem; color: var(--muted); font-variant-numeric: tabular-nums; }
.grid.one { grid-template-columns: 1fr; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 24rem), 1fr)); gap: 14px; margin: 14px 0; }
.card { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 16px 18px; min-width: 0; }
.card .note { font-size: 0.86rem; color: var(--muted); margin: 2px 0 10px; }
.card .read { font-size: 0.9rem; margin: 10px 0 0; padding-top: 10px; border-top: 1px dashed var(--line); }
.chart { position: relative; }
.chart svg { width: 100%; height: auto; display: block; overflow: visible; }
.tip { position: absolute; pointer-events: none; display: none; background: var(--panel); border: 1px solid var(--line); border-radius: 6px; box-shadow: 0 4px 14px rgba(0,0,0,.12); padding: 6px 9px; font-size: 0.8rem; white-space: nowrap; }
.tip i, .legend i { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 6px; vertical-align: middle; }
.legend { display: flex; gap: 14px; flex-wrap: wrap; font-size: 0.84rem; color: var(--muted); margin-top: 6px; }
.svgt { font-family: var(--font-mono); font-size: 11px; fill: var(--muted); }
.tablewrap { overflow-x: auto; }
table { border-collapse: collapse; width: 100%; font-size: 0.9rem; font-variant-numeric: tabular-nums; }
th, td { text-align: left; padding: 7px 9px; border-bottom: 1px solid var(--line); vertical-align: top; }
th { font-family: var(--font-display); font-size: 0.76rem; letter-spacing: 0.06em; text-transform: uppercase; color: var(--muted); font-weight: 600; }
td.num, th.num { text-align: right; }
tr.best td { background: var(--felt-soft); }
.foot { margin-top: 36px; font-size: 0.86rem; color: var(--muted); border-top: 1px solid var(--line); padding-top: 12px; }
</style>

<div class="wrap">
<header>
  <div class="eyebrow">Balatro RL · Results · updated __DATE__</div>
  <h1>What the agents have done so far</h1>
  <p class="take" id="take"></p>
  <p class="crumbs">Every number comes from <code>data/*.csv</code>, produced by <code>scripts/evaluate.py</code> and the TensorBoard logs. Rebuild with <code>scripts/build_results_page.py</code>. Companions: <a href="lab_notebook.html">lab notebook</a> · <a href="https://claude.ai/artifact/Srch9S8XhU41Qm9qrNv2CE">project map</a> · <a href="https://claude.ai/artifact/AeNegG3AcgUxvGq4E2E5iA">RL primer</a>.</p>
</header>

<div class="tiles" id="tiles"></div>

<div class="grid one">
  <div class="card" id="v3">
    <h2>v3: new networks that make every decision, by engine version</h2>
    __V3_TABLE__
  </div>
</div>

<div class="grid one">
  <div class="card" id="rust-0.2.3">
    <h2>Simulator move in progress: jackdaw 0.2.3 (Rust)</h2>
    __RUST_CARD__
  </div>
</div>

<div class="grid one">
  <div class="card" id="upgrade-42404f6">
    <h2>Simulator upgrade: every agent re-evaluated on jackdaw 42404f6</h2>
    <p class="note">__UPGRADE_NOTE_42404f6__</p>
    <div class="tablewrap"><table>
      <tr><th>Agent</th><th class=num>ca0c061</th><th class=num>42404f6</th><th class=num>Change</th><th class=num>Best run (42404f6)</th></tr>
      __UPGRADE_ROWS_ca0c061_42404f6__
    </table></div>
    <p class="read">__UPGRADE_READ_42404f6__</p>
  </div>
</div>

<div class="grid one">
  <div class="card" id="upgrade">
    <h2>Simulator upgrade: every agent re-evaluated on jackdaw ca0c061</h2>
    <p class="note">Every number on this page below this card was measured on jackdaw e66de78. On 16 Oct 2026 the project moved to ca0c061 (upstream fixes for issues #19–#24: consumables usable while a pack is open, Observatory, Credit Card, Baseball Card, Glass Joker). The same models were replayed on the same 300 panel seeds with the same flags (<code>scripts/reevaluate.py</code>, <code>data/jackdaw_ca0c061/</code>). Rows measured in the mutated game (entry 19) are not replayed; their real-game rows are. Mean blinds per run ± 95% CI across panel seeds.</p>
    <div class="tablewrap"><table>
      <tr><th>Agent</th><th class=num>e66de78</th><th class=num>ca0c061</th><th class=num>Change</th><th class=num>Best run (ca0c061)</th></tr>
      __UPGRADE_ROWS_e66de78_ca0c061__
    </table></div>
    <p class="read" id="upgrade-read"><b>How to read it.</b> Nothing on this page changes its meaning. Every change is between −0.18 and +0.15 blinds, inside each row's own interval; 0 to 53 of the 300 games come out differently, the ones where a changed rule comes into play. Paired seed for seed on the new simulator, run06 still leads run05r by +3.32 / +2.10 / +2.65 blinds per run (e66de78: +3.38 / +2.07 / +2.61), and run05r against run04 at 5M is +0.60 / +0.61 / +0.01 (e66de78: +0.83 / +0.62 / −0.03), so the hand summary alone is still not a measured improvement. Seed for seed, run06 and run05r move by −0.13 to −0.01 blinds; only run06_s1's interval (−0.13 ± 0.11) excludes zero. The lookahead baseline was not replayed (over an hour of compute). No run reaches the Ante 8 boss on either version. From run07 on, results are measured on ca0c061 only (notebook entry 21).</p>
  </div>
</div>

<div class="grid one">
  <div class="card">
    <h2>run07: the honest observation against run06, seed for seed, on jackdaw ca0c061</h2>
    <p class="note">run07 is run06 with an observation limited to what a player can know (notebook entry 22): random effects shown as a lower and an upper bound instead of the roll that is about to happen, hands left and The Tooth's charge as the engine applies them, and face-down cards hidden, including from jackdaw's own best-hand features. Combos containing a face-down card get no menu score. Both trained 5M steps, seeds 1–3; run06 trained on e66de78 and is replayed here on ca0c061, run07 trained on ca0c061. Distribution of blinds beaten over the same 300 panel seeds.</p>
    <div class="chart" id="c-run07"><div class="tip"></div></div>
    <div class="legend" id="l-run07"></div>
    <p class="read"><b>How to read it.</b> The two distributions sit on top of each other. Blinds per run: run07 7.87 / 7.63 / 7.77 against run06 8.19 / 7.64 / 7.52; seed for seed −0.32 ± 0.46, −0.01 ± 0.48 and +0.25 ± 0.46, every interval including zero, so the pre-registered rule reads “no measured cost” (the improvement rule is not met). run07 plays the best combo on offer more often (68 / 66 / 69% against 64 / 65 / 64%), but it also learned to use consumables inside packs, which run06 never learned, so that gain cannot be credited to the observation alone. The cost shows at the four bosses that deal cards face down: runs that reach them end there 31–39% of the time, against 14–16% for run06 and 19–21% at other bosses for both. run06 played a face-down card in 74–76% of its plays there; run07, which gets no score for such combos, in 32–39%. The score check found no unexplained play in about 15,800, so the bounds held throughout.</p>
  </div>
</div>

<div class="grid one">
  <div class="card">
    <h2>run07 with a scripted shop: the same hand play, a shop that values what it buys</h2>
    <p class="note">No training (notebook entry 24). run07 plays every hand and blind choice as trained; a rule-based controller runs the shop and the packs. It values each joker as the score with it minus the score without it, on 32 hands dealt from the current deck, divided by the next boss's target, and buys the best value per dollar. Gold: run07 as is. Blue: the scripted shop without a money reserve (arm C). Same 300 panel seeds, each run07 seed, jackdaw ca0c061.</p>
    <div class="chart" id="c-shop"><div class="tip"></div></div>
    <div class="legend" id="l-shop"></div>
    <p class="read"><b>How to read it.</b> The blue distribution sits about three and a half blinds to the right. Blinds per run: run07 as is 7.87 / 7.63 / 7.77; with the scripted shop 11.21 / 11.74 / 11.38, seed for seed +3.34 ± 0.54, +4.11 ± 0.57 and +3.61 ± 0.55. Runs that reach Ante 5 or later rise from 8.8% to 48%, and 7 of the 900 games beat the Ante 8 boss, the project's first wins in the real game (11 across all arms, each replayed with a check that the shop never wrote to the game). The pre-registered rule asked this of the scripted shop <i>with</i> a $0→$25 money reserve (arm D): +2.55 / +2.95 / +2.47 and 42% reaching Ante 5, so it is met: the shop, not hand play, held run07 at Ante 4. The reserve itself costs about one blind per run against arm C, because saving in Ante 1–2 delays the first jokers. run07's own shop under the same money rules (arm B) falls to 4.00 / 6.73 / 5.57: with its preferred purchase masked it sells its jokers, a policy pushed off its training distribution rather than a verdict on money. The scripted shop values jokers as they are now, so it favours jokers that decay (Popcorn, Ice Cream, Gros Michel are three of its five most bought); stage 2 values them over the rest of the ante.</p>
    <p class="read"><b>Stage 2 (entry 25).</b> Valuing jokers over the rest of the ante and paying money jokers in value made the shop <i>worse</i>: seed for seed −0.97 ± 0.37, −1.29 ± 0.34 and −1.13 ± 0.33 blinds against stage 1, every interval below zero, as pre-registered. The decaying jokers were bought less, as intended, but the simulated hands never discard, so Delayed Gratification (pays for unused discards) was valued like a ×Mult joker and became the most bought joker. A reserve that starts at Ante 3 cost a further 0.24–0.36 blinds. Stage 1 remains the best shop.</p>
    <p class="read"><b>The forward simulation alone (C2s, entry 26).</b> With the economy term off, the stage 2 valuation scores 11.42 / 11.71 / 11.45 blinds per run: seed for seed +0.21, −0.03 and +0.07 against stage 1, every interval including zero, so no measured difference; against stage 2 it is +1.2 blinds on every seed, which confirms that the economy term caused the loss.</p>
  </div>
</div>

<div class="grid one">
  <div class="card">
    <h2>run08: the same recipe trained with the scripted shop making every shop decision</h2>
    <p class="note">run08 is run07's recipe with one change: during training, scripted shop C (the blue arm above) runs every shop and pack decision, so the agent practises hand play on the boards that shop builds (notebook entry 27). Both are evaluated the same way: their own hand play and blind choices, shop C in the shop. Blue: run07 + shop C. Green: run08 + shop C. Seeds 1–3, 5M agent decisions each, the same 300 panel seeds, jackdaw ca0c061.</p>
    <div class="chart" id="c-run08"><div class="tip"></div></div>
    <div class="legend" id="l-run08"></div>
    <p class="read"><b>How to read it.</b> The two distributions sit on top of each other. Blinds per run: run08 11.54 / 11.28 / 11.35 against run07 11.21 / 11.74 / 11.38; seed for seed +0.33 ± 0.46, −0.46 ± 0.41 and −0.03 ± 0.45. The pre-registered rule needed all three intervals on one side of zero, so the reading is “no measured difference”. The 3.35M checkpoints, which had about as much hand-play practice as run07, and the 2M checkpoints read the same. Runs reaching Ante 5 or later: 47% against 48%. Played from the same position with the same deck order on the blinds where run07's runs ended, run08 and run07 clear the same share greedily (31% each) and run08 slightly fewer when sampled (21.5% against 23.9%); on run08's own fatal blinds the result is the same. Training on stronger boards did not make the hand play better. With its own shop, which it never trained, run08 scores 2.8–3.0 blinds per run.</p>
  </div>
</div>

<div class="grid one">
  <div class="card">
    <h2>run08 to run10 against run07, seed for seed, all with shop C</h2>
    <p class="note">Every PPO change since run07 is measured the same way: the trained copy plays its hands and picks its blinds, scripted shop C makes every shop decision, and the result on each of the 300 panel seeds is subtracted from the paired run07 copy's (entries 27, 31 and 32). A dot is the mean difference in blinds per run; the bar is its 95% interval. A recipe improves only if every copy's bar sits right of zero. Blue: run10, five completed seeds (verdict: no measured difference, entry 32). Gray: earlier recipes. Gold: the scripted lookahead player, the teacher candidate.</p>
    <div class="chart" id="c-paired"><div class="tip"></div></div>
    <div class="legend" id="l-paired"></div>
    <p class="read"><b>How to read it.</b> __PAIRED_READ__</p>
    <details><summary>Table view</summary><div class="tablewrap"><table><thead><tr><th>Recipe</th><th>Model</th><th>Paired with</th><th class="num">Blinds / run with C</th><th class="num">Difference ± 95% CI</th></tr></thead><tbody>
__PAIRED_ROWS__
    </tbody></table></div></details>
  </div>
</div>

<div class="grid one">
  <div class="card" id="own-shop">
    <h2>Own shop: the shop recipes (shop01 to shop02)</h2>
    <p class="note">&ldquo;Own shop&rdquo; means a learned shop head, trained for the shop, makes every shop decision; no scripted shop helps. Each copy keeps ft01&#39;s hand player (training seeds 1 to 3, 1M steps), so every result on each of the 300 panel seeds is subtracted from ft01 at 1M with shop C, the same hand player with the same training seed (entries 39 to 42). A dot is the mean difference in blinds per run; the bar is its 95% interval. Copies-mean rows average the three copies game by game, so they cover 900 games; their &plusmn; is the 95% interval of that average across the 300 panel seeds. shop02c and shop02c3 are secondary rows: shop02 with the two sell rules of entry 41 added. Measured on jackdaw 42404f6, greedy play.</p>
    <div class="chart" id="c-ownshop"><div class="tip"></div></div>
    <div class="legend" id="l-ownshop"></div>
    <div class="tablewrap"><table><thead><tr><th>Recipe</th><th>Copy</th><th class="num">Own shop: blinds / run &plusmn; 95% CI</th><th class="num">Wins</th><th class="num">ft01 + C wins</th><th class="num">Minus ft01 + C &plusmn; 95% CI</th></tr></thead><tbody>
__OWN_SHOP_ROWS__
    </tbody></table></div>
    <p class="read"><b>How to read it.</b> __OWN_SHOP_READ__</p>
  </div>
</div>

<div class="grid">
  <div class="card">
    <h2>Learning curve: blinds beaten during training</h2>
    <p class="note">Moving average over the last 200 training episodes, logged after each PPO update. The four 5M-step runs (run03 and its seeds 1–3) span the axis; the four 1M-step runs occupy the left fifth. Thin green lines: seeds 1–3 of the 1M recipe (run02_s*); thin blue lines: seeds 1–3 of the 5M recipe (run03_s*). Dashed line: Ante 1 cleared (3 blinds). run04_s* and run05_s* (entries 16–18) were trained to 2M and then continued to 5M, so their curves also span the axis.</p>
    <div class="chart" id="c-train"><div class="tip"></div></div>
    <div class="legend" id="l-train"></div>
    <p class="read"><b>How to read it.</b> run01 never leaves zero: it learned to stall instead of play. run02 (seed 0) trails its three sibling seeds until 600k steps, then takes off between 800k and 1M while they plateau near 0.6: at this budget the recipe's result depends on whether the takeoff happens before the steps run out. run03 is seed 0 continued: identical to run02 through 1M, about 3 blinds by 3M, then it wanders between 2 and 3.6 for the last three million steps with no trend. Its three sibling seeds are their 1M copies continued (identical curves through 1M): all three leave the 0.6 plateau between 1M and 2M, seeds 1 and 3 settle near 2.2–2.7, and seed 2 is slower and still climbing at 5M (1.2 at 2M, 2.2 at 4M). All eight copies were dealt the same games (jackdaw seeds episodes by environment index, not by <code>--seed</code>), so their spread is initialisation and sampling variance alone.</p>
  </div>
  <div class="card">
    <h2>Where runs end on the 300-seed panel</h2>
    <p class="note">For each agent, how many of the same 300 held-out seeds ended with exactly k blinds beaten. 3 = Ante 1 cleared, 6 = Ante 2, 9 = Ante 3.</p>
    <div class="chart" id="c-hist"><div class="tip"></div></div>
    <div class="legend" id="l-hist"></div>
    <p class="read"><b>How to read it.</b> Random and run01 are a single bar at 0. run02 beats the Small Blind on 81% of seeds, clears Ante 1 on 24%, and gets past Ante 2 on 7%. run03 moves the whole distribution right: Small Blind on 89%, Ante 1 on 44%, Ante 2 on 21%, Ante 3 on 10%, with two seeds reaching Ante 5. The three sibling seeds of run03 (table below; not drawn) sit between run02 and run03 from Ante 1 on: Ante 1 cleared on 28–40%, Ante 2 on 12–20%, Ante 3 on 4–10%. On the Small Blind alone seed 2 trails run02 (75% against 81%); seeds 1 and 3 beat it on 84% and 86%. The long right tail is seeds where the first shops happened to offer something useful.</p>
  </div>
</div>

<div class="grid one">
  <div class="card">
    <h2>The action-table fix: full table against legacy, seed for seed, at 2M steps</h2>
    <p class="note">run04 trains the run02 recipe on the full 218-combo table (notebook entry 16). Each run04 seed is paired with the legacy-table run03 copy of the same seed, stopped at its 2M checkpoint: same seed, same deals, same budget, only the action table differs.</p>
    <div class="chart" id="c-fix"><div class="tip"></div></div>
    <div class="legend" id="l-fix"></div>
    <p class="read"><b>How to read it.</b> Light bars are the legacy checkpoints, dark bars the full-table runs. Every pair moves right: Ante 1 cleared on 47 / 53 / 45% against 32 / 16 / 28%, Ante 2 on 28 / 28 / 24% against 15 / 6 / 12%. Across seeds, 3.95 ± 0.23 blinds against 2.25 ± 0.61; the worst full-table seed beats the best legacy seed, at the same budget, and beats the best 5M legacy model (3.44).</p>
  </div>
</div>

<div class="grid one">
  <div class="card">
    <h2>The hand-summary observation: run05 against run04, seed for seed</h2>
    <p class="note">run05 is run04 plus 46 numbers in the observation (best achievable score vs chips needed, hand type, best per hand type, cards short of a straight or flush, draw-pile composition; notebook entry 17). Same seeds, same deals, same 2M budget; light bars run04, dark bars run05. <b>Corrected (entry 19):</b> the hand summary wrote into the live game from run05 on, so run05 was trained and first evaluated in a mutated game; the bars show the same run05 models played in the real game.</p>
    <div class="chart" id="c-feat"><div class="tip"></div></div>
    <div class="legend" id="l-feat"></div>
    <p class="read"><b>How to read it.</b> In the real game run05 scores 4.07 / 4.39 / 2.88 blinds against run04's 3.96 / 4.18 / 3.72 (per panel seed +0.11, +0.21, −0.84). Across seeds 3.78 ± 0.80 against 3.95 ± 0.23: no measured difference. The published figures (4.35 / 5.11 / 3.16, five runs reaching the Ante 8 boss and one win) came from the mutated game and do not reproduce: no run05 model passes 17 blinds in the real game, and the win does not happen.</p>
  </div>
</div>

<div class="grid one">
  <div class="card">
    <h2>The same pairs continued to 5M steps</h2>
    <p class="note">Each 2M model above, continued to 5M steps with the same seed, flags and run folder (notebook entry 18). The decision rule was written before launch: the features count as a win only if every run05 seed beats its run04 pair and run05's spread across seeds shrinks. Light bars run04, dark bars run05, both in the real game (entry 19 corrects entry 18, which played run05 in the mutated game).</p>
    <div class="chart" id="c-feat5"><div class="tip"></div></div>
    <div class="legend" id="l-feat5"></div>
    <p class="read"><b>How to read it.</b> In the real game run05 scores 4.99 / 4.77 / 4.78 against run04's 4.12 / 4.98 / 4.95; per panel seed +0.88 ± 0.49, −0.20 ± 0.42 and −0.17 ± 0.48. Only seed 1 is above its pair, so the pre-registered rule is not met: across seeds 4.85 ± 0.12 against 4.68 ± 0.49, no measured difference in blinds. Entry 18's "every seed above its pair" (5.69 / 5.40 / 5.38) was measured in the mutated game. What survives the correction is the discard change: discards thrown while already holding a winning hand are 24–28% for run04 and 8–11% for run05, on every seed. A retrained run05 (run05r, entry 20) answers whether the features help when they are learned in the real game.</p>
  </div>
</div>

<div class="grid one">
  <div class="card">
    <h2>The scored menu: run06 against run05r, seed for seed, at 5M steps</h2>
    <p class="note">run05r is run05 retrained from scratch in the corrected game (entry 19). run06 adds the scored menu: each PlayHand slot carries its combo's score ÷ chips still needed, and the policy adds a learned multiple of it to that slot's logit (notebook entry 20). Same seeds, same deals, same 5M budget, trained together. Light bars run05r, dark bars run06. Both rules were written before launch.</p>
    <div class="chart" id="c-menu"><div class="tip"></div></div>
    <div class="legend" id="l-menu"></div>
    <p class="read"><b>How to read it.</b> Every run06 seed moves the whole distribution right. Blinds per run: 8.32 / 7.67 / 7.53 against 4.94 / 5.60 / 4.91. Seed for seed on the same panel seeds that is +3.38 ± 0.49, +2.07 ± 0.48 and +2.61 ± 0.45, each well clear of zero; across seeds 7.84 ± 0.42 against 5.15 ± 0.39. Ante 1 is cleared on 91–92% of seeds (run05r 60–70%, the lookahead player 78%) and Ante 2 on 68–75% (36–44%). The pre-registered primary metric, playing the best combo on offer, rose from 36–39% to 63–65% on every seed. The 2M checkpoints (6.28–6.81 blinds) already beat every 5M model of every earlier recipe. No run reached the Ante 8 boss (best 22 blinds). <b>Caveat:</b> the predicted scores in the menu include the outcome of random effects (Misprint, Lucky cards) before they are rolled, information a player does not have; a no-peek check (the same models with the observation scored on an independent generator) changed run06 by at most 0.04 blinds and left its lead over run05r at +3.40 / +2.07 / +2.56, so the gain does not depend on it (entry 20). run05r against run04 in the real game: +0.83, +0.62 and −0.03 per seed, so the hand summary alone is still not a measured improvement in blinds, though it cuts discards thrown while holding a winning hand from 24–28% to 7–12%.</p>
  </div>
</div>

<div class="grid one">
  <div class="card">
    <h2>Hand play alone: scripted players against the learned agent</h2>
    <p class="note">Three scripted players that never buy anything (notebook entry 15), on the same 300 seeds: <b>greedy</b> plays the highest-scoring combo in its hand and never discards; <b>greedy-discard</b> discards everything outside its best combo when that combo cannot clear the blind; <b>lookahead</b> samples replacement cards from the unseen deck to estimate, for each play or discard, the chance of clearing the blind within the hands left. run03 is the learned agent, shop included.</p>
    <div class="chart" id="c-base"><div class="tip"></div></div>
    <div class="legend" id="l-base"></div>
    <p class="read"><b>How to read it.</b> Without jokers, hand play alone ends at Ante 2 (800 chips in four hands is out of reach for a plain deck), so every scripted player's bars stop at 4–6 blinds. The question is Ante 1: lookahead clears it on 78% of seeds, greedy-discard on 36%, greedy on 7%; run03 on 44%, but across the recipe's four training seeds 35 ± 8%, level with the one-line heuristic, and that with a shop the scripted players never use. One lookahead run in 300 passed Ante 2 without a single joker; run03's long right tail comes from what the shop happened to sell it.</p>
  </div>
</div>

<div class="grid">
  <div class="card">
    <h2>Diagnostic: policy entropy</h2>
    <p class="note">SB3 logs minus-entropy. −6.2 would be "uniform over 500 actions"; 0 is "always the same action". Primer §3 and notebook entry 6.</p>
    <div class="chart" id="c-ent"><div class="tip"></div></div>
    <div class="legend" id="l-ent"></div>
    <p class="read"><b>How to read it.</b> All start near −5 (close to uniform). run01 jumps to −0.9 by 200k steps, having found its stalling habit, then drifts back to −2.3 as it dithers between equivalent idle actions. run02 settles around −0.8: decisive, still exploring a little. Its sibling seeds end between −0.26 and −0.66, the lowest-entropy copy (seed 1) being the one that plateaued earliest. run03 stays near −0.85 for four million steps: the entropy bonus holds it there.</p>
  </div>
  <div class="card">
    <h2>Diagnostic: critic's explained variance</h2>
    <p class="note">How well the value head predicts what actually happens next (1 = perfect, 0 = no better than a constant; values below −0.5 are drawn at −0.5). Primer §2 and §4.2.</p>
    <div class="chart" id="c-ev"><div class="tip"></div></div>
    <div class="legend" id="l-ev"></div>
    <p class="read"><b>How to read it.</b> run01's critic gets <i>worse</i> over time (0.7 at 100k → 0.1 at the end): once the policy stalls, every episode looks the same until the step cap, and the value head has nothing to predict with. run02's climbs to ~0.33 and its siblings to 0.34–0.42. run03's reaches ~0.38 and stays there: the critic explains little more at 5M than at 1M, which fits a policy that stopped improving.</p>
  </div>
</div>

<div class="grid one">
  <div class="card">
    <h2>Evaluation table</h2>
    <p class="note">Same 300 held-out seeds (ids 100000–100299) for every agent; training never sees them. Greedy = take the most probable action; sampled = draw from the policy. ± is a 95% confidence interval across the 300 seeds for one trained model; the spread across training seeds (run02 vs run02_s1–s3, run03 vs run03_s1–s3) is a different and here much larger quantity.</p>
    <div class="tablewrap"><table id="t-eval"><thead><tr><th>Agent</th><th>Mode</th><th class="num">Seeds</th><th class="num">Blinds / run</th><th class="num">±</th><th class="num">Mean ante</th><th class="num">Max blinds</th><th class="num">Win %</th><th class="num">Steps / run</th><th>Setup</th></tr></thead><tbody></tbody></table></div>
  </div>
  <div class="card">
    <h2>Runs</h2>
    <p class="note">What changed between runs. All: MaskablePPO with SB3 defaults, 8 parallel simulators, Red Deck, White Stake. run02_s1–s3 are the run02 recipe with training seeds 1–3; they trained alongside run03, so their steps/s are not comparable with run02's. run03_s1–s3 are the same recipe for 5M steps: s1 and s2 trained at the same time as each other and s3 alone, so only s3's steps/s is a clean figure (sharing the machine with one other run costs about 9%). The @5M rows are the 2M runs continued: their minutes and steps/s cover the 3M-step continuation only, three runs sharing the machine. The run05 rows' eval blinds were measured in the mutated game (entry 19); the evaluation table has the real-game rows (@real, @2M-real). run08 trained and is evaluated with the scripted shop C making every shop decision, so its train and eval blinds include that shop (with its own, never-trained shop it scores 2.79–2.99, entry 27); three runs shared the machine, so its steps/s is per run with the others running.</p>
    <div class="tablewrap"><table id="t-runs"><thead><tr><th>Run</th><th>Reward</th><th>Idle masked</th><th class="num">Steps</th><th class="num">Step cap</th><th class="num">Minutes</th><th class="num">Steps/s</th><th class="num">Train blinds (end)</th><th class="num">Eval blinds</th></tr></thead><tbody></tbody></table></div>
    <p class="read"><b>Definitions.</b> Blinds beaten: blinds cleared before the run ended, counted from game state. Win: reached Ante 8. Train blinds (end): the moving average at the last update; eval blinds: greedy policy on the panel.</p>
  </div>
</div>

<p class="foot">Results page · generated from the repo's data files · each budget has four training seeds; the spread across them, not the 300-seed interval, is the error bar to read any run-vs-run gap against.</p>
</div>

<script id="data" type="application/json">__DATA__</script>
<script>
(function () {
  var D = JSON.parse(document.getElementById('data').textContent);
  var COL = ['var(--s1)', 'var(--s2)', 'var(--s3)', 'var(--s4)', 'var(--muted)', 'var(--fg)'];
  var RUNCOL = { run01: 'var(--s2)', run02: 'var(--s1)', run03: 'var(--s4)', run04: 'var(--s3)', run05: 'var(--fg)' };
  var isCopy = function (n) { return /^run0[23]_s\d+$/.test(n); };   // run04 has no seed-0 parent: its three copies are drawn at full weight   // extra seeds of a recipe: thin lines in the recipe's colour
  var colOf = function (n) { return RUNCOL[n] || (/^run06_s/.test(n) ? 'var(--felt)' : /^run05r_s/.test(n) ? 'var(--s4)' : /^run02_s/.test(n) ? 'var(--s1)' : /^run04_s/.test(n) ? 'var(--s3)' : /^run05_s/.test(n) ? 'var(--fg)' : isCopy(n) ? 'var(--s4)' : COL[0]); };
  var orderNames = function (names) { return names.slice().sort(function (a, b) { return (isCopy(a) ? 0 : 1) - (isCopy(b) ? 0 : 1) || (a < b ? -1 : a > b ? 1 : 0); }); };
  var f2 = function (x) { return Number(x).toFixed(2); };
  var f0 = function (x) { return Math.round(Number(x)).toLocaleString(); };
  var fk = function (x) { return x >= 1e6 ? (x / 1e6) + 'M' : x >= 1e3 ? (x / 1e3) + 'k' : String(x); };
  var NS = 'http://www.w3.org/2000/svg';
  function el(tag, attrs, text) { var e = document.createElementNS(NS, tag); for (var k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; return e; }
  function tip(box, html, x, y) { var t = box.querySelector('.tip'); t.innerHTML = html; t.style.display = 'block'; var w = t.offsetWidth; t.style.left = Math.min(x + 12, box.clientWidth - w - 4) + 'px'; t.style.top = Math.max(y - 40, 0) + 'px'; }
  function untip(box) { box.querySelector('.tip').style.display = 'none'; }

  // ---- takeaway + tiles ----
  var S = D.summary, greedy = S.filter(function (r) { return r.mode === 'greedy' && r.note.indexOf('MUTATED GAME') < 0; });   // entry 19: mutated-game rows stay in the table, never in a headline
  var byAgent = function (a) { return S.filter(function (r) { return r.agent === a && r.mode === 'greedy'; })[0]; };
  var RND = S.filter(function (r) { return r.agent === 'random'; })[0], R1 = byAgent('run01'), R2 = byAgent('run02');
  var BEST = greedy.reduce(function (b, r) { return +r.mean_blinds > +b.mean_blinds ? r : b; }, greedy[0]);
  var BESTRUN = D.runs.filter(function (r) { return r.run === BEST.agent; })[0] || D.runs.filter(function (r) { return r.run === BEST.agent.replace('@real', '@5M'); })[0] || { timesteps: 0 };
  // Two seed sets, one per budget: run02 + run02_s* (1M steps) and run03 + run03_s* (5M steps).
  // The error bar that matters for a recipe is the sample sd across training seeds, not the 300-seed CI.
  var stats = function (xs) {
    var n = xs.length, mean = xs.reduce(function (a, b) { return a + b; }, 0) / Math.max(n, 1);
    var sd = n > 1 ? Math.sqrt(xs.reduce(function (a, b) { return a + (b - mean) * (b - mean); }, 0) / (n - 1)) : 0;
    return { n: n, mean: mean, sd: sd, min: Math.min.apply(null, xs), max: Math.max.apply(null, xs), list: xs.map(f2).join(', ') };
  };
  var seedSet = function (base) { return greedy.filter(function (r) { return r.agent === base || new RegExp('^' + base + '_s\\d+$').test(r.agent); }).map(function (r) { return +r.mean_blinds; }); };
  var S1M = stats(seedSet('run02')), S5M = stats(seedSet('run03'));
  var S2F = stats(greedy.filter(function (r) { return /^run04_s\d+$/.test(r.agent); }).map(function (r) { return +r.mean_blinds; }));
  var S2L = stats(greedy.filter(function (r) { return /^run03_s\d+@2M$/.test(r.agent); }).map(function (r) { return +r.mean_blinds; }));
  var S2H = stats(greedy.filter(function (r) { return /^run05_s\d+@2M-real$/.test(r.agent); }).map(function (r) { return +r.mean_blinds; }));
  var S5F = stats(greedy.filter(function (r) { return /^run04_s\d+@5M$/.test(r.agent); }).map(function (r) { return +r.mean_blinds; }));
  var S5H = stats(greedy.filter(function (r) { return /^run05_s\d+@real$/.test(r.agent); }).map(function (r) { return +r.mean_blinds; }));
  var S5R = stats(greedy.filter(function (r) { return /^run05r_s\d+$/.test(r.agent); }).map(function (r) { return +r.mean_blinds; }));
  var S6 = stats(greedy.filter(function (r) { return /^run06_s\d+$/.test(r.agent); }).map(function (r) { return +r.mean_blinds; }));
  var greedy2 = (D.summary2 || []).filter(function (r) { return r.mode === 'greedy'; });
  var S7 = stats(greedy2.filter(function (r) { return /^run07_s\d+$/.test(r.agent); }).map(function (r) { return +r.mean_blinds; }));
  var S6b = stats(greedy2.filter(function (r) { return /^run06_s\d+$/.test(r.agent); }).map(function (r) { return +r.mean_blinds; }));
  var SC = stats(greedy2.filter(function (r) { return /^run07_s\d+\+shopC$/.test(r.agent); }).map(function (r) { return +r.mean_blinds; }));
  var SD = stats(greedy2.filter(function (r) { return /^run07_s\d+\+shopD$/.test(r.agent); }).map(function (r) { return +r.mean_blinds; }));
  var S8C = stats(greedy2.filter(function (r) { return /^run08_s\d+\+shopC$/.test(r.agent); }).map(function (r) { return +r.mean_blinds; }));
  var wins = function (re) { return greedy2.filter(function (r) { return re.test(r.agent); }).reduce(function (n, r) { return n + Math.round(+r.win_rate * +r.n_seeds); }, 0); };
  var WINS2 = wins(/^run07_s\d+\+shop[BCD]$/), WINS8 = wins(/^run08_s\d+\+shopC$/);
  var WIN = greedy.reduce(function (b, r) { return +r.win_rate > +b.win_rate ? r : b; }, greedy[0]);
  var pm = function (st) { return f2(st.mean) + ' ± ' + f2(st.sd); };
  var gap = S5M.n && S1M.n ? (S5M.min > S1M.max ? 'Every 5M copy scores above every 1M copy, including the lucky one, so for this recipe five million steps beats one million across seeds.' : 'The two ranges overlap, so across seeds the extra steps do not separate the budgets.') : '';
  document.getElementById('take').textContent = 'The run02 recipe at one million steps gives ' + f2(S1M.min) + ' to ' + f2(S1M.max) + ' blinds per run across ' + S1M.n + ' training seeds (' + pm(S1M) + '); the ' + f2(R2.mean_blinds) + ' reported first was the best draw, seed 0. '
    + (S5M.n ? 'The same recipe for five million steps gives ' + f2(S5M.min) + ' to ' + f2(S5M.max) + ' across ' + S5M.n + ' seeds (' + pm(S5M) + '). ' + gap + ' ' : '')
    + (S2F.n ? 'With the full 218-combo action table (run04, ' + S2F.n + ' seeds at 2M steps): ' + pm(S2F) + ' against ' + pm(S2L) + ' for the same seeds\' legacy-table checkpoints at 2M, and above every 5M legacy copy. ' : '')
    + (S2H.n ? 'Adding the hand-summary observation (run05, same seeds and budget, played in the real game): ' + pm(S2H) + ', no measured difference; the Ante 8 runs and the win first reported for run05 came from a bug that let the observation change the game (entry 19). ' : '')
    + (S5H.n && S5F.n ? 'Both continued to 5M steps: run05 ' + pm(S5H) + ' against run04 ' + pm(S5F) + ' in the real game, one seed of three above its pair, so no measured difference in blinds; the features do cut discards thrown while holding a winning hand (24–28% to 8–11%). ' : '')
    + (S6.n && S5R.n ? 'The scored menu (run06, ' + S6.n + ' seeds at 5M, entry 20): ' + pm(S6) + ' against ' + pm(S5R) + ' for the same recipe without it (run05r), every seed higher by 2.1 to 3.4 blinds; Ante 1 is cleared on 91–92% of seeds, above the lookahead player\'s 78%. ' : '')
    + (S7.n && S6b.n ? 'On jackdaw ca0c061 (entries 21 and 22), run07 limits the observation to what a player can know: ' + pm(S7) + ' against ' + pm(S6b) + ' for run06 replayed there, seed for seed −0.32, −0.01 and +0.25, no measured cost; it loses more often at the bosses that deal cards face down. ' : '')
    + 'Best single model on jackdaw e66de78: ' + BEST.agent + ', ' + f2(BEST.mean_blinds) + ' blinds per run on the same 300 held-out seeds (random: ' + f2(RND.mean_blinds) + ', run01: ' + f2(R1.mean_blinds) + '), reaching Ante ' + BEST.max_ante + ' at best. The learned shop tracks no value: with a scripted shop, the same run07 hand play reaches ' + (SC.n ? pm(SC) : '–') + ' blinds per run and Ante 5 in about half its runs (entry 24).'
    + (S8C.n ? ' Trained with that shop making its shop decisions, run08 reaches ' + pm(S8C) + ' with it: no measured difference, and no better hand play on the same boards (entry 27).' : '');
  var tiles = [
    [BEST.agent + ' · blinds beaten per run', f2(BEST.mean_blinds), '± ' + f2(BEST.blinds_ci95) + ' (95% CI) · greedy · 300 seeds · ' + fk(+BESTRUN.timesteps) + ' steps · jackdaw e66de78', true],
    ['run07 · honest observation · jackdaw ca0c061', S7.n ? pm(S7) : '–', S7.n ? 'mean ± sd across ' + S7.n + ' seeds · run06 replayed on ca0c061: ' + pm(S6b) + ' · entry 22' : 'not trained yet', false],
    [BEST.agent + ' · mean ante reached', f2(BEST.mean_ante), 'best run: ' + BEST.max_blinds + ' blinds, Ante ' + BEST.max_ante, false],
    ['1M steps · legacy table · ' + S1M.n + ' seeds', pm(S1M), 'mean ± sample sd across seeds · run02 and run02_s1–s3: ' + S1M.list, false],
    ['5M steps · legacy table · ' + S5M.n + ' seeds', pm(S5M), 'mean ± sample sd across seeds · run03 and run03_s1–s3: ' + S5M.list, false],
    ['random · blinds per run', f2(RND.mean_blinds), 'the floor, same 300 seeds', false],
    ['run07 + scripted shop · no training · ca0c061', SC.n ? pm(SC) : '–', SC.n ? 'mean ± sd across ' + SC.n + ' seeds · arm C, no reserve · with the reserve (D): ' + pm(SD) + ' · entry 24' : 'not run yet', false],
    ['run08 · trained with the scripted shop · ca0c061', S8C.n ? pm(S8C) : '–', S8C.n ? 'mean ± sd across ' + S8C.n + ' seeds, with shop C · run07 + shop C: ' + pm(SC) + ' · no measured difference · entry 27' : 'not evaluated yet', false],
    ['wins (Ante 8) · real game', WINS2 ? WINS2 + ' panel games' : Math.round(+WIN.win_rate * 300) + ' of 300', WINS2 ? 'of 3,600 games: run07 hand play with the scripted shop (C, D) or under money masks (B); none without · entry 24' + (WINS8 ? ' · run08 + shop C: ' + WINS8 + ' of 900 (entry 27)' : '') : 'expected: the shop is not learned yet', false]
  ];
  document.getElementById('tiles').innerHTML = tiles.map(function (t) { return '<div class="tile' + (t[3] ? ' best' : '') + '"><div class="k">' + t[0] + '</div><div class="v">' + t[1] + '</div><div class="s">' + t[2] + '</div></div>'; }).join('');

  // ---- line chart ----
  function lineChart(id, legendId, seriesMap, opts) {
    var box = document.getElementById(id), names = orderNames(Object.keys(seriesMap));
    var W = Math.max(box.clientWidth, 320), H = opts.height || 250, m = { l: 44, r: 14, t: 10, b: 28 };
    var iw = W - m.l - m.r, ih = H - m.t - m.b;
    var all = []; names.forEach(function (n) { all = all.concat(seriesMap[n]); });
    var xmax = Math.max.apply(null, all.map(function (d) { return d[0]; }));
    var ymin = opts.y ? opts.y[0] : Math.min.apply(null, all.map(function (d) { return d[1]; }));
    var ymax = opts.y ? opts.y[1] : Math.max.apply(null, all.map(function (d) { return d[1]; }));
    if (ymax === ymin) ymax = ymin + 1;
    var X = function (v) { return m.l + v / xmax * iw; }, Y = function (v) { v = Math.max(ymin, Math.min(ymax, v)); return m.t + ih - (v - ymin) / (ymax - ymin) * ih; };
    var svg = el('svg', { viewBox: '0 0 ' + W + ' ' + H, width: '100%' });
    var ticks = 5;
    for (var i = 0; i <= ticks; i++) {
      var yv = ymin + (ymax - ymin) * i / ticks;
      svg.appendChild(el('line', { x1: m.l, x2: m.l + iw, y1: Y(yv), y2: Y(yv), stroke: 'var(--grid)' }));
      svg.appendChild(el('text', { x: m.l - 6, y: Y(yv) + 4, 'text-anchor': 'end', 'class': 'svgt' }, f2(yv)));
    }
    var xstep = Math.pow(10, Math.floor(Math.log10(xmax / 5))); if (xmax / xstep > 10) xstep *= 2; if (xmax / xstep > 10) xstep *= 2.5;
    for (var xv = 0; xv <= xmax; xv += xstep) svg.appendChild(el('text', { x: X(xv), y: m.t + ih + 18, 'text-anchor': 'middle', 'class': 'svgt' }, fk(xv)));
    svg.appendChild(el('line', { x1: m.l, x2: m.l + iw, y1: m.t + ih, y2: m.t + ih, stroke: 'var(--line)' }));
    if (opts.ref != null && opts.ref >= ymin && opts.ref <= ymax) {
      svg.appendChild(el('line', { x1: m.l, x2: m.l + iw, y1: Y(opts.ref), y2: Y(opts.ref), stroke: 'var(--muted)', 'stroke-dasharray': '4 4' }));
      if (opts.refLabel) svg.appendChild(el('text', { x: m.l + iw, y: Y(opts.ref) - 4, 'text-anchor': 'end', 'class': 'svgt' }, opts.refLabel));
    }
    names.forEach(function (n) {
      var d = seriesMap[n].map(function (p, k) { return (k ? 'L' : 'M') + X(p[0]).toFixed(1) + ' ' + Y(p[1]).toFixed(1); }).join(' ');
      svg.appendChild(el('path', { d: d, fill: 'none', stroke: colOf(n), 'stroke-width': isCopy(n) ? 1.2 : 2, 'stroke-opacity': isCopy(n) ? 0.45 : 1, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }));
    });
    var hover = el('g', { style: 'display:none' }); var rule = el('line', { y1: m.t, y2: m.t + ih, stroke: 'var(--muted)' }); hover.appendChild(rule);
    var dots = names.map(function (n) { var c = el('circle', { r: isCopy(n) ? 3 : 4, fill: colOf(n) }); hover.appendChild(c); return c; });
    svg.appendChild(hover);
    var cap = el('rect', { x: m.l, y: m.t, width: iw, height: ih, fill: 'transparent' });
    cap.addEventListener('mousemove', function (ev) {
      var r = svg.getBoundingClientRect(); var px = (ev.clientX - r.left) * W / r.width, py = (ev.clientY - r.top) * H / r.height;
      var sx = (px - m.l) / iw * xmax; hover.style.display = ''; rule.setAttribute('x1', px); rule.setAttribute('x2', px);
      var html = '<div style="color:var(--muted)">step ' + f0(sx) + '</div>';
      names.forEach(function (n, i) {
        var s = seriesMap[n], k = 0; while (k < s.length - 1 && s[k][0] < sx) k++;
        dots[i].setAttribute('cx', X(s[k][0])); dots[i].setAttribute('cy', Y(s[k][1]));
        html += '<div><i style="background:' + colOf(n) + '"></i>' + n + ': ' + f2(s[k][1]) + '</div>';
      });
      tip(box, html, px * r.width / W, py * r.height / H);
    });
    cap.addEventListener('mouseleave', function () { hover.style.display = 'none'; untip(box); });
    svg.appendChild(cap);
    box.querySelectorAll('svg').forEach(function (s) { s.remove(); }); box.insertBefore(svg, box.firstChild);
    document.getElementById(legendId).innerHTML = names.map(function (n) { return '<span><i style="background:' + colOf(n) + (isCopy(n) ? ';opacity:.5' : '') + '"></i>' + n + '</span>'; }).join('');
  }

  // ---- grouped histogram ----
  function histChart(id, legendId, rows, agents, cols, ops) {
    cols = cols || COL; ops = ops || [];
    var by0 = function (r) { return agents.indexOf(r.agent) >= 0; };
    var box = document.getElementById(id);
    var K = 14; rows.forEach(function (r) { if (by0(r) && +r.seeds > 0 && +r.blinds_beaten + 1 > K) K = +r.blinds_beaten + 1; });
    var by = {}; agents.forEach(function (a) { by[a] = []; for (var k = 0; k < K; k++) by[a].push(0); });
    rows.forEach(function (r) { if (by[r.agent]) by[r.agent][+r.blinds_beaten] = +r.seeds; });
    var W = Math.max(box.clientWidth, 320), H = 250, m = { l: 40, r: 10, t: 10, b: 40 }, iw = W - m.l - m.r, ih = H - m.t - m.b;
    var ymax = 0; agents.forEach(function (a) { by[a].forEach(function (v) { if (v > ymax) ymax = v; }); }); ymax = Math.ceil(ymax / 50) * 50 || 1;
    var gw = iw / K, bw = gw * 0.78 / agents.length;
    var Y = function (v) { return m.t + ih - v / ymax * ih; };
    var svg = el('svg', { viewBox: '0 0 ' + W + ' ' + H, width: '100%' });
    for (var i = 0; i <= 5; i++) { var yv = ymax * i / 5; svg.appendChild(el('line', { x1: m.l, x2: m.l + iw, y1: Y(yv), y2: Y(yv), stroke: 'var(--grid)' })); svg.appendChild(el('text', { x: m.l - 6, y: Y(yv) + 4, 'text-anchor': 'end', 'class': 'svgt' }, f0(yv))); }
    for (var k = 0; k < K; k++) {
      svg.appendChild(el('text', { x: m.l + gw * (k + 0.5), y: m.t + ih + 16, 'text-anchor': 'middle', 'class': 'svgt' }, String(k)));
      agents.forEach(function (a, ai) {
        var v = by[a][k], x = m.l + gw * k + gw * 0.11 + bw * ai;
        var rect = el('rect', { x: x, y: Y(v), width: bw, height: Y(0) - Y(v), rx: 2, fill: cols[ai], 'fill-opacity': ops[ai] == null ? 1 : ops[ai] });
        (function (a, k, v, ai) {
          rect.addEventListener('mousemove', function (ev) { var r = svg.getBoundingClientRect(); tip(box, '<div style="color:var(--muted)">' + k + ' blinds</div><div><i style="background:' + cols[ai] + '"></i>' + a + ': ' + v + ' of 300 seeds</div>', ev.clientX - r.left, ev.clientY - r.top); });
          rect.addEventListener('mouseleave', function () { untip(box); });
        })(a, k, v, ai);
        svg.appendChild(rect);
      });
    }
    svg.appendChild(el('text', { x: m.l + iw / 2, y: H - 4, 'text-anchor': 'middle', 'class': 'svgt' }, 'blinds beaten in the run'));
    box.insertBefore(svg, box.firstChild);
    document.getElementById(legendId).innerHTML = agents.map(function (a, i) { return '<span><i style="background:' + cols[i] + (ops[i] != null ? ';opacity:' + ops[i] : '') + '"></i>' + a + '</span>'; }).join('');
  }

  function pairedChart(id, legendId, rows, opts) {
    opts = opts || {};
    var box = document.getElementById(id);
    var C = opts.colors || { other: 'var(--muted)', run10: 'var(--pr-run10)', lookahead: 'var(--pr-look)', clone: 'var(--pr-clone)' };
    var W = Math.max(box.clientWidth, 320), rh = 18, gap = 10, m = { l: 150, r: 14, t: 8, b: 34 };
    var y = m.t, pos = [], last = null;
    rows.forEach(function (r) { if (last !== null && r.recipe !== last) y += gap; pos.push(y + rh / 2); y += rh; last = r.recipe; });
    var H = y + m.b, iw = W - m.l - m.r;
    var lo = Math.min(-1, Math.floor(Math.min.apply(null, rows.map(function (r) { return r.mean - r.ci; })))), hi = Math.max(1, Math.ceil(Math.max.apply(null, rows.map(function (r) { return r.mean + r.ci; }))));
    var X = function (v) { return m.l + (v - lo) / (hi - lo) * iw; };
    var svg = el('svg', { viewBox: '0 0 ' + W + ' ' + H, width: '100%' });
    for (var v = lo; v <= hi; v += 0.5) {
      svg.appendChild(el('line', { x1: X(v), x2: X(v), y1: m.t, y2: H - m.b, stroke: v === 0 ? 'var(--fg)' : 'var(--grid)', 'stroke-width': v === 0 ? 1.2 : 1 }));
      if (Math.abs(v - Math.round(v)) < 1e-9) svg.appendChild(el('text', { x: X(v), y: H - m.b + 16, 'text-anchor': 'middle', 'class': 'svgt' }, (v > 0 ? '+' : '') + v));
    }
    svg.appendChild(el('text', { x: m.l + iw / 2, y: H - 4, 'text-anchor': 'middle', 'class': 'svgt' }, opts.axis || 'blinds per run minus the paired run07 copy, both with shop C'));
    rows.forEach(function (r, i) {
      var cy = pos[i], col = C[r.role];
      svg.appendChild(el('text', { x: m.l - 8, y: cy + 4, 'text-anchor': 'end', 'class': 'svgt' }, r.model === 'lookahead' ? 'lookahead vs ' + r.partner : r.model));
      svg.appendChild(el('line', { x1: X(r.mean - r.ci), x2: X(r.mean + r.ci), y1: cy, y2: cy, stroke: col, 'stroke-width': 2, 'stroke-linecap': 'round' }));
      svg.appendChild(el('circle', { cx: X(r.mean), cy: cy, r: 4.5, fill: col, stroke: 'var(--panel)', 'stroke-width': 2 }));
      var hit = el('rect', { x: m.l, y: cy - rh / 2, width: iw, height: rh, fill: 'transparent' });
      hit.addEventListener('mousemove', function (ev) { var b = svg.getBoundingClientRect(); tip(box, '<div style="color:var(--muted)">' + r.recipe + '</div><div><i style="background:' + col + '"></i>' + (opts.tipLine ? opts.tipLine(r) : r.model + ' + C minus ' + r.partner + ' + C') + ': ' + (r.mean > 0 ? '+' : '') + r.mean.toFixed(2) + ' ± ' + r.ci.toFixed(2) + '</div><div style="color:var(--muted)">' + r.blinds.toFixed(2) + (opts.blindsLabel || ' blinds per run with C') + ', ' + r.n + ' panel seeds</div>', ev.clientX - b.left, ev.clientY - b.top); });
      hit.addEventListener('mouseleave', function () { untip(box); });
      svg.appendChild(hit);
    });
    box.insertBefore(svg, box.firstChild);
    document.getElementById(legendId).innerHTML = (opts.legend || [['run10', 'run10 (last PPO recipe)'], ['other', 'earlier PPO recipes'], ['clone', 'clones (teacher01, slot01, gapw01)'], ['lookahead', 'scripted lookahead']]).map(function (p) { return '<span><i style="background:' + C[p[0]] + '"></i>' + p[1] + '</span>'; }).join('');
  }

  function draw() {
    var tmax = 0; Object.keys(D.series.mean_blinds_beaten).forEach(function (n) { D.series.mean_blinds_beaten[n].forEach(function (p) { if (p[1] > tmax) tmax = p[1]; }); });
    lineChart('c-train', 'l-train', D.series.mean_blinds_beaten, { y: [0, Math.max(3.2, Math.ceil(tmax * 2) / 2)], ref: 3, refLabel: 'Ante 1 cleared' });
    lineChart('c-ent', 'l-ent', D.series.entropy_loss, { height: 210, y: [-6.5, 0] });
    lineChart('c-ev', 'l-ev', D.series.explained_variance, { height: 210, y: [-0.5, 1], ref: 0 });
  }
  draw(); histChart('c-hist', 'l-hist', D.hist, ['random', 'run01 greedy', 'run02 greedy', 'run03 greedy']);
  histChart('c-base', 'l-base', D.hist, ['greedy scripted', 'greedy-discard scripted', 'lookahead scripted', 'run03 greedy']);
  histChart('c-feat', 'l-feat', D.hist, ['run04_s1 greedy', 'run05_s1@2M-real greedy', 'run04_s2 greedy', 'run05_s2@2M-real greedy', 'run04_s3 greedy', 'run05_s3@2M-real greedy'], ['var(--s3)', 'var(--fg)', 'var(--s3)', 'var(--fg)', 'var(--s3)', 'var(--fg)'], [0.45, 0.9, 0.45, 0.9, 0.45, 0.9]);
  histChart('c-feat5', 'l-feat5', D.hist, ['run04_s1@5M greedy', 'run05_s1@real greedy', 'run04_s2@5M greedy', 'run05_s2@real greedy', 'run04_s3@5M greedy', 'run05_s3@real greedy'], ['var(--s3)', 'var(--fg)', 'var(--s3)', 'var(--fg)', 'var(--s3)', 'var(--fg)'], [0.45, 0.9, 0.45, 0.9, 0.45, 0.9]);
  if ((D.hist2 || []).length) histChart('c-run07', 'l-run07', D.hist2, ['run06_s1 greedy', 'run07_s1 greedy', 'run06_s2 greedy', 'run07_s2 greedy', 'run06_s3 greedy', 'run07_s3 greedy'], ['var(--felt)', 'var(--gold)', 'var(--felt)', 'var(--gold)', 'var(--felt)', 'var(--gold)'], [0.45, 0.95, 0.45, 0.95, 0.45, 0.95]);
  if ((D.hist2 || []).some(function (r) { return /^run08_s\d\+shopC/.test(r.agent); })) histChart('c-run08', 'l-run08', D.hist2, ['run07_s1+shopC greedy', 'run08_s1+shopC greedy', 'run07_s2+shopC greedy', 'run08_s2+shopC greedy', 'run07_s3+shopC greedy', 'run08_s3+shopC greedy'], ['var(--s4)', 'var(--felt)', 'var(--s4)', 'var(--felt)', 'var(--s4)', 'var(--felt)'], [0.45, 0.95, 0.45, 0.95, 0.45, 0.95]);
  if ((D.paired || []).length) pairedChart('c-paired', 'l-paired', D.paired);
  if ((D.ownshop || []).length) pairedChart('c-ownshop', 'l-ownshop', D.ownshop, {
    colors: { primary: 'var(--felt)', secondary: 'var(--muted)' },
    axis: 'blinds per run with its own shop minus the same copy of ft01 with shop C',
    tipLine: function (r) { return r.model + ' own shop minus ' + r.partner + ' + C'; },
    blindsLabel: ' blinds per run with its own shop',
    legend: [['primary', 'shop recipes'], ['secondary', 'secondary rows (shop02c, shop02c3)']] });
  if ((D.hist2 || []).some(function (r) { return /\+shopC/.test(r.agent); })) histChart('c-shop', 'l-shop', D.hist2, ['run07_s1 greedy', 'run07_s1+shopC greedy', 'run07_s2 greedy', 'run07_s2+shopC greedy', 'run07_s3 greedy', 'run07_s3+shopC greedy'], ['var(--gold)', 'var(--s4)', 'var(--gold)', 'var(--s4)', 'var(--gold)', 'var(--s4)'], [0.45, 0.95, 0.45, 0.95, 0.45, 0.95]);
  histChart('c-menu', 'l-menu', D.hist, ['run05r_s1 greedy', 'run06_s1 greedy', 'run05r_s2 greedy', 'run06_s2 greedy', 'run05r_s3 greedy', 'run06_s3 greedy'], ['var(--s4)', 'var(--felt)', 'var(--s4)', 'var(--felt)', 'var(--s4)', 'var(--felt)'], [0.45, 0.95, 0.45, 0.95, 0.45, 0.95]);
  histChart('c-fix', 'l-fix', D.hist, ['run03_s1@2M greedy', 'run04_s1 greedy', 'run03_s2@2M greedy', 'run04_s2 greedy', 'run03_s3@2M greedy', 'run04_s3 greedy'], ['var(--s4)', 'var(--s3)', 'var(--s4)', 'var(--s3)', 'var(--s4)', 'var(--s3)'], [0.4, 1, 0.4, 1, 0.4, 1]);
  var rt; window.addEventListener('resize', function () { clearTimeout(rt); rt = setTimeout(draw, 150); });

  // ---- tables ----
  var tb = document.querySelector('#t-eval tbody');
  tb.innerHTML = S.map(function (r) {
    var best = r.agent === BEST.agent && r.mode === 'greedy';
    return '<tr' + (best ? ' class="best"' : '') + '><td>' + r.agent + '</td><td>' + r.mode + '</td><td class="num">' + r.n_seeds + '</td><td class="num"><b>' + f2(r.mean_blinds) + '</b></td><td class="num">' + f2(r.blinds_ci95) + '</td><td class="num">' + f2(r.mean_ante) + '</td><td class="num">' + r.max_blinds + '</td><td class="num">' + (Number(r.win_rate) * 100).toFixed(1) + '</td><td class="num">' + f0(r.mean_steps) + '</td><td>' + r.note + '</td></tr>';
  }).join('');
  var rb = document.querySelector('#t-runs tbody');
  rb.innerHTML = D.runs.map(function (r) {
    return '<tr><td>' + r.run + '</td><td>' + r.reward + '</td><td>' + r.idle_masked + '</td><td class="num">' + fk(+r.timesteps) + '</td><td class="num">' + r.max_steps + '</td><td class="num">' + f2(r.train_minutes) + '</td><td class="num">' + f0(r.steps_per_sec) + '</td><td class="num">' + (isNaN(Number(r.train_final_mean_blinds)) ? r.train_final_mean_blinds : f2(r.train_final_mean_blinds)) + '</td><td class="num">' + f2(r.eval_mean_blinds_greedy) + '</td></tr>';
  }).join('');
})();
</script>
"""

if __name__ == "__main__":
    main()
