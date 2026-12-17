"""Compare per-test outcomes of two junit files on the tests both contain."""
import sys, collections
import xml.etree.ElementTree as ET
def load(p):
    out = {}
    for tc in ET.parse(p).getroot().iter('testcase'):
        k = tc.get('classname', '') + '::' + tc.get('name', '')
        st = 'passed'
        for child in tc:
            if child.tag in ('failure', 'error'): st = 'failed'
            elif child.tag == 'skipped': st = 'skipped:' + (child.get('message') or '')[:120]
        out[k] = st
    return out
a, b = load(sys.argv[1]), load(sys.argv[2])
common = set(a) & set(b)
print(f'{sys.argv[1].split("/")[-1]}: {len(a)}  {sys.argv[2].split("/")[-1]}: {len(b)}  common: {len(common)}')
print('outcomes in common, before:', collections.Counter(v.split(':')[0] for k, v in a.items() if k in common))
print('outcomes in common, after: ', collections.Counter(v.split(':')[0] for k, v in b.items() if k in common))
ch = sorted(k for k in common if a[k] != b[k])
print('changed:', len(ch))
for k in ch[:40]: print('  ', k, '|', a[k], '->', b[k])
