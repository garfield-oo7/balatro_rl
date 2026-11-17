# Step 6 path list: the 35 bundle files at the top of ~/jru (for the owner's go; nothing removed yet)

A bundle is one file holding a copy of git history; they were how code moved between machines before the "no
bundles" rule. Every head of every bundle below is on GitHub (`git branch -r --contains` against a fresh fetch of
origin, 18 Nov 2026). Kept, not in this list: `~/jru/native_obs/jd_cb107f4.bundle` (the jackdaw copy at cb107f4,
also on Linux). 35 files, 1.89 GB.

| Bundle | MB | Heads | sha256 |
|---|---:|---:|---|
| `jru_fc_launch.bundle` | 42.3 | 1 | `49dbdc0fd5db8743` |
| `jru_shop03_launch.bundle` | 42.4 | 1 | `b558ffae77d8999c` |
| `shop04.bundle` | 43.6 | 1 | `5f34f06c4eede544` |
| `shop05_frozen.bundle` | 0.0 | 1 | `7a9b5fb591d12f85` |
| `shop05_s1.bundle` | 4.1 | 2 | `175f35524d8f8649` |
| `shop07_launch.bundle` | 3.3 | 1 | `7d26115e5d65c7d6` |
| `shop08.bundle` | 53.7 | 1 | `2ccf0411a2c2ffdd` |
| `shop08_runs.bundle` | 3.5 | 1 | `764a9f5b0fb11cf2` |
| `shop09.bundle` | 60.6 | 1 | `b88b2dc6d3beed8d` |
| `shop10.bundle` | 62.7 | 1 | `7111d3635e0dfe1d` |
| `shop10_freeze_3a76505.bundle` | 62.8 | 1 | `d494dc6d8158c28f` |
| `shop11.bundle` | 67.3 | 1 | `127ead3c5b529b27` |
| `shop12.bundle` | 69.6 | 1 | `c59d451170303f4f` |
| `shop12_check.bundle` | 69.5 | 1 | `96f3a64d789ec0ce` |
| `shop13.bundle` | 75.9 | 1 | `083e7584991bc99e` |
| `shop13_back.bundle` | 80.9 | 1 | `6402010c8d74fd89` |
| `shop14.bundle` | 80.9 | 1 | `a03bbca40f6f7281` |
| `shop14_back.bundle` | 2.2 | 1 | `969d687aa4a7fef8` |
| `shop14_build.bundle` | 80.9 | 1 | `1f98195b47878428` |
| `shop15.bundle` | 82.8 | 1 | `6bbe6ccde2cf1623` |
| `shop15_back.bundle` | 86.0 | 1 | `d8ac12611d190567` |
| `shop16.bundle` | 86.1 | 1 | `b4c2e400ac0bac53` |
| `shop16_back.bundle` | 87.6 | 1 | `110b8add321afbec` |
| `shop16_run.bundle` | 86.1 | 1 | `b7407e32963c9403` |
| `shop17.bundle` | 87.6 | 1 | `713815abe0b8ddbd` |
| `shop17_back.bundle` | 4.3 | 2 | `2202c1855c8c09fb` |
| `shop17_run.bundle` | 87.6 | 1 | `67e07f664f0d9b78` |
| `shop18_back.bundle` | 0.1 | 1 | `f22af0944b36719b` |
| `shop18_build.bundle` | 4.4 | 1 | `66de097fd1eaa6d3` |
| `shop18_build2.bundle` | 0.0 | 1 | `28d5ef6605281919` |
| `shop18_build3.bundle` | 91.9 | 1 | `33db5f3d2cf573b3` |
| `shop18_build4.bundle` | 91.9 | 1 | `98189a62d92db585` |
| `shop18_lsmoke.bundle` | 91.8 | 1 | `9337c2000888b352` |
| `shop18_lsmoke_back.bundle` | 0.0 | 1 | `ea30bf1c71cca00b` |
| `shop18_run.bundle` | 91.8 | 1 | `0ff8a78e1719a817` |

## Removed (18 Nov 2026, owner's go)

All 35 removed after re-checking each sha256 against this list. `jd_cb107f4.bundle` kept.
