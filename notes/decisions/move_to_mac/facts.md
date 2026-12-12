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
