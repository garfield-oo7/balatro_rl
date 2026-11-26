"""Build check only (not evidence): the Round 34 driver with the smoke narrowed to its 12 parent replays and receipts
in this scratch folder."""
import sys
from pathlib import Path
sys.path.insert(0, "/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac/scripts")
import round34_run as D  # noqa: E402
D.STAGES["smoke"] = D.Stage(("smoke_parent",), D.HOSTS, 1, None, None)
D.RECEIPT_DIR = Path("/tmp/claude-1000/-home-lostcase--t3-worktrees-balatro-rl-round34-run-eeca4975bd35d0ac/3acdc9fa-58c7-4f72-8efe-9e4f578cf9ad/scratchpad/e2e") / "receipts"
if sys.argv[1] == "receipt":
    import round34_check as c34
    sys.exit(c34.main(sys.argv[1:]))
D.main(sys.argv[1:])
