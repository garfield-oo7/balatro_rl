"""Stage 1 review probes. Exit nonzero for each violated property.

Run from the repository with the Round 32 Python. Uses synthetic data and one
Round 24 development offer only.
"""
import copy
import csv
import gzip
import hashlib
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]

import round32_p2_check as checker
import round32_p2_map as pm
import round32_replay_gate as gate
import round32_rr_bare as rb
import test_round32_p2_stage1 as fixtures
from jackdaw.core.game import Game
from jackdaw.engine.actions import SellCard

rc = pm.rc
SEED = "round32-p2-A:0"


def shop():
    snapshot = rc.jsonable(Game.new("b_red", 1, "review-only").to_dict())
    snapshot["phase"] = "shop"
    public, _ = rc.split(snapshot)
    desc = fixtures._desc(visit=2)
    game = pm.rebuild(public, desc, SEED).game
    return rc.split(game.to_dict())


def import_action():
    deal, ex, public, _ = fixtures._ft_offer_state()
    visit = int(ex["visit"])
    built = pm.rebuild(public, fixtures._desc(visit), SEED)
    legal = [a for a in built.game.legal_actions() if isinstance(a, SellCard) and a.area == "jokers"]
    assert legal
    board_sid = public["areas/jokers"][legal[0].card_index]["sort_id"]
    deck_sid = public["areas/deck"][0]["sort_id"]
    fields = {"type": "SellCard", "entity_sid": board_sid, "target_sids": []}
    assert pm.rebuild(public, fixtures._desc(visit, first=fields), SEED)
    built_from_invalid = []
    for mutation in ({"entity_sid": deck_sid}, {"entity_sid": None}, {"target_sids": [deck_sid]}):
        try:
            pm.rebuild(public, fixtures._desc(visit, first={**fields, **mutation}), SEED)
        except (pm.Malformed, pm.Unscorable):
            continue
        built_from_invalid.append(mutation)
    assert not built_from_invalid, f"invalid action bindings imported: {built_from_invalid}"


def descriptor_facts():
    public, hidden = shop()
    sid = public["areas/deck"][0]["sort_id"]
    base = fixtures._desc(2)
    assert checker.scorable(public, hidden, base)["ok"]
    bad = {}
    for nxt in ("reroll", "stop:floor"):
        for leg in ("sell_sid", "buy_sid"):
            bad[f"{nxt}/{leg}"] = {**base, "rr78": {
                "rerolls": 1, "next": nxt, "sell_sid": None, "buy_sid": None, leg: sid}}
    bad["missing kind-b RR78 facts"] = {**base, "kind": "b"}
    bad["stop:swap skips both trade legs"] = {**base, "rr78": {
        "rerolls": 0, "next": "stop:swap", "sell_sid": None, "buy_sid": None}}
    accepted = [name for name, desc in bad.items() if checker.scorable(public, hidden, desc)["ok"]]
    assert not accepted, f"incomplete or inconsistent descriptor facts accepted: {accepted}"


def trial_guard_before_scoring():
    deal, ex, public, _ = fixtures._ft_offer_state()
    visit = int(ex["visit"])
    game = pm.rebuild(public, fixtures._desc(visit), SEED).game
    visited = []
    real_scores = rb.rr.Estimator.scores

    def scores(est, snapshot):
        if any(c["center"] == rb.FORTUNE_TELLER for c in snapshot["areas"]["jokers"]):
            visited.append(rb.FORTUNE_TELLER)
        return real_scores(est, snapshot)

    initial = game.state_hash()
    with patch.object(rb.rr.Estimator, "scores", scores):
        result = rb.fire(game, deal, visit)
    assert result.refusal == "private history" and game.state_hash() == initial
    assert not visited, f"scoring estimator read Fortune Teller trials before refusing: {len(visited)}"


def recorded_input():
    public, _ = shop()
    game = pm.rebuild(public, fixtures._desc(2), SEED).game
    initial = game.state_hash()
    rec = {"next": "stop:invented", "sell_sid": None, "buy_sid": None}
    accepted = []
    for count, decision in [(0, rec), (0, {**rec, "next": "stop:swap"}), (-1, None), (True, None), (6, None)]:
        try:
            result = rb.fire(game, 1, 2, rerolls=count, recorded=decision)
        except ValueError:
            continue
        if result.refusal is None:
            accepted.append((count, decision, result.stop))
    assert game.state_hash() == initial
    assert not accepted, f"out-of-domain RR78 inputs accepted: {accepted}"


