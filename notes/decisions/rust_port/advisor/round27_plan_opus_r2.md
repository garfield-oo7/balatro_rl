# Round 27 plan council, Opus seat, round 2 (Opus 5.5, high)

20 Nov 2026. I reviewed `notes/decisions/rust_port/round27_plan.md` DRAFT r1 (branch `round27` at a2d21dac0) against
the code in that worktree, the shop25 archive in `~/personal_projects/balatro_rl/archive/shop25/` and the committed
shop25 chunk table. I made no edits, ran no games and trained nothing. The diagnostics were reads and greps on one
core. The built-in advisor (Fable) was consulted once, before writing. It asked for two checks, which I ran (results
in "Verified this round").

All four round-1 blocking items are resolved by the r1 text. No new blocking item. The should-fix items below can be
taken at freeze without another council round. Every one of them fails closed or is wording.

## Round-1 blocking items

**Opus r1 B1 (expected treatment set rebuilt from the controls, exact equality): RESOLVED.**
- Stage A: section 4 "Lists" and gate 1. `lists-a` derives the list from the pinned archive. The list is committed
  with its sha256 before any game. At readout the checker rebuilds the expected (copy, deal, arm) set independently,
  from the archive and the hash rules. It requires an exact match: a missing or extra game fails. It also asserts
  equality with the 1,148 rows of `stageA_pairs.tsv`.
- Stage B: section 5 "Lists" and the evidence gates. Gate 1's expected set is rebuilt from every chunk's control
  games. The dispatcher's list is checked, never used as the reference. An empty copy gets an expected empty set.
- Pinning: section 6 commits `chunks.tsv` (ranges, owners, `--out` paths) before launch. Each chunk's list sha256 is
  added after its control job. This is the per-chunk record I asked for, and the pre-launch manifest no longer claims
  to hold the list.
- Test 5 has the fixture: an eligible pair missing from the dispatcher's list must fail.
- One clause of my fix 1 was not taken. I asked that a mismatch between eligibility and `blinds >= 18` fail. Lines
  74-76 make it a descriptive count, to follow Sol's trigger-based eligibility. I accept the trigger as the rule:
  it is what the hook tests (verified below). One direction of the mismatch still deserves a hard check. That is a
  pair that is ineligible but has blinds >= 18. See SF1.

