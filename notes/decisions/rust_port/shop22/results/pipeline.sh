#!/bin/bash
# shop22 (notes/decisions/rust_port/shop22_plan.md, FROZEN sha256 3d24fbd7...): rule RB vs R on the shop13c finals
# (+ov2), greedy. Linux only (owner, 18 Nov 2026: no Mac jobs). Run in the job worktree at a committed, pushed head
# (scripts/ and tests/ clean), as a systemd user unit, e.g.:
#   cd ~/personal_projects/balatro_rl/jobs/shop22/run && systemd-run --user --unit=shop22-MODE --same-dir \
#     bash notes/decisions/rust_port/shop22/results/pipeline.sh MODE
# MODE (required):
#   smoke   deals 961000-961009 (no production flag), copy s1; Stage A arms RAO RBAO and Stage B arms LH2RAOa4
#           LH2RBAOa4; checks with --test-block (no reading).
#   stageA  deals 961100-961249 (--shop22-production A), copies s1-s3, arms RAO RBAO: 900 games; stop rules + sizing.
#   stageB  deals 962000.. (first N from Stage A's SIZED record; --shop22-production B), copies s1-s3, LH2RAOa4 LH2RBAOa4.
# Status file's LAST line is exactly `Z ALLDONE` or `Z STOP <reason>`. Games under jobs/shop22/ (outside git).
# Steps: 1. models copied (never moved or linked) from the Linux backup, checked against the full sha256 pins;
# 2. shop22_check pins; 3. games (resumable); 4. validity; 5. stage readout (never overwritten).
cd "$(dirname "$0")/../../../../.." || exit 1
MODE=$1
W0=~/personal_projects/balatro_rl/jobs/shop22
SRC=~/balatro_backup/from_mac/jru/shop19_work/aov
PE=~/.cache/jdvenvs/py-rust023/bin/python
F=runs/jackdaw_0.2.3+scoreapi.597d581
PINS=notes/decisions/rust_port/shop22/results/models.sha256
case "$MODE" in
  smoke)  S=$W0/smoke_status.txt; O=notes/decisions/rust_port/shop22/results/smoke
          FIRST=961000; N=10; COPIES="1"; PFLAG=""; TB="--test-block 961000 10"; K0=10
          STAGES="A B" ;;
  stageA) S=$W0/stageA_status.txt; O=notes/decisions/rust_port/shop22/results/stageA
          FIRST=961100; N=150; COPIES="1 2 3"; PFLAG="--shop22-production A"; TB=""; K0=30
          STAGES="A" ;;
  stageB) S=$W0/stageB_status.txt; O=notes/decisions/rust_port/shop22/results/stageB
          SZ_REC=notes/decisions/rust_port/shop22/results/stageA/sizing_record.json
          FIRST=962000; N=$($PE -c "import json;r=json.load(open('$SZ_REC'));assert r['status']=='SIZED' and r['deals'][0]==962000;print(r['N'])") \
            || { echo "no SIZED sizing record" >&2; exit 2; }
          COPIES="1 2 3"; PFLAG="--shop22-production B"; TB="--sizing $SZ_REC"; K0=90
          STAGES="B" ;;
  *) echo "usage: pipeline.sh smoke|stageA|stageB" >&2; exit 2 ;;
esac
mkdir -p $W0 $O
[ -e "$S" ] && mv "$S" "$S.$(date -u +%Y%m%dT%H%M%SZ)"
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; echo "Z STOP $*" >> "$S"; exit 1; }
trap 'tail -1 "$S" 2>/dev/null | grep -qE "^Z (ALLDONE|STOP)" || echo "Z STOP exited without a final line" >> "$S"' EXIT
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
DIRTY=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')
st "start mode=$MODE head=$(git rev-parse --short HEAD) dirty=$DIRTY deals $FIRST+$N copies $COPIES stages $STAGES"
[ "$DIRTY" = 0 ] || stop "dirty code (scripts/ or tests/)"
st "engine $($PE -c "import sys;sys.path.insert(0,'scripts');from balatro_wrappers import engine_provenance as e;d=e();print(d['wheel'],d['wheel_sha256'][:16],d['official'])")"
# 1. start models
for k in 1 2 3; do
  if [ ! -e $F/shop13c_s$k/final.zip ]; then
    mkdir -p $F/shop13c_s$k
    cp $SRC/$F/shop13c_s$k/final.zip $F/shop13c_s$k/final.zip || stop "copy shop13c_s$k"
    cp $SRC/$F/shop13c_s$k/manifest.json $F/shop13c_s$k/manifest.json || stop "copy shop13c_s$k manifest"
  fi
