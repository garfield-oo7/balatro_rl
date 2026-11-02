import json, collections, statistics as st
ROOT='/home/lostcase/personal_projects/balatro_rl'
for k in (1,2,3):
    d=json.load(open(f'{ROOT}/runs/shop01b_s{k}_panel/results.json'))
    arms={a['arm']:a for a in d['results']}
    for lab,arm in (('own',arms['A']),('C',arms['C'])):
        rich=collections.Counter(); vis=collections.Counter()
        for r in arm['rows']:
            for v in r['visits']:
                vis[v['ante']]+=1
                if v['dollars_in']>=50: rich[v['ante']]+=1
        # sold cost vs bought cost pairs
        ev=collections.defaultdict(list)
        for e in arm['events']: ev[e['seed']].append(e)
        pairs=[]
        for s,es in ev.items():
            for i,e in enumerate(es):
                if e['action']=='SellJoker':
                    j=i+1
                    while j<len(es) and es[j]['action']!='NextRound':
                        if es[j]['action']in('BuyCard','PickPackCard') and es[j]['set']=='Joker':
                            pairs.append((e['cost'],es[j]['cost'],e['ante'])); break
                        j+=1
        sc=[p[0] for p in pairs]; bc=[p[1] for p in pairs]
        print(f's{k} {lab}: visits with $>=50 by ante', {a:f'{rich[a]}/{vis[a]}' for a in range(3,8)}, f'| swap pairs {len(pairs)}: sold cost mean {st.mean(sc):.2f}, bought cost mean {st.mean(bc):.2f}, bought-sold>=0 share {sum(1 for a,b,_ in pairs if b>=a)/len(pairs):.2f}')