def scoring_capability():
    deal, ex, public, pair = fixtures._ft_offer_state()
    visit = int(ex["visit"])
    built = pm.rebuild(public, fixtures._desc(visit), SEED)
    record = {"next": "trade", "sell_sid": built.ids[pair["sell_sid"]], "buy_sid": built.ids[pair["buy_sid"]]}
    result = rb.fire(built.game, deal, visit, recorded=record)
    assert result.refusal == "private history" and not result.actions
    initial = built.game.state_hash()
    unauthorized = getattr(rb, "run", None)
    if unauthorized is None:
        return
    try:
        result = unauthorized(built.game, deal, visit, recorded=record, policy=None)
    except (ValueError, PermissionError, TypeError):
        return
    assert result.refusal == "private history" and built.game.state_hash() == initial, (
        "the scoring-side module alone can execute a private-history trade via run(policy=None)"
    )


def archive_completeness():
    stop, stop_pairs, stop_got = fixtures._stop_case()
    swap, swap_pairs, swap_got = fixtures._swap_case()
    assert fixtures._cmp(gate, stop, 0, stop_pairs, stop_got[0])["status"] == "equal"
    assert fixtures._cmp(gate, swap, 1, swap_pairs, swap_got[1])["status"] == "equal"
    bad = []
    for name, source, k, pairs, got, mutate in [
        ("missing pairs_legal", stop, 0, stop_pairs, stop_got[0],
         lambda f: f["evals"][0]["eval"].pop("pairs_legal")),
        ("wrong rerolls_before", swap, 1, swap_pairs, swap_got[1],
         lambda f: f["evals"][1].update(rerolls_before=0)),
        ("reversed trade", swap, 1, swap_pairs, swap_got[1],
         lambda f: f["helpers"].__setitem__(slice(1, 3), f["helpers"][1:3][::-1])),
        ("duplicate sell", swap, 1, swap_pairs, swap_got[1],
         lambda f: f["helpers"].insert(1, f["helpers"][1])),
        ("unexpected extra k", swap, 1, swap_pairs, swap_got[1],
         lambda f: f["evals"].append({**f["evals"][1], "k": 2})),
        ("reroll helper omitted", swap, 0, swap_pairs, swap_got[0],
         lambda f: f["helpers"].pop(0)),
    ]:
        broken = copy.deepcopy(source)
        mutate(broken)
        if fixtures._cmp(gate, broken, k, pairs, got)["status"] == "equal":
            bad.append(name)
    assert not bad, f"invalid archived comparisons returned equal: {bad}"


def decision_row_binding():
    public, hidden = shop()
    copy_num, deal, visit, step = 1, 900001, 2, 62
    key = f"{copy_num}:{deal}:{visit}:{step}"
    doc = fixtures._public_doc(public, copy_num, deal, step)
    row_key = doc["records"][0]["key"]
    tree = {k: rc.sha(v) for k, v in hidden["tree"].items()}
    hid = {"records": [{"key": copy.deepcopy(row_key), "parts": {"tree": tree, "perm": rc.sha(hidden["perm"])}}],
           "blobs": {**{rc.sha(v): v for v in hidden["tree"].values()}, rc.sha(hidden["perm"]): hidden["perm"]}}
    firing, _, _ = fixtures._stop_case()
    firing.update(key=key, copy=copy_num, deal=deal, step=step, visit=visit)
    ev = firing["evals"][0]
    row = {
        "row": ev["decision_row"], "phase": "shop", "kind": "a", "public_ref": 0, "copy": copy_num,
        "deal": deal, "visit": visit, "step": step, "order": 0, "rr_firing": key,
        "proposal": {"type": rc.NEXT_ROUND}, "public_sha256": rc.public_sha(doc["records"][0]["parts"]),
        "scripted_exclusions": {"rule": "RR78", "firing": key, "k": 0, "outcome": ev["outcome"], "next": ev["next"]},
    }
    docs = {"public": doc, "hidden": hid, "records": {"copy": copy_num, "deal": deal, "rr_firings": [firing],
                                                      "decisions": [row], "r_pairs": []}}
    assert gate._check2(docs, key, 0, deal)["status"] == "equal"
    bad = []
    for fld, value in [("kind", "b"), ("step", step + 1), ("visit", visit + 1), ("rr_firing", "another-firing")]:
        altered = copy.deepcopy(docs)
        altered["records"]["decisions"][0][fld] = value
        if gate._check2(altered, key, 0, deal)["status"] == "equal":
            bad.append(fld)
    altered = copy.deepcopy(docs)
    for part in ("public", "hidden"):
        altered[part]["records"][0]["key"][2] = step + 1
    if gate._check2(altered, key, 0, deal)["status"] == "equal":
        bad.append("both artifact keys point to the wrong step")
    assert not bad, f"stale/mismatched records returned equal: {bad}"


