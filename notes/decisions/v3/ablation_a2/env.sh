# Ablation A2 job settings, sourced by every script in this folder: names, paths, the night's times and the recipe.
# The job copy is jobs/v3a2/run; these scripts are copied to jobs/v3a2/ and run from there.
# J and DRY can be set from outside for the dry run (dryrun.sh); never in a real launch.
J=${J:-$HOME/personal_projects/balatro_rl/jobs/v3a2}
RUN=v3_0_short                 # run names v3_0_short_s1, _s2, _s3 (seeds 1, 2, 3: v3.0's deal streams)
PY=.venvs/py-v3a2/bin/python   # relative to $J/run; .venvs is a symlink to the home's .venvs
R=runs/jackdaw_0.2.3           # run root (the smoke manifest confirms the jackdaw version)
STOP_AT=07:40                  # trainer --stop-at (SGT): resume bundle at the first update boundary after it
NO_START=0730                  # SGT HHMM: no start or resume from here until OPEN
BACKSTOP=0750                  # SGT HHMM: kill any copy still running from here until OPEN
OPEN=2300                      # SGT HHMM: the night window opens
DISK_KB_MAX=10485760           # guard: jobs/v3a2 over 10 GB stops the run (Ablation A ended at 6.9 GB)
SEEDS="1 2 3"
V30_FINALS=$(printf "$HOME/personal_projects/balatro_rl/jobs/v3/run/runs/jackdaw_0.2.3/v3_0_s%s/final.zip " 1 2 3)

sgt() { TZ=Asia/Singapore date -r "$(now)" +%H%M; }
# 1 when a copy may be started or resumed: OPEN..24:00 or 00:00..NO_START, SGT. Whole-day predicate, no 12:00 band.
startable() { local h; h=$(sgt); [ "$h" -ge $OPEN ] || [ "$h" -lt $NO_START ]; }
# 1 when any copy still running must be killed: BACKSTOP..OPEN, SGT.
past_backstop() { local h; h=$(sgt); [ "$h" -ge $BACKSTOP ] && [ "$h" -lt $OPEN ]; }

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

# The clock and the two commands, replaced by dryrun.sh. now() is a Unix time.
if [ -n "$DRY" ]; then
  now() { cat "$FAKE_NOW"; }
  TRAIN="bash $DRY/fake_train.sh"; EVAL="bash $DRY/fake_eval.sh"
else
  now() { date +%s; }
  TRAIN="$PY scripts/train_ppo_baseline.py"; EVAL="caffeinate -i nice $PY scripts/v3_eval.py"
fi
