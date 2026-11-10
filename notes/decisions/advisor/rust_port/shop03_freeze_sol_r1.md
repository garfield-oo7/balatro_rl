# shop03 freeze review — Sol round 1

Reviewer: fresh GPT-6.1-Sol, high reasoning effort. Reviewed commit
`0748f5b1bf5dd3004a12b81f9beda42e9b5c8429`, branch `jackdaw-rust-upgrade`, on 10 November 2026.

**OBJECT.** The recipe and native-folder registry change match the approved experiment. Fix the launch
environment/termination contract and the readout commands and missing-control case before freezing. No new
experiment choice, native rebuild, acceptance rerun or panel is needed to resolve these findings.

## Scope and evidence

Read the pre-registration, its draft at `092e113`, the diff to `0748f5b`, plan, owner answers, build notes,
native build's Campaign module section, A10–A12, handoff, thread audit's required brief, campaign protocol,
lane, trainer, registry, gates, both verdict scripts, Rust shop-panel driver and both specified test files.
The approved plan, route and face-down contract are not reopened.

No Mac access, training, panels, game simulations or test suite runs. The launch thread's Mac observations
and its 30-passed/1-skipped test result are supplied evidence, not independently verified here. Small
diagnostics used `taskset -c 5`, `OMP_NUM_THREADS=1`, the specified venv, and disabled bytecode writes.
Verdict diagnostics used in-memory fabricated CSV rows with identifiers 796701–797000; no game seeds were
played. Shell diagnostics used only short subprocesses and captured stdout. This report is the sole write.

## Blocking findings

### B1. The documented launch does not reliably select the pinned campaign interpreter

Pre-registration lines 69–72 name `PY=~/jru/native_obs/campaign/venv/bin/python`, but the command reads `$PY`
inside a single-quoted `bash -c` script. A shell assignment before that command is insufficient unless
exported. A diagnostic with an unexported parent `PY` printed `child PY=<>` in the child bash.

The lane explicitly falls back to `~/jru/native_obs/int/venv/bin/python` when NATIVE is set and PY is empty
(`shop03_mac_lanes.sh:45–46`). This can select a different module, directly contradicting the frozen binary
requirement; it can also simply fail to launch. Neither the lane nor `native_provenance()` enforces c25bdbf6:
the former checks importability, the latter records provenance. Therefore “a manifest that differs stops
the launch” must be an explicit coordinator preflight/monitoring obligation, not an assumed automatic gate.

**Required:** make the command self-contained, for example pass
`PY="$HOME/jru/native_obs/campaign/venv/bin/python"` in the environment of `nohup`, and quote `"$PY"` inside
the wrapper; or set/export that absolute interpreter inside the wrapper. State who checks module digest,
checkout commit, native tree and dirtiness before production training, and how a mismatch prevents training.
Do not use a production trainer as the preflight that discovers a wrong binary after learning has begun.
Ensure acceptance-only environment overrides such as LANE_TOTAL and GATE_EVERY are absent/defaulted.

### B2. `LANE_EXIT` is not an unconditional termination marker

Pre-registration lines 72–76 promise an end marker “whatever the reason.” The trailing echo handles a normal
lane return, a broken-check return and an observed trainer crash while the wrapper remains alive. It also
handles TERM sent specifically to the active lane PID in its lock: that lane traps TERM, exits 130 and lets
the surviving wrapper echo the status. It does **not** cover TERM to the outer `bash -c`, termination of the
wrapper/process group, SIGKILL, host crash, reboot, or failure before the wrapper starts. A diagnostic TERM
to that outer bash returned -15 and produced no marker. Separately, `false && true; echo "LANE_EXIT $?"`
printed `LANE_EXIT 1` but the wrapper itself returned **0** because echo succeeded.

**Required:** specify the supported stop PID and boundary, preserve the captured lane status as the wrapper's
exit status, and either implement appropriate wrapper traps/child cleanup or narrow the marker guarantee.
The wake/monitor must detect missing-marker abnormal termination from process/lock state and must distinguish
`lane_done`, fired gates and failures; `LANE_EXIT 0` alone is not successful training. A missing marker must
not leave the run owner asleep indefinitely. No shell can promise a marker after SIGKILL or machine loss.
This can be resolved with an accurate frozen launch/monitor contract; it does not demand a new lane design.

### B3. A stopped control copy has no runnable pre-registered readout path

`logs/shop01c_primary.py --arm shop03 --base shop02x --data ...` is valid and works for complete matched
copies. But the code only checks for a missing **arm** (`:39–41`). If shop03_sK exists and shop02x_sK is
absent because its own pre-registered gate fired, `r[base]` is empty and the coverage assertion at `:43`
raises. This is an allowed experimental outcome, not malformed input that can be assumed away.

In-memory reproduction: three complete fabricated pairs produced HELPS; removing only shop02x_s2 while
keeping shop03_s2 produced `AssertionError('rows must cover the same 300 panel seeds')` rather than a verdict.
The primary shop03-versus-shop02 comparison is unaffected because its three bases already exist.

**Required:** freeze handling of missing copies on **either** side and provide a runnable readout for it.
Recommendation: mark each absent pair explicitly, retain the stopped-copy/robustness disclosure, use only
complete 300-game pairs for the available-pair interval, forbid HELPS without all three pairs, and apply the
existing HURTS/NO MEASURED READING rule to the available pairs. No pairs means NO MEASURED READING. Distinguish
an absent stopped copy from a partial/mismatched panel, which should continue to fail closed. Do not wait
for the outcomes to decide how stopped controls enter the report.

### B4. The documented C-verdict invocation selects the wrong recipe

