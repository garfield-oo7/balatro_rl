#!/bin/bash
# Dry-run stand-in for v3_eval.py: logs its arguments; exits 1 when $DRY/evalfail exists.
echo "$(cat "$FAKE_NOW") eval $*" >> "$DRY/calls.log"
[ ! -f "$DRY/evalfail" ]
