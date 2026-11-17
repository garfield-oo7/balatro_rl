# Disk retention code review, round 1

Reviewed the uncommitted diff on `jackdaw-rust-upgrade`, based on HEAD
`a635bcf9dccbc2c2bec015d99281e2769a9fbdcc`, and the four new files named in the brief.
The scope is the requested retention, finalization, compressed reader, protocol, and disk report changes.
No source edits, commits, training, panels, or games. The only repository file written by this review is this report.

## Findings

### 1. P1: an interrupted SB3 save can displace the last usable checkpoint

Location: `scripts/train_ppo_baseline.py:343`, and the immediate scan at `:336`.

When `sidecar=False`, every matching ZIP is considered complete merely because its directory entry exists.
SB3's `CheckpointCallback` writes the ZIP directly to its final name. An interrupted save can leave a partial ZIP.
Putting the prune callback after the save callback protects a successful save in the current process, but does not
validate files left by an earlier process.

Failure scenario: a valid `ppo_50000_steps.zip` and a partial `ppo_100000_steps.zip` survive a crash. Resume from
50,000 with `--keep-ckpt 1`. On the first step, before another save, pruning counts the partial 100,000 ZIP as the
newest complete save and deletes the usable 50,000 ZIP. Another interruption now leaves no usable checkpoint.
With the default opt-in count of two, one partial ZIP also reduces the retained complete saves to one.

Confirmed with temporary files and the real pruning callback, without a model or environment. A valid ZIP at
50,000 and a truncated ZIP at 100,000 became only `ppo_100000_steps.zip`, for which `zipfile.is_zipfile` was false.

Required fix: distinguish completed saves from interrupted files across process restarts before counting them
toward N. Use validated completion evidence or atomic checkpoint publication, and retain the usable recovery
source until a replacement is complete.

### 2. P2: retention off still changes frozen manifests

Location: `scripts/train_ppo_baseline.py:376` and `:378`.

Both options have ordinary argparse defaults. Therefore `vars(args)` gains `keep_ckpt=0` and
`keep_ckpt_every=1000000` even when neither flag is supplied. `run_manifest` serializes that dictionary at `:678`,
including in a recovery entry at `:795`.

Failure scenario: resume an earlier frozen run with its original command. Training's selected resume guards do
not reject these extra fields, but the later frozen recipe comparison does. `scripts/shop10_check.py:752` compares
the recovery arguments against the historical recipe using `dict_diff`, which rejects extra keys at `:588`.
Fresh reproductions of that recipe also fail the first-launch comparison at `:719`.

Confirmed by parsing the legacy command in `tests/test_shop19.py`, calling `check_args`, and comparing it with the
saved shop18c manifest. The only differing keys were `keep_ckpt` and `keep_ckpt_every`. Applying the real frozen
`dict_diff` reported both as present where the frozen recipe expected absence. This also breaks the invariant
checked by `tests/test_shop19.py::test_absent_flags_leave_the_legacy_args_unchanged`; that test was inspected,
not run.

Required fix: preserve absence when the options are unused, as the trainer already does for other optional
features, and retrieve effective defaults without changing legacy argument dictionaries.

### 3. P2: pruning removes the checkpoint required to verify a recovery

Location: `scripts/train_ppo_baseline.py:344` through `:346`.

The prune decision knows only step numbers, the anchor, and retention counts. It does not protect checkpoints
referenced by `manifest.recoveries[*].checkpoint`.

Failure scenario: resume at `anchor + 250000` with `--keep-ckpt 2`. After complete saves at `anchor + 300000` and
`anchor + 350000`, the recovery source and its sidecars are deleted because the source is neither recent enough
nor a million-step milestone. `scripts/shop10_check.py:769` through `:783` subsequently requires that exact ZIP
and JSON sidecar, checks the ZIP hash against the recovery manifest, and rejects the run when either is missing.
The recorded hash cannot reconstruct the deleted source.

Confirmed with the real callback and temporary checkpoint placeholders at those three steps using anchor
1,001,472. Both files of the recovery source disappeared.

Required fix: preserve recovery sources and their sidecars for as long as the audit requires them, or provide an
explicit retained copy and update the verifier to use it. Retention also needs to respect named checkpoints used
by gates and readouts. The shell search found 250,000-step gates in the shop lane scripts, highest-complete-save
recovery selection in those lanes, and latest-ZIP selection in `scripts/ft01_lanes.sh:21`. Historical readers also
name checkpoints outside the million-step schedule, for example `scripts/reevaluate.py:87` and
`scripts/scripted_shop.py:908`. Those readers need their plan-specific retention exception.

