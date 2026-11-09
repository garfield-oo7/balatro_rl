import json, hashlib, sys
import numpy as np
a=json.load(open('f6.json')); b=json.load(open('rs.json'))
print("phase", a['phase'], b['phase'], "same actions so far", a['acts']==b['acts'])
print("obs differ:", [k for k in a['obs_sha'] if a['obs_sha'][k]!=b['obs_sha'].get(k)])
ma,mb=np.array(a['mask']),np.array(b['mask'])
for m in (ma,mb): print("mask hash", hashlib.sha256(np.packbits(m.astype(bool)).tobytes()).hexdigest()[:12], "legal", m.sum(), "len", len(m))
d=np.flatnonzero(ma!=mb); print("differing slots", d.tolist()[:40])
ta,tb=a['table'],b['table']; print("table lens", len(ta) if ta else None, len(tb) if tb else None)
for i in d[:20]:
    print(i, "f6", ma[i], ta[i] if ta and i<len(ta) else None, "| rs", mb[i], tb[i] if tb and i<len(tb) else None)
print("tables equal:", ta==tb)
