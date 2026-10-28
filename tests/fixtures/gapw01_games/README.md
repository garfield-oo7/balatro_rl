Three teacher01 recordings (runs/teacher01_data, TEACH seeds 205, 406, 408: the shortest games; 36 decisions, 19
searched, 17 non-tie) for tests/test_gap_weight.py. `golden.json` holds the sha256 of the policy state_dict that
`train_bc.py --data tests/fixtures/gapw01_games --epochs 2 --holdout 0.34 --policy slot --keep-best --seed 1` produced
with train_bc.py at commit 7d60f19 (slot01's frozen code, before --gap-weight existed); two runs gave the same hash.
