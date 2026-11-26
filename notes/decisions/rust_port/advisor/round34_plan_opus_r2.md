# Round 34 plan council, round 2: Opus seat

Reviewer: Opus 5.5 (claude-opus-5-5, high), 27 Nov 2026. I reviewed `round34/prereg.md` DRAFT v2 at head 4cfcd5871
against `round34/plan_brief_r2.md`, with the round 1 rules and limits. I re-read both round 1 notes. I did not read the
Sol seat's r2 note. Read-only. The scratch files are in `/tmp/round34_plan_opus/` (`bytes.py`, `bytes.out`).

## Checks this round

1. **[run] Smoke bytes against pilot bytes.** I scanned every Round 29 raw checkpoint line in
   `~/personal_projects/balatro_rl/archive/round29/out/B*/ckpt/*.jsonl.gz`. For each `pairs.csv` row I took the world
   game's line: the treatment arm for played rows, the control arm for fills. Results:

   | Games | Lines | Mean line size | Largest line | Mean blinds |
   |---|---|---|---|---|
   | Pilot copy-deals | 900 | 144.9 KB | 266.5 KB | 15.69 |
   | The 12 smoke parent games (facts 10) | 12 | 151.3 KB | 218.5 KB | 17.42 |
   | All 3,000 | 3,000 | 147.3 KB | 290.5 KB | 15.88 |

   The smoke deals are chosen to be deep, so a pilot projection from the smoke comes out about 4% high. That is small.
   With `results.json` at about 146 KB per game (facts 6.3), a game takes about 0.29 MB raw. The caps allow 0.54 MB
   per game for smoke plus pilot (0.5 GB / 924) and 0.44 MB for fresh (4 GB / 9,000). The disk rule trips only if lines
   grow about 1.5 times.
2. **[run] The merged memory rule at Firefox-open memory.** Row 1437 measured 8.5-9.6 GB available. Under v2's rule
   (1.5 + W x 1.25 x m <= available, W <= 12):
   - at 8.5 GB, W = 12 needs m <= 0.467 GB and W = 11 needs m <= 0.509 GB; above 0.509 the rule gives W = 10;
   - at 9.6 GB, W = 12 needs m <= 0.54 GB.

   W = 10 never launches fresh (28.45 h at the archive rate). Round 33's 0.34-0.37 GB leaves room, but this stack's
   per-worker memory has not been measured.
3. **[read] Buildability of what v2 names.**
   - `shop22_check.PLATFORM_ENGINES` (`:98-102`) has the Linux manylinux wheel 07d093d1 and the Mac arm64 wheel
     cded1ff5.
   - `round31_check.end_to_end_failures(lab, ref, rep, fill)` (`:138`) takes the fill flag.
   - `rust_scripted_shop.round31_list_text` exists (`:596`).
   - `finalize_panel.py` has a list mode (`--list FILE`, `list_pairs`).
   - `round33_watchdog.py` counts Linux wall hours (CLOCK_BOOTTIME) on Linux and active Mac hours on the Mac
     (docstring `:7-24`), so a converted Linux cap works.
   - `rust_shop_panel.record_results(args, results, th)` (`:2250`) takes a namespace (`entry`, `ownshop_name`,
     `overwrite`, `export_arm_a`). A checker can therefore call it after its own 3 x 300 key check.
   - The generic CLI refuses LHF2RR78AOa4 outside the Round 29 route (`rust_shop_panel.py:971`). This supports
     Sol's claim that the generic `--record-from` path cannot take Round 34's rows. I did not trace the whole path.
4. **[read] Panel receipt binding.** Round 29 bound its panel to the HELPS verdict at run time: `round29_check.py`
   `:1737-1762` writes and checks receipts that carry `verdict_sha256`. Round 33 bound its I0 report the same way
   (`round33_run.py` manifest field `i0_report_sha256`). Neither edits code between stages. v2 item 1 can be built the
   same way. Its wording ("bound to the certified fresh HELPS receipt's sha256") does not exclude a pinned constant
   added after the fresh stage, so R2-N2 below makes the run-time reading explicit.
