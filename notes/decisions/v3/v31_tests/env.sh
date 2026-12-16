# v3.1 tests L and S job settings (hypothesis.md in this folder), sourced by every script here. Adapted from
# ../v31/env.sh. The job copy is jobs/v31t/run; install_run.sh copies these scripts to jobs/v31t/ and they run there.
# DRY, J and BASE are set from outside only by the dry run (dryrun.sh), never in a real launch.
# Two arms in sequence: arm L's three copies (run names v3_1L_s1..3), then, once all three have a verified final.zip
# at 5M and arm L's curve evaluation has run, arm S's (v3_1S_s1..3). No stop time; OUTER_DAYS is a far outer bound.
DRY=${DRY:-}
J=${J:-$HOME/personal_projects/balatro_rl/jobs/v31t}
BASE=${BASE:-v3_1}             # run name = ${BASE}${ARM}_s$K (seeds 1, 2, 3: the deal streams of v3.0, A, A2 and v3.1)
ARMS="L S"
COPY="run-name ${BASE}[LS]_s[123]( |$)"   # pgrep -f pattern of the six copies only (not a smoke or another run)
# Python: the v3.1 job's setup, read-only (coordinator, 16 Dec: no new venv). Its balatro_native is the editable build
# of jobs/v31/run/native (module sha256 49fed63f), and native/ is unchanged since 50fa836c.
PY=.venvs/py-v31run/bin/python # relative to $J/run; .venvs is a symlink to the home's .venvs
R=runs/jackdaw_0.2.3           # run root
OUTER_DAYS=7                   # no launch or evaluation starts later than this after the opening; backstop +20 min
DISK_KB_MAX=15728640           # guard: jobs/v31t over 15 GB stops the run (as v3.1)
SEEDS="1 2 3"
TORCH_THREADS=${TORCH_THREADS:-2}; NATIVE_THREADS=${NATIVE_THREADS:-3}   # v3.1 lane smoke (launch_log B6)
arm_run() { echo "${BASE}$1"; }
cur_run() { local a; a=$(cat "$J/run/logs/arm" 2>/dev/null); echo "${BASE}${a:-L}"; }   # the arm the supervisor runs now

# The run's absolute times (Unix seconds) for the SGT date $1 and opening time $2 (HHMM, default now):
# opens, last_start (opens + OUTER_DAYS), backstop (last_start + 20 min), install_from (the opening day's 00:00 SGT).
night_times() {
  local at=${2:-$(TZ=Asia/Singapore date -r "$(now)" +%H%M)}
  opens=$(TZ=Asia/Singapore date -j -f "%Y-%m-%d %H%M%S" "$1 ${at}00" +%s) || return 1
  last_start=$((opens + OUTER_DAYS * 86400))
  backstop=$((last_start + 1200))
  install_from=$(TZ=Asia/Singapore date -j -f "%Y-%m-%d %H%M%S" "$1 000000" +%s)
}

# V31L / V31S from tests/test_v3_trainer.py for copy K of arm A: --timesteps 5000000, without --stop-at, threads from
# the lane smoke. Printed one argument per line; prelaunch_check.sh compares it with the test's lists.
recipe_args() {
  local K=$1 A=$2 flag
  case $A in L) flag=--v31-latent-norm;; S) flag=--v31-shop-direct;; *) echo "unknown arm $A" >&2; return 1;; esac
  printf '%s\n' --policy v31 --native --discard-menu --shop-actions --obs-version v3 --actions 2304 \
    --max-steps 1000 --shop-visit-cap 30 --reward v3 --n-envs 8 --n-steps 1024 \
    --batch-size 2048 --n-epochs 5 --gamma 0.99 --gae-lambda 0.95 --lr 3e-4 \
    --lr-schedule linear --lr-final 3e-5 --ent-coef 0.03 --ent-schedule linear \
    --ent-final 0.005 --schedule-steps 30000000 --timesteps 5000000 --norm-reward \
    --joker-layer ao1 --seed-in-prefix --seed "$K" --keep-ckpt 2 \
    --torch-threads $TORCH_THREADS --native-threads $NATIVE_THREADS --run-name ${BASE}${A}_s$K --hand-cap 32 $flag
}

# The clock, the power source and the commands; dryrun.sh replaces them. now() is a Unix time.
if [ -n "$DRY" ]; then
  now() { cat "$FAKE_NOW"; }
  on_ac() { [ ! -f "$DRY/battery" ]; }
  TRAIN="bash $DRY/fake_train.sh"; EVAL="bash $DRY/fake_eval.sh"; AOCHECK="true"; GATE="echo GATE 5M dry"
else
  now() { date +%s; }
  on_ac() { [ "$(pmset -g batt | grep -c "'AC Power'")" -gt 0 ]; }
  TRAIN="$PY scripts/train_ppo_baseline.py"; EVAL="nice $PY scripts/v3_eval.py"
  AOCHECK="$PY scripts/ao_check.py"; GATE="$PY $J/gate_5m.py"
fi
