VERDICT: DISAGREE

Opus seat (claude-opus-5-5, high), council round 2 on amendment A1 v2 (head 8292dcb21), 26 Nov 2026. Read against both
round 1 seat files, frozen v3 (sections 4, 7, 8, 12, Q4-Q6) and Sol r3. Read-only, no games, plus one read-only ssh
check on the Mac. Every round 1 point is in v2. One new blocking gap comes from combining the wider severity rule with
the council's stricter interpretations. It is a one-paragraph fix; with it, and with point 2, I would AGREE.

1. **Blocking. The new severity clause conflicts with the council's own interpretations.** A1.1 blocks a defect that
   can "refuse, cap or leave unresolved a run or arm that v3 admits". Three interpretations are deliberately stricter
   than v3's literal text:
   - an unrecorded stop is charged as active time, but v3 section 7 says "Paused (`kill -STOP`) ... intervals are not
     counted";
   - certification is refused when no time bound exists;
   - the Linux fit must hold under the floored cap, but v3 says the test "holds exactly when" the Mac fit holds.

   r4 could correctly call each one blocking. With no fifth round, (a) and (b1) would be unresolved and the teacher
   would stop, for behaviour the council chose. The Mac bullet also gives two dispositions ("reconciled ... or
   certification is refused", then "charges ... as active time"). Add after A1.1's severity bullet:
   > For this rule, "v3 admits" means v3 as read through the interpretations below once the council passes A1.
   > Behaviour they prescribe is not a finding: charging a stop the watchdog did not perform as active time (this
   > charge is the reconciliation the code is held to), refusing certification when no time bound can be established,
   > and the floored Linux cap with the Linux fit under it. r4 checks that the code implements them.
2. **Blocking (a scope guard, not an observed defect).** A1.1 reviews `git diff 07ea191d0 <r4 head> -- scripts tests`.
   Yet launch requires `scripts/`, `native/` and `tests/` to equal the r4 head (v3 line 99 uses the same triple).
   `native/` holds the Rust engine crates. Today `git diff 07ea191d0 HEAD -- scripts native tests` is empty: the r3 fixes
   are not committed yet. Any `native/` change in them would still go to launch unreviewed. Replace the bullet with:
   > - any defect introduced by the r3-fix diff (`git diff 07ea191d0 <r4 head> -- scripts native tests`);
3. **Non-blocking. A1.2, the conservative disposition: AGREE.** After a failed r4 there is no route to launch: no
   fifth round, no council launch, and launches only at the r4 head. The arms cannot start within the 72 h clause, so
   "unresolved under it" uses v3's own mechanism and opens no new unresolved route, which was my round 1 concern. The
   outcome matches my round 1 default. A1 binds the council only; the owner keeps the final word ("at most 3 rounds,
   then the owner"), and A1.2 reports to the owner.
4. **Non-blocking. Who decides which arms are affected.** Tie A1.2 to r4's record so the coordinator cannot narrow it:
   "no evidence arm that r4 names, or whose dependence on the affected path is in doubt, launches under A1."
5. **Non-blocking. The r4 head is the final code.** A code defect found after r4 (at the smoke or I0) cannot be fixed
   for launch, because section 4's "corrected under section 12" has no rounds left. That arm waits for the 72 h
   clause. Say so in the pass row so the run thread does not patch code after r4.
6. **Non-blocking. Crash-recovery clocks, checked on the Mac.** `man 3 clock_gettime` says `CLOCK_MONOTONIC` "will
   continue to increment while the system is asleep", so A1's choice is right. In `.venvs/py-rust023`,
   `time.get_clock_info('monotonic')` reports `mach_absolute_time()`, which matches `CLOCK_UPTIME_RAW` and does not
   increment in sleep. The tail must not use `time.monotonic()`, and r4 should probe this. `kern.bootsessionuuid`
   exists (`3FAB96C4-...`). Prefer it to `kern.boottime` as the boot id, which I did not verify is stable when the wall
   clock is set.
7. **Non-blocking. The rest of round 1 is resolved.** Opus 1 (the severity rule, out-of-scope defects, and the head
   rule in place of my "(i)"), 2 (point 3), 3, 6, 7, 8 and 10 are in. So are Sol 1-5 and 7: the head and arm record,
   no launch route, the planning-time note, Sol's Mac and crash texts (charging an unrecorded stop is a valid upper
   bound), and the provenance path and coverage.
8. **Non-blocking. Frozen values.** No gate, allocation, arm, cap value, host rule, identity rule or the 72 h limit
   (29 Nov 2026 03:37:48 SGT) changes. The changed passages only tighten refusal or measurement. A1.3 gives no launch
   authority.

VERDICT: DISAGREE
