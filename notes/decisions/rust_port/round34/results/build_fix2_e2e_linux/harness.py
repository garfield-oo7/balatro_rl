"""Build check only (not evidence): the Round 34 driver with the smoke narrowed to its 12 parent replays, the receipts
and the launch ledger in a scratch git clone (EVIDENCE, argv[1]) whose remote is a scratch bare repository, so the
first launch's fetch of origin/round34-run and every committed-bytes check run for real."""
import sys
from pathlib import Path
sys.path.insert(0, "/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts")
import round34_run as D  # noqa: E402
EVIDENCE = Path(sys.argv[1])
D.STAGES["smoke"] = D.Stage(("smoke_parent",), D.HOSTS, 1, None, None)
D.RECEIPT_DIR = EVIDENCE / "receipts"
D.LEDGER = EVIDENCE / "round34_launches.tsv"
if __name__ == "__main__" and sys.argv[2] == "receipt":
    import round34_check as c34
    sys.exit(c34.main(sys.argv[2:]))
if __name__ == "__main__":     # a spawned worker imports this file as __mp_main__: no driver there
    D.main(sys.argv[2:])
