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

## Additional history recovered at 05:06 SGT

Opus identified five commits that only local Git reflogs kept alive in the old worktrees.
I checked those reflogs and found the sixth in the home. Each had one commit outside origin.
I inspected the changes and verified these new GitHub heads after an atomic push.

| Branch on GitHub | Head | What it preserves |
|---|---|---|
| `linux-rescue/reflog-1176ea58` | `1176ea582958d742f8df004f8d73feed5f6748d4` | Round 32 first review tests |
| `linux-rescue/reflog-ae2a1e02` | `ae2a1e02115c9374b58ea1136b9e7d2b3377e7d0` | Round 32 second review tests |
| `linux-rescue/reflog-8d0ac011` | `8d0ac01133ad4b7fd0a98d3c565914b6e0aa0733` | Shop 26 campaign row |
| `linux-rescue/reflog-e46e7154` | `e46e715494535478fd82e965b7743a2244a91221` | Shop 26 C2-O readout and test |
| `linux-rescue/reflog-e7088d8f` | `e7088d8f4feff173015bf27d6e864ad6bd552207` | Shop 26 C1 readout, fixtures and test |
| `linux-rescue/reflog-f113e262` | `f113e262fa215b4f18482be814b29d2bf90fce06` | Project goal wording |

The 66 unreachable commits now have private Linux recovery refs. A reverse SSH fetch into the Mac home's
`refs/linux-archive/20261213/` preserved those 66, the old tag, and all 3,654 T3 refs in the 05:06 SGT snapshot.
I compared object IDs and ref names. These are not GitHub branches. Refresh the private snapshot before closing the repository.
