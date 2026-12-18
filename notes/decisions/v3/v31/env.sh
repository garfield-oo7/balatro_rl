# v3.1 job settings, sourced by every script in this folder: names, paths, the run's times and the recipe.
# Adapted from Ablation A2's env.sh. The job copy is jobs/v31/run; these scripts are copied to jobs/v31/ and run there.
# DRY, J and RUN are set from outside only by the dry run (dryrun.sh), never in a real launch.
# Owner, 14-15 Dec: no baked stop time (the owner pauses a run when needed), and launch as soon as the checks pass
# without waiting for 23:00. So the run has one opening time (the install time unless given) and no nightly stop:
# LAST_START and BACKSTOP are a far outer bound (OUTER_DAYS after the opening), not a morning deadline.
DRY=${DRY:-}
J=${J:-$HOME/personal_projects/balatro_rl/jobs/v31}
RUN=${RUN:-v3_1}               # run names v3_1_s1, _s2, _s3 (seeds 1, 2, 3: the deal streams of v3.0, A and A2)
COPY="run-name ${RUN}_s[123]( |$)"   # pgrep -f pattern of the three copies only (not a smoke or another run)
PY=.venvs/py-v31run/bin/python # relative to $J/run; .venvs is a symlink to the home's .venvs; built from the job copy
R=runs/jackdaw_0.2.3           # run root (the smoke manifest confirms the jackdaw version)
OUTER_DAYS=7                   # no launch, resume or evaluation starts later than this after the opening; backstop +20 min
DISK_KB_MAX=15728640           # guard: jobs/v31 over 15 GB stops the run (A2 ended at about 7 GB; v3.1 keeps the same checkpoints)
SEEDS="1 2 3"
TORCH_THREADS=${TORCH_THREADS:-2}; NATIVE_THREADS=${NATIVE_THREADS:-3}   # set from the lane smoke (build_plan S1)

# The run's absolute times (Unix seconds) for the SGT date $1 and opening time $2 (HHMM, default now):
# opens, last_start (opens + OUTER_DAYS), backstop (last_start + 20 min), install_from (the opening day's 00:00 SGT).
night_times() {
  local at=${2:-$(TZ=Asia/Singapore date -r "$(now)" +%H%M)}
  opens=$(TZ=Asia/Singapore date -j -f "%Y-%m-%d %H%M%S" "$1 ${at}00" +%s) || return 1
  last_start=$((opens + OUTER_DAYS * 86400))
  backstop=$((last_start + 1200))
  install_from=$(TZ=Asia/Singapore date -j -f "%Y-%m-%d %H%M%S" "$1 000000" +%s)
}

# V31 from tests/test_v3_trainer.py for copy K without --stop-at (owner, 14 Dec: no baked stop time), plus
# --keep-ckpt-at 500000. Printed one argument per line; prelaunch_check.sh compares it with the test's list.
recipe_args() {
  local K=$1
  printf '%s\n' --policy v31 --native --discard-menu --shop-actions --obs-version v3 --actions 2304 \
    --max-steps 1000 --shop-visit-cap 30 --reward v3 --n-envs 8 --n-steps 1024 \
    --batch-size 2048 --n-epochs 5 --gamma 0.99 --gae-lambda 0.95 --lr 3e-4 \
    --lr-schedule linear --lr-final 3e-5 --ent-coef 0.03 --ent-schedule linear \
    --ent-final 0.005 --schedule-steps 30000000 --timesteps 30000000 --norm-reward \
    --joker-layer ao1 --seed-in-prefix --seed "$K" --keep-ckpt 2 \
    --torch-threads $TORCH_THREADS --native-threads $NATIVE_THREADS --run-name ${RUN}_s$K --hand-cap 32 --keep-ckpt-at 500000
}

# The clock, the power source and the two commands; dryrun.sh replaces them. now() is a Unix time.
if [ -n "$DRY" ]; then
  now() { cat "$FAKE_NOW"; }
  on_ac() { [ ! -f "$DRY/battery" ]; }
  TRAIN="bash $DRY/fake_train.sh"; EVAL="bash $DRY/fake_eval.sh"
else
  now() { date +%s; }
  on_ac() { [ "$(pmset -g batt | grep -c "'AC Power'")" -gt 0 ]; }
  TRAIN="$PY scripts/train_ppo_baseline.py"; EVAL="nice $PY scripts/v3_eval.py"
fi
