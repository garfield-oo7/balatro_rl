# Round 33 retention (close-out storage step, 27 Nov 2026)

## Kept

| What | Where | Size | Second copy |
|---|---|---|---|
| All Step 1 outputs: I0 (W=15, W=12), (a), (b1), (b2) capped, verdicts, gates, logs, launch registry | Mac `archive/round33/out/` (moved from `jobs/round33/run/out/`, folder names kept) | 364 MB | Linux `~/balatro_backup/from_mac/round33/out/`, every file sha256-checked against `../r33_out_sha256.txt` (1,245 files) |
| Small result files and reviews | git: `round33/results/`, `advisor/round33_*` | under 1 MB | git |

Compression: `finalize_panel.py` on (a) (197.3 MB to 18.5 MB) and (b1) (3,161 MB to 198.5 MB), each with a verified read-back; both
still certify (`round33_run.certify`) after it. (b2) did not finish, so `finalize_panel.py` refuses it. Its 300 checkpoint parts were
gzipped (`gzip -9 -n`), each read back against the original's sha256 (list in `b2w12/ckpt_sha256_before_gzip.txt`), then the
originals were removed (owner: "zip them"): 1.2 GB to 88 MB. The I0 folders (33 MB each) stay uncompressed.

## Proposed for removal (waits on the owner's approval of this list)

Each path was checked: head an ancestor of `origin/round33`; any untracked review file is committed byte-identical on `round33`;
models have another copy.

**Mac (4.8 GB):**
- `~/personal_projects/balatro_rl/jobs/round33/run`: job copy at e0e10a1f3, clean. Its outputs are moved to the archive. Its 15
  models match `archive/shop26c/run/runs/.../shop26c2p*_s*/final.zip` by sha256. Its six `logs/run0{7,8}_s*.log` equal the home's copies.

**Linux agent worktrees (about 47 GB), all finished Round 33 review or fix children:**
- `~/.t3/worktrees/balatro_rl/t3-02d607ee-d43278a508668d86` (Gemini fix5 review; files committed)
- `~/.t3/worktrees/balatro_rl/t3-15a84302-981699ee29035004` (Sol result review; file committed)
- `~/.t3/worktrees/balatro_rl/t3-224db70f-e5029cc7db695158` (Sol r4 review)
- `~/.t3/worktrees/balatro_rl/t3-296b828d-8e248fecccf66db5` (Gemini blind review)
- `~/.t3/worktrees/balatro_rl/t3-36a5b22c-93353ddc2f60db3c` (build review)
- `~/.t3/worktrees/balatro_rl/t3-3839d7a4-e38af2f9a194b775` (GLM fix5 review; files committed)
- `~/.t3/worktrees/balatro_rl/t3-3f9f4731-0efdbeaf2c42c386` (Sol fixer; branch `r33-fix5` merged)
- `~/.t3/worktrees/balatro_rl/t3-40855574-758f7aa3882c127f` (bookkeeping review)
- `~/.t3/worktrees/balatro_rl/t3-900ee1f6-d7309e37e30225fc` (Gemini informed review)
- `~/.t3/worktrees/balatro_rl/t3-ac1ddb3b-9fc6d1c981170fe3` (earlier review child)
- `~/.t3/worktrees/balatro_rl/t3-ceba1512-c72349ec18f643bb` (GLM first attempt, failed on credits)

Removal method: `git worktree remove` for the Linux worktrees (the local branches stay), `rm -rf` for the Mac job copy.

**Kept until close-out ends:** this thread's worktree `round33-1f71c1ca1ad317c3`.

**Not Round 33's, not proposed here:** the other worktrees (round27, round28, round32 with 21 GB and 102 uncommitted files,
shop26*, ops-audit, ops-rules, the csv-gz worktree) belong to other threads.

## Disk after this step

Linux: 90 GB free of 468 GB before removal; about 137 GB after. Mac: 563 GB free; about 568 GB after.
