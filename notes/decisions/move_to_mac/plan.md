# Move balatro_rl to the Mac

The Mac becomes the only balatro_rl development and compute host. Linux stays online for all other projects. Keep both v3 histories and the data below.
The owner excluded Round 32 through Round 34 files still outstanding after the concurrent disk cleanup.
Keep earlier arrivals. The frozen policy and scripted decisions from those experiments are outside the v3 training plan.
The v3 build plan keeps AO1 joker reordering as its one scripted exception.
Use the Mac home at `~/personal_projects/balatro_rl`. All times below are SGT on 13 December 2026.

## Authority and decisions

The owner asked for the copy now and retirement by 10:00, and expressly approved deleting old Linux worktrees after verification.
Training continues until 10:40 with a 10:50 backstop. No migration step may enter the live Mac job, change the home branch,
run a build or test there before 11:00, or start training or evaluation. The run team can pause the copy.
The final scope is balatro_rl only. Keep the entire Linux backup and all other projects.
Keep the Linux service available during cutover. No host shutdown, shared cache purge or T3 shutdown.

## Sequence and evidence

1. [x] [Rescue the Linux branches](pushed_from_linux.md). Compare origin's actual tips. Keep the shared branches unchanged.
   Keep T3 checkpoints local and preserve the local repository. The nightly team pushes its later heartbeats.
2. [x] Copy the home data and the two smaller backup directories first. Then copy all untracked and ignored worktree data,
   including the surviving nested review and old diagnostics. Apply the Round 32–34 exclusion above. Include model evidence outside the home.
   Use `transfer.py inventory` to expand directory records from `git ls-files --others -z`. Walk the 882 synthetic G5 repositories without their Git internals. Inspect detached checkouts separately.
   Skip Git internals, environments, build caches, compiled Python caches and the active migration's own notes.
   Record symlink targets separately without following them. Count file contents in decimal GB.
3. [x] Use one `rsync -ptR --ignore-existing --files-from=LIST --rsync-path='nice -n 19 rsync'` over SSH
   from the Linux user home to a new private Mac directory,
   `~/personal_projects/balatro_rl/archive/from_linux_2026-12-13/`. Retain paths relative to the Linux home.
   Never delete, replace, sync a directory recursively, create a bundle or copy a Python environment.
   Resume interrupted batches with explicit missing lists. A conflicting existing file blocks that path.
4. [x] Check each file in `~/balatro_backup/from_mac` by content against Mac originals, archived files and prior backups.
   Use size to narrow candidates, then require equal SHA-256. Include the November lists and check `linux_only.sha256` on the Mac.
   Copy missing payloads only. Exclude Git metadata, caches and the legacy bundle from transfer. Record any gaps.
   Keep all of ~/balatro_backup/ as the owner requested.
5. [x] Read each transferred file on the Mac and on Linux. Require the same relative path, byte count and SHA-256.
   Commit `copy_manifest.tsv.gz` with path, bytes, sha256 and ok, plus a summary of omitted files and links.
   Recheck source paths and Git status before any cleanup. A new, changed or unreadable file blocks its checkout.
6. [x] On the Mac, fetch the pushed branches without switching the home checkout. Check tips against GitHub.
   Preserve the Mac's existing environments. Its v3 native module points into the job tree. Keep that tree in place.
   Open the existing Mac home in Mac T3. Choose a v3 branch there after the run ends. Never merge divergent build and run histories implicitly.
   No change to training code is planned. Run the minimum relevant tests after 11:00 if code paths change.
7. [x] Publish a new site snapshot from the Mac repository's verified origin/main under a new directory in the Mac home.
   The existing Mac dashboard and notebook are older. Serve just the seven HTML files on a free tailnet-only port.
   Prefer direct Tailscale Serve. If unavailable, use a loopback Python listener supervised by a user LaunchAgent.
   Compare all seven HTTP bodies through the tailnet against live Linux file hashes. Preserve unrelated routes and public Funnel settings.
   Keep the Linux endpoint if verification fails or the owner has not approved its removal.
8. [x] After independent plan review and transfer verification, remove eligible old T3 checkouts only.
   [The consolidated list](linux_paths.tsv) gives exact absolute paths, inclusive allocated bytes and required evidence.
   Recheck each checkout below. Record every removal and refusal in `deleted.md`. Measure actual freed space separately.
