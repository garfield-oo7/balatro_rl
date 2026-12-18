"""Re-evaluate every recorded agent on the installed jackdaw, for a simulator upgrade.

data/eval_summary.csv holds results measured on jackdaw e66de78, data/jackdaw_<commit>/ those of each later
version (VERSIONS). After an upgrade the same models play a changed game, so each row is replayed on the same 300 panel seeds with the same flags and
written to data/jackdaw_<commit>/ with the same columns (eval_summary.csv, eval_histogram.csv)
plus per_seed.csv (blinds per panel seed, for paired comparisons later). The old files are not
touched. Rows measured in the mutated game (entry 19) are not replayed; their real-game rows are.
Scripted baselines come from baselines.py --out (greedy, greedy-discard; lookahead is slow and
replayed only when asked).

Usage:
    .balatro/bin/python scripts/reevaluate.py --workers 12
    .balatro/bin/python scripts/reevaluate.py --agents run10_s1 run10_s1@2M                  # greedy rows only
    .balatro/bin/python scripts/reevaluate.py --agents run10_s1 run10_s3 --modes sampled     # sampled rows (torch seeded per row)
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from importlib.metadata import distribution
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent

# agent row -> (model path or None for random, mode, flags). Flags as each row's note records them.
LEGACY = {"legacy_encoding": True}
# Run folder of the first Rust campaign (shop03, shop02x): the native trainer names it after the installed jackdaw,
# 0.2.3+scoreapi.597d581 in the campaign venv (scripts/shop03_mac_lanes.sh with NATIVE=1; amendment A12).
SHOP03_RUNS = "runs/jackdaw_0.2.3+scoreapi.597d581"
SHOP19_RUNS = ("shop19ra", "shop19rb", "shop19rc", "shop19fa", "shop19fb", "shop19fc")
#: shop26 Stage C1 (shop26/stageC_prereg.md section 2; scripts/shop26c_mac_lanes.sh): arms P, O and OT, each
#: shop13c_sK/final.zip continued +1M on obs v2.
SHOP26C_RUNS = ("shop26cp", "shop26co", "shop26cot")
#: shop26 C2-O and conditional C2 (prereg 2 and 5.4): the seed-slot copies of shop26/stageC/seed_slots.tsv, one run per
#: (arm, slot) `shop26c2<arm><slot>` (arm p, o or ot; slot 1-10), lineage folders `<run>_sK` as C1's, trained by the same
#: lane script with the slot's seed; evaluated on the Stage C route only with the C2-O eligibility or the C2 amendment.
SHOP26C2_RUNS = tuple(f"shop26c2{a}{s}" for a in ("p", "o", "ot") for s in range(1, 11))
SHOP05_START = {1: 3_003_392, 2: 3_002_992, 3: 3_003_392}   # step counters of shop04c_sK/final.zip (shop05 start models)

ROWS: list[tuple[str, str | None, str, dict]] = [
    ("random", None, "n/a", {}),
    ("run01", "runs/run01/final.zip", "greedy", {**LEGACY, "allow_idle": True}),
    ("run01", "runs/run01/final.zip", "sampled", {**LEGACY, "allow_idle": True}),
    ("run02", "runs/run02/final.zip", "greedy", LEGACY),
    ("run02", "runs/run02/final.zip", "sampled", LEGACY),
    *[(f"run02_s{k}", f"runs/run02_s{k}/final.zip", "greedy", LEGACY) for k in (1, 2, 3)],
    ("run03", "runs/run03/final.zip", "greedy", LEGACY),
    *[(f"run03_s{k}", f"runs/run03_s{k}/final.zip", "greedy", LEGACY) for k in (1, 2, 3)],
    *[(f"run03_s{k}@2M", f"runs/run03_s{k}/ckpt/ppo_2000000_steps.zip", "greedy", LEGACY) for k in (1, 2, 3)],
    *[(f"run04_s{k}", f"runs/run04_s{k}/final_2M.zip", "greedy", {}) for k in (1, 2, 3)],
    *[(f"run04_s{k}@5M", f"runs/run04_s{k}/final.zip", "greedy", {}) for k in (1, 2, 3)],
    *[(f"run05_s{k}@2M-real", f"runs/run05_s{k}/final_2M.zip", "greedy", {"hand_features": True}) for k in (1, 2, 3)],
    *[(f"run05_s{k}@real", f"runs/run05_s{k}/final.zip", "greedy", {"hand_features": True}) for k in (1, 2, 3)],
    *[(f"run05r_s{k}", f"runs/run05r_s{k}/final.zip", "greedy", {"hand_features": True}) for k in (1, 2, 3)],
    *[(f"run05r_s{k}@2M", f"runs/run05r_s{k}/ckpt/ppo_2000000_steps.zip", "greedy", {"hand_features": True}) for k in (1, 2, 3)],
    *[(f"run06_s{k}", f"runs/run06_s{k}/final.zip", "greedy", {"scored_menu": True}) for k in (1, 2, 3)],
    *[(f"run06_s{k}@2M", f"runs/run06_s{k}/ckpt/ppo_2000000_steps.zip", "greedy", {"scored_menu": True}) for k in (1, 2, 3)],
    # trained on ca0c061 (entry 22)
    *[(f"run07_s{k}", f"runs/run07_s{k}/final.zip", "greedy", {"honest_menu": True}) for k in (1, 2, 3)],
    *[(f"run07_s{k}@2M", f"runs/run07_s{k}/ckpt/ppo_2000000_steps.zip", "greedy", {"honest_menu": True}) for k in (1, 2, 3)],
    # run07's recipe trained with scripted shop C in the loop, ca0c061 (entry 27); played here with its own,
    # never-trained shop: the plain rows arm A must reproduce, and pre-registered readout 5
    *[(f"run08_s{k}{tag}", f"runs/run08_s{k}/{path}", "greedy", {"honest_menu": True}) for tag, path in
      (("", "final.zip"), ("@2M", "ckpt/ppo_2000000_steps.zip"), ("@3.35M", "ckpt/ppo_3350000_steps.zip")) for k in (1, 2, 3)],
    # run09 (campaign log run09_campaign.tsv): run07's recipe with 256-unit ReLU layers (arm A, run09) and
    # with the menu head starting at 6 (arm B, run09m), five seeds each, ca0c061; plain rows for the harness gate
    *[(f"{run}_s{k}", f"runs/{run}_s{k}/final.zip", "greedy", {"honest_menu": True}) for run in ("run09", "run09m") for k in (1, 2, 3, 4, 5)],
    *[(f"{run}_s{k}@2M", f"runs/{run}_s{k}/ckpt/ppo_2000000_steps.zip", "greedy", {"honest_menu": True}) for run in ("run09", "run09m") for k in (1, 2, 3, 4, 5)],
    # run10 (run10 pre-registration, amendment 4): discard menu, 640 actions; completed seeds 1, 3, 4, 5, 6, final and @2M
    *[(f"run10_s{k}", f"runs/run10_s{k}/final.zip", "greedy", {"honest_menu": True, "discard_menu": True, "actions": 640}) for k in (1, 3, 4, 5, 6)],
    *[(f"run10_s{k}@2M", f"runs/run10_s{k}/ckpt/ppo_2000000_steps.zip", "greedy", {"honest_menu": True, "discard_menu": True, "actions": 640})
      for k in (1, 3, 4, 5, 6)],
    # sampled plain rows (run09 readout 2, run10 readout 6; campaign log 24 Oct), same flags as the greedy rows; torch seeded per row
    *[(f"run07_s{k}", f"runs/run07_s{k}/final.zip", "sampled", {"honest_menu": True}) for k in (1, 2, 3)],
    *[(f"run09m_s{k}", f"runs/run09m_s{k}/final.zip", "sampled", {"honest_menu": True}) for k in (1, 2, 3, 4, 5)],
    *[(f"run10_s{k}", f"runs/run10_s{k}/final.zip", "sampled", {"honest_menu": True, "discard_menu": True, "actions": 640}) for k in (1, 3, 4, 5, 6)],
    # teacher01 (teacher01 pre-registration): cloned students after DAgger (teacher01), before it (teacher01bc, frozen recipe;
    # teacher01bca, amendment 1: lr 3e-3, 70 epochs, keep best), run10 encoding
    *[(f"{run}_s{k}", f"runs/{run}_s{k}/final.zip", mode, {"honest_menu": True, "discard_menu": True, "actions": 640})
      for run in ("teacher01", "teacher01bc", "teacher01bca") for mode in ("greedy", "sampled") for k in (1, 2, 3)],
    # slot01 (slot01 pre-registration): per-slot scoring head, cloned like teacher01bca; slot01both_s1 (readout 6) on both batches
    *[(f"slot01_s{k}", f"runs/slot01_s{k}/final.zip", mode, {"honest_menu": True, "discard_menu": True, "actions": 640})
      for mode in ("greedy", "sampled") for k in (1, 2, 3)],
    *[("slot01both_s1", "runs/slot01both_s1/final.zip", mode, {"honest_menu": True, "discard_menu": True, "actions": 640}) for mode in ("greedy", "sampled")],
    # gapw01 (gapw01 pre-registration): slot01's recipe plus the gap-weighted kind term (train_bc.py --gap-weight)
    *[(f"gapw01_s{k}", f"runs/gapw01_s{k}/final.zip", mode, {"honest_menu": True, "discard_menu": True, "actions": 640})
      for mode in ("greedy", "sampled") for k in (1, 2, 3)],
    # ft01 (ft01 pre-registration): PPO fine-tune of gapw01_sK with shop C in the loop; rows are the 50k checkpoints
    # (final.zip sits at 1,003,520 steps and an extension to 2M would overwrite it)
    *[(f"ft01_s{k}@{tag}", f"runs/ft01_s{k}/ckpt/ppo_{step}_steps.zip", "greedy", {"honest_menu": True, "discard_menu": True, "actions": 640})
      for tag, step in (("500k", 500_000), ("1M", 1_000_000), ("2M", 2_000_000)) for k in (1, 2, 3)],
    # shop01 (shop01 pre-registration): ft01_sK@1M with a shop head cloned from shop C; the row is the model's own shop
    *[(f"shop01_s{k}", f"runs/shop01_s{k}/final.zip", "greedy", {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True})
      for k in (1, 2, 3)],
    # shop01b (shop01b pre-registration): shop01's recipe with the head also reading the offered items (shop_head offers=True)
    *[(f"shop01b_s{k}", f"runs/shop01b_s{k}/final.zip", "greedy", {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True})
      for k in (1, 2, 3)],
    # shop01c (shop01c pre-registration): shop01b_sK's weights with a greedy sell rule in the shop (shop_head sell_rule;
    # scripts/derive_sell_rule.py): shop01c mass vs best other row, shop01c3 SellJoker logits + ln 3
    *[(f"{run}_s{k}", f"runs/{run}_s{k}/final.zip", "greedy", {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True})
      for run in ("shop01c", "shop01c3") for k in (1, 2, 3)],
    # shop02 (shop02 pre-registration): PPO on shop01b_sK's shop head, trunk frozen (train_ppo_baseline --freeze-trunk);
    # shop02c / shop02c3: the final weights with shop01c's mass / ln 3 sell rule (derive_sell_rule.py), secondary rows;
    # shop02_sK@250k..@750k: checkpoints, secondary rows played after the 1M verdict only
    *[(f"{run}_s{k}", f"runs/{run}_s{k}/final.zip", "greedy", {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True})
      for run in ("shop02", "shop02c", "shop02c3") for k in (1, 2, 3)],
    *[(f"shop02_s{k}@{tag}", f"runs/shop02_s{k}/ckpt/ppo_{n}_steps.zip", "greedy", {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True})
      for tag, n in (("250k", 250_000), ("500k", 500_000), ("750k", 750_000)) for k in (1, 2, 3)],
    # the pre-registered extension resumes shop02_sK/final.zip into runs/shop02_sK_2M (the 1M final.zip stays as it is)
    *[(f"shop02_s{k}@2M", f"runs/shop02_s{k}_2M/final.zip", "greedy", {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True})
      for k in (1, 2, 3)],
    # first Rust campaign (notes/decisions/rust_port/first_campaign/plan.md): on jackdaw 0.2.3 the shop02_sK rows above
    # are the baseline (the same zips re-played, rows in data/jackdaw_0.2.3/); shop03_sK warm-starts from shop02_sK with
    # hand play unfrozen, shop02x_sK is the control (trunk still frozen). Both TRAIN on the native route (amendment A12:
    # campaign module c25bdbf6, whose jackdaw reports 0.2.3+scoreapi.597d581, so the trainer writes them under
    # SHOP03_RUNS) and are EVALUATED on the official 0.2.3 wheel's dict route, rows in data/jackdaw_0.2.3/. Steps count
    # from 1,001,472, so 250k into the run is checkpoint 1,251,472.
    *[(f"{run}_s{k}", f"{SHOP03_RUNS}/{run}_s{k}/final.zip", "greedy", {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True})
      for run in ("shop03", "shop02x") for k in (1, 2, 3)],
    *[(f"{run}_s{k}@{tag}", f"{SHOP03_RUNS}/{run}_s{k}/ckpt/ppo_{1_001_472 + n}_steps.zip", "greedy",
       {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True})
      for run in ("shop03", "shop02x") for tag, n in (("250k", 250_000), ("500k", 500_000), ("750k", 750_000)) for k in (1, 2, 3)],
    # shop04 (notes/decisions/shop04_plan.md; pre-registration notes/decisions/rust_port/shop04/preregistration.md): both arms
    # warm-start from shop03_sK/final.zip (2,002,432 steps) for 1M more on the native route (campaign module c25bdbf6);
    # shop04c = shop03's recipe, shop04s = + the Spectral layer (nudge p 0.25 in training, pack rules). Evaluated on the
    # official 0.2.3 wheel: shop04c with arm A, shop04s with arm AS (the pack rules on; rust_shop_panel.py). Checkpoint
    # milestones count from 2,002,432. The PLAIN rows below (no pack rules) are shop04c's primary control (C_off) and
    # shop04s's rules-off attribution cell (S_off) only; shop04s's primary treatment is the row shop04s_sK+shopAS that
    # rust_shop_panel.py --arms AS --record writes (pre-registration "Primary verdict").
    *[(f"{run}_s{k}", f"{SHOP03_RUNS}/{run}_s{k}/final.zip", "greedy", {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True})
      for run in ("shop04c", "shop04s") for k in (1, 2, 3)],
    *[(f"{run}_s{k}@{tag}", f"{SHOP03_RUNS}/{run}_s{k}/ckpt/ppo_{2_002_432 + n}_steps.zip", "greedy",
       {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True})
      for run in ("shop04c", "shop04s") for tag, n in (("250k", 250_000), ("500k", 500_000), ("750k", 750_000)) for k in (1, 2, 3)],
    # shop05 step 2 (notes/decisions/shop05_plan.md; pre-registration notes/decisions/rust_port/shop05/preregistration.md):
    # both arms warm-start from shop04c_sK/final.zip for 1M more on the native route (shop05 module c3ba9118, guard in);
    # shop05c = shop04c's recipe continued, shop05m = + the AM rule in the training mask (--am-rule). Milestones count
    # from each start zip's own counter (SHOP05_START: shop04c_s2's crash recovery left it 400 steps short). Evaluated on
    # the official 0.2.3 wheel. PLAIN rows below = arm A (C_off for shop05c, M_off for shop05m); the AM rows
    # shop05{c,m}_sK+shopAM (C_on, M_on) come from rust_shop_panel.py --arms AM --record.
    *[(f"{run}_s{k}", f"{SHOP03_RUNS}/{run}_s{k}/final.zip", "greedy", {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True})
      for run in ("shop05c", "shop05m") for k in (1, 2, 3)],
    *[(f"{run}_s{k}@{tag}", f"{SHOP03_RUNS}/{run}_s{k}/ckpt/ppo_{SHOP05_START[k] + n}_steps.zip", "greedy",
       {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True})
      for run in ("shop05c", "shop05m") for tag, n in (("250k", 250_000), ("500k", 500_000), ("750k", 750_000)) for k in (1, 2, 3)],
    # shop08 (notes/decisions/shop08_plan.md; pre-registration notes/decisions/rust_port/shop08/preregistration.md): +1M
    # from shop04c_sK/final.zip on the native route (shop08 module). shop08c = plain continuation (swaps masked);
    # shop08r = + agent SwapJokersLeft in the shop, cap 10 per visit, the SWAP column (from the migrated
    # shop08r_init_sK.zip). PLAIN rows = AO off (descriptive cells); the primary rows shop08{c,r}_sK+shopAO come from
    # rust_shop_panel.py --arms AO --record. The six finals only (plan 6 step 3).
    *[(f"shop08c_s{k}", f"{SHOP03_RUNS}/shop08c_s{k}/final.zip", "greedy",
       {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True}) for k in (1, 2, 3)],
    *[(f"shop08r_s{k}", f"{SHOP03_RUNS}/shop08r_s{k}/final.zip", "greedy",
       {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True, "shop_swaps": True}) for k in (1, 2, 3)],
    # shop09 (notes/decisions/shop09_plan.md section 6): the shop04c finals evaluated under obs v2 (scripts/public_view.py).
    # Played only by rust_shop_panel.py (arms A and AO; --export-arm-a writes the A rows); evaluate_row refuses them.
    *[(f"shop04c_s{k}+ov2", f"{SHOP03_RUNS}/shop04c_s{k}/final.zip", "greedy",
       {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True, "obs_version": "v2"})
      for k in (1, 2, 3)],
    # shop10 (notes/decisions/rust_port/shop09_next_plan.md section 3): shop10v_sK = shop04c_sK/final.zip continued +1M
    # on obs v2 (shop08c's recipe + --obs-version v2), and the comparator shop08c_sK (v1-trained) re-evaluated on v2.
    # Panel-only, like shop09's rows (rust_shop_panel.py --arms A AO --export-arm-a; evaluate_row refuses them).
    *[(f"{run}_s{k}+ov2", f"{SHOP03_RUNS}/{run}_s{k}/final.zip", "greedy",
       {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True, "obs_version": "v2"})
      for run in ("shop10v", "shop08c") for k in (1, 2, 3)],
    # shop12 (notes/decisions/rust_port/shop12_plan.md): shop10v_sK/final.zip continued +1M on obs v2, with the LH v2
    # imitation step (shop12t) or plain (shop12c, the control); panel-only like the shop10 rows.
    *[(f"{run}_s{k}+ov2", f"{SHOP03_RUNS}/{run}_s{k}/final.zip", "greedy",
       {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True, "obs_version": "v2"})
      for run in ("shop12t", "shop12c") for k in (1, 2, 3)],
    # shop13 (notes/decisions/rust_port/shop13_plan.md): shop12c_sK/final.zip continued +1M on obs v2, with late-game
    # training starts (shop13l, scripts/late_starts.py) or plain (shop13c, the control); panel-only like the shop12 rows.
    *[(f"{run}_s{k}+ov2", f"{SHOP03_RUNS}/{run}_s{k}/final.zip", "greedy",
       {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True, "obs_version": "v2"})
      for run in ("shop13l", "shop13c") for k in (1, 2, 3)],
    # shop18 (notes/decisions/rust_port/shop18_plan.md): shop13c_sK/final.zip continued +1M on obs v2, with the teacher
    # v2 imitation step (shop18t), plain (shop18c, the control) or plain with continuation seed K+10 (shop18d).
    *[(f"{run}_s{k}+ov2", f"{SHOP03_RUNS}/{run}_s{k}/final.zip", "greedy",
       {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True, "obs_version": "v2"})
      for run in ("shop18t", "shop18c", "shop18d") for k in (1, 2, 3)],
    # shop19 (notes/decisions/rust_port/shop19_plan.md): shop13c_sK/final.zip continued +1M on obs v2, plain, reseeded:
    # replayed deal stream TRAIN{K}x (shop19ra/rb/rc) or a fresh one (shop19fa/fb/fc).
    *[(f"{run}_s{k}+ov2", f"{SHOP03_RUNS}/{run}_s{k}/final.zip", "greedy",
       {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True, "obs_version": "v2"})
      for run in SHOP19_RUNS for k in (1, 2, 3)],
    # shop26 Stage C1: shop13c_sK/final.zip continued +1M on obs v2 with PPO seed K+80 and the joker layer in record
    # (P) or AO1 (O, OT; OT adds the copier teacher); the C2-O and C2 seed-slot copies the same with the slot's seed.
    # Evaluated on the Stage C route (rust_shop_panel.py).
    *[(f"{run}_s{k}+ov2", f"{SHOP03_RUNS}/{run}_s{k}/final.zip", "greedy",
       {"honest_menu": True, "discard_menu": True, "actions": 640, "shop_actions": True, "obs_version": "v2"})
      for run in (*SHOP26C_RUNS, *SHOP26C2_RUNS) for k in (1, 2, 3)],
]

#: shop09 (plan section 5): the observation version each model was trained on, by model path. A v2 panel identity
#: needs an entry here (rust_shop_panel.identity refuses otherwise). shop10: the shop10v finals were trained on obs v2
#: (rust_shop_panel.identity also checks this against the run's training manifest); every other model used obs v1.
TRAINED_OBS_VERSION: dict[str, str] = {
    **{f"{SHOP03_RUNS}/shop04c_s{k}/final.zip": "v1" for k in (1, 2, 3)},
    **{f"{SHOP03_RUNS}/shop10v_s{k}/final.zip": "v2" for k in (1, 2, 3)},
    **{f"{SHOP03_RUNS}/shop08c_s{k}/final.zip": "v1" for k in (1, 2, 3)},
    **{f"{SHOP03_RUNS}/{run}_s{k}/final.zip": "v2" for run in ("shop12t", "shop12c") for k in (1, 2, 3)},
    **{f"{SHOP03_RUNS}/{run}_s{k}/final.zip": "v2" for run in ("shop13l", "shop13c") for k in (1, 2, 3)},
    **{f"{SHOP03_RUNS}/{run}_s{k}/final.zip": "v2" for run in ("shop18t", "shop18c", "shop18d") for k in (1, 2, 3)},
    **{f"{SHOP03_RUNS}/{run}_s{k}/final.zip": "v2" for run in SHOP19_RUNS for k in (1, 2, 3)},
    **{f"{SHOP03_RUNS}/{run}_s{k}/final.zip": "v2" for run in (*SHOP26C_RUNS, *SHOP26C2_RUNS) for k in (1, 2, 3)},
}

#: shop10: runs whose panel identity is bound to their training manifest's obs_version (rust_shop_panel.identity)
MANIFEST_BOUND_RUNS = ("shop10v", "shop12t", "shop12c", "shop13l", "shop13c", "shop18t", "shop18c", "shop18d", *SHOP19_RUNS,
                       *SHOP26C_RUNS, *SHOP26C2_RUNS)

#: the flag keys evaluate_row forwards to run_panel; any other key is refused (shop09: obs_version would be dropped)
FORWARDED_FLAGS = frozenset({"legacy_encoding", "allow_idle", "hand_features", "scored_menu", "honest_menu", "discard_menu",
                             "actions", "shop_actions", "shop_swaps"})


def select_rows(agents: list[str] | None, modes: list[str] | None) -> list[tuple]:
    """Rows to play. No --agents: every row (a full re-evaluation). With --agents: those agents' rows in --modes, and
    without --modes only their non-sampled rows, which is what --agents meant before sampled rows were registered."""
    if agents is None:                             # shop09: obs v2 rows are the panel's, never a full re-evaluation's
        return [r for r in ROWS if (modes is None or r[2] in modes) and "obs_version" not in r[3]]
    return [r for r in ROWS if r[0] in agents and (r[2] in modes if modes else r[2] != "sampled")]


def merge_rows(name: str, old: list[dict], new: list[dict]) -> list[dict]:
    """Old rows of one output file minus those the new rows replace, then the new rows. Keyed by (agent, mode);
    eval_histogram.csv names its rows "agent mode" ("random" alone), so there the name is the key."""
    if name == "eval_histogram.csv":
        played = {r["agent"] for r in new}
        return [r for r in old if r["agent"] not in played] + new
    played = {(r["agent"], r["mode"]) for r in new}
    return [r for r in old if (r["agent"], r["mode"]) not in played] + new


def jackdaw_commit() -> str:
    """The simulator's name in data folders: the git commit for a git install (42404f6), the package version for a
    wheel install, which has no `vcs_info` (jackdaw 0.2.3: "0.2.3", so rows go to data/jackdaw_0.2.3/)."""
    info = json.loads(distribution("jackdaw").read_text("direct_url.json") or "{}")
    if "vcs_info" in info:
        return info["vcs_info"]["commit_id"][:7]
    return distribution("jackdaw").version


# Simulator versions in the order the project used them; data/eval_summary.csv holds e66de78's rows, every later
# version has data/jackdaw_<commit>/. A replay compares with the nearest older version that has the row.
VERSIONS = ["e66de78", "ca0c061", "42404f6", "0.2.3", "1.3.0"]


def data_dir(commit: str | None = None, root: Path = ROOT) -> Path:
    """The data folder of a simulator version (default: the installed one). Scripts that compare live play with
    recorded play must read this, never another version's folder: a game on one version is not a record of another."""
    return root / "data" / f"jackdaw_{commit or jackdaw_commit()}"


