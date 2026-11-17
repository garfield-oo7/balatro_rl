import math, numpy as np, sys
sys.path.insert(0,'scripts')
import obs_compat as oc
def unlog(x): return int(round(2.0 ** float(x) - 1.0)) if x > 0 else 0
bc=1e12
for name,(sc,sm,lc,lm) in oc.HAND_BASE.items():
    for L in range(76127, 300000):
        c=sc+lc*(L-1); m=sm+lm*(L-1)
        uc,um=unlog(np.float32(math.log2(1+c))), unlog(np.float32(math.log2(1+m)))
        if (uc,um)==(c,m): continue
        a=np.float32(min(math.log1p(c*m)/math.log1p(bc),2)/2); b=np.float32(min(math.log1p(uc*um)/math.log1p(bc),2)/2)
        if a!=b: print(name,L,c,m,uc,um,a,b); break
