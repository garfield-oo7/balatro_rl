# Retire ~/jru (for the owner's go; nothing removed yet)

What is left in `~/jru` and what happens to it:

| Item | What happens |
|---|---|
| `native_obs` (data, `jd_cb107f4.bundle`, jackdaw source at cb107f4, reference copy, wheels, run scripts and logs) | archived to `archive/jru/native_obs/` (235 MB), then removed |
| `wt_sapi/{wheels, src_ctl, src_patched}` (engine install files and the two engine source trees; Rust `target/` build output not kept) | archived to `archive/jru/wt_sapi/`, then removed |
| `wheel023` (the jackdaw 0.2.3 install file) | archived, then removed |
| `pre-rust-port` (an export of scripts/tests at the last Python-engine commit) | archived, then removed |
| `venvs/` (py-rust023, py-rust023-sapi-ctl, py-rust023-sapi-patched) | package lists and install sources saved in `jru_venvs/`; removed. The home's `.venvs/py-rust023` replaces py-rust023 |
| 8 loose scripts and logs at the top | archived, then removed |
| `~/.cache/jdvenvs` (link to `~/jru/venvs`) and `~/.t3/worktrees/balatro_rl/pre-rust-port` (link to `~/jru/pre-rust-port`) | links removed |
| `~/jru/main` (old checkout; clean, at b101cccb, everything on GitHub, nothing outside git but caches) | removed **after this disk-review thread ends**, because the thread runs inside it |

Every archived file was sha256 checked after copying: `step9_manifest.tsv.gz` (876 archived, 399 already elsewhere).

## Done (18 Nov 2026, owner's go)

Removed: `native_obs`, `wt_sapi`, `wheel023`, `pre-rust-port`, `venvs` and the loose files; the links
`~/.cache/jdvenvs` and `~/.t3/worktrees/balatro_rl/pre-rust-port`. `~/jru` now holds only `main` (3.9 GB), to be
removed after the disk-review thread ends: `rm -rf ~/jru` from any other folder.
