"""shop03 facts: at the first hand-phase SellJoker of each greedy board dump (board_sell.json), how many hands were
left and how far the score was from the blind's target? Non-panel game seeds only; read-only."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import torch; torch.set_num_threads(1)
from jackdaw.env import ActionType
from sb3_contrib import MaskablePPO
import scripted_shop as ss
from evaluate import make_env
d = json.load(open(ROOT / "logs/shop03/facts/board_sell.json"))
for r in d["results"]:
    if r["mode"] != "greedy" or r["arm"] != "C":
        continue
    k = r["agent"][6]
    model = MaskablePPO.load(str(ROOT / f"runs/ft01_s{k}/ckpt/ppo_1000000_steps.zip"), device="cpu")
    env = make_env(honest_menu=True, discard_menu=True, actions=640)
    for g in r["rows"]:
        if not g["dumps"]:
            continue
        ctrl = ss.ShopController("C", ss.THRESHOLDS)
        obs, info = env.reset(seed=g["seed"]); ctrl.start(g["seed"]); done = False; first = None
        while not done:
            raw, phase = env.raw_state, env._phase()
            ctrl.observe(raw, phase); mask = env.action_masks(); table = env.action_table
            dec = ctrl.act(raw, phase, mask, table)
            a = dec[0] if dec is not None else int(model.predict(obs, action_masks=mask, deterministic=True)[0])
            fa = table[int(a)]; name = ActionType(fa.action_type).name
            if first is None and phase == "selecting_hand" and name == "SellJoker" and dec is None:
                cr = raw.get("current_round", {}); blind = raw.get("blind")
                first = dict(ante=raw["round_resets"]["ante"], blind=str(getattr(blind, "name", blind)), hands_left=cr.get("hands_left"),
                             discards_left=cr.get("discards_left"), chips=raw.get("chips"), target=getattr(blind, "chips", None),
                             dollars=raw.get("dollars"), jokers=[getattr(j, "key", "?") for j in raw.get("jokers") or []])
            ctrl.record_action(raw, phase, fa, "")
            obs, _, term, trunc, info = env.step(int(a)); done = term or trunc
        print(r["agent"], g["seed"], json.dumps(first), "end blinds", info.get("run/blinds_beaten"))
