"""Replay one panel game greedily and log every agent action with phase, blind, jokers, dollars. Read-only."""
import sys, json
sys.path.insert(0, 'scripts')
import torch; torch.set_num_threads(1)
from evaluate import make_env
from sb3_contrib import MaskablePPO
from jackdaw.env import ActionType
model_path, seed = sys.argv[1], int(sys.argv[2])
model = MaskablePPO.load(model_path, device='cpu')
env = make_env(honest_menu=True, discard_menu=True, actions=640, shop_actions=True)
obs, info = env.reset(seed=seed)
done = False; steps = 0
from collections import Counter
sells_by_phase = Counter()
while not done:
    raw, phase = env.raw_state, env._phase()
    mask = env.action_masks(); table = env.action_table
    a = int(model.predict(obs, action_masks=mask, deterministic=True)[0])
    fa = table[a]; name = ActionType(fa.action_type).name
    jokers = [getattr(j, 'key', None) or getattr(j, 'center_key', '?') for j in (raw.get('jokers') or [])]
    blind = raw.get('blind'); bname = getattr(blind, 'name', blind)
    if name in ('SellJoker', 'UseConsumable', 'BuyCard', 'PickPackCard', 'NextRound', 'SelectBlind', 'SkipBlind') or phase not in ('selecting_hand',):
        if name != 'NextRound' or True:
            print(f"{steps:3d} ante {raw['round_resets']['ante']} {phase:14s} blind={bname} ${raw.get('dollars')} {name} tgt={fa.entity_target} jokers={jokers}")
    if name == 'SellJoker': sells_by_phase[phase] += 1
    obs, r, term, trunc, info = env.step(a); steps += 1; done = term or trunc
print('END blinds', info.get('run/blinds_beaten'), 'ante', info.get('run/ante'), 'won', info.get('run/won'), 'steps', steps)
print('action counts', info.get('run/action_counts'))
print('sells by phase', dict(sells_by_phase))
print('jokers at end', [getattr(j,'key',None) for j in (env.raw_state.get('jokers') or [])])