def previous_versions(commit: str) -> list[str]:
    """Older versions than `commit`, nearest first."""
    return VERSIONS[:VERSIONS.index(commit)][::-1] if commit in VERSIONS else VERSIONS[::-1]


def previous_rows(commit: str, root: Path = ROOT) -> dict[tuple[str, str], tuple[str, str]]:
    """(agent, mode) -> (version, mean_blinds) from the nearest older version that recorded the row."""
    out: dict[tuple[str, str], tuple[str, str]] = {}
    for v in previous_versions(commit):
        path = root / "data" / "eval_summary.csv" if v == "e66de78" else data_dir(v, root) / "eval_summary.csv"
        if path.exists():
            for r in csv.DictReader(open(path)):
                out.setdefault((r["agent"], r["mode"]), (v, r["mean_blinds"]))
    return out


def split_missing(rows: list[tuple], root: Path = ROOT) -> tuple[list[tuple], list[tuple]]:
    """(rows to play, rows whose model file is absent). Registered rows can name models that were never produced
    (run09_s2-s5, teacher01, an unrun extension); a replay plays the rest and lists these."""
    kept = [r for r in rows if r[1] is None or (root / r[1]).exists()]
    return kept, [r for r in rows if r not in kept]


def evaluate_row(row, n_seeds: int, seed_offset: int) -> tuple[str, str, dict]:
    import numpy as np
    from evaluate import run_panel
    agent, model_path, mode, flags = row
    unknown = sorted(set(flags) - FORWARDED_FLAGS)
    if unknown:                                    # shop09: never play a row without one of its flags
        raise SystemExit(f"{agent}: evaluate_row does not forward {unknown} (an obs v2 row runs through rust_shop_panel.py)")
    full, mask_idle = not flags.get("legacy_encoding", False), not flags.get("allow_idle", False)
    if model_path is None:
        rng = np.random.default_rng(0)
        policy = lambda obs, mask: rng.choice(np.flatnonzero(mask))  # noqa: E731
    else:
        from sb3_contrib import MaskablePPO
        model = MaskablePPO.load(str(ROOT / model_path), device="cpu")

        if mode == "sampled":
            import torch
            torch.manual_seed(seed_offset)             # reproducible sampled rows (games play in order in this process)

        def policy(obs, mask):
            return int(model.predict(obs, action_masks=mask, deterministic=mode != "sampled")[0])
    res = run_panel(policy, n_seeds, seed_offset, agent, mask_idle, full, flags.get("hand_features", False), flags.get("scored_menu", False),
                    flags.get("honest_menu", False), flags.get("discard_menu", False), flags.get("actions", 500),
                    shop_actions=flags.get("shop_actions", False), shop_swaps=flags.get("shop_swaps", False))
    return agent, mode, res


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=None, help="processes (default: scripts/machine.py recommendation)")
    p.add_argument("--worker-threads", type=int, default=0, help="torch threads per worker (0: torch default; shop02 Q7 caps at 1 "
                   "after logs/shop02/threadcap_replay.py showed identical rows)")
    p.add_argument("--seeds", type=int, default=300)
    p.add_argument("--seed-offset", type=int, default=100_000)
    p.add_argument("--agents", nargs="*", default=None, help="only these rows (agent names, e.g. run07_s1 run07_s1@2M); "
                   "their rows replace or join the existing files")
    p.add_argument("--modes", nargs="*", default=None, help="only rows in these modes (greedy, sampled, n/a); with --agents and "
                   "without --modes, sampled rows are left out")
    p.add_argument("--note", default="", help="note text for --agents rows (default: the re-evaluation note)")
    args = p.parse_args()
    from machine import cap_torch_threads, resolve_workers
    args.workers = resolve_workers(args.workers)
    commit = jackdaw_commit()
    out = data_dir(commit)
    out.mkdir(parents=True, exist_ok=True)
    old = previous_rows(commit)
    rows, skipped = split_missing(select_rows(args.agents, args.modes))
    for r in skipped:
        print(f"skipped (no model): {r[0]} {r[2]} {r[1]}")
    if not rows:
        raise SystemExit("no rows to play")
    with ProcessPoolExecutor(args.workers, initializer=cap_torch_threads, initargs=(args.worker_threads,)) as pool:
        results = list(pool.map(evaluate_row, rows, [args.seeds] * len(rows), [args.seed_offset] * len(rows)))
    summary, hist, per_seed = [], [], []
    for (agent, mode, r), row in zip(results, rows):
        prev = old.get((agent, mode))
        sc = r["score_check"]
        check = f"; score check {sc['matches']}/{sc['checks']} (random {sc.get('mismatch_random', 0)}, view {sc.get('mismatch_view', 0)}, unexplained {sc.get('mismatch_unexplained', 0)})" if sc.get("checks") else ""
        summary.append({
            "agent": agent, "mode": mode, "n_seeds": r["n"], "mean_blinds": round(r["mean_rounds"], 2), "blinds_ci95": round(r["rounds_ci"], 2),
            "mean_ante": round(r["mean_ante"], 2), "ante_ci95": round(r["ante_ci"], 2), "max_blinds": r["max_rounds"], "max_ante": r["max_ante"],
            "win_rate": round(r["win_rate"], 4), "mean_steps": round(r["mean_len"]),
            "note": (f"{args.note}, {row[1]}{check}" if args.note else
                     f"re-evaluated on jackdaw {commit}, {row[1] or 'random policy'}; {prev[0] + ' row: ' + prev[1] + ' blinds' if prev else 'no earlier row'}{check}"),
        })
        name = agent if mode == "n/a" else f"{agent} {mode}"        # eval_histogram.csv's naming
        hist += [{"agent": name, "blinds_beaten": b, "seeds": c} for b, c in sorted(r["rounds_hist"].items())]
        per_seed += [{"agent": agent, "mode": mode, "seed": args.seed_offset + i, "blinds": b} for i, b in enumerate(r["blinds"])]
    for name, new in (("eval_summary.csv", summary), ("eval_histogram.csv", hist), ("per_seed.csv", per_seed)):
        merged = new
        if (args.agents is not None or args.modes is not None) and (out / name).exists():   # merge: replace the rows played
            merged = merge_rows(name, list(csv.DictReader(open(out / name))), new)
        with open(out / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(new[0]))
            w.writeheader()
            w.writerows(merged)
    print(f"{'agent':>18s} {'mode':>8s} {'earlier':>16s} {commit:>8s}")
    for s in summary:
        prev = old.get((s["agent"], s["mode"]))
        print(f"{s['agent']:>18s} {s['mode']:>8s} {(prev[1] + ' ' + prev[0]) if prev else '-':>16} {s['mean_blinds']:>8.2f}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
