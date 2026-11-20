#!/bin/bash
# Round 27 Stage B committer, Linux side (round27_plan.md section 5 Lists, section 6). Per chunk Bk: wait for the Mac's
# Bk_control_DONE, pull the control out (explicit file list, sha256 checked), validate it and derive the treatment list
# (round27_check.py lists-b at the build head), commit the list and its sha256 into chunks.tsv from its own notes
# checkout and push, then copy the list to the Mac and write Bk_TOKEN; then wait for Bk_treatment_DONE, pull the
# treatment out, run the validity-only chunk check (no outcome) and mark the row done. Any failure: STAGEB_FAILED, stop.
# Resumable: a row already done is skipped; a row with its list committed skips to the token.
H=2342c2b9f3bdd293b2734e12015aa1ec6eb0c200
J=$HOME/personal_projects/balatro_rl/jobs/round27; F=$J/from_mac; MO=personal_projects/balatro_rl/jobs/round27/out
N=$HOME/.t3/worktrees/balatro_rl/round27-sched; SD=notes/decisions/rust_port/round27/stageB; T=$N/$SD/chunks.tsv
PY="env PYTHONDONTWRITEBYTECODE=1 nice -n 5 $HOME/.cache/jdvenvs/py-rust023/bin/python"
L=$J/logs/stageB_linux_status.txt
st() { echo "$(date -u +%FT%TZ) $*" >> $L; }
die() { st "FAILED $*"; touch $J/out/STAGEB_FAILED; exit 1; }
mac() { timeout 120 ssh -o BatchMode=yes -o ConnectTimeout=20 mac "$@"; }
wait_mac() {  # wait_mac FILE: until the Mac out has FILE; stop on the Mac's failure marker
  until mac "test -e $MO/$1"; do
    mac "test -e $MO/stageB_FAILED" && die "Mac stageB_FAILED while waiting for $1"
    sleep 60
  done
}
pull() {  # pull NAME: the Mac out NAME into from_mac/NAME, sha256 checked
  local x=$J/logs/xfer_$1
  mac "cd $MO && find $1 -type f | sort > ../logs/xfer_$1.txt && xargs shasum -a 256 < ../logs/xfer_$1.txt > ../logs/xfer_$1.sha256" || die "pull $1: list"
  scp -q mac:$MO/../logs/xfer_$1.txt mac:$MO/../logs/xfer_$1.sha256 $J/logs/ || die "pull $1: scp lists"
  rsync -a --files-from=$x.txt mac:$MO/ $F/ || die "pull $1: rsync"
  (cd $F && sha256sum -c --quiet $x.sha256) || die "pull $1: sha256"
  st "pulled $1: $(wc -l < $x.txt) files, sha256 OK"
}
field() { awk -F'\t' -v k="$1" -v c="$2" 'NR==1{for(i=1;i<=NF;i++) h[$i]=i; next} $1==k{print $h[c]}' $T; }
setrow() {  # setrow CHUNK COLUMN VALUE
  python3 - "$T" "$1" "$2" "$3" <<'EOF'
import csv, sys
p, k, c, v = sys.argv[1:]
rows = list(csv.reader(open(p), delimiter="\t")); i = rows[0].index(c)
for r in rows[1:]:
    if r[0] == k: r[i] = v
open(p, "w").write("".join("\t".join(r) + "\n" for r in rows))
EOF
}
commit() {  # commit MESSAGE: chunks.tsv and the lists, pushed to jackdaw-rust-upgrade
  (cd $N && git add $SD && git commit -qm "$1") || die "commit: $1"
  for i in 1 2 3 4 5; do
    (cd $N && git fetch -q origin && git rebase -q origin/jackdaw-rust-upgrade && git push -q origin HEAD:jackdaw-rust-upgrade) && { st "pushed: $1"; return; }
    (cd $N && git rebase --abort 2>/dev/null); sleep 30
  done
  die "push failed: $1"
}
mkdir -p $N/$SD/lists; st "start (build head $H)"
for k in $(seq 1 12); do
  K=$(printf B%02d $k); S=$((966000 + (k - 1) * 50))
  [ "$(field $K status)" = done ] && continue
  if [ -z "$(field $K list_sha256)" ] && [ "$(field $K treatment_out)" != - ]; then
    wait_mac ${K}_control_DONE
    pull ${K}_control
    (cd $J/run && $PY scripts/round27_check.py lists-b --stage B --control $F/${K}_control --deals $S 50 --copies 1 2 3 \
        --build-head $H --out $N/$SD/lists/$K.txt --platform mac > $N/$SD/lists/${K}_lists.txt 2>&1) || die "$K lists-b"
    if [ -s $N/$SD/lists/$K.txt ]; then
      setrow $K list_sha256 "$(sha256sum $N/$SD/lists/$K.txt | cut -d' ' -f1)"
    else
      setrow $K treatment_out -
    fi
    commit "Round 27 Stage B $K: control validated, treatment list committed"
  fi
  if [ "$(field $K treatment_out)" = - ]; then
    mac "test -s $MO/${K}_TOKEN" || mac "echo EMPTY > $MO/${K}_TOKEN.tmp && mv $MO/${K}_TOKEN.tmp $MO/${K}_TOKEN" || die "$K token"
  else
    SHA=$(field $K list_sha256)
    if ! mac "test -s $MO/${K}_TOKEN"; then
      scp -q $N/$SD/lists/$K.txt mac:$MO/${K}_list.txt || die "$K list copy"
      [ "$(mac "shasum -a 256 $MO/${K}_list.txt" | cut -d' ' -f1)" = "$SHA" ] || die "$K list sha on the Mac"
      mac "echo $SHA > $MO/${K}_TOKEN.tmp && mv $MO/${K}_TOKEN.tmp $MO/${K}_TOKEN" || die "$K token"
    fi
  fi
  st "$K token written"
  wait_mac ${K}_treatment_DONE
  TO=$(field $K treatment_out)
  [ "$TO" = - ] || pull ${K}_treatment
  (cd $J/run && $PY scripts/round27_check.py chunk --chunk $K --control $F/${K}_control --treatment $TO --deals $S 50 \
      --list-sha256 "$(field $K list_sha256)" --build-head $H --machine mac > $N/$SD/lists/${K}_chunk.txt 2>&1) || die "$K chunk check (lists/${K}_chunk.txt)"
  setrow $K status done
  commit "Round 27 Stage B $K: chunk check PASS (validity only)"
done
touch $J/out/STAGEB_ALL_DONE; st "all chunks done"