done
sha256sum -c $PINS > $O/models_check.txt 2>&1 || stop "start models off their pins ($O/models_check.txt)"
st "models pinned: $(cut -c1-8 $PINS | tr '\n' ' ')"
W=$($PE scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$W" ] || W=8
st "machine.py suggests $W workers; WORKERS=${WORKERS:-unset}"
[ -n "$WORKERS" ] && W=$WORKERS; [ "$W" -gt 8 ] && W=8
A=""; for k in $COPIES; do A="$A shop13c_s$k+ov2"; done
RC=0
for STG in $STAGES; do
  case $STG in A) ARMS="RAO RBAO" ;; B) ARMS="LH2RAOa4 LH2RBAOa4" ;; esac
  G=$W0/${MODE}_games_${STG}_$FIRST
  # 2. pins
  $PE scripts/shop22_check.py pins --stage $STG --copies $COPIES --out $O/E22_$STG.json > $O/pins_$STG.txt 2>&1 \
    || stop "pins $STG ($O/pins_$STG.txt)"
  st "pins $STG $(tail -1 $O/pins_$STG.txt)"
  # 3. games
  if [ ! -s $G/results.json ]; then
    if [ -d $G ]; then
      K=$(cat $G.chunks) || stop "no chunk count for the existing $G"
      st "games $STG resume workers=$W chunks=$K arms $ARMS agents$A"
      /usr/bin/time -p $PE scripts/rust_shop_panel.py $PFLAG --agents $A --arms $ARMS --seed-offset $FIRST \
          --seeds $N --workers $W --chunks $K --out $G >> $G.log 2>&1; rc=$?
    else
      K=$K0; echo $K > $G.chunks
      st "games $STG start workers=$W chunks=$K arms $ARMS agents$A"
      /usr/bin/time -p $PE scripts/rust_shop_panel.py $PFLAG --agents $A --arms $ARMS --seed-offset $FIRST \
          --seeds $N --workers $W --chunks $K --out $G --fresh > $G.log 2>&1; rc=$?
    fi
    st "games $STG exit=$rc $(grep '^real' $G.log | tail -1)"; [ $rc -eq 0 ] || stop "games $STG ($G.log; rerun resumes)"
  else
    st "games $STG done earlier ($G/results.json)"
  fi
  sha256sum $G/results.json > $O/results_$STG.sha256
  st "results $STG $(cut -c1-16 $O/results_$STG.sha256)"
  # 4. validity
  $PE scripts/shop22_check.py validity --stage $STG --results $G/results.json --expected $O/E22_$STG.json \
      --json-out $O/validity_$STG.json --copies $COPIES $TB > $O/validity_$STG.txt 2>&1; vrc=$?
  st "validity $STG exit=$vrc $(tail -1 $O/validity_$STG.txt)"
  [ $vrc -eq 0 ] || RC=1
  # 5. readout (never overwritten)
  if [ $STG = A ]; then OUTR=$O/stageA_readout.json; SZ="--sizing-out $O/sizing_record.json"; [ -n "$TB" ] && SZ=""
    [ -s $OUTR ] || $PE scripts/shop22_check.py stage-a --results $G/results.json --validity $O/validity_$STG.json \
        --out $OUTR --copies $COPIES $TB $SZ > $O/stageA_stdout.txt 2>&1 || stop "stage-a readout ($O/stageA_stdout.txt)"
    tail -30 $O/stageA_stdout.txt | while read -r l; do st "A| $l"; done
  else OUTR=$O/stageB_readout.json
    [ -s $OUTR ] || $PE scripts/shop22_check.py stage-b --results $G/results.json --validity $O/validity_$STG.json \
        --out $OUTR --copies $COPIES $TB > $O/stageB_stdout.txt 2>&1 || stop "stage-b readout ($O/stageB_stdout.txt)"
    tail -30 $O/stageB_stdout.txt | while read -r l; do st "B| $l"; done
  fi
  sha256sum -c $O/results_$STG.sha256 > /dev/null 2>&1 || stop "results $STG changed during the checks"
done
cp "$S" $O/status.txt
[ $RC -eq 0 ] || stop "a validity gate failed; see $O/validity_*.txt"
echo "Z ALLDONE" >> "$S"
