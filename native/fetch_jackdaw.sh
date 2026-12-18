#!/bin/bash
# Make native/third_party/jackdaw: a clone of our jackdaw fork at 02635fb9 (garfield-oo7/jackdaw-balatro
# branch perf/v1.3.0-turbo: upstream v1.3.0 8a26e59a + bit-exact performance patches P1–P11), the crate revision
# the balatro_native crate is built against. Refuses any other sha. Never edits the source.
#
# Usage: native/fetch_jackdaw.sh SOURCE
#   SOURCE: a jackdaw git checkout, remote URL (e.g. https://github.com/garfield-oo7/jackdaw-balatro.git),
#           read-only bare repo, or git bundle (*.bundle), e.g.
#           ~/personal_projects/balatro_rl/archive/upstream_jackdaw/jackdaw_v1.3.0_turbo_02635fb9.bundle.
#   Upstream unpatched v1.3.0 (8a26e59a) is in archive/upstream_jackdaw/jackdaw_v1.3.0_8a26e59a.bundle.
#   The 0.2.3 revision (cb107f4) is in archive/jru/native_obs/jd_cb107f4.bundle, for older checkouts.
# The source is only read (git clone --no-hardlinks); nothing is written into it.
set -euo pipefail
SHA=02635fb9654c23359ad422b77a8da5937c4f622d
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
