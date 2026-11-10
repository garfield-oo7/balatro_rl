import json, sys
from jackdaw._core import Game
d = json.load(open(sys.argv[1]))
snap = d['detail'][0]['snapshot']
g = Game.from_snapshot(json.dumps(snap))
print('target_info Tower', g.consumable_target_info('consumables', 0), 'Justice', g.consumable_target_info('consumables', 1))
la = json.loads(g.legal_actions())
print('legal UseConsumable listed by engine:', [a for a in la if a[0] == 'UseConsumable'][:12])
for act in (["UseConsumable", 0, [1]], ["UseConsumable", 0, [2]]):
    g2 = Game.from_snapshot(json.dumps(snap))
    try:
        g2.step(json.dumps(act)); print(act, 'ACCEPTED')
    except Exception as e:
        print(act, 'REFUSED', type(e).__name__, e)
