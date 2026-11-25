"""Stage 1 development probe (Round 24 states only, A3 item 1 firewall).

    python stage1_exact_check.py N   (from the worktree root; rebuilds the first N Round 24 files and compares EXACT_FIELDS with the hidden part)
"""
import sys, gzip, json, glob, collections, time
sys.path.insert(0,'scripts')
import round32_capture as rc, round32_p2_map as m
fs=sorted(glob.glob('/home/lostcase/personal_projects/balatro_rl/archive/round24/replay_c2/exits/*.json.gz'))
N=int(sys.argv[1]) if len(sys.argv)>1 else 15
c=collections.Counter(); t0=time.time()
desc=lambda v: {"token":"t","shape":"shop","kind":"a","visit":int(v),"rule":None,"candidate":None,
  "first_action":{"type":"NextRound","entity_sid":None,"target_sids":[]},"rr78":None,"cells":[]}
for f in fs[:N]:
    for ex in json.load(gzip.open(f))['exits']:
        pub,hid=rc.split(ex['snapshot'])
        try:
            rb=m.rebuild(pub, desc(ex['visit']), "round32-p2-A:0")
        except Exception as e:
            c[f"raise {type(e).__name__} {str(e)[:80]}"]+=1; continue
        c['ok']+=1
        d=rc.jsonable(rb.game.to_dict())
        pb=m.post_boss(pub)
        bad=[]
        for p in m.EXACT_FIELDS:
            if p in m.POST_BOSS_ONLY and not pb: continue
            ok,hv=rc._get(hid['tree'],rc._path(p)); _,gv=rc._get(d,rc._path(p))
            if not ok or rc.canon(hv)!=rc.canon(gv): bad.append(p); c['mis '+p]+=1
        c['allexact' if not bad else 'somemis']+=1
        if bad and c['shown']<5: c['shown']+=1; print(f, ex['visit'], [(p, rc._get(hid['tree'],rc._path(p))[1], rc._get(d,rc._path(p))[1]) for p in bad])
print(dict(c), round(time.time()-t0,1))
