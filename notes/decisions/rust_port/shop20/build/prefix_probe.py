"""shop20 build: run shop20_check.prefix_failures on recorded facts games (no new deals), to exercise the branch for
games that end before Ante 4 before production does. Read-only; prints only.

    prefix_probe.py REF_RESULTS REF_ARM NEW_RESULTS NEW_ARM START N

Example (facts block 933000-933093): ~/jru/shop20_work/facts/games/inv1/results.json LH2AO
~/jru/shop20_work/facts/games/inv2/results.json LH2AOa4only 933000 94. LH2AOa4only plays LH at Ante 4 only, so its
Antes 1-3 and its first Ante 4 entry must equal LH2AO's exactly as LH2AOa4's must.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "scripts"))
import shop20_check as s20  # noqa: E402


def jobs(path: str, arm: str) -> dict[str, dict]:
    return {j["agent"]: j for j in json.loads(Path(path).read_text())["results"] if j["arm"] == arm}


def main() -> int:
    ref_p, ref_arm, new_p, new_arm, start, n = sys.argv[1:7]
    deals = range(int(start), int(start) + int(n))
    ref, new = jobs(ref_p, ref_arm), jobs(new_p, new_arm)
    total = 0
    for agent in sorted(set(ref) & set(new)):
        r = dict(ref[agent], rows=[x for x in ref[agent]["rows"] if int(x["seed"]) in deals])
        bad, summ = s20.prefix_failures(agent, r, new[agent], deals)
        total += len(bad)
        print(f"{agent}: {summ}")
        for b in bad[:10]:
            print(f"   FAIL {b}")
    print(f"prefix probe {ref_arm} vs {new_arm} on {deals.start}..{deals[-1]}: failures {total}")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
