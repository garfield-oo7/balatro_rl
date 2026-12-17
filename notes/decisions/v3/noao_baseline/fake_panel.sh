#!/bin/bash
# Dry-run stand-in for scripts/panel_valid.py: logs its arguments; exits 1 when $DRY/panelfail exists.
echo "$(cat "$FAKE_NOW") panel $*" >> "$DRY/calls.log"
[ ! -f "$DRY/panelfail" ]
