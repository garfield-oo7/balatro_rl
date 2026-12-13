# What the Mac migration must preserve

Linux inventory on 13 December 2026, 04:44 to 04:55 SGT. The Linux clock supplies the times.
All sizes in the tables count allocated bytes with `du -sB1`, including children.
Do not add nested rows. File transfer sizes count file contents instead.

## Git

[Branches](branches.tsv) lists all 69 initial local heads. [Worktrees](worktrees.tsv) lists all 31 initial checkouts,
including 27 directories directly under the T3 project, the main checkout and three detached checkouts.
The detached ones are under Round 32, the main checkout's jobs and a Claude scratch directory in /tmp.
The tables capture the initial heads, before rescue and new v3 commits.
I compared `git ls-remote --heads origin` with the cached remote tips, then used `git for-each-ref --contains` for ancestry.
Only the main and upgrade columns establish the usual durable branches. Other columns show possible handoffs.
A branch on its own remote is insufficient proof of integration.

For each checkout I ran short status including all untracked files, repeated it with `--ignored=traditional`,
checked the environment link, and ran `lsof +D` as the current user.
A dash for processes means none visible at sampling time. Quoted paths in Round 32 account for 48 additional jobs entries.
The three dirty checkouts had only untracked files. [Rescue pushes and exact heads](pushed_from_linux.md) cover all branch work.
The build and night branches have diverged. Preserve both. The local tag `pre-rust-port` points to 38087c55 on remote main.

[Local commit IDs](local_commits.tsv.gz) captures the pre-push object inventory.
Three commits belonged to local branches only, 16 older commits survived through other refs, and 3,647 had T3 checkpoint subjects.
Six more were reachable only via reflogs. A connectivity scan found 66 unreachable commits, including dropped stash and test objects.
Commands were `git rev-list --branches --not --remotes`, the same with `--all` then `--all --reflog`,
and `git fsck --connectivity-only --unreachable`. T3 creates new refs as work continues.
Do not publish private checkpoint trees or remove the repository that holds them.

The home contains a broken `.claude/worktrees/agent-a9b3aca9a585fceaa/.git` pointer into the Mac.
Nine native jackdaw checkouts were clean at cb107f4 with no local-only commits against cached remotes.
The separate `~/.cache/jdrust/src` has detached a9604a6 and 246 commits outside its cached remotes. Keep that source.
Round 32 also has nested synthetic Git repositories inside test outputs.

## Disk and data

[All candidate paths](linux_paths.tsv) includes the service files and scratch directories.
[Directory sizes](directories.tsv) breaks down the home and worktrees, including tracked logs and build products.
Linux had 90 GiB free at the first check. The T3 project directory alone used 89,544,777,728 bytes.

| Linux location | Allocated bytes | Contents |
|---|---:|---|
| `~/personal_projects/balatro_rl` | 24,452,177,920 | Main repo, site, ignored skills, 31 root run logs and data below |
| `runs` | 8,989,138,944 | 2,649 zip paths, plus labels, manifests and diagnostics |
| `jobs` | 8,094,322,688 | Round 32 gate checkout and Shop 26 outputs |
| `archive` | 5,787,111,424 | Rounds 24, 27 to 31 and shops 22, 25, 26, 26c |
| `logs` | 56,311,808 | Includes 173 tracked files |
| T3 `round32/jobs` | 17,766,236,160 | Includes the detached 4,375,855,104-byte tree |
| `~/balatro_backup/from_mac` | 33,108,090,880 | Old Mac models, labels, raw games, wheels, manifests and archives |
| `~/balatro_backup/linux_worktree_ignored` | 28,246,016 | Preserved files from old worktrees |
| `~/balatro_backup/shop26c_c2o_linux` | 32,190,464 | Shop 26c evidence |
| `~/.cache/jru_score_api/runs` | 2,534,846,464 | Additional model and diagnostic data outside the repo |

