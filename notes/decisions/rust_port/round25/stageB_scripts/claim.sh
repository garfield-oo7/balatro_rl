#!/bin/bash
# shop25 A3 item 2: claim one Mac-queue row for Linux. Usage (on Linux): claim.sh B<k>
# Prints "CLAIM OK B<k> start n witness W" (exit 0) or "CLAIM VOID <reason>" (exit 1). The manifest is NOT touched here;
# the thread commits the manifest row (A3 item 2.6) only after CLAIM OK. Test hook: SHOP25_MAC (ssh target, default mac).
C=$1; [ -n "$C" ] || { echo "CLAIM VOID no chunk given"; exit 1; }
out=$(timeout 120 ssh -o ConnectTimeout=15 ${SHOP25_MAC:-mac} "bash -s -- $C" <<'REMOTE'
C=$1; J=${SHOP25_J:-$HOME/personal_projects/balatro_rl/jobs/shop25}; L=$J/logs; Q=$L/queue_mac_A2.tsv
ev() { grep -q "chunk $1 start" $L/runner_mac.log 2>/dev/null || [ -e $L/chunk_$1.log ] || [ -e "$J/$2" ]; }  # start evidence
mkdir $L/queue_edit.lock 2>/dev/null || { echo "CLAIM VOID queue_edit.lock held"; exit 1; }
trap 'rm -rf $L/queue_edit.lock' EXIT
crow=$(awk -F'\t' -v c="$C" '$1==c' $Q); [ -n "$crow" ] || { echo "CLAIM VOID $C not in queue"; exit 1; }
cout=$(echo "$crow" | cut -f4); ev $C $cout && { echo "CLAIM VOID $C has start evidence"; exit 1; }
# C must be the highest-numbered row without start evidence (A3 item 2, Opus r2 N1)
top=""; while IFS=$'\t' read -r a s n o; do [ -z "$a" ] || [ "${a:0:1}" = "#" ] && continue; ev $a $o || top=$a; done < $Q
[ "$top" = "$C" ] || { echo "CLAIM VOID highest unstarted row is $top, not $C"; exit 1; }
# 2.1 precondition and 2.2 mv in one command chain
w=$(while IFS=$'\t' read -r a s n o; do [ -z "$a" ] || [ "${a:0:1}" = "#" ] && continue; [ ! -e "$J/$o" ] && { echo "$a $o"; break; }; done < $Q)
read -r W wo <<< "$w"
[ -n "$W" ] && [ "$W" != "$C" ] && ! ev $W $wo && cp $Q $L/queue_mac_A2.pre_$C && awk -F'\t' -v c="$C" '$1!=c' $Q > $Q.new && mv $Q.new $Q \
  || { echo "CLAIM VOID precondition failed (witness '${W:-none}')"; exit 1; }
restore() { cp $L/queue_mac_A2.pre_$C $Q.new && mv $Q.new $Q; echo "CLAIM VOID $1 (row restored)"; exit 1; }
ev $W $wo && restore "witness $W started after the mv"        # 2.3
sleep 35                                                       # 2.4
grep -q "^$C	" $Q && restore "$C still in queue"
ev $C $cout && restore "$C has start evidence after the wait"
echo "CLAIM OK $(echo "$crow" | cut -f1-3 | tr '\t' ' ') witness $W"
REMOTE
)
rc=$?; echo "${out:-CLAIM VOID ssh failed rc $rc}"
case "$out" in "CLAIM OK"*) exit 0;; *) exit 1;; esac
