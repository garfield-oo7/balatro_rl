import csv, math, collections
rows=collections.defaultdict(dict)
with open('data/jackdaw_42404f6/per_seed.csv') as f:
    r=csv.DictReader(f)
    cols=r.fieldnames
    for d in r:
        rows[(d['agent'],d['mode'])][int(d['seed'])]=d
print('columns:',cols)
def blinds(d):
    for k in ('blinds_beaten','blinds','rounds_beaten_blinds'):
        if k in d: return float(d[k])
    raise KeyError(d.keys())
def paired(a,b):
    A=rows[(a,'greedy')];B=rows[(b,'greedy')]
    seeds=sorted(set(A)&set(B)); assert len(seeds)==300,(a,b,len(seeds))
    diffs=[blinds(A[s])-blinds(B[s]) for s in seeds]
    m=sum(diffs)/300; sd=math.sqrt(sum((x-m)**2 for x in diffs)/299); hw=1.96*sd/math.sqrt(300)
    better=sum(x>0 for x in diffs); worse=sum(x<0 for x in diffs); same=300-better-worse
    return diffs,m,hw,sd,better,worse,same
for base,label in (('shop01b','primary'),('ft01_s%d@1M+shopC','vsC')):
    allD=[]
    for k in (1,2,3):
        b = base%k if '%d' in base else f'{base}_s{k}'
        diffs,m,hw,sd,be,wo,sa=paired(f'shop02_s{k}',b)
        allD.append(diffs)
        ma=sum(blinds(x) for x in rows[(f'shop02_s{k}','greedy')].values())/300
        mb=sum(blinds(x) for x in rows[(b,'greedy')].values())/300
        print(f'{label} s{k}: {ma:.2f} vs {mb:.2f} d {m:+.3f} +/- {hw:.3f} CI {m-hw:+.3f} to {m+hw:+.3f} b/w/s {be}/{wo}/{sa} sd {sd:.2f}')
    cm=[sum(t)/3 for t in zip(*allD)]
    m=sum(cm)/300; sd=math.sqrt(sum((x-m)**2 for x in cm)/299); hw=1.96*sd/math.sqrt(300)
    print(f'{label} copies-mean {m:+.3f} +/- {hw:.3f} CI {m-hw:+.3f} to {m+hw:+.3f}')
# sell-rule rows
for suf in ('c','c3'):
    allD=[]
    for k in (1,2,3):
        diffs,m,hw,sd,be,wo,sa=paired(f'shop02{suf}_s{k}',f'shop02_s{k}')
        allD.append(diffs); print(f'shop02{suf}_s{k} d {m:+.3f} +/- {hw:.3f}')
    cm=[sum(t)/3 for t in zip(*allD)]; m=sum(cm)/300; sd=math.sqrt(sum((x-m)**2 for x in cm)/299); hw=1.96*sd/math.sqrt(300)
    print(f'shop02{suf} copies-mean {m:+.3f} +/- {hw:.3f} CI {m-hw:+.3f} to {m+hw:+.3f}')
# wins and modes
for a in ['shop01b_s1','shop01b_s2','shop01b_s3','shop02_s1','shop02_s2','shop02_s3','ft01_s1@1M+shopC','ft01_s2@1M+shopC','ft01_s3@1M+shopC','shop02c3_s2']:
    A=rows[(a,'greedy')]
    wins=[s for s,d in A.items() if blinds(d)>=24]
    hist=collections.Counter(int(blinds(d)) for d in A.values())
    mode=hist.most_common(3)
    antes=[float(d.get('ante') or d.get('ante_reached') or d.get('max_ante') or 0) for d in A.values()]
    print(a,'wins',wins,'mode',mode,'mean ante',round(sum(antes)/300,2))
