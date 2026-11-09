#!/bin/bash
# One job at a time on core 5 (coordinator's limit, 13:20 SGT): wait for the official recording, then the rebuild
# check of the control wheel, then the control, 4.1 and 4.2 recordings.
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$HOME/.cache/jru_score_api/runs; Q=$R/queue_core5.log
J=$HOME/personal_projects/jackdaw-wt/score-api-023
log() { echo "$(date -Is) $*" >> $Q; }
while kill -0 2884033 2>/dev/null; do sleep 30; done
log "official recording finished: $(tail -n1 $R/oracle_official_777bb7a/RUN.txt)"
# rebuild check: detached v0.2.3 in the same worktree path, same command
O=$HOME/.cache/jdrust/wheel023_local_rebuild; mkdir -p $O
git -C $J status --short > $O/status_before.txt
git -C $J checkout -q --detach v0.2.3 && { git -C $J rev-parse HEAD; git -C $J status --short; } > $O/tree_at_build.txt
( cd $J && export PATH=$HOME/.cargo/bin:$PATH CARGO_BUILD_JOBS=1 && time taskset -c 5 $HOME/.cache/jru_score_api/buildvenv/bin/maturin build --release --compatibility linux --out $O ) > $O/build.log 2>&1
git -C $J checkout -q score-api/v0.2.3
( cd $O && sha256sum *.whl; for w in $O/*.whl $HOME/.cache/jdrust/wheel023_local_control/*.whl; do echo "$(unzip -p $w jackdaw/_core.abi3.so | sha256sum | cut -d' ' -f1)  _core.abi3.so in $w"; done ) > $O/SHA256.txt
log "rebuild done: $(head -1 $O/SHA256.txt)"
P=$HOME/.cache/jdvenvs
$H/oracle_record.sh $P/py-rust023-local/bin/python $HOME/.cache/jru_score_api/port_head $R/oracle_localctl_777bb7a 5; log "control done"
$H/oracle_record.sh $P/py-rust023-scoreapi/bin/python $HOME/.cache/jru_score_api/port_head $R/oracle_patched_head_777bb7a 5; log "4.1 done"
BALATRO_SCORE_ROUTE=auto $H/oracle_record.sh $P/py-rust023-scoreapi/bin/python $HOME/.cache/jru_score_api/port_api $R/oracle_patched_api_e547707 5; log "4.2 done"
log ALLDONE
