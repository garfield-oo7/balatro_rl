import csv, math, collections
rows = collections.defaultdict(dict)
for r in csv.DictReader(open('data/jackdaw_42404f6/per_seed.csv')):
    rows[(r['agent'], r['mode'])][int(r['seed'])] = float(r['blinds'])
def key(agent):
    ks=[k for k in rows if k[0]==agent]
    return ks
for a in ['shop02_s1','shop01b_s1','shop01b_s1+shopC','ft01_s1','ft01_s1@1M+shopC']:
    print(a, key(a))
def paired(a,b,mode_a='greedy',mode_b='greedy'):
    A=rows[(a,mode_a)]; B=rows[(b,mode_b)]
    seeds=sorted(set(A)&set(B)); assert len(seeds)==300, (a,b,len(seeds))
    d=[A[s]-B[s] for s in seeds]
    m=sum(d)/len(d); sd=math.sqrt(sum((x-m)**2 for x in d)/(len(d)-1))
    hw=1.96*sd/math.sqrt(len(d))
    return seeds,d,m,hw,sd,sum(A.values())/300,sum(B.values())/300
import numpy as np
for base,label in [('shop01b_s%d','vs shop01b'),('shop01b_s%d+shopC','vs C')]:
    print('==',label)
    D=[]
    for k in (1,2,3):
        seeds,d,m,hw,sd,ma,mb=paired('shop02_s%d'%k, base%k)
        D.append(d)
        better=sum(x>0 for x in d); worse=sum(x<0 for x in d); same=sum(x==0 for x in d)
        print(f'seed {k}: {ma:.3f} vs {mb:.3f} d {m:+.3f} +/- {hw:.3f} sd {sd:.2f} better/worse/same {better}/{worse}/{same}')
    D=np.array(D).mean(0)
    m=D.mean(); sd=D.std(ddof=1); print(f'copies-mean {m:+.3f} +/- {1.96*sd/math.sqrt(300):.3f}')
# wins
for k in (1,2,3):
    for a in ['shop02_s%d'%k,'shop01b_s%d'%k,'shop01b_s%d+shopC'%k,'shop02c_s%d'%k]:
        A=rows[(a,'greedy')]
        print(a, 'wins', sorted(s for s,v in A.items() if v>=24), 'max', max(A.values()), 'hist', collections.Counter(int(v) for v in A.values()).most_common()[:3])
# distribution of blinds per seed
for k in (1,2,3):
    A=rows[('shop02_s%d'%k,'greedy')]; B=rows[('shop01b_s%d'%k,'greedy')]; C=rows[('shop01b_s%d+shopC'%k,'greedy')]
    def h(X):
        c=collections.Counter(int(v) for v in X.values()); return [c.get(i,0) for i in range(25)]
    print('s%d shop02 '%k, h(A)); print('s%d shop01b'%k, h(B)); print('s%d +C    '%k, h(C))
