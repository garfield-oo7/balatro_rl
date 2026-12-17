#!/bin/bash
# Dry-run stand-in for smoke.sh: logs the call; exits 1 when $DRY/smokefail exists, else writes logs/smoke.PASS for
# the fake build identity ($DRY/ident), as the real smoke does for the job copy's head and module.
echo "$(cat "$FAKE_NOW") smoke" >> "$DRY/calls.log"
[ -f "$DRY/smokefail" ] && { echo "SMOKE FAIL (dry)"; exit 1; }
{ cat "$DRY/ident"; echo "dry_smoke $(date -u +%FT%TZ)"; } > logs/smoke.PASS
