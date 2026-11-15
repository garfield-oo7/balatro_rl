#!/bin/bash
# shop19 money facts, on the Mac in the scratch clone ~/jru/shop19_work/money/build:
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop19/facts/money_games.sh smoke > ~/jru/shop19_work/money/smoke.nohup 2>&1 &
#   nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop19/facts/money_games.sh full  > ~/jru/shop19_work/money/full.nohup 2>&1 &
# smoke: probe on vs off on deals 932000-932009 (plain rust_shop_panel.py arm AO vs scripts/shop19_money_facts.py play),
#        then the check and a summary of the 30 probe games.
# full:  shop13c_s1-s3+ov2, arm AO, deals 932000-932299 (900 games) with the probe, then the summary into
#        notes/decisions/rust_port/shop19/facts/out/money.txt. Resumes (finished jobs are skipped).
# Models: copies of shop13c_s{1,2,3}/final.zip (+ manifest.json) from ~/jru/shop13_run, sha256 checked below.
# Status file ~/jru/shop19_work/money/status.txt: "<stage> ALLDONE" or "STOP".
W=~/jru/shop19_work/money; P=~/jru/venvs/py-rust023/bin/python
F=runs/jackdaw_0.2.3+scoreapi.597d581; S=$W/status.txt; O=notes/decisions/rust_port/shop19/facts/out
WK=${WK:-6}
A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; exit 1; }
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
cd $W/build || stop "no build clone"
mkdir -p $O
st "start $1 build=$(git rev-parse --short HEAD) dirty=$(git status --porcelain -- scripts | wc -l | tr -d ' ') workers=$WK"
for pin in 164f0d2c:1 e0a25f7e:2 68de30e4:3; do
  h=$(shasum -a 256 $F/shop13c_s${pin##*:}/final.zip | cut -c1-8); [ "$h" = "${pin%%:*}" ] || stop "model s${pin##*:} sha256 $h != ${pin%%:*}"
done
st "models match the pins"
case "$1" in
smoke)
  if [ ! -s $W/smoke_ref/results.json ]; then
    /usr/bin/time -p $P scripts/rust_shop_panel.py --agents $A --arms AO --seed-offset 932000 --seeds 10 --workers 3 \
        --out $W/smoke_ref > $W/smoke_ref.log 2>&1 || stop "plain panel ($W/smoke_ref.log)"
  fi
  # --chunk 2 on 3 workers: 15 jobs, so each worker process runs several jobs (the nested-probe bug of the first full
  # run, 2f98a50, only showed there)
  /usr/bin/time -p $P scripts/shop19_money_facts.py play --agents $A --arm AO --first 932000 --n 10 --chunk 2 --workers 3 \
      --out $W/smoke > $W/smoke_play.log 2>&1 || stop "probe play ($W/smoke_play.log)"
  $P scripts/shop19_money_facts.py check --dir $W/smoke --panel-out $W/smoke_ref > $O/money_smoke_check.txt 2>&1 || stop "check: $(head -3 $O/money_smoke_check.txt)"
  $P scripts/shop19_money_facts.py summarize --dir $W/smoke --out $W/smoke_summary.txt > /dev/null 2>$W/smoke_summary.err || stop "summary ($W/smoke_summary.err)"
  st "smoke ALLDONE $(head -1 $O/money_smoke_check.txt)";;
full)
  /usr/bin/time -p $P scripts/shop19_money_facts.py play --agents $A --arm AO --first 932000 --n 300 --chunk 25 --workers $WK \
      --out $W/full2 >> $W/full2_play.log 2>&1 || stop "probe play ($W/full2_play.log; rerun resumes)"
  st "games done $(grep real $W/full2_play.log | tail -1)"
  # full2: the first full run ($W/full, 2f98a50) nested the probe in multi-job workers (rows doubled); kept, not read
  $P scripts/shop19_money_facts.py summarize --dir $W/full2 --out $O/money.txt > /dev/null 2>$W/full2_summary.err || stop "summary or its checks ($W/full2_summary.err)"
  st "full ALLDONE";;
*) stop "usage: money_games.sh smoke|full";;
esac