The [November backup record](../disk/backup/README.md) identifies the old Mac and Linux lists.
On Linux, `sha256sum -c` in `~/balatro_backup/from_mac` passed all 4,750 Mac model and label rows
and all 97 raw-result rows. This only proves the Linux copy.
The newest file there was a Round 33 list dated 27 November at 02:48 SGT. No v3 training data appeared there.
Against `linux_only.sha256`, 7,647 original Linux paths matched, 1,030 paths were absent and none present differed.
Check the Mac backup before assuming the absent files survived. Later rounds have separate lists.
An old Jackdaw Git bundle lives under `from_mac/jru/native_obs`. Keep it offline if its original is missing.

There is no Linux home `.venvs`. Ten T3 checkouts and the detached /tmp checkout link to the real directory
`~/.cache/jdvenvs`. It contains 15 Python environments and eight build directories.
The old oracle trees in `~/.cache/jru_score_api` have ten links to the former jackdaw-rust-upgrade worktree
and two to /tmp/jru. Do not follow these links. The two golden JSONL files in fix1 scratch and /tmp match
at SHA-256 `36003d0be45d5533c1815d697f6720630d36fa9b311f720fa231eb460ee328c0`.
The build team recorded its earlier pytest scratch removal in v3-build's build_status.md.
Shared uv and pip caches used about 1.1 GiB and 412 MiB. They are outside cleanup.

## Services and other users of this machine

The enabled user unit `balatro-site.service` runs system Python on 127.0.0.1:8090 from the main checkout.
Tailnet HTTP 8080 proxies to it. The index, dashboard and lab notebook returned the same SHA-256
as their Linux files. Local main and origin/main have identical site trees.
The user has no crontab. A name and path scan of readable system cron and systemd definitions and user units
found only the service and its backup. No project timer appeared in `systemctl --user list-timers --all`.
The three T3 scheduled heartbeats for Round 34, Rust port build and shop03 were disabled.
The live run has a separate watcher in `~/.cache/v3night1`. T3 itself listens on loopback 3773 and 40957.
The Linux project had 37 unsettled threads in the initial non-subagent list. T3 userdata occupies about 7.8 GiB,
and Claude project histories matching balatro-rl about 1.04 GB. These are private application state.

Other user units include MLA, CFA, DEA, GenAI, res1b, SAA, F1, instant-dm, btop, display, pstack and devbox checks.
Other timers cover CFA backups and GitHub sync, GenAI backups, devbox checks, pstack, Ubuntu Insights,
firmware notification and Launchpad cache cleanup. Leave them running.
The MLA phone address remains http://100.70.46.2:10014/m/ via TCP 10014 to 8788, also HTTPS 10012.

`tailscale serve status` and `tailscale funnel status` also showed TCP 10032 to 8830, HTTPS 443 to 3000,
and these unrelated mappings. All are private except the existing Funnel on 8443.

| Ports | Targets in order |
|---|---|
| 8443 | 8870 and /instant-dm on 8860 |
| 10000, 10001, 10002, 10003, 10004 | balatrobench-site, strategy-site, 3020, design-board, oss-approval-site |
| 10010, 10013, 10020 | 8787, mla-progress, 8816 with API on 8815 |
| 10030, 10031, 10033, 10040 | 8830, 8831, 3010, 8840 |
| 10041, HTTP 10042 | T3 scratch deliverables |
| 10051, 10060, 10070, 10071 | 8851, 8861, 8870, 8871 |

Other entries in `~/personal_projects` stay untouched. These include .claude, balatro-bench-runner, balatrobench,
balatrobench-site, balatrobot, balatrollm, its audit HTML, bench, mastery, pass3, pass4-a1 and pass4-review-sol,
f1-companion, f1-copilot, instant_dm, internet_testing, interview_arena, jackdaw-balatro, jackdaw-upstream-pr,
jackdaw-wt, luna-notes, mac-ssh-setup.md, merchant-trust-arena, people-of-singapore, ssr-synthetic-consumers and t3code.
The separate balatro-bench and balatrobot_mod_backups in the user home stay out of scope.

## Mac inventory

