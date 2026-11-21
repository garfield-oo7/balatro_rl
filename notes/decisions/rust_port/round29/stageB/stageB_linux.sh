#!/bin/bash
# Round 29 Stage B committer, Linux side (round29_plan.md sections 8-10; amendment A1). Runs as a systemd user unit from
# its deployed copy jobs/round29/stageB/ (never from the notes checkout, which it moves). Its notes checkout is the
# detached ~/.t3/worktrees/balatro_rl/round29-sched, following origin/jackdaw-rust-upgrade; it reads the committed
# sizing record, chunks.tsv and control lists there (sha256 pinned below) and edits only stageB/progress.tsv and
# stageB/lists/. Checks run from the Linux job copy jobs/round29/run at build head H.
#
# Per chunk Bkk (progress.tsv row kk; machine from the row):
#   mac row:   wait for the Mac's Bkk_control_DONE, pull out/Bkk_control (explicit file list from the Mac's sha256 list,
#              checked here), run lists-b (validates the control; writes lists/Bkk.txt and lists/Bkk.receipt.json),
#              fill the row and commit and push from the notes checkout; then copy the list and receipt to the Mac and
#              write out/Bkk_TOKEN (list sha256 or EMPTY, receipt sha256) only once the commit is on origin; wait for
#              Bkk_treatment_DONE, pull the treatment, run `chunk` (validity only), mark the row done, commit and push.
#   linux row: a chunk moved by its reassignment record (stageB/reassign/Bkk.json, committed by the operator; the Mac
#              holds Bkk_MOVED and never started the chunk). This unit plays both jobs itself, W=$LINUX_W, then the same
#              lists-b, commit, chunk check, with --machine linux and the record's flags. No pull, no token.
# An empty list (lists-b writes a 0-byte list and a receipt) sets treatment_out "-": no treatment job, `chunk` with
# --treatment -. Re-run safe: a done row is skipped; a row whose receipt exists skips lists-b (it refuses a second run);
# a committed row skips to the token. A Mac stageB_FAILED is logged and waited out (the Mac rerun resumes). Stops:
# out/STOP_stageB_linux (between steps). Markers in jobs/round29/out:
# STAGEB_FAILED (mirrored on the Mac as out/linux_committer_FAILED: the Mac volume ignores case, so STAGEB_FAILED there
# would be the Mac's own stageB_FAILED; remove both after the fix) and STAGEB_ALL_DONE. A restart first commits a row
# left uncommitted by a stop (each step writes its columns in one atomic setrow).
#   usage: stageB_linux.sh
set -u
H=e1bb69cf9237f18d5076ab19dff3e8fbb542cb70
SIZING_SHA=1384bb0d84480a5f592f5949ab243623e58a43e143e90b5accc03d19c8a0ae0c
SCHED_SHA=41a14432df1703e1176b89dd603edaca124cbdbcf96283a7da3903818d61d7bc
CTRL_SHA=524c4eb1932e7457fb02638c7eee197bef982e3760105f1c62190af2afe8ceb6    # control_lists.sha256
BR=jackdaw-rust-upgrade; NCHUNK=20; FIRST=980000
LINUX_W=${STAGEB_LINUX_W:-6}; CHUNKS_CONTROL=4; CHUNKS_TREAT=4
CTRL=LH2RR78AOa4; TREAT=LHF2RR78AOa4; A="shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2"
SLEEP=${STAGEB_SLEEP:-60}
J=$HOME/personal_projects/balatro_rl/jobs/round29; LO=$J/out; MO=personal_projects/balatro_rl/jobs/round29/out
N=$HOME/.t3/worktrees/balatro_rl/round29-sched; SD=notes/decisions/rust_port/round29/stageB
SZP=$N/notes/decisions/rust_port/round29/stageA/sizing.json; SCH=$N/$SD/chunks.tsv; T=$N/$SD/progress.tsv
PY0=$HOME/.cache/jdvenvs/py-rust023/bin/python
PY="env OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 nice -n 5 $PY0"
mkdir -p "$LO" "$J/logs"
L=$J/logs/stageB_linux_status.txt
st() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
mac() { timeout 120 ssh -o BatchMode=yes -o ConnectTimeout=20 mac "$@"; }
die() { st "FAILED $*"; touch "$LO/STAGEB_FAILED"; mac "touch $MO/linux_committer_FAILED" > /dev/null 2>&1; exit 1; }
halt() { [ -e "$LO/STOP_stageB_linux" ] && { st "STOP_stageB_linux $*"; exit 0; }; return 0; }
sha() { sha256sum "$1" | cut -d' ' -f1; }
gitn() { git -C "$N" "$@"; }
field() { awk -F'\t' -v k="$1" -v c="$2" 'NR==1{for(i=1;i<=NF;i++) h[$i]=i; next} $1==k{print $h[c]}' "$T"; }
setrow() {  # setrow CHUNK COLUMN VALUE [COLUMN VALUE ...]: one atomic rewrite of the row
  python3 - "$T" "$@" << 'EOF' || die "setrow $*"
import sys
p, k, kv = sys.argv[1], sys.argv[2], sys.argv[3:]
rows = [line.rstrip("\n").split("\t") for line in open(p)]
hit = [r for r in rows[1:] if r[0] == k]
assert len(hit) == 1 and len(kv) % 2 == 0, (k, len(hit), kv)
for c, v in zip(kv[::2], kv[1::2]):
    hit[0][rows[0].index(c)] = v
open(p + ".tmp", "w").write("".join("\t".join(r) + "\n" for r in rows))
import os; os.replace(p + ".tmp", p)
EOF
}
sync() {  # follow origin/BR; local commits are rebased and pushed first; uncommitted row edits keep HEAD where it is
  local n
  for n in 1 2 3 4 5 6; do
    if gitn fetch -q origin; then
      [ -n "$(gitn status --porcelain --untracked-files=no)" ] && return 0
      if gitn merge-base --is-ancestor HEAD origin/$BR; then gitn checkout -q --detach origin/$BR && return 0; fi
      if gitn rebase -q origin/$BR && gitn push -q origin HEAD:$BR; then st "pushed $(gitn rev-parse --short HEAD)"; continue; fi
      gitn rebase --abort > /dev/null 2>&1
    fi
    sleep "$SLEEP"
  done
  die "sync with origin/$BR failed"
}
commit() {  # commit MESSAGE: progress.tsv and lists/, then pushed (sync) and checked on origin
  gitn add -A -- "$SD" && gitn commit -qm "$1" || die "commit: $1"
  sync
  pushed || die "not on origin/$BR after push: $1"
  st "committed and pushed: $1"
}
settle() {  # commit and push anything a stop left uncommitted in stageB/ (a row, lists, receipts)
  [ -z "$(gitn status --porcelain --untracked-files=all -- "$SD")" ] && return 0
  st "resume: uncommitted stageB changes found: $(gitn status --porcelain --untracked-files=all -- "$SD" | tr '\n' ' ')"
  commit "Round 29 Stage B: changes left uncommitted by a stop, committed on restart"
}
pushed() { gitn fetch -q origin && [ -z "$(gitn status --porcelain --untracked-files=no)" ] && gitn merge-base --is-ancestor HEAD origin/$BR; }
inputs() {  # the pinned inputs in the notes checkout
  [ "$(sha "$SZP")" = "$SIZING_SHA" ] || die "sizing.json sha256 in $N is not $SIZING_SHA"
  [ "$(sha "$SCH")" = "$SCHED_SHA" ] || die "chunks.tsv sha256 in $N is not $SCHED_SHA"
  [ "$(sha "$N/$SD/control_lists.sha256")" = "$CTRL_SHA" ] || die "control_lists.sha256 in $N is not $CTRL_SHA"
  ( cd "$N/$SD/control_lists" && sha256sum -c --quiet ../control_lists.sha256 ) || die "control list sha256 check"
}
wait_mac() {  # wait_mac FILE: until the Mac out has FILE (a Mac stageB_FAILED is logged once; the Mac's rerun resumes
  local seen=0  # and this unit keeps waiting); stop on the local STOP file
  until mac "test -e $MO/$1"; do
    if [ $seen = 0 ] && mac "test -e $MO/stageB_FAILED"; then st "Mac stageB_FAILED seen while waiting for $1; waiting"; seen=1; fi
    halt "while waiting for the Mac's $1"
    sleep "$SLEEP"
  done
}
pull() {  # pull NAME: the Mac's finalized out NAME into out/NAME, from the Mac's own sha256 list, checked here
  local d=$LO/$1 x=$LO/$1.sha256
  mkdir -p "$d"
  scp -q "mac:$MO/$1.sha256" "$x.tmp" && mv "$x.tmp" "$x" || die "pull $1: sha256 list"
  grep -q ' \./results\.json\.gz$' "$x" && grep -q ' \./manifest\.json$' "$x" && grep -q ' \./finalized\.json$' "$x" \
    || die "pull $1: the sha256 list lacks results.json.gz, manifest.json or finalized.json (not finalized)"
  awk '{print $2}' "$x" > "$LO/$1.files"
  rsync -a --files-from="$LO/$1.files" "mac:$MO/$1/" "$d/" || die "pull $1: rsync"
  ( cd "$d" && sha256sum -c --quiet "$x" ) || die "pull $1: sha256"
  [ "$(cd "$d" && find . -type f | wc -l)" -eq "$(wc -l < "$x")" ] || die "pull $1: local files differ from the list"
  st "pulled $1: $(wc -l < "$x") files, sha256 OK"
}
ljob() {  # ljob NAME LIST ARGS...: a moved chunk's job on Linux inside this unit, finalized with LIST (never relaunched
  local name=$1 list=$2; shift 2   # into an out with results; an unfinished out resumes)
  [ -e "$LO/${name}_DONE" ] && return 0
  if [ ! -e "$LO/$name/results.json" ] && [ ! -e "$LO/$name/results.json.gz" ]; then
    st "$name start on Linux W=$LINUX_W; $(uptime)"
    $PY0 scripts/machine.py >> "$L" 2>&1
    echo "=== $(date -u +%FT%TZ) launch" >> "$LO/$name.log"
    $PY scripts/rust_shop_panel.py "$@" >> "$LO/$name.log" 2>&1 || die "$name rc=$? (see out/$name.log; rerun resumes it)"
    st "$name end rc=0"
  fi
  env PYTHONDONTWRITEBYTECODE=1 $PY0 scripts/finalize_panel.py "$LO/$name" --list "$list" >> "$LO/${name}_finalize.log" 2>&1 \
    || die "finalize $name"
  ( cd "$LO/$name" && find . -type f | LC_ALL=C sort | while read -r f; do sha256sum "$f"; done ) > "$LO/$name.sha256"
  st "$name finalized; sha256 list $(wc -l < "$LO/$name.sha256") files"
  touch "$LO/${name}_DONE"
}

