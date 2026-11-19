# shop25 A3 r1: Opus council review (19 Nov 2026)

Reviewed: `round25/amendment_A3.md` r1 (sha256 4c073277b80c70e8..., commit f7d976ca8), against A1 (adopted), A2 (adopted
r5), `round25/chunks.tsv`, `stageB_scripts/{dispatcher,runner,watch3,pull_chunk}.sh`, AGENTS.md "MacBook power rule",
and `scripts/shop25_check.py` (`read_manifest`, `manifest_failures`). The owner's choice of which machine works is out
of scope. Read-only; no ssh; one core.

## What I checked locally
- The live Linux `jobs/shop25/logs/runner.sh` is byte-identical to the committed `stageB_scripts/runner.sh` (`cmp`), and
  `jobs/shop25/run` is at d02654fca. So item 3.3's "same chunk command as B26" holds on Linux, given the same `PY` and
  W=8 as B26's launch row (the launch row should show both).
- `runner.sh` with a one-row queue `queue_linux_<chunk>.tsv` reads its stop file as `STOP_queue_linux_<chunk>`, so the
  existing `STOP_queue_linux` does not block it. It runs the one row, then exits with "queue empty".
- Checker with several rows for one chunk, a synthetic call of `manifest_failures`:
  - One `done` Linux row plus `excluded` rows for a Mac duplicate and a failed Linux copy: no failures.
  - The excluded Mac copy's results also given: refused ("results files outside the counted chunks").
  - Both copies marked counted: refused ("counted chunks overlap").
  
  So item 6 is true: the exactly-once tiling and the single counted copy are enforced by the checker. Item 5 and the
  item 3.4 exclusion each need their own extra manifest row, which `read_manifest` accepts.
- Power on the Mac is gated locally by `dispatcher.sh` from its own `pmset` samples. That holds whether or not Linux can
  reach the Mac. A Mac that is away and on battery pauses or holds without any action from the thread.

