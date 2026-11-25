VERDICT: DISAGREE

Opus seat (claude-opus-5-5, high), council on Round 33 Step 1 amendment A1 (`round33/amendment_a1.md` at 92ffbf62b),
26 Nov 2026. Read against frozen v3 (`step1_prereg.md`, freeze row 1404, 25 Nov 19:37:48Z = 26 Nov 03:37 SGT), Sol
build reviews r1-r3 and `build_design.md` (r1 changes, interface v2). Read-only; no games; Sol's A1 seat file not opened.
The shape of A1 is sound. Two wording gaps (points 1 and 2) can let an over-tight fix through, or mark an arm unresolved
early. Both are text fixes; with them I would AGREE.

## Q1: is one scoped round (A1.1-A1.3) a faithful, conservative extension of section 12?

Yes in shape. Section 12 caps the full review at 3 rounds and does not say what follows a third FIX. AGENTS.md "The
advisor" says "at most 3 rounds, then the owner", and "Autonomy" sends the routing decision to this council. Round 32's
post-r3 route (campaign log lines 1332 and 1351: "Post-round-3 route met", "Pre-declared route after round 3") froze code once the r3 probes passed as red
tests, with no fourth look. A1 is stricter than that precedent. Declaring (a), (b1) and (b2) unresolved now would waste
fixable defects. Launching unverified would be weaker than A1. No fifth round, and a failure goes to the owner: both agree
with the AGENTS.md rule.

1. **Blocking. The A1.1 severity rule leaves out wrongful refusals, and A1.1 does not say what an out-of-scope finding
   does.** r2 F6 (a b2-only error blocked (a) and (b1)) and r2 F8 (the Linux (a) pinned route was refused) were blocking,
   and neither fits A1's four clauses. The r3-fix diff rewrites cap fit, Linux eligibility and active-time accounting. An
   over-tight fix there could falsely cap or refuse b1, which stops the teacher (Q4). Under A1 that would be
   "non-blocking ... does not delay launch". Replace A1.1's third bullet and last sentence with:
   > - under this severity rule: blocking if it can admit wrong evidence, move a gate, certify a capped or failed run,
   >   let a run exceed its frozen cap undetected, or refuse, cap or leave unresolved a run or arm that v3 admits.
   > It does not re-review code that r3 found sound. A defect r4 finds outside this scope that meets the severity rule
   > is still blocking under A1.2. Evidence launches only at the r4 head, or at a head whose `scripts/`, `native/` and
   > `tests/` equal it; a later code change follows A1.2 (i).

2. **Blocking. A1.2 (ii) can be read as declaring arms unresolved early, and A1.2 sets no default when the owner does
   not answer.** v3 makes an arm unresolved only through §4 (an I0 failure), §7 (a cap or assertion stop) and §7's
   72 h clause ("An arm not started within 72 h of the freeze log row is unresolved"). A build-review FIX is none of
   these, so the arm should wait rather than be called unresolved. Replace A1.2's second sentence with:
   > The coordinator takes the finding, its proposed fix and the clock to the owner, who chooses between (i) launching
   > with the fix verified by a red test that reproduces r4's probe and the coordinator's check, the fix diff logged and
   > named to the step 9 result review, or (ii) not launching the touched arms on that code: they wait under section 7
   > and are unresolved when its 72 h clause runs out (an unresolved (a) or (b1) stops the teacher, Q4). Until the owner
   > chooses (i), (ii) applies. The council cannot choose (i).

3. Non-blocking. A1.1's Sol settings (high, normal speed) follow the owner's 24 Nov global rule. The project AGENTS.md
   still says xhigh, priority (12 Nov text). The later owner rule wins; say so in the pass row.

## Q2: the interpretations, against v3

4. **Mac active time: AGREE. It is stricter than v3; not blocking.** v3 §7: "Paused (`kill -STOP`) and sleep intervals
   are not counted." A1 excludes only pauses made with the watchdog command, so a raw group `kill -STOP` is charged (r3
   interface G noted this). This can only over-count: the cost is a false cap, never wrong evidence. Operating rule for
   the run thread: pause only through `round33_watchdog.py pause|resume`.
5. **Linux wall time: AGREE.** v3 §7: "Linux cap = ... in Linux wall hours." Counting every second, pauses included,
   is that sentence. Excluding pauses (r3 finding 4) broke it.
6. **Crash-recovery tail: AGREE. It is stricter than v3; not blocking.** On the Mac, a wall-time tail from the last tick
   to the resume can span downtime, sleep and pauses, which v3's "active" definition excludes. A1 calls it an upper bound,
   and r3 property 2 asks for one; the driver tick is only a lower bound. Two notes: the run thread resumes promptly after
   a crash, and the ledger's tail row lets the result review see whether a cap bound only because of the tail. Limit
   "a wall clock that went backwards refuses certification" to the interval the recovery uses, so an unrelated small
   clock step does not refuse a whole run.
7. **Linux eligibility: AGREE.** v3 §7 requires the converted cap to cover the full game count "including the final
   write", and says the test "holds exactly when the Mac, at I0's Mac price and worker count, would finish the arm within
   its own cap". The Mac fit formula with `finish_seconds` is that test. A floor never exceeds the frozen conversion,
   which the current ceil (`scripts/round33_run.py:396`) does. Requiring the Linux fit under the floored cap is stricter
   than "holds exactly when", but a failure makes the arm wait rather than run into a cap, so it is conservative. Add:
   "the cap is floored to whole seconds; the Mac fit test applies when a Mac I0 price exists; with no Mac report, (a)'s
   pinned route (§7, r2 F8) is unchanged and the Linux fit carries the final write."
8. **C2-O provenance: AGREE.** I checked the inventory. It was committed at 912646ddf (26 Nov 01:39 SGT), before the
   freeze row. It has 2,736 lines and lists 8 AO1C `.jsonl` parts for each of the 15 P copies `shop26c2p{1..5}_s{1,2,3}`
   under `out/c2o/c2o_m{1..4}/ckpt`. The hashes are of the uncompressed files, so matching decompressed bytes is right on
   either host. Two notes: (a) pin the inventory's own sha256 in the code pins
   (`fff2b88ae379665caa83cfc649865fd92306749b230e0dd7ff5a4cb3df127fac`, since `notes/` is not code-pinned); (b) require
   the set of files read for each copy to equal the inventory's set for that copy, with no extra or missing parts.

## Q3: does A1 change a gate, allocation, cap value, host rule or the 72 h limit?

9. No gate value, allocation, arm, cap value, host rule or identity rule changes. Points 4, 6 and 7 tighten measurement
   or refusal and cannot admit a run that v3 refuses. Point 2's wording is the one place A1 could shorten the 72 h wait.
10. Non-blocking. The 72 h end checks out: freeze row 1404 + 72 h = 29 Nov 03:37 SGT. A1.3's "about 23:30 SGT 28 Nov" is
    a planning time, not a limit. Add "(a planning time, not a new limit; the only limit is section 7's 72 h clause)".
    The 27 Nov 12:00 SGT trigger leaves time for the I0 rerun on the Mac, which the r4 head needs.

VERDICT: DISAGREE