**Sol r1 B1 (eligibility by the rule's actual trigger; validated control; divergence cut; fixture): RESOLVED.**
- Section 3 "Eligibility" uses the hook's predicate and no exit count: an `events` row with `phase == "shop"`,
  `action == "NextRound"`, an empty rule label and `ante in {7, 8}`. I checked that this predicate equals the hook for
  both LH arms; see "Verified".
- `lists-b` validates the control (complete, required streams, pins, manifest) before it derives the list.
- The divergence cut is the first rule-labelled event (`RAO` sale of a swap, any k, or an `RR` reroll) at an ante 7-8
  firing. It is cut at that firing's `events_before`, and every complete blind row up to its `blinds_done` is
  compared. The first step of a k = 0 swap is its sale under `RAO`, so the cut catches it.
- The test 5 fixtures include a late shop at an exit ordinal other than 18. The fallback (treatment on every pair) is
  kept for the case where the trigger cannot be read.

**Sol r1 B2 (archived-control comparison; one executable): RESOLVED.**
- Gate 2 compares gameplay identity after removing `model`, `thresholds` and `engine_by_chunk`, and checks thresholds
  separately.
- The wheel must be the exact pinned wheel of its platform, for each archived chunk and each new job.
- The 26 archive outs are pinned by sha256 in `round27/stageA/archive_inputs.sha256`. The checker refuses any other
  file.
- Every Round 27 out has a manifest whose head equals the frozen build head, strict on restart. Scorer override
  variables are refused at launch.
- In Stage B, both jobs of a chunk run on one machine with the same wheel, and all counted chunks share one head.
- Gate 6 compares the check samples on the raw streams, with shop25's named timing exclusions.
- See SF2 and SF3 for two places the build must take care.

**Sol r1 B3 (launch permissions; smoke through the sparse-list route): RESOLVED.**
- Section 8 freezes a permission table:
  - Shop25's own routes are unchanged.
  - Stage A admits LH2RRAOa4 and LH2RR78AOa4 on 964000-965249 only through `--round27-production A` with the logged
    list sha. `--shop25-production` alone never admits LH2RR78AOa4.
  - 966000-967999 admits only the two arms, and only with `--round27-production B`.
  - The Linux identity block is 968000-968059.
  - LH2RRAOa4's ordinary use elsewhere is preserved.
- The guard runs at the CLI pre-check and at every worker's game start (section 8 code bullet), and test 4 covers
  every row.
- The smoke runs the treatment through the new per-copy list route, from a list the checker derives from the smoke
  control. That covers save, finalize, read-back, rebuild and exact match.

## New BLOCKING items

None.

## SHOULD-FIX (take at freeze; none changes a verdict rule)

**SF1. An ineligible pair with blinds >= 18 should fail or be force-played.**
- Gate 1 rebuilds with the same predicate as the list. The skip samples draw only from 15-17 blinds. So a pair with
  blinds >= 18 and no ante 7-8 `NextRound` row is zero-filled, and no gate looks at it.
- For these arms the predicate equals the hook (verified). The only way to reach this state is an episode that ends
  inside the Ante 7 shop without an exit, through truncation or the step cap. In that case the hook never fires and
  the zero is exact.
- **Fix:** make the inverse direction a hard check. Either (a) any ineligible pair with blinds >= 18 fails gate 1, or
  (b) every such pair is added to the skip-check sample and must be identical end to end.
- (b) is the safer choice because it fails only on a real difference. On shop25's 3,750 games the expected count is
  0, so neither option costs anything.
- The other direction (eligible with blinds < 18) needs no check: that treatment game is played and gated.

**SF2. Strict head against "commit the list sha before the treatment job" (sections 5-6).**
- `pin_manifest` reads `git rev-parse HEAD` and `git_dirty` of `ROOT`, the job copy (`rust_shop_panel.py:813-820`).
- If the dispatcher commits the chunk's list sha in the job copy, the treatment job's head is no longer the frozen
  build head. Gate 2 then fails every chunk. This fails closed, but it would stop Stage B.
- **Fix:**
  - The commit lands in a separate notes checkout, never a job copy.
  - Job copies stay at the build head with no tracked changes.
  - List files go to an untracked path or into the out. The out's `manifest.json` already pins `file_sha256` and
    `list_sha256` for list runs (`:836-842`).
  - A failed commit or push writes FAILED and stops the dispatcher. The alternative is an explicit rule that the
    list sha is logged in the out and committed at the next heartbeat. The checker's independent rebuild is the real
    protection either way.

**SF3. Manifest trigger for range runs.**
- `pin_manifest` runs today only for list runs or `s26` arms (`rust_shop_panel.py:761-762`).
- These runs are contiguous ranges and need a strict manifest too:
  - the Stage B control (with `--round27-production B`);
  - the smoke control (a range on 963000-963019 with no flag);
  - the identity runs.
- **Fix:** name the trigger, for example every run with a Round 27 flag or an `rr78` arm, plus an explicit
  `--round27-manifest` for the smoke control. The checker already refuses an out without the manifest, so this is
  about making it buildable, not about validity.

**SF4. Pin the smoke's comparison inputs.**
- The smoke control "must equal shop25's archived records of those games". Those records are in
  `archive/shop25/out/smoke` (963000-963009, Linux) and in `out/identity_linux` and `from_mac/identity_mac_r2`
  (963010-963019).
- None of these is among the 26 counted outs that `archive_inputs.sha256` lists.
- **Fix:** add them, with the same refusal on a hash mismatch, and name which archive each smoke deal is compared
  against. `archive/shop25/sha256.txt` has 51 lines for `smoke` and `identity_` files, so the hashes exist.

**SF5. Gate 4 timing keys.**
- "Every field except `seconds`" is right for R's fields: `R_COMPARE` excludes only `seconds`
  (`shop25_check.py:437`).
- Say it the way gate 6 does: rows compared after shop25's `strip_timing` (`TIMING_KEYS` at any depth,
  `shop25_check.py:128, 179-184`). That way no nested timing key fails every pair.

**SF6. Small wording.**
- `s_A` in the sizing rule: state `ddof 1`, as the intervals do.
- The smoke control "runs as a range": say which range. 963000-963019 is a superset of the nine listed deals.
- In the permission table, say that 965250-965999 and 968060-969999 are kept unseen by convention, not by a guard.
  This is not a validity issue.

## Verified this round (my own checks)

