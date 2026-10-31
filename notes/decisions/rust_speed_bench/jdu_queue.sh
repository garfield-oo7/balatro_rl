#!/bin/bash
# jackdaw upgrade queue (owner instruction 31 Oct 18:15 SGT): wait until no ft01 unit is active and the box is idle, then
# 1 speed comparison ca0c061 vs 42404f6, 2 Rust measurement, 3 the 42404f6 replays, 4 the 42404f6 suite. Logs in logs/jdu/.
set -u
WT=/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-42404f6
V=/home/lostcase/.cache/jdvenvs
B=/home/lostcase/.cache/jdrust/bench
SRC=/home/lostcase/.cache/jdrust/src
L=$WT/logs/jdu
mkdir -p $L
cd $WT
stamp() { echo "$(date -u +%FT%TZ) $*"; }
box() { echo "load $(cut -d' ' -f1-3 /proc/loadavg) | free $(free -m | awk '/^Mem:/ {print $7}') MB | ft01 active: $(systemctl --user list-units 'ft01*' --state=active --no-legend | wc -l)"; }
CORE=3

# 0. wait for the box
while true; do
  act=$(systemctl --user list-units 'ft01*' --state=active,activating --no-legend | wc -l)
  l1=$(cut -d' ' -f1 /proc/loadavg)
  if [ "$act" -eq 0 ] && awk -v l="$l1" 'BEGIN{exit !(l < 1.5)}'; then break; fi
  sleep 60
done
stamp "box free: $(box)"
lscpu | grep -E "Model name|^CPU\(s\)|MHz" > $L/cpu.txt; cat /sys/devices/system/cpu/cpu$CORE/cpufreq/scaling_governor >> $L/cpu.txt 2>/dev/null

