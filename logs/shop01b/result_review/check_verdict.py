import json, csv, math, collections, numpy as np
ROOT='/home/lostcase/personal_projects/balatro_rl'
ps=collections.defaultdict(dict)
for row in csv.DictReader(open(f'{ROOT}/data/jackdaw_42404f6/per_seed.csv')):
    if row['mode']=='greedy': ps[row['agent']][int(row['seed'])]=float(row['blinds'])
diffs=[]
for k in (1,2,3):
    d=json.load(open(f'{ROOT}/runs/shop01b_s{k}_panel/results.json')); arms={a['arm']:a for a in d['results']}
    A={r['seed']:r for r in arms['A']['rows']}; C={r['seed']:r for r in arms['C']['rows']}
    runs={int(r['seed']):r for r in csv.DictReader(open(f'{ROOT}/data/jackdaw_42404f6/shop_baseline/ft01_s{k}@1M+shopC/runs.csv'))}
    own_ok=sum(1 for s in A if ps[f'shop01b_s{k}'][s]==A[s]['blinds'])
    c_ok=sum(1 for s in C if int(runs[s]['blinds'])==C[s]['blinds'] and int(runs[s]['steps'])==C[s]['steps'] and runs[s]['jokers_at_end']==C[s]['jokers_at_end'])
    csv_ok=sum(1 for s in C if ps[f'ft01_s{k}@1M+shopC'][s]==C[s]['blinds'])
    dd=np.array([A[s]['blinds']-int(runs[s]['blinds']) for s in sorted(A)])
    diffs.append(dd)
    print(f's{k}: per_seed own==arm A {own_ok}/300; arm C == ft01+shopC runs.csv (blinds,steps,jokers) {c_ok}/300; per_seed C == arm C {csv_ok}/300; d from raw {dd.mean():.3f} +/- {1.96*dd.std(ddof=1)/math.sqrt(300):.3f}; own wins {[s for s in A if A[s]["won"]]}, C wins {[s for s in C if C[s]["won"]]}')
m=np.mean(diffs,0); print(f'copies-mean from raw {m.mean():.3f} +/- {1.96*m.std(ddof=1)/math.sqrt(300):.3f} -> CI {m.mean()-1.96*m.std(ddof=1)/math.sqrt(300):.3f} to {m.mean()+1.96*m.std(ddof=1)/math.sqrt(300):.3f}')
# prefix comparison on lost seeds
for k in (1,2,3):
    d=json.load(open(f'{ROOT}/runs/shop01b_s{k}_panel/results.json')); arms={a['arm']:a for a in d['results']}
    for seed in (100079,100230,100276,100279):
        ea=[(e['ante'],e['action'],e['key'],e['cost'],e['dollars']) for e in arms['A']['events'] if e['seed']==seed]
        ec=[(e['ante'],e['action'],e['key'],e['cost'],e['dollars']) for e in arms['C']['events'] if e['seed']==seed]
        i=0
        while i<min(len(ea),len(ec)) and ea[i]==ec[i]: i+=1
        print(f's{k} {seed}: identical event prefix {i} of own {len(ea)} / C {len(ec)}; first divergence own {ea[i] if i<len(ea) else None} vs C {ec[i] if i<len(ec) else None}')
