#!/bin/bash
# The final oracle (plan 4.0 at Stage 2's gate commit 612cb85) and gates 4.1 / 4.2, one job at a time on core 5
# (coordinator's CPU limit). Waits for the dry-run queue (queue_core5.sh) to end.
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$HOME/.cache/jru_score_api/runs; Q=$R/queue_final.log; C=$HOME/.cache/jru_score_api
W=/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-score-api
log() { echo "$(date -Is) $*" >> $Q; }
while pgrep -f "score_api/build/queue_core5.sh" > /dev/null; do sleep 30; done
log "dry-run queue ended: $(tail -n1 $R/queue_core5.log)"
# fresh copy of the Stage 2 inputs (hard links to the first copy, so changed files get new inodes; source read only)
O=$C/oracle612; rm -rf $O; mkdir -p $O
date -Is > $O/COPIED_AT.txt
cp -al $C/oracle/jru $O/jru
taskset -c 5 nice rsync -a --delete /tmp/jru/ $O/jru/
( cd $O/jru && taskset -c 5 nice find . -type f -print0 | sort -z | xargs -0 taskset -c 5 sha256sum ) > $O/MANIFEST.sha256
log "copy done: $(wc -l < $O/MANIFEST.sha256) files, manifest $(sha256sum $O/MANIFEST.sha256 | cut -c1-16)"
for x in "port_612 612cb85" "port_api612 $(git -C $W rev-parse --short jackdaw-score-api)"; do set -- $x
  rm -rf $C/$1 && mkdir -p $C/$1 && git -C $W archive $2 | tar -x -C $C/$1 && echo $2 > $C/$1/COMMIT; done
log "exports: port_612=612cb85 port_api612=$(cat $C/port_api612/COMMIT)"
P=$HOME/.cache/jdvenvs; export ORACLE=$O/jru
$H/oracle_record.sh $P/py-rust023/bin/python $C/port_612 $R/final_official_612cb85 5; log "official done"
$H/oracle_record.sh $P/py-rust023-scoreapi/bin/python $C/port_612 $R/final_patched_head_612cb85 5; log "4.1 done"
BALATRO_SCORE_ROUTE=auto $H/oracle_record.sh $P/py-rust023-scoreapi/bin/python $C/port_api612 $R/final_patched_api_$(cat $C/port_api612/COMMIT) 5; log "4.2 done"
log ALLDONE
