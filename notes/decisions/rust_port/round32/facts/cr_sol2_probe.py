import copy
import gzip
import json
from pathlib import Path
import round32_capture as cap
import round32_check as check
import round32_dispatch as dispatch
import round32_rules as rules

root = Path('/tmp/round32_cr_sol2')
source = Path('/home/lostcase/.t3/worktrees/balatro_rl/t3-7cb1a6bd-61ec7366cec35b4e/runs/round32_fixa_smoke/walk1_13')
key = (1, 980607)
a, b = (check.accepted_games(source, cell)[key] for cell in ('off', 'on'))
g = b['line']
c = check.load_capture(g, b['capture_dir'])
assert not check.archive_failures(key, g)
assert not check.onoff_failures('saved 980607', a['line'], g)
assert not any(check.coverage_failures(key, g, c).values())

def trial(name, change):
    part = copy.deepcopy(c)
    change(part)
    bad = check.coverage_failures(key, g, part)
    print(name, {field: failures[:2] for field, failures in bad.items() if failures})
    return part

def hidden_blob(part):
    row = part['records']['decisions'][0]
    _, h = cap.record_state(part['public'], part['hidden'], row['public_ref'])
    secret = h['tree']['rng']
    part['public']['blobs'][cap.sha(secret)] = secret

def changed_hand(part):
    row = next(r for r in part['records']['decisions'] if (r.get('pack') or {}).get('dealt_hand'))
    card = row['pack']['dealt_hand'][0]
    card['rank'] = 'King' if card['rank'] != 'King' else 'Ace'

def missing_rerolls(part):
    n = len(part['records']['executed'])
    part['records']['executed'] = [x for x in part['records']['executed'] if x['type'] != cap.REROLL]
    print('deleted executed rerolls', n-len(part['records']['executed']))

def missing_continuation(part):
    row = next(r for r in part['records']['decisions'] if r['kind'] == 'a' and (r['proposal'] or {}).get('type') == cap.NEXT_ROUND)
    row['visit'] = 987654

p = trial('unreferenced public RNG blob', hidden_blob)
f = root / 'public' / 'probe.json.gz'
f.parent.mkdir(exist_ok=True)
f.write_bytes(gzip.compress(json.dumps(p['public']).encode()))
assert cap.load_public(f) == p['public']
trial('changed dealt hand rank with intact sort_id', changed_hand)
trial('missing reroll executions', missing_rerolls)
trial('incorrect visit join', missing_continuation)
w = rules.Walk((9, 17), [rules.Candidate((1,4),True,10), rules.Candidate((2,4),True,20),
                         rules.Candidate((3,),True,30)], {i:(i+9,i+9) for i in range(1,5)})
print('first rows with two offers both requiring the same later selection to displace', w.first_rows)

def helper_identity(part):
    firing = next(f for f in part['records']['rr_firings'] if f['helpers'])
    firing['helpers'][0]['entity_sid'] = 999999
    for fx in part['fixtures']:
        if fx['firing'] == firing['key']:
            fx['helper_trace'][0]['entity_sid'] = 999999

def cashouts(part):
    part['records']['cashouts'] = []
    for row in part['records']['decisions']:
        row['interest_next_cashout'] = 'unavailable'

trial('wrong resolved helper entity in both copies', helper_identity)
trial('erased cashouts and matching row values', cashouts)
idout = root/'noncert'
idout.mkdir(exist_ok=True)
ledger = root/'fake-host.jsonl'
ledger.touch()
models = {1:'a',2:'b',3:'c'}
man = {'mode':'identity', 'platform':'linux', 'head':'h0', 'models':models, 'list_sha256':dispatch.list_pins(),
       'walk':None, 'complete':True, 'identity':{'certification':True, 'pass':True, 'pairs':30,
                                                'keys':dispatch.identity_keys()}}
(idout/'manifest.json').write_text(json.dumps(man))
(idout/'ledger.jsonl').touch()
for event in ('start','stop'):
    dispatch.append_ledger(ledger, {'event':event, 'run_id':'fake', 'host':'linux:h', 'out':str(idout)})
print('certification failures with no accepted lines', dispatch.certification_failures(idout,'linux','h0',models,
      dispatch.list_pins(),ledger))
print('archive CashOut vs captured count', sum(e.get('action') == 'CashOut' for e in g['events']), len(c['records']['cashouts']))
print('archive row arrays', [name for name,v in g['row'].items() if isinstance(v,list)])
