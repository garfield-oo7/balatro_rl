# shop03 freeze review — Sol round 2

Reviewer: fresh GPT-6.1-Sol, high reasoning effort, 10 November 2026.
Reviewed `51460d0990bc9513f8f000c49829ab5424e9c9a7`, branch `jackdaw-rust-upgrade`,
against round 1 and `git diff 0748f5b 51460d0`.

**OBJECT.** B1, B3 and B4 are resolved. B2's status propagation and narrowed termination
guarantee are resolved, but the new append-only launch log leaves recovery monitoring
ambiguous: an earlier attempt's end marker satisfies the documented watcher condition.
Resolve this before freezing. No recipe change, training, panel or native rebuild is needed.

## Remaining blocker: scope the completion marker to the current launch attempt

`first_campaign/build/launch_mac.sh:46` appends every attempt, including `RECOVER=1`, to
the same `logs/first_campaign/lane_K.out`. Pre-registration lines 93–98 say the watcher
ends on `LANE_EXIT` in that file **or** disappearance of the wrapper PID. Neither the
launcher nor the text records a log offset or identifies a particular attempt's marker.

Concrete allowed sequence:

1. TERM the active lane PID as documented. The lane cleans up its lock and exits 130;
   the surviving wrapper writes `LANE_EXIT 130` and exits 130.
2. Record the recovery amendment and run the supported `RECOVER=1` launch for K.
   Preflight can pass, and the new trainer starts. The old marker remains in `lane_K.out`.
3. A watcher implementing the documented presence condition immediately finishes on
   that old marker while the new wrapper is still running. The PID alternative does
   not prevent this because the conditions are joined by OR.

This also occurs after an ordinary trainer error that returns through the wrapper.
It is a monitoring defect, not evidence that a copy passed its gates: the separate
`lane_done` rule correctly prevents that inference. A heartbeat is useful fallback,
but does not make this completion wake refer to the recovery job.

**Required resolution:** preserve attempt identity in the supported launch/monitor
contract. For example, archive the previous lane output before each launch and start a
new file, or use a unique attempt log with its path recorded beside the PID. Alternatively,
keep appending but record the pre-launch byte offset and require the watcher to inspect
only bytes after that offset. Bind the watcher to that attempt's PID as well. Preserve
previous logs as evidence. A small shell/log diagnostic covering old marker + live new
attempt is sufficient; do not train to test this. The successor runs thread must still
arm and verify its actual wake mechanism before production launch.

## Round 1 fixes and the requested Mac checks

- **B1 resolved.** All requested lane seeds are preflighted before the launch loop:
  frozen HEAD, clean checkout, absolute campaign interpreter's module digest and package
  version/run folder, input files and absent locks. The environment explicitly passes PY,
  NATIVE and K and removes acceptance overrides. The manifest-check obligations now name
  their owners and stop action. Those checks remain real launch duties, not automatic
  manifest enforcement by the lane.
- **B2 partly resolved as described above.** The wrapper preserves ordinary return codes;
  isolated diagnostics returned and printed 0, 1, 7 and 130 correctly. The text accurately
  excludes wrapper death, SIGKILL and machine loss from the marker guarantee and names
  TERM to the lane PID as the supported stop.
- **B3 resolved for the requested readout.** The script names and excludes a pair when
  either copy is absent. Synthetic CSV diagnostics cover a missing control, missing
  treatment, negative available-pair result, no pairs and a partial paired panel: respectively
  NO MEASURED READING, NO MEASURED READING, HURTS, NO MEASURED READING and an assertion.
  Three complete positive pairs still give HELPS. The confidence interval and three-pair
  requirement for HELPS are unchanged. Executing the old and new script against existing
  historical CSV data gives byte-identical stdout for shop01c, shop01c3 and shop02 versus
  shop01b, including their HELPS verdicts. This change does not alter those recorded results.
- **B4 resolved.** The C comparison now selects `--run shop03`; the scripted-C panel
  command supplies the six intended agent names, `--arms C`, output and recording flags,
  with stopped copies excluded and disclosed.
- **Shell portability:** the launcher introduces no apparent Bash-4-only construct.
  `${RECOVER:+RECOVER="$RECOVER"}` is valid shell parameter expansion: unset RECOVER
  supplies no assignment; a set value supplies one environment argument. Isolated Linux
  Bash diagnostics confirmed absence, `1`, and a value containing spaces, with the PY path
  also containing spaces and LANE_TOTAL removed. This is not an execution test of macOS
  Bash 3.2 or BSD utilities; none was available locally. The repeated `env -u` form is
  appropriate for the stated Mac launch and is not itself an objection.
- **PID semantics:** `$!` names the background env/nohup/caffeinate launch process, not
  necessarily the inner Bash PID. Treat it as the launch/supervisor lifetime identifier;
  the existing text correctly directs supported termination to the lane lock PID instead.
  Do not use the recorded supervisor PID as a trainer process-group identifier. This does
  not resolve the stale-marker problem.
- **Recovery locks:** the preflight deliberately rejects any existing lock, including a
  stale post-reboot lock. That is consistent with the lane's existing instruction at
  `scripts/shop03_mac_lanes.sh:27` to remove stale locks after a reboot. Verify that the
  old job is gone before removing one; RECOVER must not bypass a live lock. No new blocking
  recovery defect follows from this check.

## Limits

The working checkout was clean and at the requested commit before review. No code edits,
commits, training, panels, game simulation, Mac SSH, or full test-suite execution. Diagnostics
used the specified py-rust023 interpreter with `taskset -c 5`, `OMP_NUM_THREADS=1` and
bytecode writing disabled. Fabricated CSV identifiers were 796701–797000; historical
checks only read existing CSVs and played no games. All diagnostic output was captured
in memory; this report is the sole file written. Mac module/no-job/data-directory facts
remain supplied evidence, not independently verified observations. Approved plan A10,
route A12 and contract A11 are not reopened.

AGREE requires one final round after the attempt-scoped monitoring fix. There is no
owner experiment decision introduced by this finding.

OBJECT
