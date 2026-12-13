# Close the Linux checkout from Mac T3

Run this in the existing Mac T3 project at `/Users/garfield007/personal_projects/balatro_rl`.
Use the first idle window after training and evaluation. Wait for Linux T3 to mark the migration
thread settled and for its shell to release the checkout. Day one and the build have settled.
The Mac coordinator relayed approval for the day-one checkout including its nested Jackdaw
checkout, day-one test scratch and the remaining six checkout paths. Recheck all guards.
The Mac diagnostics decision stays with that coordinator. Do not enter or modify the live job trees.

Use `git show origin/move-to-mac:notes/decisions/move_to_mac/final_linux_cleanup.md` without changing
the Mac home branch. The Mac alias `devbox` points to lostcase. Keep the Linux T3 app, history, all
other projects, Steam and **all** of `/home/lostcase/balatro_backup`. Never remove the Linux T3 project
through a command that deletes its sessions.

## Exact closing paths

Sizes at inventory are in [linux_paths.tsv](linux_paths.tsv). Remeasure before acting.
The home includes its detached Round 32 gate. The detached base is under a separate scratch directory.

| Linux path | Reason to hold until close |
|---|---|
| `/home/lostcase/.t3/worktrees/balatro_rl/v3-day1-ae2dfdea9bf2eaed` | Approved with native/third_party/jackdaw, recheck the nested source |
| `/home/lostcase/.t3/worktrees/balatro_rl/v3-build-10547085191444df` | Build handoff, native module and environment link |
| `/home/lostcase/.t3/worktrees/balatro_rl/move-to-mac-bfb21a49c1a88de6` | This handoff and manifests |
| `/home/lostcase/personal_projects/balatro_rl/jobs/round32/gate` | Detached checkout at fcb3e1c6 |
| `/tmp/claude-1000/-home-lostcase--t3-worktrees-balatro-rl-t3-c84feb54-3c9a651cfe703750/3f1e5310-4925-49ab-855a-ac5c851439ab/scratchpad/basewt` | Detached checkout at c9893ee7 |
| `/home/lostcase/personal_projects/balatro_rl` | All worktrees share its Git directory. Remove last. |

## Required checks

1. Verify in Linux T3 that all remaining owners have settled, no remaining task is running or scheduled for these paths,
   and no other thread is using the repository. Check user units, timers, cron and running processes again.
   Confirm that no service or Tailscale route still depends on this checkout.
2. Check the exact paths with the owner before removal outside the approved worktrees.
   Review all differences from [the original inventory](worktrees.tsv), including ignored files, links,
   nested repositories, Git hooks and `.git` metadata. Preserve new work first. Stop on new, unreadable or changed data.
   Use the original backup lists in `notes/decisions/disk/backup`. Never remove an entry from the backup itself.
3. Use the Mac block below in Bash. It only reads Linux and adds private refs on the Mac. Use a fresh namespace every time.
   Keep the directory it prints. It contains the evidence for the second block. Run both from the same Mac shell.
   If a status or hash changes between blocks, repeat the checks. The Mac must have enough space and be idle. Record the Linux backup check from the same Mac shell.
   Do not change the Mac branch or push the private refs to GitHub.

```bash
set -euo pipefail
cd "$HOME/personal_projects/balatro_rl"
mkdir -p "$HOME/.cache"
audit=$(mktemp -d "$HOME/.cache/balatro-audit.XXXXXXXX")
echo "$audit"
ns=refs/linux-archive/$(basename "$audit")
repo=devbox:personal_projects/balatro_rl
git fetch --no-tags origin 'refs/heads/*:refs/remotes/origin/*'
git fetch --no-tags "$repo" "refs/*:$ns/*"
ssh devbox 'cd personal_projects/balatro_rl && git for-each-ref --format="%(objectname) %(refname)"' > "$audit/linux"
git for-each-ref --format='%(objectname) %(refname)' "$ns/" | sed "s| $ns/| refs/|" > "$audit/mac"
cmp "$audit/linux" "$audit/mac"
test "$(git rev-parse "$ns/heads/move-to-mac")" = "$(git rev-parse origin/move-to-mac)"
test "$(git rev-parse refs/linux-archive/20261213/jackdaw-cb107f4)" = cb107f4d17a10c8e098233678f9c6dae4c020a44
for name in transfer.py copy_manifest.tsv.gz symlinks.tsv.gz; do
  git show "origin/move-to-mac:notes/decisions/move_to_mac/$name" > "$audit/$name"
done
gzip -dc "$audit/copy_manifest.tsv.gz" | tail -n +2 | cut -f1-3 > "$audit/expected"
cut -f1 "$audit/expected" | nice -n 19 python3 -B "$audit/transfer.py" arrival > "$audit/actual"
cmp "$audit/expected" "$audit/actual"
ssh devbox 'cd personal_projects/balatro_rl && git worktree list --porcelain && git stash list'
batch=v3_0_30M_20261213
prefix="origin/v3-night2:notes/decisions/disk/backup/v3/$batch"
git show "$prefix/files.sha256" > "$audit/backup.sha256"
git show "$prefix/files.list" > "$audit/backup.list"
cut -c67- "$audit/backup.sha256" | cmp - "$audit/backup.list"
test "$(wc -l < "$audit/backup.list")" -eq 49
test "$(shasum -a 256 < "$audit/backup.sha256" | cut -d' ' -f1)" = 9a6edbad52ba5b7845792ffee3d6fc7805975c0a52e4968df03bf8bf3f028e24
ssh devbox "cd balatro_backup/from_mac/v3/$batch && sha256sum --strict -c -" < "$audit/backup.sha256" > "$audit/backup.result"
test "$(grep -c 'OK$' "$audit/backup.result")" -eq 49
```

