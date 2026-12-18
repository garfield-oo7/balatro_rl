# No-AO baseline job settings, sourced by every script in this folder: names, paths, pins, the night's times and the
# recipe. The job copy is jobs/v3noao/run (make_job_copy.md); install_night.sh copies these scripts to jobs/v3noao/.
# DRY, J, RUN and PY are set from outside only by the dry run (dryrun.sh) and by prelaunch_check.sh's own test runs,
# never in a real launch.
DRY=${DRY:-}
J=${J:-$HOME/personal_projects/balatro_rl/jobs/v3noao}
RUN=${RUN:-v3_noao}            # run names v3_noao_s1, _s2, _s3 (tests/test_v3_trainer.py NO_AO; A2's seeds 1-3)
COPY="run-name ${RUN}_s[123]( |$)"   # pgrep -f pattern of the three copies only (not the smoke or another run)
PY=${PY:-.venvs/py-v3noao/bin/python}   # relative to $J/run; .venvs is a symlink to the home's .venvs
R=runs/jackdaw_1.3.0           # run root: the trainer names it after the installed wheel (balatro_wrappers.py:596)
OPEN=2300                      # SGT HHMM on the night's date: the window opens
LAST_START=0730                # SGT HHMM next morning: no smoke, launch, resume or evaluation starts from here
BACKSTOP=0750                  # SGT HHMM next morning: SIGTERM to anything still running; SIGKILL 5 min later
# No stop time in the recipe (owner, 14 Dec: "don't bake the stop time"): night 1 ends at the backstop, and a copy
# resumes on night 2 from its newest verified checkpoint (one every 49,152 steps). An owner-approved change of these
# times for one run lives in $J/window.env (outside git, written by hand, logged in launch_log.tsv).
[ -f "$J/window.env" ] && . "$J/window.env"
DISK_KB_MAX=10485760           # guard: jobs/v3noao over 10 GB stops the run (A2's job folder ended at 5.9 GB)
SEEDS="1 2 3"

# Pins checked by prelaunch_check.sh and smoke_check.py (notes/decisions/upstream/jackdaw_130/: plan.md, repin.md)
PIN_WHEEL=8c0598e549dbee37f31d2147766fd49477d9bb070279ed052d84d6e5458f4b3e    # jackdaw-1.3.0 macOS arm64 wheel
PIN_JACKDAW=02635fb9654c23359ad422b77a8da5937c4f622d                          # JACKDAW_SHA: the fork at 02635fb9 (v1.3.0 + turbo P1-P11), native/fetch_jackdaw.sh
PIN_DIGEST=64cabfd48d1777cd4f3517ca5464fc3ed852110324bbe5b90d292d6ffa8eda06   # public_view.digest() at 21e50f2d (rollout-turbo; tests/test_noao_smoke_check.py)
PIN_GOLDEN=6a502b05c26fc526368a55fabadfa83b2e9ace3bffe0272cc9dee7386e043a77   # golden_v123.py on 1.3.0, dict route

# The night's absolute times (Unix seconds) for the SGT date $1 the night starts on: opens, last_start, backstop.
# $2, optional, is an earlier opening time HHMM on that date that the owner approved.
night_times() {
  opens=$(TZ=Asia/Singapore date -j -f "%Y-%m-%d %H%M%S" "$1 ${2:-$OPEN}00" +%s) || return 1
  last_start=$(TZ=Asia/Singapore date -j -v+1d -f "%Y-%m-%d %H%M%S" "$1 ${LAST_START}00" +%s)
  backstop=$(TZ=Asia/Singapore date -j -v+1d -f "%Y-%m-%d %H%M%S" "$1 ${BACKSTOP}00" +%s)
  install_from=$(TZ=Asia/Singapore date -j -f "%Y-%m-%d %H%M%S" "$1 080000" +%s)   # 08:00 SGT on the night's date
}

# NO_AO from tests/test_v3_trainer.py for copy K (A2's recipe without its joker layer), without its stop time and
# with --keep-ckpt-at 15000000 (the 15M look; build_plan "Length of training"). Printed one argument per line;
# prelaunch_check.sh compares it with the test's list.
recipe_args() {
  local K=$1
  printf '%s\n' --policy v3 --native --discard-menu --shop-actions --obs-version v3 --actions 2304 \
    --max-steps 1000 --shop-visit-cap 30 --reward v3 --n-envs 8 --n-steps 1024 \
    --batch-size 2048 --n-epochs 5 --gamma 0.99 --gae-lambda 0.95 --lr 3e-4 \
    --lr-schedule linear --lr-final 3e-5 --ent-coef 0.03 --ent-schedule linear \
    --ent-final 0.005 --schedule-steps 30000000 --timesteps 30000000 --norm-reward \
    --seed-in-prefix --seed "$K" --keep-ckpt 2 \
    --torch-threads 2 --native-threads 3 --run-name ${RUN}_s$K --keep-ckpt-at 15000000
}

# The run folders' ledger (artifacts.jsonl), shared by the supervisor and night2_check.sh. A file is verified when its
# sha256 matches its newest ledger line. newest_bundle DIR prints "cut STEP" for each newer checkpoint whose zip or
# .resume.pkl is not verified (a save cut by a kill), then "ok STEP" for the newest checkpoint with both verified, if any.
sha() { shasum -a 256 "$1" | cut -d" " -f1; }
ledger() { grep "\"file\": \"$2\"" "$1/artifacts.jsonl" 2>/dev/null | tail -1 | sed 's/.*"sha256": "\([0-9a-f]*\)".*/\1/'; }
verified() { local w; w=$(ledger "$1" "$2"); [ -n "$w" ] && [ -f "$1/$2" ] && [ "$w" = "$(sha "$1/$2")" ]; }
newest_bundle() {
  local z
  for z in $(ls "$1"/ckpt/ppo_*_steps.zip 2>/dev/null | sed 's/.*ppo_\([0-9]*\)_steps.zip/\1/' | sort -rn); do
    if verified "$1" ckpt/ppo_${z}_steps.zip && verified "$1" ckpt/ppo_${z}_steps.resume.pkl; then echo "ok $z"; return; fi
    echo "cut $z"
  done
}

# The clock, the power source, the build identity and the commands; dryrun.sh replaces them. now() is a Unix time.
# ident() names the code a smoke passed on: the job copy's head and its native module's sha256 (logs/smoke.PASS).
if [ -n "$DRY" ]; then
  now() { cat "$FAKE_NOW"; }
  on_ac() { [ ! -f "$DRY/battery" ]; }
  ident() { cat "$DRY/ident"; }
  TRAIN="bash $DRY/fake_train.sh"; EVAL="bash $DRY/fake_eval.sh"; AOCHECK="bash $DRY/fake_aocheck.sh"
  SMOKE="bash $DRY/fake_smoke.sh"; PANEL="bash $DRY/fake_panel.sh"
else
  now() { date +%s; }
  on_ac() { [ "$(pmset -g batt | grep -c "'AC Power'")" -gt 0 ]; }
  ident() { echo "head=$(git rev-parse HEAD) module=$($PY -c 'import hashlib, balatro_native._native as m; print(hashlib.sha256(open(m.__file__, "rb").read()).hexdigest())')"; }
  TRAIN="$PY scripts/train_ppo_baseline.py"; EVAL="nice $PY scripts/v3_eval.py"; AOCHECK="$PY scripts/ao_check.py"
  SMOKE="bash $(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/smoke.sh"; PANEL="$PY scripts/panel_valid.py --run $RUN"
fi
