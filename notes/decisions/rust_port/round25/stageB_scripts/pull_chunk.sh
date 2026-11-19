#!/bin/bash
# Finalize a DONE Mac chunk on the Mac, copy it to Linux jobs/shop25/from_mac/ from an explicit file list, check sha256,
# and spot-check (deals, masked actions, dead ends, step accounting, RR failures; no game results printed).
# Usage: pull_chunk.sh B02_mac_964050
set -e -o pipefail
C=$1; J=~/personal_projects/balatro_rl/jobs/shop25; T=$C   # list files named by the full chunk folder (a mac2 rerun gets its own; Opus r2 S8)
ssh mac "set -o pipefail; cd personal_projects/balatro_rl/jobs/shop25 && test -e out/$C/DONE && ../../.venvs/py-rust023/bin/python run/scripts/finalize_panel.py out/$C | tail -1 && cd out && find $C -type f | sort > ../logs/from_mac_$T.list && xargs shasum -a 256 < ../logs/from_mac_$T.list > ../logs/from_mac_$T.sha256"
scp -q mac:personal_projects/balatro_rl/jobs/shop25/logs/from_mac_$T.{list,sha256} $J/logs/
rsync -a --files-from=$J/logs/from_mac_$T.list mac:personal_projects/balatro_rl/jobs/shop25/out/ $J/from_mac/
if ! (cd $J/from_mac && sha256sum -c --quiet ../logs/from_mac_$T.sha256); then echo "SHA MISMATCH: $C not counted"; exit 1; fi
echo "sha OK $(wc -l < $J/logs/from_mac_$T.list) files"
~/.cache/jdvenvs/py-rust023/bin/python - "$J/from_mac/$C/results.json.gz" <<'PY'
import gzip, json, sys
d = json.load(gzip.open(sys.argv[1]))
for r in d['results']:
    rows = r['rows']; seeds = sorted(x['seed'] for x in rows)
    ok = seeds == list(range(seeds[0], seeds[0] + len(seeds)))
    bad = [x['seed'] for x in rows if x['masked_taken'] or x['dead_end']]
    acct = all(x['steps'] == x['engine_steps'] == x['agent_steps'] + x['rule_swaps'] + x.get('rr_steps', x.get('rao_steps', 0)) for x in rows)
    fail = sum(x.get('rr_current_fails', 0) + x.get('rr_preflight_fail', 0) + x.get('rr_scorer_fail', 0) for x in rows)
    print(r['agent'], r['arm'], len(rows), f'{seeds[0]}..{seeds[-1]}', 'contiguous' if ok else 'NOT CONTIGUOUS', 'masked/dead', bad, 'acct', acct, 'rr_fail', fail)
PY