def unaccepted_fresh_file():
    copy_num, deal = 1, 980999
    key = f"{copy_num}:{deal}:20:60"
    records = {
        "copy": copy_num, "deal": deal, "decisions": [{"row": 4, "ante": 6, "board": []}],
        "rr_firings": [{"key": key, "evals": [{"k": 0, "decision_row": 4}]}],
        "r_pairs": [{"firing": key, "k": 0, "buy_key": rb.FORTUNE_TELLER}],
    }
    assert gate.fresh_set([records], [], [])["members"] == [[key, 0]]
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
        capture = Path(tmp) / "capture"
        folder = capture / "records"
        folder.mkdir(parents=True)
        (folder / f"shop13c_s1+ov2_{deal}.json.gz").write_bytes(gzip.compress(json.dumps(records).encode()))
        (Path(tmp) / "ledger.jsonl").touch()
        with patch.object(gate, "_check2", return_value={"status": "equal"}) as compare:
            try:
                result = gate.compute(capture, [])
            except (gate.GateRefused, ValueError):
                return
        assert not compare.called and not result["fresh_set"]["members"], "orphan capture file populated fresh set"


def unknown_fresh_population():
    key = "1:980999:20:60"
    doc = {
        "copy": 1, "deal": 980999, "decisions": [{"row": 4, "ante": 6, "board": []}],
        "rr_firings": [{"key": key, "evals": [{"k": 0, "decision_row": 4}]}],
        "r_pairs": [{"firing": key, "k": 0, "buy_key": rb.FORTUNE_TELLER}],
    }
    assert gate.fresh_set([doc], [], [])["members"] == [[key, 0]]
    bad = []
    for name, decisions in [("missing row", []),
                            ("ambiguous row", [*doc["decisions"], {"row": 4, "ante": 3, "board": []}])]:
        try:
            fresh = gate.fresh_set([{**doc, "decisions": decisions}], [], [])
        except (ValueError, gate.GateRefused):
            continue
        if not fresh.get("incomplete"):
            bad.append(name)
    assert not bad, f"fresh population was reported as known despite {bad}"


def freeze_log(folder):
    log = folder / "campaign.tsv"
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    digest = hashlib.sha256(gate.MAP_MD.read_bytes()).hexdigest()
    log.write_text(f"phase\tdecision\nfreeze\tgate_head={head} map_sha256={digest}\n")
    return log


def wrong_replay_list():
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
        folder = Path(tmp)
        wrong = folder / "alternate.tsv"
        official = list(csv.DictReader(gate.REPLAY_LIST.read_text().splitlines(), delimiter="\t"))
        official[0]["step"] = str(int(official[0]["step"]) + 10000)
        with wrong.open("w") as out:
            writer = csv.DictWriter(out, fieldnames=list(official[0]), delimiter="\t")
            writer.writeheader()
            writer.writerows(official)
        verdict = folder / "v.json"
        with patch.object(gate, "compute", return_value={"pass": True}) as compute:
            try:
                gate.run(verdict=verdict, capture=folder / "capture", replay_list=wrong,
                         campaign_log=freeze_log(folder))
            except (gate.GateRefused, ValueError, SystemExit):
                pass
        assert not compute.called and not verdict.exists(), "substitute 20-firing, 49-evaluation list reached execution"


