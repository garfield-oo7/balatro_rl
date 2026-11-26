# Round 34 plan council, round 3: Opus seat

Reviewer: Opus 5.5 (claude-opus-5-5, high), 27 Nov 2026. I reviewed `round34/prereg.md` DRAFT v3 at head 8ed9e9e9d
against `round34/plan_brief_r3.md`: the "Council r2 changes" table, sections 0, 5, 10, 13 and 14, and
`git diff 00764f900 -- notes/decisions/rust_port/round34/prereg.md`. I re-read my round 2 note. I did not read the Sol
seat's r3 note. I also read v3 sections 5, 10, 11 and 12 in full, not only the diff, to look for v2 sentences left
behind that contradict the new rules. I found none (Q2). Read-only. Scratch script:
`/tmp/claude-1000/-home-lostcase--t3-worktrees-balatro-rl-round34-698c39afa3637f3f/93e8393b-e388-4010-9d17-0d121c0abf9e/scratchpad/secs.py`
(nice 19, one core).

## Checks this round

1. **[read] The v3 arithmetic.**
   - Per-worker memory limits: (8.5 - 1.5) / (12 x 1.25) = 0.467 GB for W=12, and 7.0 / (11 x 1.25) = 0.509 GB for
     W=11. At 9.6 GB, 8.1 / 15 = 0.54 GB for W=12. All three match section 10.
   - Fresh disk: 1.25 x 330,000 bytes x 9,000 = 3,712,500,000 bytes, rounded up to the cap of 4,000,000,000 bytes.
     Smoke plus pilot: 500,000,000 bytes / 924 games = 0.54 MB per game, against about 0.29 MB measured (my r2 check 1).
   - The W=10 correction (Sol 7) is right, and my r2 wording "W=10 never launches" was too strong. At P <= 27 h and
     W=10, c + p <= 196.4 worker-s. With p = 103.449, the candidate fits at W=10 if it plays about 10% faster per game
     than the parent (c <= 92.9). That case is reachable.
   - Linux smoke factor at the reference W=8: (12 / 103.449) / (8 / 258.6) = 3.75. Without a Mac smoke, the Linux
     smoke cap is floor((14,400 - 900) x 3.7497), about 50,600 s. The Linux pilot (about 8.9 h, or 32,000 s, section
     11) uses its own factor, R_Mac / R_Linux. With R_Linux from the deeper smoke games, that factor is about 4.9, so
     the charge is about 6,500-8,500 Mac-equivalent s (the higher figure at the smoke factor of 3.75). The balance
     stays positive either way (about 4,700 s or more left), and the 900 s Mac reserve is held apart.
2. **[read] Buildability of the Sol 3 and Sol 10 text against the code.**
   - `round33_watchdog.py` takes `--time-cap S` (active seconds) and `--disk-cap B` (bytes under OUT) per launch
     (`:3`, `:494-495`). Its ledger has `bytes` and `lines` columns (`:68`). A per-launch cap set from a shared
     balance, the "audited peak bytes" charge, and the check that "audited checkpoint line count = certified game
     count" can all be built from what the ledger already records.
   - `round33_run.py` pins `chunk_games` in the manifest and refuses a run with fewer chunks than W (`:599-606`).
     "At most one game per chunk for the 24-game smoke" is `chunk_games = 1`: 24 chunks, enough for W <= 12.
   - The pool is `ProcessPoolExecutor(..., mp_context=mp.get_context())` (`:839-844`), and `round33_run.py`,
     `rust_shop_panel.py` and `machine.py` contain no `set_start_method` or `forkserver`. Under Python 3.13 that means
     fork on Linux and spawn on the Mac. Either way the workers are direct children of the run process, and
     `shutdown(wait=True)` reaps them, so reading (b) of the R2-N1 peak-RSS definition works on both hosts. If a
     later Python makes forkserver the default, (b) would miss the workers, but reading (a) (`ps` every 10 s) still
     covers them, and the rule takes the larger of the two.
3. **[run] Is 900 s enough for the Mac smoke after a Linux pilot?** I read the archived `seconds` of the 12 smoke
   parent games from the Round 29 checkpoint lines. They are 18-249 s each and sum to 1,565 worker-s (mean 130). With
   one game per chunk, a fair bound on the smoke's wall time is (sum of both arms) / W + the longest game, plus one
   model load per game (not measured here):
   - Candidate at the parent's rate (3,130 worker-s, longest 249 s): about 510 s at W=12 and 640 s at W=8.
   - Candidate 28% slower, the W=12 price limit (1,565 + 2,003 = 3,568 worker-s, longest about 319 s): about 615 s
     at W=12 and 765 s at W=8. At W=6 it comes to about 915 s and would not fit.

   The reserve is therefore enough at W=12, the W the memory rule gives with Firefox open (m = 0.37 GB), and holds
   down to about W=8. Section 11's "about 0.1 h per host" (360 s) agrees at W=12.
