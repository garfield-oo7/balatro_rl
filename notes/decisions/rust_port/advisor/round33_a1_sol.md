VERDICT: DISAGREE

1. **Non-blocking. A1.1, AGREE.** Section 12 caps full-tier review at three rounds and
   leaves a third FIX without a disposition. One council-approved verification of the
   five open properties and regressions introduced by their fixes is a conservative
   extension. Run the r3 probes or faithful equivalents and judge the properties as
   well as the examples. Record the exact reviewed head and which arms each finding
   blocks. The amendment needs both seats' agreement and a pass row before r4 starts.

2. **Blocking. A1.2 permits launch after a failed r4 on coordinator verification.**
   Rounds 2 and 3 showed that a fix can pass a named probe and still admit wrong
   evidence. Section 4 blocks dependent launches until a shared defect is corrected
   under section 12 and I0 reruns. Section 8 preserves an unresolved result.

   Replace A1.2 in full with:

   > **A1.2 Disposition after r4.** If r4 reports a blocking finding, log it and
   > mark every evidence arm that depends on the affected path unresolved under
   > sections 4 and 7. Do not launch those arms under A1. An unresolved (a) or
   > (b1) stops the teacher. An unaffected arm may proceed only if its own
   > prerequisites, the section 8 order and the original start deadline permit
   > it. Report the disposition to the owner. There is no fifth round. Log
   > non-blocking findings and proceed under the frozen launch checks.

3. **Non-blocking. A1.3, AGREE as a notification trigger.** A notice at 12:00 SGT
   on 27 Nov can prompt planning while verification is pending. The 23:30 SGT
   estimate on 28 Nov is a scheduling target. Compute actual slack after I0
   pricing and leave room for section 8's between-arm checks. The freeze row
   gives 29 Nov 2026 03:37:48 SGT as the 72 h deadline for each arm to start.
   Timing pressure grants no launch authority.

4. **Blocking. Host clocks.** AGREE that Linux pauses count under section 7's
   "in Linux wall hours." On Mac, the draft ties the exclusion to the watchdog's
   pause command. Section 7 says "Paused (`kill -STOP`) and sleep intervals are
   not counted." An out-of-band process-group stop also needs a disposition.

   Replace the "Mac active time vs Linux wall time" bullet with:

   > **Mac active time vs Linux wall time (section 7).** Mac caps count elapsed
   > time while the run's processes run, summed over resumed segments, excluding
   > verified process-group pauses and system sleep. Use the watchdog to record
   > planned pauses. If an out-of-band pause is discovered, reconcile it from
   > reliable timing evidence or refuse certification. Linux caps count elapsed
   > wall time from launch through the final write, including pauses and sleep.

5. **Blocking. Crash recovery.** AGREE with charging a proven upper bound,
   including any downtime inside that bound. Section 7 requires enforcement
   "through completion and the final output write, including resumed work."
   A clock can step back during the gap and still read higher at resume than
   at the last tick. Confirming the group is gone proves the end of possible
   work precedes resume. It leaves elapsed time to be established.

   Replace the "Crash recovery" bullet with:

   > **Crash recovery.** Persist the active total and recovery timestamp from
   > the same sample before any delayed ledger write. After confirming the
   > old process group is gone, charge the elapsed interval from the last
   > trustworthy sample to resume using a clock that bounds elapsed time
   > across the interval, including sleep. Use wall timestamps only with
   > evidence that their difference is an upper bound. Round the charge
   > conservatively. If a bound cannot be established, refuse certification.

6. **Non-blocking. Linux eligibility, AGREE.** Section 7 requires the full arm
   including the final write and says the measured Mac setup must fit its own
   cap. Apply the same measured Mac fit to both launch paths. Keep Q5's pinned
   fallback for (a) when the Mac price is missing. Q5's exact converted value
   remains the cap. At whole-second enforcement precision, floor it and check
   the full Linux projection, including its final write, against the floor.
   Keep the disk, power and one-host checks in sections 7 and 8 and Q6.

7. **Non-blocking. C2-O provenance, AGREE.** Sections 3 and 4 specify the actual
   C2-O records for the same copies and deals. The committed Stage C inventory
   lists the original JSONL paths and hashes. The slot-1 s1 first checkpoint on
   the Linux backup matches its entry. Verify the bytes actually parsed, using
   the canonical inventory path without the compression suffix. Cover formal I0
   selection and comparison, I1, I2, I4, and gate 3. Keep the same-bytes binding.

8. **Non-blocking. A1.4 and frozen values.** The draft names no replacement
   gate, roster, allocation, disk cap, time cap formula, host choice or 72 h
   start limit. The replacements address launch and clock accounting. No games ran.