# 1a. env-only steps/s, one core, interleaved A B (3 repeats)
stamp "1a env-only start: $(box)"
for rep in 1 2 3; do
  for kind in base:20000 run07:5000 run10:1000; do k=${kind%%:*}; n=${kind##*:}
    for ver in ca0c061 42404f6; do
      taskset -c $CORE $V/py-$ver/bin/python -I $B/bench_env.py $WT $k $n $rep >> $L/env_only.jsonl 2>> $L/env_only.err
    done
  done
done
stamp "1a env-only done: $(box)"
# 1b. run07-recipe PPO smoke, 20,480 steps, 8 envs, interleaved (3 repeats)
for rep in 1 2 3; do
  for ver in ca0c061 42404f6; do
    stamp "1b ppo run07 $ver rep $rep: $(box)" >> $L/ppo_run07.txt
    /usr/bin/time -v $V/py-$ver/bin/python scripts/train_ppo_baseline.py --timesteps 20480 --n-envs 8 --subproc --honest-menu --seed 1 \
      --run-name jdu_smoke_run07_${ver}_$rep > $L/ppo_run07_${ver}_$rep.log 2>&1
    grep -E "^done:|fps" $L/ppo_run07_${ver}_$rep.log | tail -n 3 >> $L/ppo_run07.txt
  done
done
stamp "1b ppo run07 done: $(box)"
# 1c. ft01-style fine-tune smoke (gapw01_s1 clone, shop C pool 4, discard menu, 640 actions), 4,096 steps, one each
for ver in ca0c061 42404f6; do
  stamp "1c ppo ft01 $ver: $(box)" >> $L/ppo_ft01.txt
  /usr/bin/time -v $V/py-$ver/bin/python scripts/train_ppo_baseline.py --resume runs/ft01_smoke_src/final.zip --timesteps 4096 \
    --n-envs 8 --seed 1 --discard-menu --discard-draws 6 --actions 640 --seed-in-prefix --subproc --shop C --shop-pool 4 \
    --torch-threads 1 --run-name jdu_smoke_ft01_$ver > $L/ppo_ft01_$ver.log 2>&1
  grep -E "^done:|fps" $L/ppo_ft01_$ver.log | tail -n 3 >> $L/ppo_ft01.txt
done
stamp "1 speed comparison done: $(box)"

# 2. Rust
export PATH=$HOME/.cargo/bin:$PATH
stamp "2a cargo build + perf: $(box)"
( cd $SRC && /usr/bin/time -v cargo test --release -p jackdaw-core --test perf --no-run > $L/cargo_build.log 2>&1 )
( cd $SRC && taskset -c $CORE cargo test --release -p jackdaw-core --test perf -- --ignored --nocapture > $L/cargo_perf_1.log 2>&1 )
( cd $SRC && taskset -c $CORE cargo test --release -p jackdaw-core --test perf -- --ignored --nocapture > $L/cargo_perf_2.log 2>&1 )
stamp "2b local editable build (maturin release) + pytest -m benchmark: $(box)"
[ -x $V/py-rust022src/bin/python ] || uv venv -q $V/py-rust022src --python 3.13
( cd $SRC && /usr/bin/time -v uv pip install --python $V/py-rust022src/bin/python -e . pytest > $L/src_build.log 2>&1 )
( cd $SRC && taskset -c $CORE $V/py-rust022src/bin/python -m pytest tests/benchmarks -m benchmark -o addopts="" -p no:cacheprovider -s -q > $L/pytest_benchmark.log 2>&1 )
stamp "2c micro-benchmarks: $(box)"
for rep in 1 2; do
  for ver in ca0c061 42404f6; do taskset -c $CORE $V/py-$ver/bin/python -I $B/bench_py.py $WT > $L/micro_py_${ver}_$rep.json 2>> $L/micro.err; done
  taskset -c $CORE $V/py-rust022/bin/python -I $B/bench_rs.py > $L/micro_rs_wheel_$rep.json 2>> $L/micro.err
  ( cd /tmp && taskset -c $CORE $V/py-rust022src/bin/python -I $B/bench_rs.py > $L/micro_rs_src_$rep.json 2>> $L/micro.err )
done
stamp "2d env-only Rust gym: $(box)"
for rep in 1 2 3; do taskset -c $CORE $V/py-rust022/bin/python -I $B/bench_env.py $WT rustgym 200000 $rep >> $L/env_only.jsonl 2>> $L/env_only.err; done
stamp "2e lookahead scoring count (150 decisions): $(box)"
for ver in ca0c061 42404f6; do taskset -c $CORE $V/py-$ver/bin/python -I $B/count_lookahead.py $WT 150 > $L/lookahead_count_$ver.json 2>> $L/lookahead_count.err; done
stamp "2 Rust measurement done: $(box)"
touch $L/MEASUREMENTS_DONE

# 3. replays on 42404f6 (one CSV writer at a time, 6 workers)
P=$V/py-42404f6/bin/python
CHUNKS=$($P - <<'PY'
import sys; sys.path.insert(0, "scripts")
import reevaluate as rv
kept, _ = rv.split_missing(rv.ROWS)
groups = {}
for a, _, _, _ in kept:
    g = a.split("@")[0].rsplit("_s", 1)[0] if a != "random" else "random"
    groups.setdefault(g, [])
    if a not in groups[g]:
        groups[g].append(a)
print("\n".join(" ".join(v) for v in groups.values()))
PY
)
while read -r agents; do
  [ -z "$agents" ] && continue
  stamp "3 reevaluate: $agents"
  $P scripts/reevaluate.py --agents $agents --modes greedy sampled n/a --workers 6 >> $L/reevaluate.log 2>&1; stamp "  exit $?"
done <<< "$CHUNKS"
$P scripts/baselines.py --policy greedy --workers 6 --out data/jackdaw_42404f6/baseline_greedy.json > $L/baseline_greedy.log 2>&1; stamp "3 baseline greedy exit $?"
$P scripts/baselines.py --policy greedy-discard --workers 6 --out data/jackdaw_42404f6/baseline_greedy-discard.json > $L/baseline_greedy-discard.log 2>&1; stamp "3 baseline greedy-discard exit $?"
$P scripts/scripted_shop.py --run run07 --arms A C --record --workers 6 --entry "entry 37" --out runs/jdu_run07_shopC_panel > $L/shop_run07.log 2>&1; stamp "3 +C run07 exit $?"
for R in run08 gapw01 slot01; do
  $P scripts/scripted_shop.py --run $R --arms A C --versus run07 --record --workers 6 --entry "entry 37" --out runs/jdu_${R}_shopC_panel > $L/shop_$R.log 2>&1; stamp "3 +C $R exit $?"
done
$P scripts/scripted_shop.py --run ft01@1M --arms A C --versus gapw01 --record --workers 6 --entry "entry 37" --out runs/jdu_ft01_1M_shopC_panel > $L/shop_ft01_1M.log 2>&1; stamp "3 +C ft01@1M exit $?"
stamp "3 replays done: $(box)"

# 4. the whole 42404f6 suite
$P -m pytest -q -p no:cacheprovider -rfEs > $L/suite_42404f6.txt 2>&1; stamp "4 suite exit $? $(tail -n 1 $L/suite_42404f6.txt)"
stamp "queue done"