4. **[read] The HELPS row against section 8.** v3's "panel win rates of both arms and their paired intervals" matches
   section 8, which already said "the panel win rates of both arms and the paired differences with their intervals".
   The parent side is the stored Round 29 panel rows (section 4's deals table, 28 wins of 900), paired by copy and
   seed.

## Q1. Does anything v3 added break what I agreed in round 2?

No.
- **B1-B3** are unchanged in substance. Section 10 still has the 1.25 headroom, the 27 h margin, the wait with a
  heartbeat, and the fixed caps. Section 13 item 2 still records hand-event steps only.
- **R2-N1 is applied as I asked**, and it is better than my text: the sampling window is defined, both readings are
  kept, the units are named on both hosts (`ps` in KB, `ru_maxrss` in bytes on macOS and KB on Linux), and the result
  is converted to `machine.py`'s GB. Check 2 confirms that the readings work with this pool.
- **R2-N2 is applied as written**: the panel is checked at launch against the committed fresh HELPS receipt's sha256,
  with no code edit after the freeze.
- **R2-N6 (first half) is applied.** The second half moves to the freeze, and the new disk bullet already says that
  these caps supersede facts 6.3's last bullet.
- **I accept the reasons for not applying R2-N3, R2-N4 and R2-N5.**
  - R2-N4: a wrong pinned key list would stop the smoke, so the section 15 review owns it.
  - R2-N5: a pending panel's rerun goes through a dated amendment. That is the normal channel, and it agrees with
    Sol 10's single approved OUT per stage.
  - Sol 9: leaving it out keeps a routing row both seats accepted.
- **Sol 3 replaces my R2-N3.** Its Linux pilot factor uses candidate rates. Without a Mac smoke, R_Mac comes from the
  pilot-like 103.449, and R_Linux from the deeper smoke games (mean 130 worker-s in the parent archive, check 3). That
  makes the Linux cap about 1.26 times generous and charges the Linux pilot a little less Mac-equivalent time than it
  really costs. This does no harm, because the 900 s reserve for the Mac smoke is set apart before either Linux cap.
  No change needed.

## Q2. Anything in the v2-to-v3 diff that is wrong or unbuildable

I found nothing that gives a wrong verdict, admits wrong evidence, or stops the round dead in a reachable case. The
Sol 3 and Sol 10 texts are strict, but checks 1-3 show that each rule can be met with the existing watchdog, ledger
and manifest fields. The unchanged text agrees with the new rules: section 5 still requires a smoke on every launch
host and the cross-host candidate comparison; section 10's `c` transfer after a Linux pilot uses the same Mac-smoke
and Linux-smoke candidate games as the Linux fallback; section 11's disk figures are estimates, not caps, and no old
GB cap or old Linux cap rule is left; section 12 step 3 orders the Mac smoke after a Linux pilot and before fresh.
Two non-blocking notes for the build:

### R3-N1 (non-blocking): use like-for-like per-game seconds in the price

`p = 103.449 x (smoke parent worker-s) / (archived worker-s)`. The archive's per-game figure is each checkpoint line's
`seconds` (facts 6.1), which leaves out the model load. With `chunk_games = 1`, the smoke's `done.json`
`worker_seconds` adds one model load per game (`play_chunk` times run_job "including the model load",
`round33_run.py:797`). If the build divides that end-to-end figure by the archive's `seconds`, p and c come out high by
about one load over 130 s per game. The error makes the price conservative, so it is never wrong in the dangerous
direction, but it could push a price near 27 h over the margin. The fix: the price inputs (p, c and the conversion
rates) use the checkpoint lines' `seconds` on both sides, and the end-to-end figure is logged beside them.

### R3-N2 (non-blocking): the heartbeat for a Mac smoke that would not fit 900 s

The reserve fits down to about W = 8 (check 3). If the Mac smoke after a Linux pilot would launch below W = 8, it should wait
like the fresh stage (a heartbeat naming the W that would fit) rather than launch and risk a capped smoke, because a
capped smoke closes the round unresolved. This needs no new rule if the build applies section 10's wait language to
that launch. I note it only so the launch row checks it.

VERDICT: AGREE
