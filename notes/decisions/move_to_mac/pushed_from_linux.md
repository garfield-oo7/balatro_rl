# Linux rescue pushes, 13 December 2026

All rows refer to `garfield-oo7/balatro_rl`. I compared each head with `git ls-remote --heads origin` at 04:52 SGT.
No push changed `main` or `jackdaw-rust-upgrade`. No force push. The last two pushes came from the active teams.

| Branch on GitHub | Head | What it preserves |
|---|---|---|
| `linux-rescue/main` | `502564cd057adfd59c6213da89cd7ee7361efd6a` | Linux main's review rule change |
| `backup/linux-stale-shop21-start-2026-11-16` | `ebaed8697e3fe74ff426b951cc495a5791bd0730` | Shop 21 merge and stale start row at 4b2ee521 |
| `linux-rescue/round32` | `7311bf3b0ee0b099293064139597fa62a28b3dfe` | 620 untracked Round 32 review outputs |
| `linux-rescue/tree` | `c7054368de4eefec7f159e22287de18d87aa3253` | 39 files including three acceptance scripts in the nested detached checkout |
| `linux-rescue/round34-698c39afa3637f3f` | `964e5bbfb6cc2bc108723fc31891796065c00bfa` | Failed decomposition command output |
| `v3-build` | `e6a502a81425287d2596bfcc9a879f4677700a89` | Build, tests and builder briefs |
| `v3-night1-run` | `6542aaad1d98c87fc9c27fc9cba95d9af60ba622` | Live run at inventory, including the extension to 11:00 SGT |

The main repository is the only matching clone found by scanning Git configs under `~/personal_projects`.
All 31 registered checkouts share its references. There were no stashes.
The only branch commits without a remote were 502564cd, ebaed869 and 4b2ee521.
After rescue, `git rev-list --count --branches --not --remotes` returned zero.

I used separate indexes under `~/.cache` with `git read-tree`, explicit paths, `write-tree` and `commit-tree`.
Each tree differs from its original HEAD by exactly the selected files. The original indexes and files stayed in place.
The three snapshots exclude 774 pytest scratch entries and 20 moved-cache fixtures in Round 32, including deliberately altered source.
No secret file was selected. I left ignored data for the private Mac archive.
Private T3 checkpoints, reflog entries and discarded objects stay out of GitHub. See [the inventory](facts.md).
