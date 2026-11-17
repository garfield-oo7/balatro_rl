# shop03 freeze review — Sol round 3 (final)

Reviewer: fresh GPT-6.1-Sol, high reasoning effort, 10 November 2026.
Reviewed commit `4190d128eee9c2efbb1cd8e245e2feb381cc6e81`, branch
`jackdaw-rust-upgrade`, including `git diff 51460d0 4190d12` and the round-2 report.

**OBJECT.** The ordinary recovery stale-marker case is fixed. One remaining blocker
is the same-second concurrent-launch collision: attempt log creation is not exclusive.
This is round 3; the decision now goes to the owner, not another automatic review round.
The approved recipe, native route A12, plan A10 and face-down contract A11 are not reopened.

## Blocker: two launchers can still share one attempt log

`first_campaign/build/launch_mac.sh:43-44` computes a seconds-resolution UTC attempt
and checks that each output path does not exist. Line 52 subsequently opens that path
with ordinary `>` in the background command. The absence check and creation are separate
operations; no launcher lock or exclusive file reservation joins them.

Concrete interleaving for two invocations containing the same lane K:

1. Both finish preflight before either lane has acquired its run lock.
2. Both receive the same UTC timestamp and pass line 44 while the log is absent.
3. Launcher A opens the output and starts its supervisor/lane. Launcher B then opens
   the same output with `>`, truncating A's evidence, and starts its own supervisor.
4. The lane's mkdir lock can prevent duplicate training, but cannot prevent the output
   collision: it is acquired inside the lane, after the wrapper log has been opened.
   The losing lane returns an error and its wrapper writes `LANE_EXIT 1` into the shared
   file while the winning lane can remain alive.
5. Both launch.txt entries have the same lane and attempt token and the same output
   path, but different PIDs. Default or explicit-attempt selection cannot distinguish
   the attempts reliably, and even a watcher holding the winner's PID ends on the
   loser's marker because markers correctly take precedence over PID checks.

The guard **does** reject a sequential same-second retry once the first file exists.
The issue is specifically overlapping launchers, not ordinary serialized recovery.
Nevertheless, the requested same-second collision case violates the stated contract
("always a new file", earlier evidence preserved, one attempt's marker cannot end
another attempt's watcher). It recreates the monitoring failure that round 2 blocked.

Evidence: a deterministic, in-memory shell diagnostic placed a synchronization barrier
between the actual `[ ! -e "$OUT" ]` predicate and ordinary `>` opens in two Bash
processes. Both predicates passed. After A wrote its running output, B's open truncated
it and wrote `LANE_EXIT 1`; the diagnostic asserted that marker was visible while A
remained alive. A subsequent sequential predicate correctly rejected the existing path.
The diagnostic isolates the file-operation ordering; it did not execute the launcher,
start a trainer, or exercise a real lane lock. The production ordering and lock placement
were checked directly in `launch_mac.sh` and `scripts/shop03_mac_lanes.sh`.

Resolution options for the owner: require genuinely exclusive parent-side log/attempt
allocation before backgrounding, or serialize launch invocations with an atomic launcher
lock held across preflight and log allocation. A collision must fail before starting the
colliding wrapper or publishing its launch.txt identity. Merely enabling noclobber on
the background redirection is insufficient if the parent still publishes a duplicate
attempt identity bound to the existing output. This needs no experiment recipe change.

## What passed

- **Ordinary round-2 recovery scenario:** new timestamped logs retain previous output;
  launch.txt records the attempt, supervisor PID and output path. The watcher resolves
  that record once, rather than following subsequent launch.txt additions.
- **Selection:** `grep '^lane K attempt '` plus `tail -n 1` selects the latest record for
  that exact lane under the generated format, excluding other lanes. A full generated
  timestamp supplied as ATTEMPT selects that timestamp; generated timestamps have fixed
  length, end in Z, and contain no regex metacharacters. Prefix input is not exact-match
  validated, so operators should supply the full recorded token.
- **Quoting:** the local script is Bash. `$SSH` intentionally splits the default `ssh mac`
  into command and host; the remote command is one quoted argument. The unquoted remote
  tilde expands in `cd ~/jru/wt_launch`; OUT is single-quoted inside the remote command,
  and marker substitutions/variables are escaped until the remote shell evaluates them.
  Generated K, PID, timestamp and path values contain no problematic shell characters.
  The remote command uses syntax compatible with sh and zsh. Local execution against
  /bin/sh and /bin/bash passed; macOS zsh itself was not available or tested.
- **Marker/PID ordering:** the marker is read first; if absent and kill -0 fails, it is
  read again before GONE is reported. This closes the ordinary exit-between-checks race.
  An existing marker wins even when its PID has disappeared. LANE_EXIT is notification,
  not success: the printed lane status and lane_done / .fired / stopped artifacts remain
  the outcome evidence. The watcher intentionally exits 0 for any observed LANE_EXIT.
- **Independent local watcher diagnostics:** with both /bin/sh and /bin/bash as simulated
  remote shells, stale old LANE_EXIT 130 plus a live latest attempt waited for the latest
  LANE_EXIT 0; explicit old attempt returned its own 130 marker; absent PID without marker
  returned GONE with status 3; no matching attempt returned NO_ATTEMPT with status 1;
  ten consecutive empty/failed polling responses returned SSH_FAIL with status 2.
  Initial transport failure separately returned SSH_FAIL with status 1. Both scripts
  passed `bash -n`.

## Non-blocking operational notes and limits

- An actual SSH command can hang beyond POLL: no transport connection/liveness timeout is
  specified here. The ten-failure rule counts completed empty checks, not elapsed time.
  The separate heartbeat remains necessary, as already specified.
- PID reuse after a reboot can delay GONE until the unrelated process exits. PID identity
  is a lifetime heuristic, not proof that a trainer still runs. Inspect artifacts and use
  the heartbeat; do not interpret a live PID alone as training health.
- Preserve the existing obligation to arm and verify the real background wake mechanism
  and heartbeat before production launch, and re-arm for each recovery attempt.
- Review began with a clean checkout at the requested commit. No code changes, commits,
  training, panels, game simulation, Mac SSH, or full-suite tests. Diagnostics ran under
  `taskset -c 5`, `OMP_NUM_THREADS=1`, `PYTHONDONTWRITEBYTECODE=1` using
  `~/.cache/jdvenvs/py-rust023/bin/python`; fixtures and captured output stayed in memory
  (anonymous memfd descriptors), with no on-disk diagnostic artifacts. No game seeds were
  used. This report is the sole filesystem write. Supplied Mac module/no-job/data-dir
  facts remain unverified supplied evidence. Earlier resolved B1/B3/B4 findings were
  not changed by this diff.

OBJECT
