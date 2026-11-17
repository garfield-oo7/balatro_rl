#!/bin/bash
# Mac job queue for the native-obs work: at most 4 jobs at once across this thread and all its sub-agents.
# Usage (on the Mac): ~/jru/native_obs/q.sh <who> <command...>   e.g. q.sh pieceE cargo test --release
# Takes one of 4 mkdir lock slots (~/jru/native_obs/locks/s1..s4), waits for a free one, logs start/end.
set -u
who="$1"; shift
root="$HOME/jru/native_obs"; mkdir -p "$root/locks"
export PATH="$HOME/.cargo/bin:/opt/homebrew/bin:$PATH" CARGO_BUILD_JOBS="${CARGO_BUILD_JOBS:-4}" PYO3_PYTHON="$root/venv/bin/python"
slot=""
while [ -z "$slot" ]; do
  for s in 1 2 3 4; do
    d="$root/locks/s$s"
    if mkdir "$d" 2>/dev/null; then echo "$who $$ $(date +%FT%T)" > "$d/owner"; slot="$d"; break; fi
    # stale lock: owner pid gone
    if [ -f "$d/owner" ]; then p=$(awk '{print $2}' "$d/owner"); if ! kill -0 "$p" 2>/dev/null; then rm -rf "$d"; fi; fi
  done
  [ -z "$slot" ] && sleep 5
done
trap 'rm -rf "$slot"' EXIT INT TERM
echo "$(date +%FT%T) START $who slot=${slot##*/} pid=$$ :: $*" >> "$root/queue.log"
"$@"; rc=$?
echo "$(date +%FT%T) END   $who slot=${slot##*/} rc=$rc" >> "$root/queue.log"
exit $rc
