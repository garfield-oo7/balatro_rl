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