cd "$J/run" || die "no job copy $J/run"
[ -e "$LO/STAGEB_FAILED" ] && { st "STAGEB_FAILED is present: fix the cause, remove it and the Mac's linux_committer_FAILED, rerun"; exit 1; }
[ "$(git rev-parse HEAD)" = "$H" ] || die "job copy HEAD $(git rev-parse HEAD) is not $H"
[ -z "$(git status --porcelain --untracked-files=no)" ] || die "job copy has tracked changes"
[ -d "$N/.git" ] || [ -f "$N/.git" ] || die "no notes checkout $N"
settle; sync; inputs
mkdir -p "$N/$SD/lists"
st "start: build head $H, notes checkout $(gitn rev-parse --short HEAD)"
SZ="--sizing $SZP --sizing-sha256 $SIZING_SHA --schedule $SCH --schedule-sha256 $SCHED_SHA"
SZP_FLAGS="--round29-sizing $SZP --round29-sizing-sha256 $SIZING_SHA --round29-schedule $SCH --round29-schedule-sha256 $SCHED_SHA"
i=0
while [ $i -lt $NCHUNK ]; do
  K=B$(printf %02d $i); S=$((FIRST + 50 * i)); c=$i; i=$((i + 1))
  [ "$(field $c status)" = done ] && continue
  halt "before $K"
  sync; inputs; mkdir -p "$N/$SD/lists"
  REC=$N/$SD/reassign/$K.json
  if [ -e "$REC" ] && [ "$(field $c machine)" = mac ]; then        # adopt a committed move (operator's record)
    [ -z "$(field $c list_sha256)" ] || die "$K: reassignment record for a chunk whose control was validated on the Mac"
    mac "test -e $MO/${K}_MOVED && ! test -e $MO/${K}_control && ! test -e $MO/${K}_control.log" \
      || die "$K: reassignment record but the Mac has no ${K}_MOVED or has started the chunk"
    setrow $c machine linux reassignment "$REC" reassignment_sha256 "$(sha "$REC")"
    commit "Round 29 Stage B $K: moved to Linux by its reassignment record (sha256 $(sha "$REC"))"
  fi
  M=$(field $c machine); RP=$(field $c reassignment); RS=$(field $c reassignment_sha256)
  RF=""; PF=""
  if [ "$RP" != - ] && [ -n "$RP" ]; then
    [ "$(sha "$RP")" = "$RS" ] || die "$K: reassignment record sha256 is not the row's"
    RF="--reassignment $RP --reassignment-sha256 $RS"; PF="--round29-reassignment $RP --round29-reassignment-sha256 $RS"
  fi
  CO=$LO/${K}_control; TO=$LO/${K}_treatment; LF=$N/$SD/lists/$K.txt; RC=$N/$SD/lists/$K.receipt.json
  if [ -z "$(field $c list_sha256)" ]; then
    if [ "$M" = mac ]; then
      wait_mac ${K}_control_DONE
      pull ${K}_control
    else
      CL=$N/$SD/control_lists/$K.txt
      ljob ${K}_control "$CL" --round29-production B --round29-head $H $SZP_FLAGS $PF --lh-deal-list "$CL" \
        --list-sha256 "$(sha "$CL")" --arms $CTRL --agents $A --workers $LINUX_W --chunks $CHUNKS_CONTROL --out "$CO"
    fi
    halt "before $K lists-b"
    if [ ! -e "$RC" ]; then
      $PY scripts/round29_check.py lists-b --control "$CO" --deals $S 50 --machine $M $SZ $RF --build-head $H \
        --out "$LF" > "$N/$SD/lists/${K}_lists.txt" 2>&1 || die "$K lists-b (see lists/${K}_lists.txt)"
    fi
    [ -e "$LF" ] && [ -e "$RC" ] || die "$K: lists-b left no list or receipt"
    TOUT=-; [ -s "$LF" ] && TOUT=$TO
    setrow $c control_out "$CO" list_file "$LF" list_sha256 "$(sha "$LF")" receipt "$RC" receipt_sha256 "$(sha "$RC")" \
      treatment_out "$TOUT"
    commit "Round 29 Stage B $K: control validated (lists-b PASS), treatment list committed ($(grep -c . "$LF") pairs)"
  fi
  sync; pushed || die "$K: the list commit is not on origin/$BR"                    # the token only after the push
  LS=$(field $c list_sha256); RCS=$(field $c receipt_sha256); TOUT=$(field $c treatment_out)
  [ "$(sha "$LF")" = "$LS" ] && [ "$(sha "$RC")" = "$RCS" ] || die "$K: list or receipt differs from the row"
  if [ "$M" = mac ] && ! mac "test -s $MO/${K}_TOKEN"; then
    if [ "$TOUT" = - ]; then
      TOK=EMPTY
    else
      scp -q "$LF" "mac:$MO/${K}_list.txt" && scp -q "$RC" "mac:$MO/${K}_list.receipt.json" || die "$K: copy to the Mac"
      [ "$(mac "shasum -a 256 $MO/${K}_list.txt" | cut -d' ' -f1)" = "$LS" ] || die "$K: list sha256 on the Mac"
      [ "$(mac "shasum -a 256 $MO/${K}_list.receipt.json" | cut -d' ' -f1)" = "$RCS" ] || die "$K: receipt sha256 on the Mac"
      TOK=$LS
    fi
    mac "printf '%s\n%s\n' $TOK $RCS > $MO/${K}_TOKEN.tmp && mv $MO/${K}_TOKEN.tmp $MO/${K}_TOKEN" || die "$K: token"
    st "$K: token written ($TOK)"
  fi
  if [ "$TOUT" != - ]; then
    if [ "$M" = mac ]; then
      wait_mac ${K}_treatment_DONE
      pull ${K}_treatment
    else
      ljob ${K}_treatment "$LF" --round29-production B --round29-head $H $SZP_FLAGS $PF --round29-receipt "$RC" \
        --round29-receipt-sha256 "$RCS" --lh-deal-list "$LF" --list-sha256 "$LS" --arms $TREAT --agents $A \
        --workers $LINUX_W --chunks $CHUNKS_TREAT --out "$TO"
    fi
  fi
  halt "before $K chunk check"
  $PY scripts/round29_check.py chunk --control "$CO" --treatment "$TOUT" --list "$LF" --receipt "$RC" \
    --receipt-sha256 "$RCS" --deals $S 50 --machine $M $SZ $RF --build-head $H > "$N/$SD/lists/${K}_chunk.txt" 2>&1 \
    || die "$K chunk check (see lists/${K}_chunk.txt)"
  setrow $c status done
  commit "Round 29 Stage B $K: chunk check PASS (validity only)"
done
settle
touch "$LO/STAGEB_ALL_DONE"; st "all $NCHUNK chunks checked and committed"
