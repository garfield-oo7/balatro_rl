# Step 1: second copy of the models (17 Nov 2026, 04:15-04:45 SGT)

Every model and label file (`*.zip`, `*.npz`, outside git, build and Python folders) was hashed (sha256) on both
machines: Mac `~/jru` and `~/personal_projects/balatro_rl`; Linux `~/personal_projects/balatro_rl`,
`~/.t3/worktrees/balatro_rl`, `~/.cache/jru_score_api`, `~/.cache/jdrust`. Full lists: `mac_hashes.tsv.gz`,
`linux_hashes.tsv.gz` (sha256, bytes, path).

| | Files | GB | Copied to | Check |
|---|---:|---:|---|---|
| Only on the Mac (includes shop13c 164f0d2c / e0a25f7e / 68de30e4) | 4,750 | 10.56 | Linux `~/balatro_backup/from_mac/` | `mac_only.sha256`: all OK on Linux |
| Only on Linux (includes run09, run09m, run10) | 8,677 | 8.69 | Mac `~/balatro_backup/from_linux/` | `linux_only.sha256`: all OK on the Mac |
| On both already | 2,357 | | | |

Each copy keeps the path relative to the home folder, plus small manifest files (`.json`, `.sha256`, `.txt`, `.md`,
`.yaml` under 5 MB) from the same folders. The Mac copy to Linux also carries every `*.whl` under `~/jru` (outside
`target/`) and `native_obs/jd_cb107f4.bundle`. Copy lists: `mac_to_linux.list.gz`, `linux_to_mac.list.gz`.
Nothing at the source was changed. Raw game results (`results.json`, `blinds.csv`) still have one copy; they are kept
in place until the slim archive is built.

## Raw game results to Linux (17 Nov 2026, owner's go)

Every `results.json`, `results.json.gz`, `blinds.csv` and `blinds.csv.gz` on the Mac (`~/jru`, the home; 3,370 files,
341 distinct contents by sha256, 16.0 GB distinct) was compared with the same files on Linux (374) and with the
git-tracked copies (decompressed). 97 contents existed only on the Mac (10.4 GB); one copy of each went to Linux
`~/balatro_backup/from_mac/<path under home>`. `raw_mac_only.sha256`: all OK on Linux. The other 39 not on Linux are in
git.