def dirty_gate_checkout():
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
        folder = Path(tmp)
        # Copy Git references and objects by reference, but materialize only the file the test changes.
        checkout = folder / "checkout"
        subprocess.run(["git", "clone", "-q", "--no-checkout", "--shared", str(ROOT), str(checkout)], check=True)
        head = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
        subprocess.run(["git", "-C", str(checkout), "update-ref", "--no-deref", "HEAD", head], check=True)
        subprocess.run(["git", "-C", str(checkout), "read-tree", "HEAD"], check=True)
        gate_script = "scripts/round32_replay_gate.py"
        subprocess.run(["git", "-C", str(checkout), "checkout-index", gate_script], check=True)
        all_tracked = subprocess.check_output(["git", "-C", str(checkout), "ls-files", "-z"])
        other_files = b"\0".join(p for p in all_tracked.split(b"\0") if p != gate_script.encode())
        subprocess.run(["git", "-C", str(checkout), "update-index", "--skip-worktree", "-z", "--stdin"],
                       input=other_files, check=True)
        assert not subprocess.check_output(["git", "-C", str(checkout), "status", "--porcelain"])
        with (checkout / gate_script).open("a") as script:
            script.write("\n# Local change after the reviewed commit.\n")
        assert subprocess.check_output(["git", "-C", str(checkout), "status", "--porcelain"]).strip()
        verdict = folder / "v.json"
        log = freeze_log(folder)
        with patch.object(gate, "ROOT", checkout), patch.object(gate, "compute", return_value={"pass": True}) as compute:
            try:
                gate.run(verdict=verdict, capture=folder / "capture", replay_list=gate.REPLAY_LIST, campaign_log=log)
            except (gate.GateRefused, ValueError):
                pass
        assert not compute.called and not verdict.exists(), "the frozen head admitted an edited implementing file"


def run_once():
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
        folder = Path(tmp)
        log = freeze_log(folder)
        args = {"capture": folder / "capture", "replay_list": gate.REPLAY_LIST, "campaign_log": log}

        def attempt(name):
            try:
                gate.run(verdict=folder / name, **args)
            except (gate.GateRefused, FileExistsError):
                return False
            return True

        # Synchronize entry before either invocation can claim the same gate.
        barrier = Barrier(2)
        real_check = gate._refuse_unless_frozen

        def check(*args):
            barrier.wait(timeout=5)
            return real_check(*args)

        with patch.object(gate, "compute", return_value={"pass": False}) as compute:
            with patch.object(gate, "_refuse_unless_frozen", check), ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(attempt, ("first.json", "second.json")))
            assert sum(results) == 1 and compute.call_count == 1, "two paths launched the same frozen gate"


def fresh_verdict_membership():
    firings = [f"1:900001:{i}:{i}" for i in range(1, 21)]
    evaluations = [(f, k) for i, f in enumerate(firings) for k in range(3 if i < 9 else 2)]
    equal_1 = [{"firing": f, "status": "equal"} for f in firings]
    equal_2 = [{"firing": f, "k": k, "status": "equal"} for f, k in evaluations]
    key = "1:900002:10:70"
    fresh = {"members": [[key, 0]], "population_size": 20, "definition": "synthetic"}
    equal_fresh = [{"firing": key, "k": 0, "status": "equal"}]
    verdict = gate.gate_verdict(evaluations, equal_2, firings, equal_1, fresh, equal_fresh)
    assert not verdict["pass"], "gate passed even though 19 selected members were omitted"


PROBES = (
    import_action, descriptor_facts, trial_guard_before_scoring, recorded_input, scoring_capability,
    archive_completeness, decision_row_binding, unaccepted_fresh_file, unknown_fresh_population,
    wrong_replay_list, dirty_gate_checkout, run_once, fresh_verdict_membership,
)

if __name__ == "__main__":
    failed = False
    for probe in PROBES:
        if len(sys.argv) > 1 and probe.__name__ not in sys.argv[1:]:
            continue
        try:
            probe()
        except AssertionError as error:
            print(f"RED {probe.__name__}: {error}", flush=True)
            failed = True
        else:
            print(f"GREEN {probe.__name__}", flush=True)
    sys.exit(int(failed))
