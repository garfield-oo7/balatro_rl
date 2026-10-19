#!/usr/bin/env bash
# Move the git-ignored artefacts between the MacBook and the Linux box, in either direction.
#
# Code, data CSVs, notes, pages and this script travel through git (commit, push, pull). This moves what
# git ignores and the project still needs on the other machine:
#   runs/            models, checkpoints, TensorBoard logs, manifests (tests load run06_s1, run07_s1 and run08 models)
#   logs/ runs_*.log training and panel logs the decision trails cite
#   .claude/skills/  the project skills AGENTS.md routes to (git-ignored with the rest of .claude/)
# Never the virtual environment: .balatro/ is built per machine (arm64 wheels on the Mac, x86_64 here;
# README "Python environment"). Never __pycache__.
#
# Usage:
#   scripts/sync_machines.sh pull user@host[:/path/to/balatro_rl]     # the other machine -> this one
#   scripts/sync_machines.sh push user@host[:/path/to/balatro_rl]     # this one -> the other machine
#   scripts/sync_machines.sh push /mnt/some/dir                      # a local directory or mounted drive
# Dry run by default (prints what would move). Add --go to transfer.
# Safety: rsync --archive keeps timestamps, --update never replaces a file that is newer on the receiving
# side, and nothing is ever deleted; a run folder that exists on both sides is merged file by file. If the
# same run was trained on both machines under one name, rename one first: the copy with the later mtime wins.
set -euo pipefail

here="$(cd "$(dirname "$0")/.." && pwd)"
mode="${1:-}"; target="${2:-}"; go="${3:-}"
if [[ -z "$mode" || -z "$target" || ! "$mode" =~ ^(push|pull)$ ]]; then
  sed -n '2,20p' "$0"; exit 2
fi
if [[ "$target" == *@* && "$target" != *:* ]]; then
  target="$target:personal_projects/balatro_rl"          # default project path on either machine's home
fi
[[ "$target" == *:* ]] || target="${target%/}"
flags=(--archive --update --human-readable --info=stats1,progress2 --exclude='__pycache__/' --exclude='.DS_Store' --exclude='.balatro/')
[[ "$go" == "--go" ]] || flags+=(--dry-run)
items=(runs logs .claude/skills)
for f in "$here"/runs_*.log; do [[ -e "$f" ]] && items+=("$(basename "$f")"); done
echo "mode=$mode target=$target $([[ "$go" == "--go" ]] && echo TRANSFER || echo DRY-RUN)"
for item in "${items[@]}"; do
  if [[ "$mode" == push ]]; then
    [[ -e "$here/$item" ]] || continue
    rsync "${flags[@]}" --relative "$here/./$item" "$target/"
  else
    rsync "${flags[@]}" --relative "$target/./$item" "$here/" 2>/dev/null || echo "  (nothing at $target/$item)"
  fi
done
[[ "$go" == "--go" ]] || echo "dry run only; add --go to transfer"
