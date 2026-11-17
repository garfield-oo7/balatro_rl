# Step 4 path list: port-era scratch (for the owner's go; nothing removed yet)

58 folders from the port and shop04-shop08 era, 56.5 GB in `du`: `shop04_work`-`shop08_work`, `shop07_facts`, the small
`wt*` copies, `attic`, `tmpdata`, the `gate*`/`s3*`/`stage*` test folders, `upstream_jackdaw`, `native_obs` (all but
the kept items below) and `wt_sapi` (all but the kept items below).

**Kept, not in this list:** `wt_launch` (step 6b); `native_obs/{data, jd_cb107f4.bundle, jackdaw-src,
ref_upgrade_9a990be, wheels}`; `wt_sapi/{wheels, src_ctl, src_patched}` and `wheel023`, because the remaining
`~/jru/venvs` setups record those wheel files as their install source and `engine_provenance()` hashes them.

## Checks
- Git: 62 repositories; every HEAD, branch and tag is on GitHub (this project) or on the jackdaw fork
  (`garfield-oo7/jackdaw-balatro`, `upstream_jackdaw`: `main` fff1cec, `player-view-observation` f79f675, checked with
  `git ls-remote`). The jackdaw copies at cb107f4 equal `native_obs/jd_cb107f4.bundle` (kept; also on Linux). All 13
  bundles' heads are on GitHub.
- Nothing kept points into the list apart from the wheel files above, which were taken out of it. No process uses
  these folders.
- Untracked files: `step4_manifest.tsv.gz` lists every one with its sha256 and where its copy lives. 145,808 have an
  identical copy elsewhere; 16,309 existed only here (7.16 GB, including 0.82 GB of models that also have a Linux
  copy since step 1). Those are in `archive/step4_unique/<path under ~/jru>`, text gzipped (2.78 GB stored), each
  checked by sha256.

| Folder | du GB |
|---|---:|
| `~/jru/shop04_work` | 1.05 |
| `~/jru/shop05_work` | 3.12 |
| `~/jru/shop06_work` | 1.51 |
| `~/jru/shop07_work` | 1.42 |
| `~/jru/shop07_facts` | 0.00 |
| `~/jru/shop08_work` | 12.50 |
| `~/jru/wt` | 0.19 |
| `~/jru/wt_A` | 0.19 |
| `~/jru/wt_B` | 0.19 |
| `~/jru/wt_coord` | 0.19 |
| `~/jru/wt_coord2` | 0.20 |
| `~/jru/wt_fc_smoke` | 0.03 |
| `~/jru/wt_first` | 0.13 |
| `~/jru/wt_launch_smoke` | 0.27 |
| `~/jru/wt_native_smoke` | 0.18 |
| `~/jru/wt_nlane` | 0.15 |
| `~/jru/wt_shop04` | 0.25 |
| `~/jru/attic` | 0.69 |
| `~/jru/tmpdata` | 0.63 |
| `~/jru/gate` | 0.00 |
| `~/jru/gate_A` | 0.00 |
| `~/jru/gate_B` | 0.00 |
| `~/jru/gate_coord` | 0.00 |
| `~/jru/s3A` | 0.00 |
| `~/jru/s3B` | 0.00 |
| `~/jru/s7deep` | 0.01 |
| `~/jru/speed` | 0.00 |
| `~/jru/stage1_testdata` | 0.06 |
| `~/jru/stage2_1113` | 0.01 |
| `~/jru/stage2_build` | 0.00 |
| `~/jru/stage2_inputs` | 0.01 |
| `~/jru/stage2_testdata` | 0.09 |
| `~/jru/stage3_regen` | 0.00 |
| `~/jru/tapes3` | 0.00 |
| `~/jru/xm` | 0.07 |
| `~/jru/port` | 0.08 |
| `~/jru/mac_job_01` | 0.26 |
| `~/jru/runs_ro` | 0.01 |
| `~/jru/upstream_jackdaw` | 1.06 |
| `~/jru/native_obs/agents` | 19.00 |
| `~/jru/native_obs/campaign` | 2.00 |
| `~/jru/native_obs/ckpt` | 0.01 |
| `~/jru/native_obs/final` | 3.08 |
| `~/jru/native_obs/int` | 2.28 |
| `~/jru/native_obs/locks` | 0.00 |
| `~/jru/native_obs/runs` | 0.00 |
| `~/jru/native_obs/venv` | 0.78 |
| `~/jru/native_obs/wire` | 0.20 |
| `~/jru/native_obs/wt` | 0.18 |
| `~/jru/wt_sapi/buildvenv` | 0.05 |
| `~/jru/wt_sapi/ci_dev.sh` | 0.00 |
| `~/jru/wt_sapi/data` | 1.15 |
| `~/jru/wt_sapi/freeze_nojackdaw.txt` | 0.00 |
| `~/jru/wt_sapi/port_612` | 0.19 |
| `~/jru/wt_sapi/port_api612` | 0.19 |
| `~/jru/wt_sapi/runs` | 1.95 |
| `~/jru/wt_sapi/src_dev` | 0.95 |
| `~/jru/wt_sapi/tools` | 0.00 |
| **Total** | **56.5** |

## Removed (18 Nov 2026, owner's go)

All 58 folders removed (one small folder first, then the rest from this list; each checked to be a real path under
`~/jru` and not one of the kept items). Free space on the Mac data volume went from 565.3 to 610.7 GiB (df -k:
+45.32 million KiB, about 46 GB). The kept `~/jru/venvs/py-rust023` still reports `official: True`.
