#!/bin/bash
# run_job.sh NAME DIR CMD...: run CMD in DIR with the taskset shim on PATH; stdout to logs/NAME.txt, wall time to logs/NAME.time
N=$1; D=$2; shift 2; export PATH=$HOME/jru/mac_job_01/bin:$PATH
cd "$D"; s=$(date +%s); echo "start $(date)" > ~/jru/mac_job_01/logs/$N.time
"$@" > ~/jru/mac_job_01/logs/$N.txt 2>&1; rc=$?
e=$(date +%s); echo "end $(date) rc=$rc wall_s=$((e-s))" >> ~/jru/mac_job_01/logs/$N.time