5. **[read] Arithmetic in v2.**
   - At P = 27 h, c + p = 19.636 x W. With p = 103.449, the candidate may cost up to +27.8% more per game than the
     parent at W = 12, +8.8% at W = 11 and +84.7% at W = 15. This matches section 10.
   - At the archive rate, P is 23.71 h at W = 12 and 28.45 h at W = 10. This also matches.
   - The spread MDE is 2.802 x 3.46 / sqrt(1500) = 0.250 blinds.
   - S >= 90 is the same as +0.10 blinds over 900 copy-deals.
   - The expected spend is about 7, 15 and 22 Mac h at the three effects in section 11.

## Q1. My round 1 blocking findings, one by one

- **B1 (workers and launch margin): applied correctly.** Section 10 has the memory rule with 1.25 headroom on a
  measured m, the smoke sized at m = 0.37 GB, the 27 h launch margin, the wait with a heartbeat that names the W that
  would fit, and the launch-row logging. Section 12 points to section 10. Two of the editor's changes differ from my
  text:
  - Measured peak RSS instead of one reading 5 minutes in. Accepted: the Mac smoke may end before 5 minutes, and a
    peak is the safer number.
  - "Up to 12" instead of "12 or nothing". Accepted: W = 11 prices at 25.86 h and stays reachable.

  With the peak and the 1.25 headroom together, the rule is stricter than either seat's r1 text. Check 2 gives the
  bound: the rule drops to W = 10 and waits only if this stack's workers peak above about 0.51 GB with Firefox open.
  The heartbeat then tells the owner what to close, so the wait can be undone. Non-blocking (R2-N1).
- **B2 (price after a Linux pilot): applied correctly.**
  - `c` is transferred by the 12-game Mac/Linux candidate ratio.
  - `p` is set from the Mac smoke's parent replays.
  - A Mac smoke always runs before fresh.
  - The Linux pilot cap uses the Round 33 conversion, and the extra Mac smoke is charged to the smoke + pilot
    allocation.
- **B3 (record only what Round 34 reads): applied correctly.** Item 2 records hand-event steps only, with no trace and
  no post-reset hash. The repricing sentence in section 11 is gone, and the caps are fixed at the freeze.
- **r1 N1-N5 applied. r1 N6:** the `pmset` line and the projected finish are in section 12. **I withdraw r1 N6's second half**
  (stop and restart at a larger W mid-run). It would be a new mid-run decision rule, and the 27 h margin already covers
  the case it guarded against.

## Q2. Sol's blocking findings as v2 applied them

- **Sol 1 (claim and deployment): accept.** Section 0 and the HELPS row in section 14 carry the claim text, the win
  interval and whether it includes a loss. The swap takes effect only after a valid, recorded and published panel.
  Section 6.2 gives the integer kill. The HELPS row also merges my r1 N2 wording.
- **Sol 3 (margin, Firefox sizing, Linux pilot price): accept.** These are the same edits as B1 and B2 above. The
  disk caps are checked against measured smoke and pilot bytes. Check 1 shows that this projection is unbiased to
  within 4%.
- **Sol 4 (smoke identity): accept.** Section 5 says which reference each game is checked against, the identity each
  live game must equal, the fill rule (the common configuration plus the live LHF block equal to its pin), the
  per-host wheel pin and the manifest checks before workers spawn. Check 3 confirms that the wheel pins and the
  comparator's fill flag exist. "Common gameplay configuration" is left for the build to name. The full Sol review in
  section 15 covers that code, so I leave it non-blocking (R2-N4).
- **Sol 6 (recording path and certification): accept.** Section 13 items 2-6 and section 15 cover list-output
  certification, the resume refusals, the certified exporter through `record_results` (buildable, check 3), the
  generic CLI left unchanged, and minimum test 6 around the export.

## Q3. The editor's three conflict resolutions and two added rules

1. **The W = 15 / 27 h close rule: accept.** It closes only if the candidate costs at least 85% more per game than
   the parent (check 5). It replaces an open-ended wait between 27 and 30 h with a clean close. It is stricter than
   the lever decision's "above 30 h", which makes it a tightening and not a reopening. At W = 15, per-game time rises
   about 7% (rows 1429 and 1437), which the formula leaves out. This matters only near the +85% boundary, which is far
   outside the forecast.
