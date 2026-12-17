#!/bin/bash
# Dry-run stand-in for ao_check.py: logs its arguments; exits 1 when $DRY/aofail exists.
echo "$(cat "$FAKE_NOW") aocheck $*" >> "$DRY/calls.log"
[ ! -f "$DRY/aofail" ]
