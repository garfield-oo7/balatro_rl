"""Build check only (not evidence): the Round 34 driver with the smoke narrowed to its 12 parent replays, the
receipts and the launch ledger in this scratch folder (the scratch ledger cannot be committed, so its commit check is
taken as met)."""
import sys
from pathlib import Path
sys.path.insert(0, "/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts")
import round34_run as D  # noqa: E402
HERE = Path(__file__).resolve().parent
D.STAGES["smoke"] = D.Stage(("smoke_parent",), D.HOSTS, 1, None, None)
D.RECEIPT_DIR = HERE / "receipts"
D.LEDGER = HERE / "launches.tsv"
D.ledger_committed = lambda: True
if __name__ == "__main__" and sys.argv[1] == "receipt":
    import round34_check as c34
    sys.exit(c34.main(sys.argv[1:]))
if __name__ == "__main__":     # a spawned worker imports this file as __mp_main__: no driver there
    D.main(sys.argv[1:])
