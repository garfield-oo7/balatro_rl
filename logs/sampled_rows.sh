#!/bin/bash
# sampled plain rows (run09 readout 2, run10 readout 6) for run07, run09m and run10. Waits until lane 2 of
# logs/run10_readouts.sh has recorded the run10@2M + C panel: both write data/jackdaw_ca0c061/*.csv, so they never overlap.
cd /home/lostcase/personal_projects/balatro_rl
stamp() { echo "$(date -u +%FT%TZ) $*"; }
until grep -q "lane2 2M+C exit" logs/run10_readouts.log 2>/dev/null; do sleep 120; done
stamp "start sampled rows"
.balatro/bin/python scripts/reevaluate.py --agents run07_s1 run07_s2 run07_s3 run09m_s1 run09m_s2 run09m_s3 run09m_s4 run09m_s5 \
  run10_s1 run10_s3 run10_s4 run10_s5 run10_s6 --modes sampled --workers 2 \
  --note "sampled plain row (own shop, torch seeded per row), run09 readout 2 / run10 readout 6" > logs/reevaluate_sampled.log 2>&1
stamp "sampled rows exit $?"