Secondary readout 2 (`preregistration.md:110–111`) names `logs/shop01_primary.py` with only `--data`.
Its argparse default is `--run shop01`; it therefore reads shop01_sK, not shop03_sK. On Rust data with no
shop01 rows it can silently print NO MEASURED READING for the wrong recipe.

**Required:** document the actual invocation with the official-wheel Python:

```
~/jru/venvs/py-rust023/bin/python logs/shop01_primary.py --run shop03 --data data/jackdaw_0.2.3/per_seed.csv
```

For complete reproducible panel commands, also supply `--agents` to `rust_shop_panel.py --arms C`, which
requires that argument: `shop03_s1 shop03_s2 shop03_s3 ft01_s1@1M ft01_s2@1M ft01_s3@1M` for the stated C
comparison, restricted to available copies with stopped copies disclosed. Preserve the approved ordering.

## Answers to the six review questions

1. **Recipe/registry: pass, conditional on B1's interpreter selection.** NATIVE=1 composes the stated flags,
   five envs, four stepping threads, two learner threads, warm-start paths, run names and 2,001,472 target.
   Only shop02x adds freeze-trunk. `load_for_resume` loads weights/optimizer/counter, overrides lr/entropy,
   and re-applies trunk freezing for the control. `run_dir()` uses the installed package version. All **24**
   shop03/shop02x registry entries (six finals and eighteen checkpoints) point at the native folder and the
   right milestones, with baseline-equivalent evaluation flags. Official-wheel evaluation selects the stated
   data folder; it must not run from the campaign venv. The two changed registry tests check this wiring.
2. **Primary formula and complete-pair control: pass; commands/edge cases: B3 and B4.** The primary script
   computes each training copy's paired differences, then the game-wise mean across copies, with 1.96 times
   sample sd / sqrt(300). HELPS needs three copies and lower CI > 0; HURTS uses upper CI < 0 over copies
   present. The same code accepts `--base shop02x`. Predictions +0.3 to +1.0 and 0 to +0.6 are numeric,
   low-confidence, and fixed before shop03 panels: draft OPEN 5 is resolved. Treat these as predictions of
   the respective copies-mean differences, not required CI bounds; they cannot replace the verdict rule.
3. **Stop rules: pass.** At +250k/+500k/+750k the lane runs inverse trunk + health + S1–S3 for shop03, trunk +
   S1–S3 for shop02x. Health thresholds apply only through +500k; the +750k call still checks sidecar validity
   and reports but does not fire those thresholds. Finals gate trunk identity/movement; final S1–S3 is only
   a readout. Fired gates stop/rename that seed and return 0. Therefore the chained control starts, as
   disclosed. **Acceptable:** it is a separately warm-started independent arm with its own gates, not a
   continuation of the failed treatment. No change to that behavior is required. The per-RUN fired-file scan
   blocks subsequent starts/recoveries of other seeds until matching waivers exist; it does not stop already
   running sibling seeds. The wording correctly limits this to new starts/recovery. Stopped copies remain
   reported; restarting/waiving requires the recorded amendments. B3 must cover a control that also stops.
4. **End marker: fail as universally stated; B2.** Ordinary nonzero exits are printed but masked in the wrapper
   status; TERM depends on which PID receives it. A machine crash cannot produce that echo.
5. **Q6 reconciliation: adequate.** Given the supplied fresh Mac facts, the native three-lane measurement,
   parked port work and exclusive campaign ownership, three native lanes use what the port leaves. This is
   not a request to reopen the approved allocation. Refresh the no-job check immediately before launch.
6. **Blocking versus notes:** B1–B4 above block the freeze. The following are clarifications, not new
   experimental decisions.

## Non-blocking notes and freeze bookkeeping

- “+1M” is a target: with inherited n_steps=512 and five envs, PPO completes 391 rollouts = **1,000,960** new
  steps on an uninterrupted run, final counter **2,002,432**, not exactly 2,001,472. The milestone filenames
  remain correct. Record actual counters, including recovery-dependent rollout rounding, in results.
- “Training deals ... from game 0” is imprecise. SB3 load retains the zip's training seed and calls
  `env.seed(seed)` in model setup. NativeVecEnv's first reset receives numeric seeds K+i; the native base
  uses their decimal strings, increments its episode counter, then generates prefix-counter deals on
  unseeded resets. The two arms use the same scheme and no panel seeds, so the approved comparison is
  unaffected. Describe this actual scheme rather than asserting that the first deal is TRAIN<K>x<i>_0.
- The CI averages these fixed trained copies over paired panel games; it is not a confidence interval over
  the population of future training copies. Keep per-copy outcomes and robustness visible. This is the
  approved existing rule, not a reason to change it during freeze.
- The narrative “16 bytes of macOS metadata” is stronger than native build.md: it says probably metadata,
  not investigated. Retain “probably” and the actual spot-check evidence; no native revalidation is requested.
- Hand-event files support sale/use review triggers; by themselves their columns do not prove the final
  joker count or an Ankh's post-use edition. The board-dump/Ankh readouts may need state tracing during the
  readout phase. They remain secondary review triggers, not a substitute for the primary verdict.
- The opening claim that the document is already frozen is prospective at this commit: the hash sidecar/log
  entry are still freeze-and-launch duties. After resolving findings and obtaining AGREE, log the **final**
  document sha256 and commit before launch. Subsequent changes need dated amendments as the protocol says.
- This review does not authorize launching without the successor run thread and its verified wake mechanism.
  Preserve the sole-writer CSV boundary and unique cache folders from the handoff.

AGREE is available after these concrete launch/readout fixes receive a fresh round. Do not train or play
panels to resolve them.

OBJECT
