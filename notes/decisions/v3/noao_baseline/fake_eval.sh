#!/bin/bash
# Dry-run stand-in for v3_eval.py: logs its arguments; exits 1 when $DRY/evalfail exists; when $DRY/evalhang exists,
# runs until SIGKILL (ignores SIGTERM); when $DRY/evalorphan exists, leaves a worker in its group that ignores SIGTERM
# and exits 0 itself (a pool worker outliving its parent).
echo "$(cat "$FAKE_NOW") eval $*" >> "$DRY/calls.log"
[ -f "$DRY/evalhang" ] && { trap '' TERM; while :; do sleep 0.2; done; }
[ -f "$DRY/evalorphan" ] && { ( trap '' TERM; while :; do sleep 0.2; done ) & echo $! > "$DRY/orphan.pid"; exit 0; }
[ ! -f "$DRY/evalfail" ]
