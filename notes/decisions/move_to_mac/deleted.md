# Linux removals on 13 December 2026

## Worktrees removed by the separate disk cleanup

The disk-cleanup thread removed 17 old worktrees while the transfer was in progress.
Their initial allocation was 79,676,059,648 bytes, counting the detached checkout inside Round 32 once.
This is a sum of pre-removal directory sizes, not a measurement of newly free space.
The rows include that nested checkout for traceability. The other thread retained all 17 local branches.
I checked each head against live origin tips with `git merge-base --is-ancestor`.
The last column names a GitHub branch that contains the commit. It does not certify ignored files.

The first nine removals included a 2,117-byte Round 33 log. I reconstructed it from prior output
and matched its pre-removal hash. The owner excluded outstanding Round 32–34 material before its transfer.
The other eight included Round 32's jobs and Shop 26 run files. The owner authorized those removals directly
in the disk thread. They happened before all files were sent. Rsync reported vanished files in batch 003.
The [rescue commits](pushed_from_linux.md) already protected the non-cache untracked work in Round 32,
its nested checkout and Round 34. The initial inventory found no tracked modifications there.

| Absolute Linux path | Allocated bytes | Local branch | Commit | Contains it on origin |
|---|---:|---|---|---|
| `/home/lostcase/.t3/worktrees/balatro_rl/ops-audit-8a63535f536bc562` | 4367077376 | `ops-audit` | `76f9fa4417eacf156fd009639ce0e0a3bdff16f3` | `ops-audit` |
| `/home/lostcase/.t3/worktrees/balatro_rl/round27-3466b1b82d9e99a6` | 4066414592 | `round27` | `3e7d1ff22b39c9544d8025bb44414606e86cbc20` | `round27` |
| `/home/lostcase/.t3/worktrees/balatro_rl/round28-f1bec53789dd735e` | 4278550528 | `round28` | `05d20d2e5a40693842f8bca38f62486ae69d2213` | `round28` |
| `/home/lostcase/.t3/worktrees/balatro_rl/round32` | 22260944896 | `round32` | `4c57967f6bf4a9f6951cef8ce31a82ccc1055e65` | `round32` |
| `/home/lostcase/.t3/worktrees/balatro_rl/round32-r3` | 4399185920 | `t3/round32-p1fix` | `b8e9c7d2112fe53abf7ec2b81aaf3e38cb449ef4` | `t3/round32-p1fix` |
| `/home/lostcase/.t3/worktrees/balatro_rl/round32/jobs/p2s2a_cr_sol3/tree` | 4375855104 | `detached` | `b50b576b54444c347739c5a628a385d41f71883c` | `main` |
| `/home/lostcase/.t3/worktrees/balatro_rl/round33-1f71c1ca1ad317c3` | 720818176 | `round33` | `548855dd0361addfa51476f519ae1d22ed4f0fea` | `round33` |
| `/home/lostcase/.t3/worktrees/balatro_rl/round34-698c39afa3637f3f` | 686948352 | `round34` | `3583602e4aabb487e37bac4315513544407755f5` | `round34` |
| `/home/lostcase/.t3/worktrees/balatro_rl/round34-run-eeca4975bd35d0ac` | 741220352 | `round34-run` | `cb4b2bc2745a02cd519cc78eca36fb9dd60d5913` | `round34-run` |
| `/home/lostcase/.t3/worktrees/balatro_rl/shop26-run-39e6316809111123` | 4366999552 | `shop26-run` | `b3d53168f140cbed1b59a8bf7485caf1bf4f888d` | `main` |
| `/home/lostcase/.t3/worktrees/balatro_rl/shop26-stageC-build-f87d13dd86fccff2` | 4696027136 | `shop26-stageC-build` | `072b924d3839db289c764960821f98a9912129a9` | `shop26-stageC-build` |
| `/home/lostcase/.t3/worktrees/balatro_rl/shop26-stageC-f8e822f7e1c468e4` | 4367589376 | `shop26-stageC` | `d8af37cdc12ed69a2f7e7d5d44d75f8f97fefe48` | `main` |
| `/home/lostcase/.t3/worktrees/balatro_rl/shop26c-log` | 4572712960 | `jackdaw-rust-upgrade` | `108cb135e8bc27e94b9a6df29ebbff187856e1bd` | `jackdaw-rust-upgrade` |
| `/home/lostcase/.t3/worktrees/balatro_rl/shop26c-run` | 6101241856 | `shop26c-run` | `0fef4ece2bba76a903288b2ad90c32fb99555f09` | `shop26-stageC-build` |
| `/home/lostcase/.t3/worktrees/balatro_rl/t3-7b5c985d-50fade9b2edbcbe6` | 4406181888 | `t3/round32-fix-c` | `8a156e3aa1499be22a4eb7ff197feacf42f96190` | `t3/round32-fix-c` |
| `/home/lostcase/.t3/worktrees/balatro_rl/t3-f49540f9-62bd2a470544f1f5` | 4367998976 | `t3/round32-analysis` | `32f35a36f28107024914b821f08c16ee1aa93c00` | `t3/round32-analysis` |
| `/home/lostcase/.t3/worktrees/balatro_rl/t3-ops-rules-e7a9e8803433942d` | 4577902592 | `t3/ops-rules` | `a8f4e2179339986a08ab3a2a7ac7225c662df18f` | `t3/ops-rules` |
| `/home/lostcase/.t3/worktrees/balatro_rl/t3-round33-csv-gz-6ea92ec0eefc6975` | 698245120 | `t3/round33-csv-gz` | `04d1a4998ee1b47decf0e4c278ac49140d7277b7` | `t3/round33-csv-gz` |

