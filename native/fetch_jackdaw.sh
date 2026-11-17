#!/bin/bash
# Make native/third_party/jackdaw: a clone of jackdaw at cb107f4 (v0.2.3 + score API 597d581 + pyproject label),
# the crate revision the balatro_native crate is built against. Refuses any other sha. Never edits the source.
#
# Usage: native/fetch_jackdaw.sh SOURCE
#   SOURCE: a jackdaw git checkout or bare repo (e.g. ~/jru/native_obs/jackdaw-src on the Mac,
#           ~/personal_projects/jackdaw-wt/score-api-023 on Linux, read-only), or a git bundle (*.bundle).
# The source is only read (git clone --no-hardlinks); nothing is written into it.
set -euo pipefail
SHA=cb107f4d17a10c8e098233678f9c6dae4c020a44
src="${1:?usage: fetch_jackdaw.sh SOURCE (jackdaw checkout or .bundle)}"
here="$(cd "$(dirname "$0")" && pwd)"
dst="$here/third_party/jackdaw"

if [ -d "$dst/.git" ]; then
  have="$(git -C "$dst" rev-parse HEAD)"
  if [ "$have" = "$SHA" ] && [ -z "$(git -C "$dst" status --porcelain)" ]; then
    echo "third_party/jackdaw already at $SHA (clean)"; exit 0
  fi
  echo "third_party/jackdaw is at $have or dirty; refusing to touch it. Remove $dst and rerun." >&2; exit 1
fi

mkdir -p "$here/third_party"
git clone --quiet --no-hardlinks --no-checkout "$src" "$dst"
git -C "$dst" -c advice.detachedHead=false checkout --quiet "$SHA"
have="$(git -C "$dst" rev-parse HEAD)"
if [ "$have" != "$SHA" ]; then
  echo "checked out $have, expected $SHA; removing" >&2; rm -rf "$dst"; exit 1
fi
echo "third_party/jackdaw at $SHA"
