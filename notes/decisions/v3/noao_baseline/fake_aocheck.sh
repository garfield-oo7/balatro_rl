#!/bin/bash
# Dry-run stand-in for ao_check.py: logs its arguments; exits 1 when $DRY/aofail exists, or on a curve output when
# $DRY/aofail_curves exists.
echo "$(cat "$FAKE_NOW") aocheck $*" >> "$DRY/calls.log"
[ -f "$DRY/aofail_curves" ] && echo "$*" | grep -q curves && exit 1
[ ! -f "$DRY/aofail" ]
