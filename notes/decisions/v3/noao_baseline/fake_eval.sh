#!/bin/bash
# Dry-run stand-in for v3_eval.py: logs its arguments; exits 1 when $DRY/evalfail exists; when $DRY/evalhang exists,
# runs until SIGKILL (ignores SIGTERM).
echo "$(cat "$FAKE_NOW") eval $*" >> "$DRY/calls.log"
[ -f "$DRY/evalhang" ] && { trap '' TERM; while :; do sleep 0.2; done; }
[ ! -f "$DRY/evalfail" ]
