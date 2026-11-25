"""Stage 1 development probe (Round 24 states only, A3 item 1 firewall).

    python stage1_rehearsal.py LO HI   (from the worktree root; Round 24 copy-2 exit files LO..HI)

Round 24 rehearsal of Check 2's mechanism: R's first evaluation on the raw state (`round32_rr_bare.fire`, exact
history) vs the public-only rebuild (`round32_replay_gate.check2_fire`); both were `run(policy=None)` before code review
r1."""
import sys, gzip, json, glob, collections, time, copy
sys.path.insert(0,'scripts')
import round32_capture as rc, round32_p2_map as m, round32_rr_bare as rb, round32_replay_gate as gate
from jackdaw.core.game import Game, _from_json
fs=sorted(glob.glob('/home/lostcase/personal_projects/balatro_rl/archive/round24/replay_c2/exits/*.json.gz'))
lo,hi=int(sys.argv[1]),int(sys.argv[2])
c=collections.Counter(); t0=time.time(); diffs=[]
desc=lambda v: {"token":"t","shape":"shop","kind":"a","visit":int(v),"rule":None,"candidate":None,
  "first_action":{"type":"NextRound","entity_sid":None,"target_sids":[]},"rr78":None}
for f in fs[lo:hi]:
    D=json.load(gzip.open(f)); deal=int(D['deal'])
    for ex in D['exits']:
        pub,_=rc.split(ex['snapshot'])
        if rc.ROUND_TARGETS and {str(x['center']) for x in pub['areas/jokers']} & {'j_fortune_teller','j_satellite'}: c['private']+=1; continue
        r=m.rebuild(pub, desc(ex['visit']), "round32-p2-A:0")
        g0=Game.from_dict(_from_json(copy.deepcopy(ex['snapshot'])))
        fr=rb.fire(g0, deal, int(ex['visit']), exact_history=True)
        fb=gate.check2_fire(r.game, deal, int(ex['visit']))
        c['states']+=1
        e0,e1=fr.evals[0],fb.evals[0]
        ids=r.ids
        mp=lambda pr: None if pr is None else [ids[pr[0]], ids[pr[1]]]
        same={'outcome':e0['outcome']==e1['outcome'],
              'eligible':sorted(mp(p) for p in e0['eligible'])==sorted(e1['eligible']),
              'chosen':mp(e0['chosen'])==e1['chosen'],'next':e0['next']==e1['next'],
              'means':sorted((tuple(mp([s['sell_sid'],s['buy_sid']])),round(s['mean_new'] or 0,6)) for s in e0['stats'])==sorted(((s['sell_sid'],s['buy_sid']),round(s['mean_new'] or 0,6)) for s in e1['stats'])}
        if e0['stats']: c['reached_estimator']+=1
        for k,v in same.items(): c[k+'_equal']+=v
        if not all(same.values()):
            held={x['center'] for x in pub['areas/jokers']}; offered={x['center'] for x in pub['areas/shop_jokers']}
            tg=[t for t,j in rc.ROUND_TARGETS.items() if j in offered]
            diffs.append((deal, ex['visit'], [k for k,v in same.items() if not v], 'target jokers offered:', tg))
print(dict(c), round(time.time()-t0,1)); print(diffs)