## Seven settled V3 workers, 06:18 SGT

I removed these worktrees (5,879,500,800 allocated bytes before removal) with `git worktree remove`,
then removed each local branch with `git branch -d`. No force. Git warned that the upstream contained each
commit while the migration branch did not. Both origin/v3-build and origin/v3-night1-run also contained every head.
The same-name remote branches remain. Dry-run prune found no stale registrations. After prune, all 3,661
pre-removal T3 refs still had the same IDs.

Each owner was settled. I checked `lsof +D`, timers, units, cron and T3 tasks.
Each checkout was clean. The ignored Linux modules passed the [manifest](copy_manifest.tsv.gz).
The native dependency checkouts were clean at cb107f4, copied privately via Git to the Mac.
The rest were environment links or rebuildable caches. Shared environment targets remain intact.

| Absolute Linux path | Allocated bytes | Local branch | Commit |
|---|---:|---|---|
| `/home/lostcase/.t3/worktrees/balatro_rl/t3-0668372e-3c73874a0d602125` | 737902592 | `t3/build-v3-s3-reward-cap` | `b0a6a9e33c3ca05fdb2635cff159c6ac8bbc4d89` |
| `/home/lostcase/.t3/worktrees/balatro_rl/t3-1bc96934-a363df86c8bea87f` | 976359424 | `t3/v3-ao1-evaluation` | `7a38f32f34b2609c8d97dbc86d5fe5eb751c7539` |
| `/home/lostcase/.t3/worktrees/balatro_rl/t3-41484db9-03b651514c52dc7b` | 736296960 | `t3/build-v3-actions-shop-rows` | `a2fdb85a3e0e8786d101b8681ee6d8340ece6c4c` |
| `/home/lostcase/.t3/worktrees/balatro_rl/t3-7cedaa41-50ab60304383bf82` | 736272384 | `t3/v3-observation-public-info-fixes` | `c3ba77ccc75a507657c87afe9397dcf290711c3c` |
| `/home/lostcase/.t3/worktrees/balatro_rl/t3-c84feb54-3c9a651cfe703750` | 987402240 | `t3/v3-scaffold-plumbing` | `d66b158a3fc30cd8e831c6403b3da7d423197251` |
| `/home/lostcase/.t3/worktrees/balatro_rl/t3-cd710cb1-ad4fa863a1da2e3b` | 969707520 | `t3/v3-trainer-pooled-critic-resume` | `dad9537c1518b89d61747a8f5b38cc768c92421c` |
| `/home/lostcase/.t3/worktrees/balatro_rl/t3-d2e8ea7c-46e98b51aa554d49` | 735559680 | `t3/build-s5-reference-shop-rows` | `45e9805d37bc3a650d25e0b4ec7813d638d55419` |

## Site cutover, 06:19 SGT

