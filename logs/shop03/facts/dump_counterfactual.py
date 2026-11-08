"""shop03 facts: replay each greedy board-dump game (board_sell.json, ft01_sK@1M + C, non-panel game seeds) with
SellJoker masked in selecting_hand during the dump blind only. Everything before that blind is identical (greedy,
deterministic). Reports whether the blind was then beaten, and the game's blinds with and without the mask. Read-only."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import numpy as np
import torch; torch.set_num_threads(1)
from jackdaw.env import ActionType
from sb3_contrib import MaskablePPO
import scripted_shop as ss
from evaluate import make_env
d = json.load(open(ROOT / "logs/shop03/facts/board_sell.json"))
tot = [0, 0, 0]
for r in d["results"]:
    if r["mode"] != "greedy" or r["arm"] != "C":
        continue
    k = r["agent"][6]
    model = MaskablePPO.load(str(ROOT / f"runs/ft01_s{k}/ckpt/ppo_1000000_steps.zip"), device="cpu")
    env = make_env(honest_menu=True, discard_menu=True, actions=640)
    for g in r["rows"]:
        for x in g["dumps"]:
            target = (x["ante"], x["blind"])
            ctrl = ss.ShopController("C", ss.THRESHOLDS)
            obs, info = env.reset(seed=g["seed"]); ctrl.start(g["seed"]); done = False; masked = 0
            while not done:
                raw, phase = env.raw_state, env._phase()
                ctrl.observe(raw, phase); mask = env.action_masks().copy(); table = env.action_table
                dec = ctrl.act(raw, phase, mask, table)
                if dec is None and phase == "selecting_hand":
                    blind = raw.get("blind")
                    if (raw["round_resets"]["ante"], str(getattr(blind, "name", blind))) == target:
                        for i, fa in enumerate(table):
                            if i < len(mask) and mask[i] and ActionType(fa.action_type).name == "SellJoker":
                                mask[i] = False; masked += 1
                a = dec[0] if dec is not None else int(model.predict(obs, action_masks=mask, deterministic=True)[0])
                ctrl.record_action(raw, phase, table[int(a)], "")
                obs, _, term, trunc, info = env.step(int(a)); done = term or trunc
            idx = 3 * (x["ante"] - 1) + x["slot"]
            nb = int(info.get("run/blinds_beaten", 0))
            beaten = nb > idx
            tot[0] += 1; tot[1] += beaten; tot[2] += nb - g["blinds"]
            print(f"{r['agent']} seed {g['seed']} ante {x['ante']} {x['blind']:12s}: with selling {g['blinds']} blinds; "
                  f"selling masked in that blind -> {nb} blinds ({'BEATEN' if beaten else 'lost'}){' WON' if info.get('run/won') else ''}")
print(f"dump blinds beaten when selling is masked: {tot[1]} of {tot[0]}; blinds gained in total {tot[2]}")
