#!/bin/bash
# shop20 primary (notes/decisions/rust_port/shop20_plan.md sections 2-5 and 9): LH2AOa4 vs LH2AO on the shop13c finals
# (+ov2), greedy. On the Mac, in a fresh clone at a committed head (scripts/ and tests/ clean), for example
# ~/jru/shop20_work/run:
#   cd ~/jru/shop20_work/run && nohup perl -e 'setpgrp(0,0); exec @ARGV' caffeinate -i bash notes/decisions/rust_port/shop20/results/pipeline.sh production > ~/jru/shop20_work/pipeline.nohup 2>&1 &
# MODE (required; nothing is played without it):
#   production  deals 951000-951799 (rust_shop_panel.py --shop20-production), copies s1-s3, both arms: 4,800 games.
#               Status ~/jru/shop20_work/pipeline_status.txt; games ~/jru/shop20_work/games_951000 (outside git);
#               outputs notes/decisions/rust_port/shop20/results/out/.
#   smoke       deals 976000-976009 (not reserved: no production flag), copy s1, both arms, one game per chunk; the
#               check tool with --test-block (no reading). Status ~/jru/shop20_work/smoke_pipeline_status.txt; games
#               ~/jru/shop20_work/smoke_games_976000; outputs notes/decisions/rust_port/shop20/build/smoke_out/.
# Steps: 1. the start models copied (cp, never moved or linked) from ~/jru/shop18_work/run (read-only) into runs/,
# checked against the full sha256 pins (shop20/facts/out/models.sha256); 2. shop20_check.py pins (identities: LH2AO =
# shop17's recorded LH2AO, LH2AOa4 = LH2AO + the Ante 4 start; engine, obs v2) -> E20.json; 3. the games, W from
# machine.py or the environment's WORKERS (e.g. WORKERS=12), capped at 12, resumable: an existing games folder is resumed with its recorded chunk count, a finished
# results.json is never replayed; 4. validity (four gates); 5. the readout (never overwritten; GATE FAILED prints no
# verdict). The status file's LAST line is exactly `Z ALLDONE` or `Z STOP <reason>`; earlier lines carry UTC stamps.
# An existing status file is moved aside to <file>.<UTC stamp> at start (a rerun resumes the games).
cd "$(dirname "$0")/../../../../.." || exit 1
MODE=$1
W0=~/jru/shop20_work; SRC=~/jru/shop18_work/run; PE=~/jru/venvs/py-rust023/bin/python
F=runs/jackdaw_0.2.3+scoreapi.597d581
case "$MODE" in
  production) S=$W0/pipeline_status.txt; G=$W0/games_951000; O=notes/decisions/rust_port/shop20/results/out
              FIRST=951000; N=800; COPIES="1 2 3"; PFLAG=--shop20-production; TB=""; K0=50 ;;
  smoke)      S=$W0/smoke_pipeline_status.txt; G=$W0/smoke_games_976000; O=notes/decisions/rust_port/shop20/build/smoke_out
              FIRST=976000; N=10; COPIES="1"; PFLAG=""; TB="--test-block 976000 10"; K0=10 ;;
  *) echo "usage: pipeline.sh production|smoke" >&2; exit 2 ;;
esac
mkdir -p $W0 $O
[ -e "$S" ] && mv "$S" "$S.$(date -u +%Y%m%dT%H%M%SZ)"
st() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" >> "$S"; }
stop() { st "STOP $*"; echo "Z STOP $*" >> "$S"; exit 1; }
trap 'tail -1 "$S" 2>/dev/null | grep -qE "^Z (ALLDONE|STOP)" || echo "Z STOP exited without a final line" >> "$S"' EXIT
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
DIRTY=$(git status --porcelain -- scripts tests | wc -l | tr -d ' ')
st "start mode=$MODE head=$(git rev-parse --short HEAD) dirty=$DIRTY deals $FIRST+$N copies $COPIES"
[ "$DIRTY" = 0 ] || stop "dirty code (scripts/ or tests/)"
# 1. start models
for k in 1 2 3; do
  if [ ! -e $F/shop13c_s$k/final.zip ]; then
    mkdir -p $F/shop13c_s$k
    cp $SRC/$F/shop13c_s$k/final.zip $F/shop13c_s$k/final.zip || stop "copy shop13c_s$k"
    cp $SRC/$F/shop13c_s$k/manifest.json $F/shop13c_s$k/manifest.json || stop "copy shop13c_s$k manifest"
  fi
