# No-AO baseline: making the job copy and its Python setup

Draft, 17 Dec 2026. Nothing here has been run. Run it in the day, after the owner approves pushing the branch.
Making the copy needs no approval of its own: it removes nothing, trains nothing and evaluates nothing.
It follows the A2 recipe (`../ablation_a2/night_plan.md`, "Before night 1", steps 3-5; `launch_log.tsv` row B2) and
`notes/decisions/disk/move_home.md`, "Job copies".

What it makes:
- `~/personal_projects/balatro_rl/jobs/v3noao/run`: an APFS clone of the pushed head. It holds the tracked files only,
  with the home's `.git` (without `worktrees/`) on a detached HEAD. A per-file copy keeps out the git-ignored files of
  this worktree: `native/third_party/jackdaw-cb107f4`, `native/target`, the worktree's own `_native.abi3.so`, `runs/`
  and `logs/`. A copy of whole top-level folders would bring them in.
- `native/third_party/jackdaw` in the copy, cloned at 8a26e59a from the archived v1.3.0 bundle.
- `~/personal_projects/balatro_rl/.venvs/py-v3noao`: the packages of `py-j130` (its `uv pip freeze`), the official
  1.3.0 wheel, and the crate built from the job copy. The editable install makes `py-v3noao` load the module that
  `jobs/v3noao/run/native/python` holds, and no other.

Do not touch `py-j130`, `py-v3co`, `py-v3a2`, `py-v31run` or any other job copy.

Keep `jobs/v3a2` until the baseline is closed out. The prelaunch tests read A2 copy 1's `final.zip` and manifest
(`tests/unit6_support.py`, `test_v3_eval.driver_copy`) every night, and the readout reads A2's V3_DEV evaluation
(`paired_noao.py --ref`). Without them, `prelaunch_check.sh` fails and the night is refused.

## Commands

Set the variables. `SHA` is the head you pushed: the commit that holds this folder and the scripts.

```bash
H=~/personal_projects/balatro_rl
W=~/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c   # this worktree
J=$H/jobs/v3noao/run
V=$H/.venvs/py-v3noao
SHA=<the pushed head>
```

1. Check the head before copying anything:

   ```bash
   cd $W
   git fetch origin
   git branch -r --contains $SHA | grep -qx '  origin/a2-two-step-tarot' || echo "NOT PUSHED"
   [ "$(git rev-parse HEAD)" = "$SHA" ] && [ -z "$(git status --porcelain)" ] || echo "HEAD OR TREE DIFFERS"
   [ ! -e $H/jobs/v3noao ] && [ ! -e $V ] || echo "ALREADY EXISTS: stop and ask"
   ```

   Go on only if none of the three lines printed anything.

2. Clone the tracked files, one by one, so that no ignored file comes along (9,327 files on 17 Dec):

   ```bash
   mkdir -p $J
   git ls-files -z | while IFS= read -r -d '' f; do mkdir -p "$J/$(dirname "$f")"; cp -c "$f" "$J/$f"; done
   ```

3. Clone the home's `.git` without `worktrees/`, then point the copy at `SHA`:

   ```bash
   mkdir $J/.git
   for e in $H/.git/*; do [ "$(basename "$e")" = worktrees ] || cp -cR "$e" $J/.git/; done
   cd $J && git update-ref --no-deref HEAD $SHA && git reset -q
   git rev-parse HEAD                  # prints SHA
   git status --porcelain | wc -l      # prints 0
   ln -s $H/.venvs $J/.venvs
   ```

4. Clone jackdaw v1.3.0 into the copy (the folder is git-ignored, so step 2 did not bring it):

   ```bash
   $J/native/fetch_jackdaw.sh $H/archive/upstream_jackdaw/jackdaw_v1.3.0_8a26e59a.bundle
   git -C $J/native/third_party/jackdaw rev-parse HEAD   # 8a26e59a9675eb4bb63a3ae94ca9cf43f1e6e975
   ```

5. Make the Python setup with `py-j130`'s packages. `py-j130` was built from `requirements-rust.txt`, which pins only
   the direct packages. Its `uv pip freeze` also pins the packages those pull in, so `py-v3noao` gets the exact
   versions every 1.3.0 test ran on. This is how A2's `py-v3a2` was made from `py-v3`. The jackdaw wheel goes in from
   `.venvs/wheels/`, after its sha256 is checked. The crate is built from the job copy:

   ```bash
   uv venv $V --python 3.13.14
   uv pip freeze --python $H/.venvs/py-j130/bin/python | grep -vE '^-e |^jackdaw @' > $H/jobs/v3noao/py-v3noao.freeze.txt
   uv pip install --python $V/bin/python -r $H/jobs/v3noao/py-v3noao.freeze.txt
   shasum -a 256 $H/.venvs/wheels/jackdaw-1.3.0-cp312-abi3-macosx_11_0_arm64.whl
   #   must print 8c0598e549dbee37f31d2147766fd49477d9bb070279ed052d84d6e5458f4b3e
   uv pip install --python $V/bin/python $H/.venvs/wheels/jackdaw-1.3.0-cp312-abi3-macosx_11_0_arm64.whl
   cd $J/native && VIRTUAL_ENV=$V PATH=$V/bin:$HOME/.cargo/bin:/opt/homebrew/bin:$PATH maturin develop --release --uv
   ```

## Checks after

Run each one from `$J`. Write the results into a `launch_log.tsv` row: the head, the module sha256, the package
diff and the prelaunch result.

```bash
cd $J
cat $V/lib/python3.13/site-packages/balatro_native.pth          # prints $J/native/python, nothing else
.venvs/py-v3noao/bin/python -c "import balatro_native._native as m, hashlib; print(m.__file__, hashlib.sha256(open(m.__file__,'rb').read()).hexdigest())"
#   the path is under jobs/v3noao/run/native/python; record the sha256
diff <(uv pip freeze --python $H/.venvs/py-j130/bin/python | grep -v '^-e ') <(uv pip freeze --python $V/bin/python | grep -v '^-e ')
#   no difference
$H/.venvs/py-j130/bin/python -c "import balatro_native._native as m; print(m.__file__)"
#   py-j130 still loads the worktree's module, not the job copy's
bash notes/decisions/v3/noao_baseline/prelaunch_check.sh       # PRELAUNCH PASS
.venvs/py-v3noao/bin/python -m pytest -q tests/test_v3_trainer.py tests/test_v3_eval.py tests/test_ao_rule.py tests/test_jackdaw_pin.py tests/test_noao_smoke_check.py
```

`prelaunch_check.sh` checks the rest:
- the recipe;
- the wheel (1.3.0, official, 8c0598e5);
- that the loaded module is this copy's own build;
- `JACKDAW_SHA` against the clone and the pin;
- the digest `ba50e1b7`;
- that `native/` is clean;
- the golden record `6a502b05`;
- the tests and the dry run.

`install_night.sh` runs it again on every night it installs.

## Disk

The copy shares disk blocks with the worktree until a file changes. A2's job folder measured 5.9 GB with `du` on
17 Dec. Of that, the `.git` clone was 0.72 GB and the native build 0.19 GB (`du` counts shared blocks too). The
baseline's runs and evaluations add the amounts in `hypothesis.md`, "Disk".