2. **Sol's peak RSS reading: accept**, with R2-N1 on how to measure it.
3. **"Up to 12 workers": accept.**
4. **A stage whose projected bytes exceed its cap does not launch and is unresolved: accept.** It is reachable only
   if lines grow about 1.5 times (check 1). The check costs one comparison, and it ends the case without an amendment.
5. **The routing row for "fresh cannot launch": accept.** The round closes unresolved without the kill row's S4
   consequence. That is right, because a cost or disk stop says nothing about the candidate.

## Q4. Anything wrong, unbuildable, or designed for a case that cannot occur

I found nothing that gives a wrong verdict, admits wrong evidence, or dead-stops the round in a reachable case. Every
named tool exists (check 3). The Linux pilot, the Mac smoke after it, the wait, and the disk and price stops are all
reachable. The non-blocking notes:

### R2-N1 (non-blocking): how the smoke measures peak worker RSS

Section 13 has no item that measures peak RSS, but sections 5 and 10 depend on it. Suggested addition to item 3:
"`round34_run.py` records the peak per-worker RSS (`resource.getrusage(RUSAGE_CHILDREN).ru_maxrss` after the pool
joins, which is bytes on macOS and KB on Linux, or the maximum of `ps -o rss=` over the worker PIDs sampled every
10 s) and the swap in use, in the smoke's row." Also add to section 10: "With Firefox open at 8.5 GB available, W = 12
needs m <= 0.47 GB and W = 11 needs m <= 0.51 GB. Above that the stage waits." With that added, the owner can see
before the build when the rule would cause a wait.

### R2-N2 (non-blocking): the panel binding is a run-time check

Section 13 item 1 should read: "the panel stage admitted only against the committed, certified fresh HELPS receipt,
whose sha256 is checked at launch (the Round 29 `verdict_sha256` pattern). No code edit after the freeze." This keeps
the reviewed tree and the manifest's tree pins unchanged between the fresh stage and the panel (check 4).

### R2-N3 (non-blocking): which games set the Linux cap's rates

Section 10's Linux pilot cap compares a Mac parent rate (103.449, or the Mac smoke's) with "the Linux smoke's" rate,
over both arms and deeper games. That makes the Linux cap a little generous, which does no harm. If the build wants
like for like, it should use the 12 parent replays on both hosts.

### R2-N4 (non-blocking): name "common gameplay configuration" for fills

In section 5, list the keys. I diffed the `identity` of the first `B00_control` and `B00_treatment` lines for copy 1 in
the Round 29 archive [run, inline script, nice]. Every block is equal except `lhf`, which only the treatment carries:
`ao`, `bell_guard`, `engine`, `flags`, `lh`, `model_sha256`, `obs`, `recorder`, `rr` and `rr78`. `thresholds` sits at
the top of the line, outside `identity`. The fill comparison is therefore: thresholds plus `ao`, `bell_guard`,
`flags`, `lh`, `recorder`, `rr` and `rr78` equal to the live identity's blocks, `obs` under the digest rule, and the
engine block checked against the host's wheel pin. These are the blocks I found equal to this head in r1 check 4.

### R2-N5 (non-blocking): a pending deployment needs a next step

The HELPS row reports "pending deployment" if the panel is incomplete or invalid. A capped output never resumes, so
add: "the council may rerun the panel on the same list into a new output by a dated amendment; the panel has no
decision threshold, so a rerun selects nothing." The 4 h cap against 2.5 h of expected play makes this unlikely.

### R2-N6 (non-blocking): small text fixes

- Section 10, fresh disk cap: 1.25 x 0.33 MB x 9,000 is 3.7 GB, so write "3.7 GB, rounded up to 4 GB".
- Facts 6.3's last bullet still says the smoke reprices the caps. The prereg's fixed-cap rule wins, so add a one-line
  "superseded by prereg v2 section 10" note to the facts file at freeze time.

VERDICT: AGREE