done
shasum -a 256 -c notes/decisions/rust_port/shop20/facts/out/models.sha256 > $O/models_check.txt 2>&1 \
  || stop "start models off their pins ($O/models_check.txt)"
st "models pinned: $(cut -c1-8 notes/decisions/rust_port/shop20/facts/out/models.sha256 | tr '\n' ' ')"
# 2. pins and expected identities
$PE scripts/shop20_check.py pins --copies $COPIES --out $O/E20.json > $O/pins.txt 2>&1 || stop "pins ($O/pins.txt)"
st "pins $(tail -1 $O/pins.txt); E20 $(shasum -a 256 $O/E20.json | cut -c1-16)"
# 3. games
W=$($PE scripts/machine.py | sed -n 's/.*-> \([0-9]*\) workers.*/\1/p'); [ -n "$W" ] || W=8
st "machine.py suggests $W workers; WORKERS=${WORKERS:-unset}"
[ -n "$WORKERS" ] && W=$WORKERS; [ "$W" -gt 12 ] && W=12
A=""; for k in $COPIES; do A="$A shop13c_s$k+ov2"; done
if [ ! -s $G/results.json ]; then
  if [ -d $G ]; then
    K=$(cat $G.chunks) || stop "no chunk count for the existing $G"
    st "games resume workers=$W chunks=$K deals $FIRST+$N arms LH2AO LH2AOa4 agents$A"
    /usr/bin/time -p $PE scripts/rust_shop_panel.py $PFLAG --agents $A --arms LH2AO LH2AOa4 --seed-offset $FIRST \
        --seeds $N --workers $W --chunks $K --out $G >> $G.log 2>&1; rc=$?
  else
    K=$K0; echo $K > $G.chunks
    st "games start workers=$W chunks=$K deals $FIRST+$N arms LH2AO LH2AOa4 agents$A"
    /usr/bin/time -p $PE scripts/rust_shop_panel.py $PFLAG --agents $A --arms LH2AO LH2AOa4 --seed-offset $FIRST \
        --seeds $N --workers $W --chunks $K --out $G --fresh > $G.log 2>&1; rc=$?
  fi
  st "games exit=$rc $(grep '^real' $G.log | tail -1)"; [ $rc -eq 0 ] || stop "games ($G.log; rerun resumes)"
else
  st "games done earlier ($G/results.json)"
fi
shasum -a 256 $G/results.json > $O/results.sha256
st "results $(cut -c1-16 $O/results.sha256)"
# 4. validity (four gates: validity, pins, prefix, loophole)
$PE scripts/shop20_check.py validity --results $G/results.json --expected $O/E20.json --json-out $O/validity.json \
    --copies $COPIES $TB > $O/validity.txt 2>&1; vrc=$?
st "validity exit=$vrc $(grep '^gates:' $O/validity.txt | tail -1)"
grep '^prefix identity' $O/validity.txt | while read -r l; do st "$l"; done
# 5. readout (refuses an existing --out; GATE FAILED when a gate failed). A readout of another validity.json (an earlier
# run's) is moved aside to <file>.stale_<UTC stamp>, never reported as this run's.
VSHA=$(shasum -a 256 $O/validity.json | cut -d' ' -f1)
if [ -s $O/readout.json ] && ! grep -q "$VSHA" $O/readout.json; then
  TS=$(date -u +%Y%m%dT%H%M%SZ)
  for x in readout.json readout.txt readout_stdout.txt; do [ -e $O/$x ] && mv $O/$x $O/$x.stale_$TS; done
  st "readout of an earlier validity.json moved aside (.stale_$TS)"
fi
if [ ! -s $O/readout.json ]; then
  $PE scripts/shop20_check.py readout --results $G/results.json --validity $O/validity.json --out $O/readout.json \
      --copies $COPIES $TB > $O/readout_stdout.txt 2>&1 || stop "readout ($O/readout_stdout.txt)"
fi
grep -E 'P: |exposure gate|VERDICT|GATE FAILED|TEST BLOCK: no|route' $O/readout.txt | while read -r l; do st "$l"; done
grep -E 's/game' $O/readout.txt | sed 's/:.*s\/game/ s\/game/; s/; Mr\..*//' | while read -r l; do st "$l"; done
shasum -a 256 -c $O/results.sha256 > /dev/null 2>&1 || stop "results.json changed during the checks"
cp "$S" $O/status.txt
[ $vrc -eq 0 ] || stop "gate failed: $(grep '^gates:' $O/validity.txt | tail -1) ($O/validity.txt); no verdict"
echo "Z ALLDONE" >> "$S"