If refs differ, inspect the difference before continuing. A private Git ref that upload-pack hides
needs separate preservation. The owner must choose a handoff branch if an active branch is still unique
and the standard merge check has no second durable branch. Never make a merge solely to pass that check.

## Linux removal block

After the checks above, set `CLOSE_APPROVED=yes` in the same Mac Bash shell only for the reviewed list.
Set `DAY1_JACKDAW_APPROVED=yes` only after approval for the nested checkout.
The script checks untracked payloads against the verified manifest and refuses new ones.
Before proceeding, confirm the durable handoff for each branch. A local branch without a configured
upstream can fail the merge check against Linux main. In that case stop and inspect it. Never force deletion.
It assumes only the six checkouts listed above remain. Stop on any refusal, including `git branch -d`.
The last step requires the Linux site to be retired first. Save the output and commit the actual removals
to `deleted.md` on the Mac's move-to-mac branch. Never force a worktree removal.

```bash
test "${CLOSE_APPROVED:-no}" = yes
test "${DAY1_JACKDAW_APPROVED:-no}" = yes
ssh devbox 'cd personal_projects/balatro_rl && git for-each-ref --format="%(objectname) %(refname)"' > "$audit/final"
cmp "$audit/linux" "$audit/final"
ssh devbox 'bash -se' <<'LINUX' | tee "$audit/removed"
set -euo pipefail
export TMPDIR="$HOME/.cache" GIT_OPTIONAL_LOCKS=0
test "$HOME" = /home/lostcase
test "$(hostname -s)" = lostcase
test "$(TZ=Asia/Singapore date +%Y%m%d%H%M)" -ge 202612131100
cd "$HOME"
home="$HOME/personal_projects/balatro_rl"
top="$HOME/.t3/worktrees/balatro_rl"
move="$top/move-to-mac-bfb21a49c1a88de6"
build="$top/v3-build-10547085191444df"
day="$top/v3-day1-ae2dfdea9bf2eaed"
gate="$home/jobs/round32/gate"
base=/tmp/claude-1000/-home-lostcase--t3-worktrees-balatro-rl-t3-c84feb54-3c9a651cfe703750/3f1e5310-4925-49ab-855a-ac5c851439ab/scratchpad/basewt
paths=("$base" "$gate" "$build" "$day" "$move" "$home")
check_idle() {
  local rc=0 msg
  msg=$(lsof -nP +D "$1" 2>&1) || rc=$?
  test "$rc" = 1 && test -z "$msg" || { echo "$msg"; exit 1; }
}
test ! -e "$HOME/.config/systemd/user/balatro-site.service"
test -z "$(git -C "$home" worktree list --porcelain | grep -E '^(locked|prunable)' || true)"
test "$(git -C "$home" worktree list --porcelain | grep -c '^worktree ')" = 6
test -z "$(git -C "$home" stash list)"
test "$(git -C "$home" rev-parse HEAD)" = "$(git -C "$home" rev-parse origin/linux-rescue/main)"
test "$(git -C "$home" rev-list --count --branches --not --remotes=origin)" = 0
status=$(mktemp "$TMPDIR/balatro-close-status.XXXXXXXX")
for dir in "${paths[@]}"; do
  test "$(realpath "$dir")" = "$dir"
  test "$(git -C "$dir" rev-parse --show-toplevel)" = "$dir"
  test -z "$(findmnt -rn -o TARGET | grep -F -- "$dir/" || true)"
  git -C "$dir" status --porcelain --untracked-files=all > "$status"
  test ! -s "$status"
  check_idle "$dir"
  du -sB1 "$dir"
  git -C "$dir" rev-parse HEAD
done
test "$(git -C "$base" rev-parse HEAD)" = c9893ee789e34810006bec312664d945a6f62019
test "$(git -C "$gate" rev-parse HEAD)" = fcb3e1c641f568fb9e15cabae356d9a150dff2c9
test "$(git -C "$home" branch --show-current)" = main
for pair in "$build v3-build" "$day v3-day1" "$move move-to-mac"; do
  dir=${pair% *}
  branch=${pair##* }
  test "$(git -C "$dir" branch --show-current)" = "$branch"
  test "$(git -C "$dir" rev-parse --abbrev-ref --symbolic-full-name '@{upstream}')" = "origin/$branch"
  remote=$(git -C "$dir" ls-remote origin "refs/heads/$branch" | cut -f1)
  test -n "$remote"
  test "$remote" = "$(git -C "$dir" rev-parse "origin/$branch")"
  git -C "$dir" merge-base --is-ancestor HEAD "$remote"
  if test "$dir" = "$move"; then
    test "$(git -C "$dir" rev-parse HEAD)" = "$remote"
  else
    git -C "$dir" merge-base --is-ancestor HEAD origin/main
  fi
done
for dir in "$base" "$gate"; do
  git -C "$dir" merge-base --is-ancestor HEAD origin/main
done
for jd in "$build/native/third_party/jackdaw" "$day/native/third_party/jackdaw"; do
  test "$(realpath "$jd")" = "$jd"
  test "$(git -C "$jd" rev-parse --show-toplevel)" = "$jd"
  test "$(git -C "$jd" rev-parse HEAD)" = cb107f4d17a10c8e098233678f9c6dae4c020a44
  git -C "$jd" status --porcelain --ignored > "$status"
  test ! -s "$status"
  test "$(git -C "$jd" rev-list --count HEAD --branches --not --remotes)" = 0
done
python3 -B - "$move/notes/decisions/move_to_mac" "${paths[@]}" <<'PY'
import gzip, os, sys
from pathlib import Path
docs = Path(sys.argv[1])
sys.path.insert(0, str(docs))
from transfer import digest
def rows(name):
    with gzip.open(docs/name, 'rt') as f:
        for line in f:
            yield line.rstrip('\n').split('\t')
expected = {p: (int(n), h) for p,n,h,ok in rows('copy_manifest.tsv.gz') if ok=='1'}
links = {p: dest for _,p,dest in rows('symlinks.tsv.gz')}
import subprocess
for root in map(Path,sys.argv[2:]):
    tracked = set(subprocess.check_output(['git','-C',root,'ls-files','-z']).decode().split('\0'))
    def fail(error): raise error
    for folder, dirs, files in os.walk(root, onerror=fail):
        for entry in dirs[:] + files:
            file=Path(folder)/entry
            rel=str(file.relative_to(root))
            if rel in tracked: continue
            if file.is_relative_to(Path.home()): key=str(file.relative_to(Path.home()))
            else: key=str(file.relative_to('/'))
            if file.is_symlink():
                if rel=='.venvs' and file.resolve()==Path.home()/'.cache/jdvenvs': continue
                if links.get(key)!=os.readlink(file): raise SystemExit(key)
                continue
            if entry=='.git' or (root==Path(sys.argv[4]) and rel=='native/target') or (root in map(Path,sys.argv[4:6]) and rel=='native/third_party/jackdaw') or (root==Path(sys.argv[-1]) and rel=='jobs/round32/gate') or entry in ('__pycache__','.pytest_cache'):
                if entry in dirs: dirs.remove(entry)
                continue
            if entry in dirs or entry.endswith('.pyc'): continue
            if expected.get(key)!=(file.stat().st_size,digest(file)): raise SystemExit(key)
PY
for dir in "${paths[@]}"; do check_idle "$dir"; done
for dir in "$base" "$gate" "$build" "$day" "$move"; do
  check_idle "$dir"
  b=$(git -C "$dir" branch --show-current)
  git -C "$home" worktree remove "$dir"
  echo "Removed $dir"
  if test -n "$b"; then git -C "$home" branch -d "$b"; fi
done
prune=$(git -C "$home" worktree prune --dry-run --verbose 2>&1)
test -z "$prune"
git -C "$home" worktree prune
test "$(git -C "$home" worktree list --porcelain | grep -c '^worktree ')" = 1
check_idle "$home"
git -C "$home" status --porcelain --untracked-files=all > "$status"
test ! -s "$status"
test "$home" = /home/lostcase/personal_projects/balatro_rl
rm -r --one-file-system -- "$home"
echo "Removed $home"
LINUX
```

## Paths outside checkout closure

[The inventory](linux_paths.tsv) also names the environment store, build caches, scratch and old source copies.
Leave shared consumers in place. Recheck links into `~/.cache/jdvenvs` after removing every linked checkout.
Rebuild Linux environments from the project recipes only if needed. Never copy them to the Mac.
The migration scratch directory is `/home/lostcase/.cache/balatro-move-20261213`.
Keep it until all discrepancies and receipts have been reviewed. Do not remove shared cache roots, agent histories
or the unrelated video analysis. Use [the backup procedure](plan.md#back-up-future-v3-models) from the Mac.
