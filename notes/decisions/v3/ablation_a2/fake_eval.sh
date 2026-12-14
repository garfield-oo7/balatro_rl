#!/bin/bash
# Dry-run stand-in for v3_eval.py: logs its arguments.
echo "$(cat "$FAKE_NOW") eval $*" >> "$DRY/calls.log"