`ssh mac` reached the Mac at 100.81.143.41. Reverse SSH via devbox also succeeded.
`df -h ~` showed 524 GiB free. No external backup disk appeared under /Volumes.
The home at `/Users/garfield007/personal_projects/balatro_rl` was clean on jackdaw-rust-upgrade at c268e501,
760 commits behind its cached upstream at 548855dd. It lacked the v3-night1-run remote ref.
There were four local branches, no stash, and an older Claude worktree at 7a81dfdc.
The old `~/jru/main` still exists. The two legacy jdvenvs and pre-rust-port links were absent.

Both Python 3.13 executables exist under `.venvs/py-rust023` and `.venvs/py-v3`.
The local arm64 jackdaw wheel is present. The v3 native .pth points into the current job's run tree.
Do not retire that tree or redirect the module during training.
The home already has runs, jobs, logs and archives for jru, linux_worktree_ignored, python_engine,
Round 24, 27, 29 to 31, 33, shops 25 and 26c, and step2_unique and step4_unique.
The Mac archive lacks Round 28 and shops 22 and 26 by those names.
Its separate `~/balatro_backup/from_linux` contains Round 28, shop22 and several shop26 batches.
A directory name alone cannot establish file identity.

T3 reports a reachable approval-required Mac link. The project list showed no registered Mac project at that home.
Mac Serve has private 443 and 8773 and existing Funnels on 8443 and 10000. No 8080 mapping or 8090 listener appeared.
The Tailscale CLI is inside the app. System rsync is openrsync protocol 29.
The first transfer used an explicit three-file list to the new archive and sent 28,230,679 bytes.

## Follow-up checks

The build head advanced to e6a502a8 and the run continued adding heartbeats.
[The push report](pushed_from_linux.md) records all the rescue heads, including the six recovered after review.
The Mac fetched origin's branches. Its existing checkout stayed at c268e501.
The separate Jackdaw checkout's cached upstream/main contains a9604a6.
The Mac's historical from_linux backup passed all 8,677 rows of linux_only.sha256, including the 1,030 paths absent locally.
The legacy bundle already exists on the Mac at archive/jru/native_obs/jd_cb107f4.bundle with matching SHA-256.

The linked Mac T3 environment denied project registration with capability_denied.
The link has approval-required access. Registration requires full access.
In Mac T3, add the existing folder `/Users/garfield007/personal_projects/balatro_rl` and use the Mac environment for new threads.
Do not clone it again. Linux T3 and unrelated projects stay online.

