# Disk retention code review, round 2

Reviewed the uncommitted changes on `jackdaw-rust-upgrade`, based on HEAD
`05309223a32f06429979cee839642c0703b6bc41`. Read round 1 first, then `git diff`, all four new files named
in the brief, the surrounding trainer and panel code, and the installed SB3 save and callback implementations.
This review made no source edits or commits and ran no training, panels, or games. Diagnostics used temporary
files. This report is the only added review artifact.

## Findings

### 1. P2: an interrupted SB3 save can still pass the new completeness check

Location: `scripts/train_ppo_baseline.py:333-338`, used for retention at `:363-365`.

`ZipFile.testzip()` establishes that each ZIP member matches its CRC. It does not establish that SB3 finished
writing the model. The installed `stable_baselines3/common/save_util.py:319-333` writes members inside a ZIP
context manager. If `torch.save` raises, including `KeyboardInterrupt`, the context managers close the partially
written member and the archive. The resulting ZIP has valid CRCs even though its Torch payload is incomplete
and later model members are absent.

Confirmed without a model or environment: called the real `save_to_zip_file` with small dictionaries and patched
`torch.save` to write some bytes and raise `KeyboardInterrupt`. The surviving archive contained `data` and
`policy.pth`. `testzip()` returned `None`, and `ckpt_complete(path, False)` returned `True`. The real
`load_from_zip_file` rejected the same archive with `UnpicklingError`.

Failure scenario: complete saves at 50,000, 100,000, and 150,000 coexist with that interrupted 200,000 save.
Resume from 50,000 with `--keep-ckpt 2`. The source protection correctly retains 50,000, but pruning counts
200,000 as complete and deletes 100,000. It retains only one of the newest two usable saves, 150,000. The real
pruning callback reproduced exactly that selection. With N=1, it can delete the newest usable save as well.
The protection added for round 1 finding 3 limits the damage but does not repair the completeness test.

Required fix: use successful-save completion evidence, preferably publication through a temporary ZIP and atomic
rename after the save succeeds. For existing archives, require evidence that the whole SB3 save completed,
rather than CRC validity alone. A final member or marker written only after all required model members would
distinguish this interruption. The current truncated-ZIP test covers a different interruption shape.

### 2. P2: a resumed save schedule can lose the first checkpoint past a named step or milestone

Location: `scripts/train_ppo_baseline.py:323-325`, with the assumed interval supplied at `:879`.

Both predicates keep a save only within one fixed interval after the threshold. This equals "the first save at
or past" only while the save sequence has no longer gap. SB3's ordinary `CheckpointCallback` restarts its call
count on resume. Resuming from `final.zip`, rather than a checkpoint on its old save schedule, can create such
a gap. That is an accepted trainer input, and the final ZIP's name does not identify a protected checkpoint step.

Confirmed with the installed `CheckpointCallback`, a save-only stub, and the real pruning callback. With six
environments and 512 steps per rollout, a requested 1,000,000-step run finishes at 1,001,472. Its last ordinary
checkpoint is 999,960. After resuming from the final, the next saves are 1,051,470, 1,101,468, and 1,151,466.
The first save past 1,000,000 is 1,051,470, but its distance from that threshold is 51,470, greater than the
49,998 interval. Neither the million-step predicate nor `keep_at=(1000000,)` protects it. The callback with
N=1 deleted it. With N=2, it also expires once all three later saves exist.

Failure scenario: a plan requests the first saved model at or past 1,000,000, and a continuation uses the final
model from the preceding budget. Training silently prunes the model needed for that readout, despite the explicit
`--keep-ckpt-at 1000000`. The default million-step retention has the same gap.

Required fix: select the first complete saved step at or above each named or periodic threshold from the observed
save steps. Do not infer that selection solely from distance to a threshold and the nominal interval.

### 3. P2: file fsyncs leave the manifest replacement unprotected against a machine crash

Location: `scripts/finalize_panel.py:46` and `:62-66`, following the gzip rename at `scripts/raw_files.py:60`.

The temporary manifest now protects against a torn write during a process interruption. However, neither its
replacement directory entry nor the gzip's new directory entry receives a directory fsync before the plain
source is removed. Fsyncing the regular files does not provide that directory-entry durability guarantee.
This is the remaining machine-crash part of round 1 finding 5.

Failure scenario: while finalizing a JSONL in `ckpt/`, the compressed file is fsynced, the updated manifest is
renamed in `OUT/`, and the original JSONL is unlinked in `OUT/ckpt/`. A machine crash can leave the unlink durable
while the manifest rename is not. The previous manifest survives without the JSONL's verification record.
A retry enumerates only plain JSONLs at `:57`, so it skips that compressed-only file and does not restore its
record. An unpersisted gzip directory entry also lacks the promised durable publication before source removal.

Required fix for machine-crash safety: persist the gzip's parent directory after publishing it, then persist
`OUT/` after replacing `finalized.json`, before unlinking the source. Persist source-directory deletion afterward
if the completed state must survive a crash. A process-interruption-only guarantee must say so explicitly.

This finding comes from the missing durability barriers, not a power-cut experiment. A small trace of the real
finalizer confirmed that its four fsync calls for two files all targeted regular files, with no directory fsync.

## Round 1 fixes checked

- **Finding 1, incomplete saves:** truncated ZIPs and missing or unparsable milestone JSON are now excluded.
  Successful validations are cached per step, while failed validations are retried. The remaining SB3 interruption
  case is finding 1 above.
- **Finding 2, legacy manifests:** fixed. All three retention flags use `argparse.SUPPRESS`, and absent flags stay
  absent from `vars(args)`. The historical manifest comparison in `tests/test_shop19.py` passes. Small parser checks
  also confirmed rejection of either dependent flag without `--keep-ckpt`, and rejection of N=0 and N=-1.
- **Finding 3, recovery protection:** fixed for the trainer's checkpoint names. In `main()`, `:825` constructs the
  current recovery's checkpoint record, `:826` appends the recovery to `old_manifest`, and `:827` assigns
  `manifest = old_manifest`. Only afterward, at `:880-884`, callback construction reads every recovery path plus
  `args.resume`. Thus the protected set sees the current recovery and earlier recoveries. Pruning excludes their
  steps before deleting any sidecars. The new named-step option works on a continuous schedule, with the resume
  gap exception in finding 2 above.
- **Finding 4, interrupted finalization:** fixed for process interruptions. The results guard accepts the plain
  file or its gzip, the permitted interruption test passes, and successful repeated finalization returns the same
  record without recompressing removed originals.
- **Finding 5, torn manifest:** fixed for process interruptions. A temporary-write failure left the previous
  manifest intact in an additional temporary-directory check. The remaining machine-crash limitation is finding 3.
- **Finding 6, omitted build and Git files:** fixed. A temporary root with allocated files under `.git/objects/`
  and `native/target/` yielded both files and their allocated bytes from `disk_report.walk`.

## Checks and limits

- Ran once:

  ```sh
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
    .venvs/py-rust023/bin/python -m pytest -q tests/test_disk_retention.py tests/test_shop19.py
  ```

  Result: **47 passed in 10.67s**.
- Small diagnostics used the same thread caps, ran sequentially, and created only temporary test files. They did
  not load a trained policy, step a game, or touch real checkpoints or panel output.
- `git diff --check` passed. The working diff stayed unchanged during the review.
- Did not run the known pre-existing version-registry failure, a broader suite, or a real-job smoke.
- Used the repository review and writing skills within this independent review. No further agents were started.

OBJECT