## Blocking
**B1. Item 3 can move a chunk the Mac has already started, and the justification for 3.4 ("Linux, written first") is
not true in every ordering.**
- **Mac reachable.** Step 3.1 commits the manifest (owner `linux`) before step 3.2 removes the Mac queue row. The
  dispatcher re-reads its queue before each launch, so in that window it can start the row. This happens when the
  chosen chunk is the Mac's next row, which is the case once the two machines meet in the middle.
  - Step 3.2 reads back only the queue file. It does not check the Mac's out folder, and step 3.3 launches on Linux
    regardless.
  - The result is a chunk that started on the Mac and then moved to Linux. That breaks A1 ("a chunk started on either
    machine never moves") and A2 item 7.
  - It also gives a collision that 3.4 does not cover, because 3.4 speaks only of "after being unreachable".
- **Mac unreachable.** The Mac may start the chunk during the outage, before Linux's manifest commit. "Written first"
  then describes the Linux row, not the order in which the chunk started.

**Fix:**
1. When the Mac answers ssh, do the queue step first. Remove the row (new file, then `mv`) and read it back.
2. Wait longer than one dispatcher pass (more than 15 s: a 10 s loop plus the 3 s post-launch sleep), then check three
   things on the Mac:
   - no dispatcher launch line for `B<k>` in `runner_mac.log`;
   - no `logs/chunk_B<k>.log`;
   - no `out/B<k>_mac_<start>`.

   The out folder alone is not enough. The dispatcher writes its launch line and the chunk log at once, but
   `rust_shop_panel.py` creates `--out` only when a worker writes its first `ckpt/*.jsonl`
   (`run_job`, `path.parent.mkdir`, line 293), which comes after interpreter start, imports and the identity build. If
   any of the three exists, put nothing on Linux and leave the chunk with the Mac.
3. Only then commit and push the manifest row, then launch.
4. When the Mac does not answer, keep the current order.

Removing a queue row before the manifest change is the safe direction: at worst the chunk is briefly unowned and
nobody runs it.

Also restate 3.4 as one unconditional rule:
- For any chunk whose manifest owner is `linux` at the time Linux launches it, the Linux copy (or its `linux2` rerun)
  is the only counted copy.
- Every Mac copy of that chunk is `excluded`, whenever it started, whichever copy finishes first, and whether or not
  the Linux copy fails.
- The rule is fixed by this amendment and never reads game results.
- Any collision that gets past the check in step 2 falls under this rule.

State this as **the one explicit exception to A1's "a started chunk never moves" (and A3 item 2)**. It covers only a
Mac start the thread could not see when Linux launched: the Mac was unreachable, or the start came after the step 2
check. Without this sentence, r2 would contradict its own item 2.

## Should-fix
- **S1. No trigger for 3.4 in case (b).**
  - `watch3.sh` reports MAC BACK only while `logs/mac_away` exists and its own `fails` counter is at 3 or more.
  - In case (b), without `mac_away`, a Mac that comes back resets `fails` silently.
  - A re-armed watcher starts again at `fails=0`. Without `mac_away` it wakes on MAC UNREACHABLE every 3 minutes, and
    with `mac_away` it can miss MAC BACK.

  Fix: in case (b) the thread touches `mac_away` (or a separate marker the watcher reads) and carries the failure state
  across re-arms. Also, the thread makes one Mac probe before every Linux launch and on every wake, and runs the 3.4
  queue clean-up as soon as a probe succeeds.
- **S2. A Linux chunk that dies without DONE or FAILED.**
  - `watch3.sh` checks only the unit `shop25-stageB-linux`, not `shop25-<chunk>-linux`.
  - If the unit is killed (OOM, `systemctl stop`, reboot), `runner.sh` writes neither marker.

  Fix: the background wait also ends when the unit is no longer active, and item 5 treats that case as a failed chunk.
  For item 5, use a distinct unit name for the rerun (`shop25-<chunk>-linux2`), or run `reset-failed` first;
  `systemd-run` refuses a unit name that is still loaded.
- **S3. The excluded Mac duplicate, explicitly.**
  - It gets its own manifest row (owner `mac`, its `from_mac/...` out, status `excluded`) and is never passed to
    validity.
  - If it FAILs (which stops the dispatcher under A2 S6), it is not rerun under A2 item 7. The dispatcher is restarted
    through the lock, and the failure is logged.
  - Say whether a running duplicate is left to finish or stopped. Stopping it marks it FAILED and stops the dispatcher.
- **S4. Evidence in the Linux launch row.** Record the manifest commit, the case (1a, 1b or 1c) with its evidence (the
  owner's words, the watcher line, or the BATTERY event id and the timer time), and the last Mac probe (time, the Mac's
  highest started chunk, and the queue read-back).
- **S5. Case (c) with a late yes.** State that a yes after the timer has fired and Linux has launched still gives the
  Mac a `PERMIT_BATTERY` for the current episode (if it is still the same episode), and the Linux chunk finishes on
  Linux (item 4). The text already implies this.
- **Note (not a fix).** Case (b) can fire on a network blip while the Mac is still running on AC. Validity holds; at
  worst Linux spends 3 h on a chunk the Mac would have played in 44 min. The tail of Stage B can also end up to about
  3 h after the Mac's queue empties. Both are the owner's trade-off.

## Answers
- **Q1.** Validity: yes.
  - The manifest keeps one counted row per deal range, and the checker refuses gaps, overlaps, or a given excluded copy.
  - Dispatch reads only availability, power, start state and completion, never game results.
  - The chunk command is unchanged.

  Power rule: yes.
  - 1(c) is the AGENTS.md rule as written: ask, start the 5-minute timer, and on no or no answer run on Linux. That
    takes back A2's wait-for-AC override for unstarted chunks only.
  - The Mac's paused chunk stays paused on the Mac, and the Mac never runs on battery without a permission tied to that
    episode.

  A1/A2: yes, except B1 (a started Mac chunk can move to Linux).
- **Q2.** Sound for validity: the counted copy is named by a rule fixed before any such chunk has results, and it never
  depends on results or on which copy finishes first. As written, it is not justified in every ordering, and it misses
  the reachable-race case. B1's queue-first check (with the wait) closes the reachable case. The restated 3.4, declared
  as the one exception to A1, covers whatever slips through and the unreachable case, without relying on "written
  first".

r2 with B1 fixed gets AGREE from me; the should-fixes can go in the same revision.

VERDICT: DISAGREE
