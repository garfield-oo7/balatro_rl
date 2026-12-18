# Ablation A2 job settings, sourced by every script in this folder: names, paths, the night's times and the recipe.
# The job copy is jobs/v3a2/run; these scripts are copied to jobs/v3a2/ and run from there.
# DRY, J and RUN are set from outside only by the dry run (dryrun.sh), never in a real launch.
DRY=${DRY:-}
J=${J:-$HOME/personal_projects/balatro_rl/jobs/v3a2}
RUN=${RUN:-v3_0_short}         # run names v3_0_short_s1, _s2, _s3 (seeds 1, 2, 3: v3.0's deal streams)
COPY="run-name ${RUN}_s[123]( |$)"   # pgrep -f pattern of the three copies only (not a smoke or another run)
PY=.venvs/py-v3a2/bin/python   # relative to $J/run; .venvs is a symlink to the home's .venvs
R=runs/jackdaw_0.2.3           # run root (the smoke manifest confirms the jackdaw version)
STOP_AT=07:40                  # trainer --stop-at (SGT): resume bundle at the first update boundary after it
OPEN=2300                      # SGT HHMM on the night's date: the window opens
LAST_START=0730                # SGT HHMM next morning: no launch, resume or evaluation starts from here
BACKSTOP=0750                  # SGT HHMM next morning: SIGTERM to anything still running; SIGKILL 5 min later
# An owner-approved change of these times for one run lives in $J/window.env (outside git, written by hand, logged in
# launch_log.tsv); the dry run never has one. 14 Dec 2026: "take it all the way up to 1030 Singapore".
[ -f "$J/window.env" ] && . "$J/window.env"
DISK_KB_MAX=10485760           # guard: jobs/v3a2 over 10 GB stops the run (Ablation A ended at 6.8 GB)
SEEDS="1 2 3"

# The night's absolute times (Unix seconds) for the SGT date $1 the night starts on: opens, last_start, backstop.
# $2, optional, is an earlier opening time HHMM on that date that the owner approved (14 Dec: "launch now").
night_times() {
  opens=$(TZ=Asia/Singapore date -j -f "%Y-%m-%d %H%M%S" "$1 ${2:-$OPEN}00" +%s) || return 1
  last_start=$(TZ=Asia/Singapore date -j -v+1d -f "%Y-%m-%d %H%M%S" "$1 ${LAST_START}00" +%s)
  backstop=$(TZ=Asia/Singapore date -j -v+1d -f "%Y-%m-%d %H%M%S" "$1 ${BACKSTOP}00" +%s)
  install_from=$(TZ=Asia/Singapore date -j -f "%Y-%m-%d %H%M%S" "$1 080000" +%s)   # 08:00 SGT on the night's date
}

# ABLATION_A2 from tests/test_v3_trainer.py for copy K (v3.0's RECIPE with --gamma 0.99 --gae-lambda 0.95), plus
# --keep-ckpt-at 500000. Printed one argument per line; prelaunch_check.sh compares it with the test's list.
recipe_args() {
  local K=$1
  printf '%s\n' --policy v3 --native --discard-menu --shop-actions --obs-version v3 --actions 2304 \
    --max-steps 1000 --shop-visit-cap 30 --reward v3 --n-envs 8 --n-steps 1024 \
    --batch-size 2048 --n-epochs 5 --gamma 0.99 --gae-lambda 0.95 --lr 3e-4 \
    --lr-schedule linear --lr-final 3e-5 --ent-coef 0.03 --ent-schedule linear \
    --ent-final 0.005 --schedule-steps 30000000 --timesteps 30000000 --norm-reward \
    --joker-layer ao1 --seed-in-prefix --seed "$K" --keep-ckpt 2 --stop-at $STOP_AT \
    --torch-threads 2 --native-threads 3 --run-name ${RUN}_s$K --keep-ckpt-at 500000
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