### 4. P2: finalization cannot resume after its first file is removed

Location: `scripts/finalize_panel.py:39`, with the processing order at `:43` and deletion at `:47`.

The first file processed is `results.json`, and it is removed immediately after its record is written. Every
later invocation nevertheless requires the plain `results.json` to exist. The compressed-reader fallback is
unreachable because of that existence guard.

Failure scenario: stop after results compression but before the first JSONL file, or encounter a compression,
space, or verification error on a later file. A retry refuses with "no results.json", leaving the remaining
JSONL files unfinalized. A successful finalization also refuses on a second invocation, which prevents a partly
completed multi-directory close-out command from being retried as a whole.

Confirmed by injecting `KeyboardInterrupt` just before JSONL compression. The remaining files were
`results.json.gz`, `finalized.json`, and the plain JSONL. A retry raised `SystemExit` before processing it.

Required fix: validate the results from either representation, reconcile the record with remaining files, and
make repeated finalization finish the same operation. This follows the repository's Make Operations Idempotent
principle: the interrupted state must be a supported input to the next invocation.

### 5. P2: an interrupted manifest overwrite destroys earlier verification records

Location: `scripts/finalize_panel.py:46`.

Each file rewrites the whole `finalized.json` directly with `write_text`. That opens and truncates the existing
manifest before the replacement is complete. By then, earlier plain files have already been deleted.

Failure scenario: results compression succeeds and its plain file is removed. While publishing the next file's
record, an interruption or write failure leaves an empty or partial manifest. The previous results hash and
verification record are gone. The gzip payload survives a process interruption, but the promised record of the
verified originals does not. There is also no durability barrier before deleting originals if machine-crash
safety is intended.

Confirmed by simulating a torn second manifest write. `finalized.json` contained only `{`, the plain results file
was absent, and the compressed results remained readable. This is separate from the retry guard above: accepting
`results.json.gz` would still leave an unreadable manifest.

Required fix: publish the complete updated manifest through a temporary file and atomic replacement before
unlinking the source. For machine-crash guarantees, also make the compressed files and manifest durable before
removing their originals.

### 6. P3: the disk report's total silently excludes build caches and Git

Location: `scripts/disk_report.py:21`, `:26`, and the total label at `:62`.

`walk` excludes every directory named `.git`, `target`, `node_modules`, `__pycache__`, or `.pytest_cache` before
counting bytes. The report nevertheless calls the result the root's "total", and its docstring describes sizes
as `du` counts them.

Failure scenario: a Rust build cache grows under `native/target`, or a job copy contains a large target tree. The
project total and job-copy subtotal omit it, so close-out reporting misses that storage use. The filesystem-wide
free-space line does not explain which directory consumed the missing bytes.

Confirmed with a temporary root containing one allocated 4,096-byte file under `target`: `walk` counted zero bytes.
This is a reporting issue, not a deletion risk. Include those allocations or label the exclusions explicitly.

## Checks and limits

- Ran `OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
  .venvs/py-rust023/bin/python -m pytest -q tests/test_disk_retention.py`. All 10 tests passed.
- Ran only small, single-process diagnostics with the same thread caps. All destructive scenarios used temporary
  files. No real checkpoint or panel output was changed.
- Inspected installed SB3's `CallbackList` and `CheckpointCallback`. Callback ordering is correct for successful
  current-process saves. The warm-start anchor and the normal drifting-name milestone arithmetic also match the
  intended schedule. The failure in finding 1 is recognition of files left by an interrupted earlier process.
- Confirmed two fresh local gzip compressions of identical bytes produced identical compressed bytes. The helper
  fixes the timestamp, filename, and compression level, verifies the decompressed SHA-256 and size, and refuses a
  mismatched existing gzip. No issue found in that local determinism or round-trip logic. Cross-version zlib byte
  identity was not tested.
- Confirmed `--record-from` uses the shared reader for explicit `.gz` paths and fallback from a missing plain
  path. Existing plain-file reading remains available.
- Searched checkpoint use across `scripts/` and `logs/*.sh`, including ignored shell files. Findings 1 and 3 cover
  the important recovery interactions; plan-specific older readouts must also be retained when selected.
- `git diff --check` passed. The known pre-existing
  `tests/test_shop09_versioning.py::test_trained_version_registry_covers_ov2_models` failure was not rerun or
  attributed to this change. No broader suite or real-job smoke was run under this read-only review brief.

Findings 1 through 5 need fixes before using the destructive retention and finalization steps.

OBJECT
