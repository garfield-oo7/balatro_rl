# shop25 A3 r2: Opus council review, round 2 (19 Nov 2026)

Reviewed: `round25/amendment_A3.md` r2 (commit 786b0f3fd, sha256 e7315beb5397db20...), against the round-1 reviews
(`shop25_A3_opus_r1.md`, `shop25_A3_sol_r1.md`), A1, A2 r5, `round25/chunks.tsv`, `stageB_scripts/{dispatcher,runner,
watch3,handover}.sh` and AGENTS.md "MacBook power rule". The owner's choice of machine is out of scope. Read-only, no
ssh, one core. Item 6 is reviewed as described.

## Evidence used
- `dispatcher.sh:96-101`: it scans only when no chunk is running. Each scan reopens the queue by path
  (`done < "$Q"`) and takes the **first line** whose out folder is missing. A `mv` over the file is therefore seen at
  the next scan, and a scan already in progress reads the old file.
- `dispatcher.sh:111-115`: the `chunk <c> start` line is written before the panel launches, and the redirection
  creates `logs/chunk_<c>.log` at launch. Together they mark every start, including a start whose out folder does
  not exist yet.
- `handover.sh`: the dispatcher's stdout goes to `logs/runner_mac.log`, and its queue is `logs/queue_mac_A2.tsv`.
- `dispatcher.sh:88`: a FAILED chunk makes the dispatcher exit. A chunk that fails fast therefore cannot lead to a
  second scan inside the claim window.
- **Assumption (not checked, no ssh, no copy on Linux):** `queue_mac_A2.tsv` lists B05-B25 in ascending order. The
  campaign log is consistent with this: B06 launched first after the handover (row 03:07:51Z).

## Round-1 blocking items
| Item | Resolved? | How |
|---|---|---|
| Opus r1 B1 (manifest before queue; race; started chunk moves) | **Yes** | Item 2 orders the steps: remove the queue row, wait more than one pass, check the start line, the chunk log and the out folder, and only then write the manifest. A failed check voids the claim. No started chunk moves. |
| Opus r1 B1, second half (unconditional counted-copy rule as an A1 exception) | **Moot; I withdraw it** | The rule was needed only if a collision could get past the fence. Under the fence (Q2 below) the Mac cannot start a claimed row, and in an outage Linux runs only a row fenced in advance (item 3). No exception to A1 is needed. |
| Sol r1 B1 (claim exclusive before reassignment; outage uses pre-fenced rows only) | **Yes**, given condition C1 | Items 2 and 3. |
| Sol r1 B2 (fresh eligibility at each start; recovery survives watcher restarts) | **Yes** | Item 1 checks eligibility fresh at each start and the launch row records it. Item 6 keeps `mac_unreach` across watcher restarts, so MAC BACK no longer depends on the in-process `fails` counter. |
| Opus r1 S1-S5, Sol should-fixes | Taken | S1 item 6. S2 items 4-5. S3 moot. S4 item 4. S5 item 1(c). Superseded attempts and the results list are in item 7. |

## Condition C1 (wording; it must go into the adopted text)
Item 2.1 states the fence by chunk number ("below it", "lowest number"), but the dispatcher picks by line order. As
written, "below it in the queue" can also be read as *later* lines, which is the wrong direction. Under r2's own rules
I found no reachable state in which number order and line order disagree for a never-started row:
- `mac2` rerun rows (A2 item 7) are appended at the end, but each already has a start line, so none is "never started".
- A voided claim (item 2.3) returns only a row the Mac has already started, or no row at all.
- A returned reserve (item 3) is appended only when no other row is unstarted. After that the precondition cannot hold
  again.

The fence therefore holds, but its argument should not rest on the queue being in number order. Replace item 2.1's
first sentence with:

> "Precondition: in the current Mac queue file, the first line whose out folder is missing is not the claimed row, and
> that line's chunk has never started on the Mac (no `chunk B<j> start` line in `runner_mac.log`, no
> `logs/chunk_B<j>.log`, no out folder). The precondition check and the `mv` of step 2 run in one ssh command,
> chained with `&&`."

The single ssh command keeps the gap between the check and the `mv` far shorter than any chunk. B09 and B10 are only
10 deals each, so they are the short case to guard.

## New issues (none blocking)
- **N1. Target choice can loop.** The claim takes the highest-numbered row. That row can be a `B<k>_mac2` rerun row, for
  example when B24 fails on the Mac after B25 is claimed. Step 2.3 then voids the claim (the start line exists), which
  keeps validity. But the next claim targets the same row again, so Linux can never refill its reserve. Fix: choose the
  target from the rows with no earlier Mac start for that chunk, and check this before removing the row.
- **N2. Rerun queue.** `runner.sh:16` skips a row whose out folder already exists. The item 5 rerun therefore needs its
  own queue row that names `out/B<k>_linux2_<start>`. Use a new queue file, for example `queue_linux_<chunk>_2.tsv`.
- **N3. Exit code.** After FAILED, `runner.sh` exits 0 with "queue empty", so the unit's state says nothing about the
  result. The background wait in item 4 must read the DONE and FAILED markers.
- **N4. Watcher noise.** Without `mac_away`, a re-armed watcher starts at `fails=0` and wakes on MAC UNREACHABLE about
  every 3 minutes during an outage. Item 6 should wake on UNREACHABLE only when it *creates* `mac_unreach`. The
  existing `out/B*/FAILED` rule (`watch3.sh:41`) fires on every pass while an excluded Linux attempt keeps its FAILED
  marker. Give it an acknowledgement file, or rename the marker once the attempt is recorded.
- **N5. Small text fixes.**
  - Item 1(a): "answers on AC at home" cannot be checked from Linux. Clear `mac_away` on the owner's word, or when a
    probe succeeds and the Mac reports AC.
  - Item 3: a returned reserve changes back both the owner and the out path (`from_mac/B<k>_mac_<start>`).
  - State one consequence: the last unstarted row can never meet the precondition, so it always waits for the Mac.

## Answers
- **Q1. Yes**, with C1.
  - Validity: the chunk command is unchanged. The manifest keeps exactly one `done` row per range, every superseded
    attempt is its own `excluded` row, and the checker enforces both (my r1 synthetic checks). Dispatch reads only
    availability, power, start state and completion.
  - Power rule: item 1(c) follows the AGENTS.md rule as written (ask, 5-minute timer, then Linux on a no or no answer).
    The Mac never runs on battery without a permission for that episode, because `dispatcher.sh` enforces this
    locally, reachable or not. A paused Mac chunk stays on the Mac.
  - A1/A2: no started chunk moves. A2 item 3's "manifest before queue" still applies to rows going to the Mac (the
    reserve return). The claim runs in the safe direction: the queue row is removed first, so at worst a chunk is
    briefly unowned.
- **Q2. Yes**, with C1.
  - The claim is exclusive for three reasons. A scan of the old file stops at an earlier never-started line. Scans
    happen only between chunks. A fast failure stops the dispatcher. Step 2.3's check after more than 30 s backs this
    up.
  - If the claim cannot finish (for example, ssh drops after the `mv`), the row is unowned and nobody runs it, which is
    safe. Linux starts only rows it owns.
  - The reserve keeps Linux useful through one outage, one chunk deep (about 3 h of Linux time), without breaking the
    fence, because it was fenced while the Mac answered.
  - N1 affects how useful Linux is, not validity.

This AGREE covers r2 with exactly the C1 substitution in item 2.1. N1-N5 are recommended in the same edit, but the
AGREE does not depend on them.

VERDICT: AGREE
