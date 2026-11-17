#!/bin/bash
# shop20 section 6 board facts: one core, stdlib python, reads recorded files only (no games).
# Run from the scratch clone root: bash notes/decisions/rust_port/shop20/board/run.sh
cd "$(dirname "$0")/../../../../.." || exit 1
OUT=notes/decisions/rust_port/shop20/board/out
mkdir -p "$OUT"
echo "START $(date -u +%FT%TZ) $(git rev-parse --short HEAD)" > "$OUT/status.txt"
"$HOME/.local/bin/python3.13" -I scripts/shop20_board_facts.py --out "$OUT" > "$OUT/log.txt" 2>&1
rc=$?
echo "EXIT $rc $(date -u +%FT%TZ)" >> "$OUT/status.txt"