9. [x] Report the copy and cleanup to the owner and notify the run team. Keep T3 online.
   Add the existing home from the local Mac T3 application for future balatro_rl threads.
   Confirm the project root. Existing Linux sessions finish where they started.
   Keep the Linux T3 server, its history and settings, MLA and all other projects in place.

## How to read the removal list

All rows are candidates. No row is cleared merely by its size. Nested entries count once in any total.
The three protected paths are the v3-build, v3-night1-run and move-to-mac rows. Also hold the home and external scratch.
Apply the history check to every worktree and branch. Keep shared or unverified paths.

| Check | Required proof |
|---|---|
| git | Fetch, compare live heads and check `git branch -r --contains HEAD`. Require durable main, upgrade or a confirmed handoff beyond the checkout's own branch. Preserve branches without that proof. |
| files | Match payloads on the Mac by SHA-256, preserve links as metadata and explain every exclusion. Check the historical lists before removing models or raw data. |
| wip | Match the rescue tree against every saved non-cache edit. Verify ignored and untracked files before using any dirty-checkout exception. |
| quiet | No owning active thread, open file, process cwd, scheduled task, timer or unit. Recheck `lsof +D` immediately. Confirm settled ownership. |
| children | Deal with nested worktrees first. Never remove a parent containing a held child. |
| history | Preserve private refs, tag, reflogs and any unique objects and source. Keep the shared Git directory until all dependants leave. |
| site | Verify the replacement and approve the exact Linux service, backup file, enablement link and 8080 mapping separately. |
| independent | Verify another device or storage provider before retiring the Linux backup. A second directory on the Mac shares the same disk. |
| ownership, rebuild | Confirm exclusive project use and no linked consumers. Record rebuild inputs for disposable Linux environments and targets. Leave mixed or uncertain paths alone. |

Prefer T3's worktree removal where available. Otherwise use `git worktree remove` after the checks.
Use force only under the owner's verified-untracked-data exception, never for a lock, live job or missing commit.
Use `git branch -d` only for a retired local work branch. Stop on refusal. Never delete durable or remote branches.
Prune only verified stale registrations after a dry run. No blanket removal of other directories.
The main checkout includes tracked logs and a live service. Any later data removal there needs a file-level list.

## Final scope and reviews

The owner chose Mac T3 for all future project work and kept Linux for the other projects and all backups.
Keep the Linux home until the three protected threads finish. Remove only verified project material.
The earlier site fallback applies until the Mac pages pass the tailnet check.
Use [the push report](pushed_from_linux.md) for Opus 5.5's history blocker and its resolution.
Sol reviewed only the verifier at the owner's request. It now rejects parent links, excludes the bundle,
and includes 1,322 nested scratch files. Compare against the verified transfer when deciding which backups are missing.
Run Mac hash scans with nice 19, exclude the live job and use background I/O priority for read-back.

## Back up future v3 models

On the Mac, select the finals, recovery checkpoints, manifests and raw results named by that night's retention record.
Write one explicit list of relative regular files below the Mac home. Keep the list and SHA-256 file in
`notes/decisions/disk/backup/v3/<batch>/`. Check that no path is absolute or traverses a link.
Use the Mac SSH alias `devbox` for lostcase. Create a fresh destination per batch. Run from the Mac home.
The commands below assume the reviewed list is in the shell variable LIST as an absolute file name and BATCH is unique.

```bash
set -euo pipefail
cd "$HOME"
out="balatro_backup/from_mac/v3/$BATCH"
ssh devbox "umask 077 && mkdir -p balatro_backup/from_mac/v3 && mkdir '$out'"
while IFS= read -r file; do shasum -a 256 -- "$file"; done < "$LIST" > "$LIST.sha256"
rsync -ptR --ignore-existing --files-from="$LIST" ./ "devbox:$out/"
ssh devbox "cd '$out' && sha256sum -c --quiet -" < "$LIST.sha256"
```

Commit the lists after successful verification. Retry an interrupted batch against the same directory with
the same list, skipping directory creation. Never overwrite a mismatched file. Preserve the Mac originals.

## Handoff

The [manifest](copy_manifest.tsv.gz) covers archive arrivals. [Content matches](content_matches.tsv.gz)
covers existing Mac originals and Linux backup paths. The owner kept all of the Linux backup.
[Removals](deleted.md) distinguishes the separate disk cleanup from migration actions.
Follow [final Linux cleanup](final_linux_cleanup.md) after the three remaining threads have finished.
The Mac's T3 must add the project locally. Its linked environment refused remote registration.