The Mac Tailscale app refused directory serving under its sandbox.
A new user LaunchAgent `~/Library/LaunchAgents/local.balatro-rl.site.plist` runs Python on 127.0.0.1:8090 at low priority.
The document root is `~/personal_projects/balatro_rl/archive/site-548855dd/site`, exported from origin/main.
Mac Serve proxies private HTTP 8080 to it. All seven HTTP bodies matched Linux SHA-256 at 05:01 SGT.
The [Mac site](http://agamjyots-macbook-pro.taile462c1.ts.net:8080/) needs the Mac awake with the user logged in.
It is a snapshot. Publish a new verified export and point the LaunchAgent at it for later results.

## GitHub rescue heads and initial v3 tips

The [push record](pushed_from_linux.md) explains the rescue. The run branch continues to advance.

| Branch on GitHub | Head | What it preserves |
|---|---|---|
| `linux-rescue/main` | `502564cd057adfd59c6213da89cd7ee7361efd6a` | Linux main's review rule change |
| `backup/linux-stale-shop21-start-2026-11-16` | `ebaed8697e3fe74ff426b951cc495a5791bd0730` | Shop 21 merge and stale start row at 4b2ee521 |
| `linux-rescue/round32` | `7311bf3b0ee0b099293064139597fa62a28b3dfe` | 620 untracked Round 32 review outputs |
| `linux-rescue/tree` | `c7054368de4eefec7f159e22287de18d87aa3253` | 39 files including three acceptance scripts in the nested detached checkout |
| `linux-rescue/round34-698c39afa3637f3f` | `964e5bbfb6cc2bc108723fc31891796065c00bfa` | Failed decomposition command output |
| `v3-build` | `e6a502a81425287d2596bfcc9a879f4677700a89` | Build, tests and builder briefs |
| `v3-night1-run` | `6542aaad1d98c87fc9c27fc9cba95d9af60ba622` | Live run at inventory, including the extension to 11:00 SGT |
| `linux-rescue/reflog-1176ea58` | `1176ea582958d742f8df004f8d73feed5f6748d4` | Round 32 first review tests |
| `linux-rescue/reflog-ae2a1e02` | `ae2a1e02115c9374b58ea1136b9e7d2b3377e7d0` | Round 32 second review tests |
| `linux-rescue/reflog-8d0ac011` | `8d0ac01133ad4b7fd0a98d3c565914b6e0aa0733` | Shop 26 campaign row |
| `linux-rescue/reflog-e46e7154` | `e46e715494535478fd82e965b7743a2244a91221` | Shop 26 C2-O readout and test |
| `linux-rescue/reflog-e7088d8f` | `e7088d8f4feff173015bf27d6e864ad6bd552207` | Shop 26 C1 readout, fixtures and test |
| `linux-rescue/reflog-f113e262` | `f113e262fa215b4f18482be814b29d2bf90fce06` | Project goal wording |

## Verified transfer, 06:17 SGT

The Mac archive at `~/personal_projects/balatro_rl/archive/from_linux_2026-12-13/` holds 65,677 regular files,
47,556,950,885 bytes. All matched by path, byte count and SHA-256. A separate Mac directory listing matched
the complete [copy manifest](copy_manifest.tsv.gz), with zero extra or missing files. Its columns are
path, bytes, sha256 and ok. Every ok is 1. Paths are relative to the Linux home except that Linux
`/tmp/claude-1000/…` evidence uses `tmp/claude-1000/…`. Treat archived Linux binaries only as evidence.

| Source batch | Files | Bytes |
|---|---:|---:|
| Linux home and two smaller backup trees | 44,861 | 18,518,766,005 |
| Additional logs, service files and historical evidence | 30 | 15,214,350 |
| Nested scratch evidence | 1,322 | 3,085,654,537 |
| Worktree data and cache evidence, including interrupted arrivals | 14,242 | 7,269,883,051 |
| Missing contents from the Linux copy of older Mac files | 5,166 | 18,614,746,460 |
| V3 golden files, logs, probes and detached scratch module | 56 | 52,686,482 |

All transfers used an explicit list and a single low-priority rsync receiver. For each batch,
the request list matched the source hash report, and the complete Mac read-back matched that report.
Linux hashed the removed paths before the concurrent cleanup. I kept 6,488 files (2,215,564,856 bytes)
from Round 32 and six (22,301,379 bytes) from Round 32 R3 that had arrived. The owner excluded the rest
of Rounds 32–34. Those 306,582 outstanding paths totaled 8,582,088,623 bytes, including two Round 33
backup lists totaling 219,260 bytes still on Linux. The count includes copies of test fixtures.
It does not measure unique lost content. [Removal record](deleted.md).

[Content matches](content_matches.tsv.gz) maps 997 other removed paths from Shop 26 to 872 Mac archive files
by SHA-256. All 997 matched existing originals. It also maps the 17,203 in-scope regular Linux from_mac paths.
Of those, 12,037 already matched Mac originals and 5,166 now have verified copies in the new archive.
The existing legacy bundle matched without transfer. The 24 internal Git metadata files were excluded.
The original Linux backup is unchanged. Do not count a repeated file or matching path as additional bytes sent.

[Link targets](symlinks.tsv.gz) records 3,184 symlinks as metadata. No links were followed or recreated.
Python environments, interpreter caches, Rust build caches, test cache directories, Git internals,
agent session data and the live Mac job stayed out of the file stream. The source inside the native
Jackdaw clones is also preserved at Mac ref `refs/linux-archive/20261213/jackdaw-cb107f4`.
The run and build teams continued to push after the first inventory. At 06:17 SGT their respective
tips on GitHub were a925d54f and 4f11a77f. All branch commits were reachable from origin.

## Where to work next

At 06:22 SGT a second private Git snapshot matched all 3,866 Linux refs on the Mac under
`refs/linux-archive/20261213-0622/`. The original snapshot still retains the retired branch tips.
The Mac user LaunchAgent is running. The old Linux endpoint is off.
The [deletion log](deleted.md) and [Mac-side closing instructions](final_linux_cleanup.md)
cover the remaining dependencies. The Bash blocks passed syntax checks. The read-only file guard
rejected a new untracked report and passed all six remaining paths once the report was staged.
The final removal block has not run.

In the Mac T3 app, open the project picker, add the existing folder
`/Users/garfield007/personal_projects/balatro_rl`, then start new threads there.
Use the local Mac environment. The Mac home still has its earlier branch checked out.
Wait for the live run to finish before selecting the intended V3 branch. No training code was changed.

## Afternoon follow-up on 13 December 2026

GitHub main merged V3 in 5871c718. After the notebook and decision merges, I verified cb651f5b on
GitHub and fetched it into the Mac's origin/main. It contains the Linux build, night-one and day-one heads.
The Mac home kept its branch and the Mac T3 project is registered. The retired Mac ~/jru path was absent.

The [copy manifest](copy_manifest.tsv.gz) now includes 16 more day-one files (18,403,624 bytes) and
the owner's 56,381,239-byte Steam executable. The new total is 65,694 regular files and 47,631,735,748 bytes.
All 17 additions passed SHA-256 read-back. The new archive listing exactly matched the updated manifest.
Day-one evidence includes the golden files, probes, review notes and the Linux native module.
The Rust target and pytest scratch stayed on Linux. See [the additional path list](afternoon.tsv).

The installed game stays at `~/.local/share/Steam/steamapps/common/Balatro/Balatro.exe` on lostcase.
The Mac private reference is under `~/personal_projects/balatro_rl/archive/from_linux_2026-12-13/`
at the same home-relative path, including the leading `.local`. Both matched the pre-existing research hash
`0d75fe164accf3312734d4b37ac98788dd15f0b8e4f9bb8b7f90c4e59de93f47`.
No game files were committed or executed. No rules comparison was performed.

## Retirement handoff, 13 December 2026, 16:17 SGT

The Mac coordinator relayed approval for the Linux day-one worktree, its Jackdaw checkout and its test
scratch. The build and day-one threads have settled. The Mac coordinator retains the diagnostics decision.
Do not touch the Mac job directories. The original Linux backup stays on lostcase.

I rechecked the Linux backup batch `v3_0_30M_20261213` against the list and SHA-256 file committed on
`v3-night2` at 1227f70f. All 49 paths were present, all 49 hashes passed, there were no extra regular files
or symlinks, and the three 30M finals were included. This checks the Linux copy without reading the Mac jobs.
The list also covers selected checkpoints, resume records, evaluation and training logs. It does not cover every
intermediate checkpoint.

The last explicit transfer added 546 files, 2,083,352,629 bytes, including previously excluded day-one test
models and the retired night-one watch scripts. All 561 files on the final list, including 15 earlier copies,
passed SHA-256 read-back and a second source check. I recorded 77 additional link targets without following
them during transfer. The [updated manifest](copy_manifest.tsv.gz) lists 66,240 regular files, 49,715,088,377 bytes.
The full Mac archive listing matched the updated path list. All batches passed their arrival checks. A fresh
single-pass read of the entire archive remains a prerequisite for final removal once the Mac is idle.

The six-checkout payload check passed. The Linux user has no crontab. I found no live timer, service,
Tailscale route or scheduled task using these paths. No stash or branch commit was missing from origin.
The build, day-one and both detached heads are in origin/main. The Linux main tip is on origin/linux-rescue/main.
The two nested Jackdaw clones were clean at cb107f4. No unrelated Linux project or Mac job was changed.
Use [the closing procedure](final_linux_cleanup.md) from Mac T3 after this thread settles and compute finishes.
That procedure repeats the checks because new files or commits invalidate earlier results.
