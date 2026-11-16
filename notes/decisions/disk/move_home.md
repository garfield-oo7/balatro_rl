# Project home moved to ~/personal_projects/balatro_rl (17 Nov 2026)

Owner decision (17 Nov 2026, about 02:48 SGT; `synthesis.md` "Owner answers"): one home with the same path on both
machines. Code, notes and CSV data go through GitHub. Models and raw results go over ssh. `~/jru` is retired step by
step (steps 2-8 of `synthesis.md`), and each step needs the owner's go.

## What was done on the Mac

1. **Branch.** The old checkout was on `exp/run04-run05-5M` and clean. Before the switch, no git-ignored file sat on a
   path the new branch tracks (`comm` of `git ls-tree` and `git ls-files --others`: 0 paths). The switch used
   `git checkout --no-overwrite-ignore -b jackdaw-rust-upgrade --track origin/jackdaw-rust-upgrade`. `runs/` (run01-run08
   models), `.balatro/`, the root `runs_*.log` files and `.claude/skills/` (29 skills) are unchanged. The registered
   worktree `.claude/worktrees/agent-a9b3aca9a585fceaa` is at 7a81dfdc, which is on `origin/main`. It is left alone.
2. **Python.** `.venvs/py-rust023/` was built from `uv pip freeze` of `~/jru/venvs/py-rust023`. jackdaw was installed
   from `.venvs/wheels/jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl` (sha256 `cded1ff5...`). Checks:
   - The package lists are identical apart from the jackdaw source line.
   - `jackdaw/_core.abi3.so` sha256 is `a952ccf3...` in both setups.
   - `engine_provenance()` gives the same output in both setups (`official: True`, `hash_source: file`).
   - A first install straight from the release URL gave `official: False`, because no hash was recorded, so jackdaw
     must always be installed from the local file.
3. **Ignore rules.** `.venvs/`, `jobs/` and `archive/` were added to `.gitignore`. `pytest.ini` sets `testpaths = tests`
   so pytest never walks into job copies or the archive.
4. **Tests.** The shop20 and shop21 tests (`tests/test_shop21.py`, `test_shop20_arms.py`, `test_shop20_check.py`) give
   35 passed and 13 skipped in both `~/jru/main` (old setup) and here (new setup). A full-suite comparison was started
   and stopped after about 85 minutes at 26% in the old home. A full suite is out of proportion (minimum-tests rule).
   The setups are identical by package list, engine binary hash and `engine_provenance()`. Note: 18 legacy test files
   fail to load under the Rust setup in both homes, because they need the old engine. That is not new.

## Job copies (replaces "cp -c of ~/jru/main")

```bash
cd ~/personal_projects/balatro_rl            # at a committed, pushed head
J=jobs/<experiment>/<run|build>; mkdir -p "$J"
git ls-tree --name-only HEAD | while read e; do cp -cR "$e" "$J/"; done
cp -cR .git "$J/"
(cd "$J" && git status --porcelain | wc -l)  # must print 0
```

These are APFS clones: copies that share disk blocks until either file changes. A test copy showed 3.9 GB in `du`, and
the disk's free space did not change. Only tracked files are copied, so a job brings in its models explicitly (copy,
check sha256 against the plan's pins), never the whole `runs/`. Raw outputs go in `jobs/<experiment>/` outside the
code copy. At close-out the copies are removed, after the retention list is written.

## Still pointing into ~/jru (handle before that folder is retired)

- `~/.cache/jdvenvs`: a symlink to `~/jru/venvs`.
- `~/.t3/worktrees/balatro_rl/pre-rust-port`: a symlink to `~/jru/pre-rust-port`.
- The three other Python setups (`py-42404f6`, `py-rust023-sapi-ctl`, `py-rust023-sapi-patched`). Save each one's
  freeze and wheel hashes to the archive before retiring; rebuild them when needed.
- Four idle worker processes still run from `~/jru/venvs/py-rust023`, left from shop19 (0% CPU).
- Old pipelines and scripts that name `~/jru` (shop03-08 lanes, shop13/14 checks, shop18 probe, shop19/20/21
  `pipeline.sh`). They are records of closed experiments and stay as written.
