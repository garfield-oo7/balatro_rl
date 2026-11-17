# Disk retention code review, round 3

Reviewed the uncommitted changes on `jackdaw-rust-upgrade`, based on HEAD
`05309223a32f06429979cee839642c0703b6bc41`. Read rounds 1 and 2 first, then `git diff`, the four new files
named in the brief, the surrounding trainer and panel code, and the installed SB3 save implementation.
No source edits, commits, training, panels, or games. This report is the only repository file written by the review.

## Findings

No open findings. The three round 2 objections are resolved, and this review found no new defect requiring a fix.

### Round 2 finding 1, P2, resolved: interrupted SB3 saves do not count as complete

Location: `scripts/train_ppo_baseline.py:341-345`.

The check now requires both `system_info.txt` and a passing `ZipFile.testzip()`. The installed
`stable_baselines3/common/save_util.py:323-333` writes all Torch payloads before that final member.
An interruption inside `torch.save` therefore cannot leave the completion evidence. The sidecar requirement
still applies to milestone saves.

Repeated the earlier failure scenario with the installed `save_to_zip_file`, small dictionaries, and a patched
`torch.save` that writes partial bytes and raises `KeyboardInterrupt`. The surviving archive held `data` and
`policy.pth`, with valid CRCs, but `ckpt_complete(..., False)` returned false. An uninterrupted save passed and
loaded with `load_from_zip_file`. No trained policy or environment was involved.

This addresses interrupted saves from this writer. It is not a general guarantee against arbitrary model
corruption or later modification of a previously validated file.

### Round 2 finding 2, P2, resolved: threshold selection survives a resumed save schedule

Location: `scripts/train_ppo_baseline.py:321-332`.

For each periodic or named threshold, selection now uses the smallest complete saved step at or above it.
The pruning interval only controls scan frequency. It no longer determines which checkpoint qualifies.
In a small sequential diagnostic, the round 2 continuation from `final.zip` retained 1,051,470 after subsequent
saves at 1,101,468 and 1,151,466. The permitted regression test also covers that gap and a named threshold.

### Round 2 finding 3, P2, resolved: publication precedes durable source deletion

Location: `scripts/finalize_panel.py:73-79`, with manifest publication at `:51-57`.

Traced the real finalizer on temporary results and JSONL files. For each source, the observed order was:

1. Rename the verified gzip into place, fsync its contents, and fsync its parent directory.
2. Write, flush, and fsync the temporary manifest, replace `finalized.json`, and fsync OUT.
3. Unlink the source and fsync its parent directory.

The nested JSONL case fsyncs `ckpt/` for gzip publication and source deletion, and OUT for manifest publication.
Before each unlink, the diagnostic also checked that the published manifest contained the source record and
the gzip reproduced its original bytes. A finished rerun returned the same record.
These are the required durability barriers. This was a call-order and filesystem diagnostic, not a power-cut test.

## Answer to the incomplete first-save question

The earlier save is not pruned when it completes.

At `scripts/train_ppo_baseline.py:370-371`, a failed completeness check is retried on later scans.
At `:321` and `:328-331`, the first qualifying complete save is recomputed from the current disk contents on
every scan. Selection is not cached. An incomplete save is outside `done`, so `:332` cannot prune it.
Once it completes, it becomes the earliest qualifying step and enters `keep` before the deletion list is built.

Confirmed with the real pruning callback and temporary SB3 archives. With a 1,000,000 threshold, N=1, complete
saves at 1,099,956, 1,149,954, and 1,199,952, and a missing sidecar at 1,049,958, the first scan kept the incomplete
1,049,958, the temporary threshold choice 1,099,956, and the latest save 1,199,952. After writing the missing
sidecar, the next scan kept 1,049,958 and 1,199,952 and removed 1,099,956. A further scan retained 1,049,958.
The diagnostic enabled both the periodic threshold and the same explicit `keep_at` threshold.

Thus the later save can temporarily represent the first *complete* save past a threshold. When the earlier
save completes, the earlier save gains protection and the later substitute can expire.

## Checks and limits

- Ran once:

  ```sh
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1 \
    PYTHONDONTWRITEBYTECODE=1 .venvs/py-rust023/bin/python -m pytest -q -p no:cacheprovider \
    tests/test_disk_retention.py tests/test_shop19.py
  ```

  Result: **49 passed in 10.03s**. This is a test result, not a training or performance measurement.
- Small diagnostics ran sequentially with the same thread caps and temporary files only. No real checkpoint
  or panel output was changed.
- Read all of `scripts/raw_files.py`, `scripts/finalize_panel.py`, `scripts/disk_report.py`, and
  `tests/test_disk_retention.py`. No additional issue found in the compressed reader, gzip verification,
  disk accounting, or protocol diff within the requested scope.
- `git diff --check` passed. SHA-256 checks confirmed that all seven reviewed source, test, and protocol files
  were unchanged during this review.
- Did not run the known pre-existing version-registry failure, a broader suite, or a real-job smoke.
  No further agents were started.

AGREE