- **Predicate equals hook for LH2RRAOa4 and LH2RR78AOa4.** I took each part of the hook and checked it against the
  plan's predicate.
  - **The hook's conditions.** It needs `ctrl.rr`, `decision is None`, `snap is not None`, the agent's action being
    NEXT_ROUND, and `rao.in_scope(phase, snap.d)` (`rust_scripted_shop.py:1520-1521`). `in_scope` reads
    `d["round_resets"]["ante"]` (`replacement_rule.py:207-208`).
  - **Where the event row reads the ante.** `event()` reads `raw["round_resets"]["ante"]` (`:1156`), and
    `raw["round_resets"]` is `d.get("round_resets")` (`rust_shop_state.py:302-303`). It is the same field.
  - **Why the label is empty.** For LH arms `ctrl.act` returns None in the shop: `scripted=False` and `money=False`
    (`:122`), so `rule = ""` (`:1405`).
    - The only relabels are `LH`, guarded to `selecting_hand` (`:1421`), and `AF`, `AM` and `AR`, which are off for
      these arms.
    - So the agent's shop NextRound is logged with an empty label (`:1592-1594`).
  - **The NextRound row after rule steps.** It is still the agent's exit. `a` is re-resolved to NextRound (`:1543`).
- **Event labels.** Swap steps are labelled `rao.RULE_LABEL = "RAO"` (`replacement_rule.py:780`) and rerolls
  `RR_LABEL = "RR"` (`:1304`) (`rust_scripted_shop.py:1523-1526`). `fire_rr` receives `events_before` (`:1534`), so
  the divergence cut can be built as written.
- **The 26 counted outs and the 1,250 deals.**
  - `round25/chunks.tsv` lists B01-B22 on the Mac (B09 and B10 have 10 deals each, B11 has 80) and B23, B24,
    B25_linux2 and B26 on Linux. That is 1,050 + 200 = 1,250 deals. B25's first attempt is excluded.
  - All 26 folders and the smoke and identity archives exist under `archive/shop25/{from_mac,out}`.
  - `archive/shop25/sha256.txt` has 1,677 lines for the B outs and 51 for the smoke and identity outs.
- **S2 and S3 counters exist.** `current_fail`, `preflight_fail`, `scorer_fail`, `current_attempt` and
  `preflight_attempts` are in `replacement_rule.py` and are read by `shop25_check.py`. So are `end_blinds_done`,
  `removed_by` and `REMOVED = ("agent_shop", "agent_blind", "R", "destroyed")` (`replacement_rule.py:159`). Rule sales
  (`R`) and destruction are separable as the plan says.
- **Code binding.** `pin_manifest` relaxes `git` and `git_dirty` only for list runs (`rust_shop_panel.py:853`). The
  plan's "strict on restart, no relaxed head for lists" removes exactly that, and the refusal of uncommitted code
  (`:843-850`) already exists for list runs.
- **The empty list.** `read_deal_list` refuses an agent with no deals (`:799-801`). The plan's "skipped, not refused,
  on this option only" is the needed change, and it is confined to the new option.
- **Smoke data exists.** Copy s1 of LH2RRAOa4 on 963000-963009 (Linux smoke) and 963010-963019 (identity, both
  platforms) is archived, so the smoke's comparison of the control with shop25's records can be built (see SF4).
  shop25's Linux = Mac identity on 963010-963019 passed 20 of 20 (data facts).
- **Stop and sizing arithmetic after the r1 changes.**
  - S1 at 150 pooled is 4% of 3,750. 40 per copy is 3.2% of 1,250.
  - The HELPS exposure floor `ceil(min_A_count x N / 2500)` equals half the lowest copy's Stage A share times N.
  - With s_A near 0.53, D_A's half-width is about 1.96 x 0.53 / sqrt(1,250), about 0.029. S6 (upper end below
    +0.025) fires only if D_A's mean is at or below about -0.004. A true +0.05 effect would trip it with very small
    probability.
  - Stage B's skip cost of 0.085 per deal matches my r1 measurement (106 of 3,750).

## Carried from round 1 or from Sol, not re-checked this round

- That a firing with no step leaves the game unchanged (`fire_rr`'s isolation assertions; the shop21 precedent).
- That no gameplay change touches LH2RRAOa4 since d02654fca. Gate 5 and the 48-pair rerun prove it or fail closed.
- That 966000-968059 is free.
- The sizing analog (N = 1,100 at s_A = 0.53).
- Sol's reconstruction of the Stage A set and the check-sample records.

VERDICT: AGREE