All seven Mac HTTP responses matched the Linux HTML files again at 06:18 SGT.
I removed only Linux HTTP 8080. The full Serve JSON otherwise matched, including the MLA TCP 10014 route.
I disabled and stopped the Linux service. Both unit files matched their archived copies.

| Path | File bytes | Verification |
|---|---:|---|
| `/home/lostcase/.config/systemd/user/balatro-site.service` | 372 | SHA-256 in copy manifest |
| `/home/lostcase/.config/systemd/user/balatro-site.service.bak-2026-11-17` | 419 | SHA-256 in copy manifest |
| `/home/lostcase/.config/systemd/user/default.target.wants/balatro-site.service` | 56 | Enablement link to the first row, removed by systemctl disable |

## Linux data files, 06:24 to 06:25 SGT

[Exact deleted paths, file bytes and SHA-256](deleted_files.tsv.gz) lists 44,607 regular files
totaling 18,448,354,809 bytes. All paths are relative to `/home/lostcase`. I checked the historical backup
lists and the complete Mac manifest. Of the 44,607 paths, 22,352 had hashes in older backup records.
Every file passed the Mac read-back, a fresh Linux SHA-256 check and an identity check before unlinking.
I checked that no candidate was tracked, no files were open, and the checkout was clean before and after.
I compared the deletion receipt with the manifest and verified all listed files were gone.

| Within /home/lostcase/personal_projects/balatro_rl | Regular files | Bytes |
|---|---:|---:|
| runs | 27,949 | 8,911,640,488 |
| archive | 10,949 | 5,759,082,604 |
| jobs/shop26 | 5,415 | 3,705,717,440 |
| logs, ignored files only | 263 | 48,636,859 |
| Root run logs | 31 | 23,277,418 |

I removed the two dangling links below after confirming their recorded targets are in the verified archive.
The [link inventory](symlinks.tsv.gz) retains the exact relative targets.

| Link | Link bytes |
|---|---:|
| `/home/lostcase/personal_projects/balatro_rl/runs/run10diag1M_s1/final.zip` | 38 |
| `/home/lostcase/personal_projects/balatro_rl/runs/run10diag1M_s2/final.zip` | 49 |

## Remaining Linux dependencies

All 24 retired top-level worktrees together measured 85,555,560,448 allocated bytes before removal.
Data-file sizes above are logical bytes. Avoid adding the two measures as a claim about filesystem free space.
The main repo still held 5,866,622,976 allocated bytes at 06:25 SGT, including the detached gate.
The three active worktrees, two detached checkouts and main are in the [closing script](final_linux_cleanup.md).
The V3 build and detached base still link to `~/.cache/jdvenvs`. The watch scripts serve the run.
Leave those paths until the threads settle. The older oracle and Rust trees mix caches and source material.
Keep them for separate review with the other outstanding [inventory rows](linux_paths.tsv).
No Linux backup directory was removed or changed. No unrelated service, project or T3 setting was changed by this migration.

## Night-one checkout, 15:12 SGT

Removed `/home/lostcase/.t3/worktrees/balatro_rl/v3-night1-run-be5a90bec743bee6`,
686,006,272 allocated bytes, then its local branch `v3-night1-run` with `git branch -d` from
the merged day-one checkout. Commit aabec143c9778bc6de5a013811cac13a1275fd72 remains on
GitHub and the Mac. Both main and day one contain it. The owning thread settled, Git showed no changes
or ignored data, and no visible open files, scheduled tasks, cron jobs or units referenced it.
Prune found no stale entries and every T3 checkpoint ref survived.
Day one's own worktree and [the held paths](afternoon.tsv) remain. No Mac data was deleted here.

## Day-one test scratch, 16:17 SGT

Removed `/home/lostcase/.cache/v3day1`, 2,634,182,656 allocated bytes, after the Mac coordinator confirmed approval.
The approved directory included 555 regular payloads totaling 2,088,342,911 bytes. All matched the Mac by SHA-256
immediately before removal. The link inventory covers the 77 local test links. The other contents were Rust build
products, Python bytecode and Git internals of seven synthetic pytest repositories. I checked for open files,
mounts, symlinks and environment markers. The directory is gone. No checkout was removed during this step.

The day-one dependency and its parent checkout are now approved but still present. All six remaining checkout
paths stay together until the Mac-side closing checks. Neither the backup nor Mac diagnostics were removed.
