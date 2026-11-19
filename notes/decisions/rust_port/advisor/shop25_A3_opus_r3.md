# shop25 A3 r3: Opus council review, round 3 (19 Nov 2026)

Reviewed: `round25/amendment_A3.md` r3 (commit 716d7e96a, sha256 302ba79da279e5ab...), against my r2
(`shop25_A3_opus_r2.md`, AGREE with condition C1), Sol r2 (`shop25_A3_sol_r2.md`, DISAGREE), A1, A2,
`stageB_scripts/{dispatcher,runner,watch3}.sh`, `scripts/rust_shop_panel.py`, `scripts/shop25_check.py`
(`manifest_failures`) and AGENTS.md "MacBook power rule". `git diff 786b0f3fd 716d7e96a` on the amendment: every
changed line maps to an entry in its r3 Revisions list; items 1(b), 7 and the status scope are unchanged.
The owner's choice of machine is out of scope. Read-only, no ssh, one core. I take the thread's fact (the Mac queue
lists B05-B25 in ascending order, one line each) as given; the fence no longer depends on it.

## C1: met
Item 2.1 carries C1's text verbatim: line order, never-started witness, and check plus `mv` in one ssh command chained
with `&&`. Item 2's lead-in also states the line-order rule.

## Sol r2's race: closed by the witness re-check (item 2.3)
I checked the argument against the code:
- `dispatcher.sh:99-101` selects the first non-blank, non-`#` line whose `$J/$out` does not exist. Each scan reads one
  open file. A `mv` swaps the name, not the inode, so a scan in progress reads the old file to the end.
- A scan of the old file reaches C's line only if W's out folder existed when that scan tested W's line, because W
  comes before C and W's out was missing at the precondition.
- Out folders only ever appear. No Stage B script removes one, and `rust_shop_panel.py:668` makes `--fresh` refuse an
  existing `--out` rather than delete it. So "W has no out folder after the `mv`" means W had none at any earlier
  moment, and no old-file scan can have passed W. The start-line and chunk-log checks in 2.3 add margin; the proof
  needs only the out folder.
- If 2.3 fails, item 2.5 puts C back and leaves the manifest unchanged. Even if the Mac did start C from the old file,
  C stays Mac-owned and Linux never runs it. A re-added line whose out exists is skipped, so nothing runs twice.
- The lock in item 2 serializes queue edits, so no thread write can slip between the check and the `mv`.

The fence no longer depends on how long the dispatcher takes to launch. Item 2.4 (more than 30 s, C absent, no start
evidence) is now only a backstop.

## Other r2 points
- N1-N5 are all taken: target excludes rows with Mac start evidence (item 2), rerun queue `queue_linux_<chunk>_2.tsv`
  (item 4), DONE/FAILED markers not the exit code (item 4), wake only on creating `mac_unreach` plus `failed_ack`
  (item 6), and `mac_away` clearing, the returned reserve's out path and "last row waits" (items 1a, 3, 2).
- Sol r2's small points are taken: one battery episode for answer, timer and fresh check (1c); a yes before launch
  cancels it (1c); reserve refill on reconnect (item 3); item 5's rerun waits for item 1.

## Nits (none blocking; for the implementation)
- **R1.** The precondition script should parse the queue exactly as `dispatcher.sh:99-101` does: skip blank and `#`
  lines, take the out column, and test `$J/$out`. If it picks W by any other rule, the proof no longer covers it.
- **R2.** `watch3.sh:43` still keys "LINUX runner ended" on the unit `shop25-stageB-linux`. With the new unit names
  it fires on every pass unless `logs/linux_ended_ack` exists. Keep that ack in place, or key the rule on the A3
  units. The `failed_ack` skip should also cover the Mac `FAILED` lines the probe returns (`watch3.sh:16`), not
  only the Linux loop.
- **R3.** If ssh drops in the middle of a claim, `logs/queue_edit.lock` stays on the Mac. Clear it by hand after
  checking that no thread edit is running, as for `dispatcher.lock`. This affects liveness only.
- **R4.** While a Mac chunk is before its first checkpoint, the first line with a missing out folder is that running
  chunk, which has start evidence, so the precondition fails. That is the safe outcome: retry after the next start,
  and do not log it as a broken fence.

## Answers
- **Q1. Yes.**
  - Stage B validity: the chunk command is unchanged (`runner.sh`, W=8, the same flags as B26). Item 7 keeps one `done`
    row per chunk and every superseded attempt as its own `excluded` row. `shop25_check.py` `manifest_failures`
    requires the counted rows to tile the block exactly once (no overlap, full cover), each counted out to hold
    exactly its deals, and no given output from an uncounted row. Dispatch reads only availability, power and completion.
  - Power rule: item 1(c) follows AGENTS.md (ask first, 5-minute timer, Linux on a no or no answer, logged), tied to
    one episode. The Mac still runs on battery only with a `PERMIT_BATTERY` for that episode, and `dispatcher.sh:57-66`
    enforces this on the Mac whether or not Linux can reach it.
  - A1/A2: no started chunk moves. Linux reruns stay on Linux (item 5), as the Mac's do under A2 item 7. A row going
    back to the Mac gets its manifest row before its queue row (item 3, as A2 item 3 requires). A3 replaces A2 item 2's
    "Linux starts nothing more" and item 4's "no Linux fallback", which its status line declares.
- **Q2. Yes.**
  - The claim is exclusive: the witness argument above, with a void on any failed or inconclusive check.
  - A claim cut short (for example, ssh drops after the `mv`) leaves C unowned and unrun, which is safe.
  - The reserve keeps Linux working one chunk deep (about 3 h) through an outage. It cannot break the fence, because
    it was claimed while the Mac answered and Linux starts only claimed rows. The refill on reconnect and the return
    to the Mac when nothing else is left keep it from stranding work. The last unstarted row always waits for the Mac.

My AGREE on r2 carries over to r3: C1 is met, and nothing new blocks Stage B validity, claim exclusivity, the power
rule or A1/A2.

VERDICT: AGREE
