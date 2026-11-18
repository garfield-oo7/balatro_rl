# shop25 amendment A1 (PROPOSED, 19 Nov 2026, about 07:30 SGT): Stage B size and block

Status: proposed to the council (Sol + Opus), revision r2. Not in effect until both AGREE and a log row records it.

## Facts (all from committed files)
- Plan `rust_port/shop25_plan.md` FROZEN (sha256 9a830a89). Section 5 sizing, fixed before Stage A data:
  s_plan = max(s_A x 1.0533 x 1.129, 0.933); N = ceil(7.85 s_plan^2 / 0.15^2) up to a multiple of 50, min 400. "If the
  computed integer N exceeds 600, the council confirms before any Stage B game; above 1,000 it decides the block."
  "Confirms means the council accepts the computed N or cancels Stage B; it never picks a smaller N." The early Mac
  exception covers only 600 < N <= 1,000. "For N > 1,000 the block amendment is settled and logged and the production
  guard updated before any production launch."
- Stage A (`round25/stageA/readoutA.txt`): all evidence gates PASS; no stop rule fired. RRAO - RAO +0.591 +/- 0.252
  (CI +0.339 to +0.843), copies +0.44 / +0.72 / +0.61. s_A = 1.5749 (shop21's Stage A per-deal sd was 0.8258). The RR
  arm rerolled in 338 of 450 games; how much of the larger spread comes from the rerolls is not shown by this comparison.
- Sizing record (`round25/stageA/sizing.json`, sha256 a6a39127): s_plan 1.8729, raw N 1224, **N = 1250**.
- Identity Linux = Mac PASS with coverage (`round25/stageA/ID.json`). Prices: Mac about 91 worker-s per LH game
  (mean of the two arms), Linux 285.5 (smoke). 1,250 deals = 7,500 LH games. Projection from the recorded start
  (07:19 SGT, tail x1.2): the Mac could play 430 deals before 14:00 SGT today (recomputed from the actual launch time); Linux 820 deals in about 58.5 h; Linux alone about 89 h. After 14:00 SGT the Mac
  can keep working under the power rule (on AC), which would shorten that.
- Deals: 963000-969999 is unseen except shop25's own reservations (963000-963059, 963100-963249, 964000-964999);
  965000-965249 has never been played.

## Proposal
1. **Accept the computed N = 1,250** (the plan's only alternative is cancelling Stage B; no smaller N).
2. **Block:** Stage B plays deals **964000-965249** (half-open [964000, 965250)). Nothing else changes: arms, primary P,
   verdict order, exposure gate (ceil(0.10 x 1250) = 125 games with an RR-only swap per copy), routes.
3. **Code (one commit, tested before any Stage B game; Sol r1 B1-B2):**
   - Production guard `rust_scripted_shop.SHOP25_BLOCKS["B"] = (964000, 965249)`; the panel's `--shop25-production B`
     range check reads it. Test 5 boundaries: 965000 and 965249 refused without the flag and accepted for
     LH2RAOa4 / LH2RRAOa4 with `B`; 965250 free without the flag and refused by `--shop25-production B`.
   - Checker: `STAGES["B"]["block"] = range(964000, 965250)`. The committed sizing record stays unchanged (sha256
     a6a39127, status `BLOCK_AMENDMENT`, `deals: null`), and so does the frozen 1,000 trigger (`N_BLOCK`). `block_of`
     (used by both `validity` and `stage-b`) accepts a `BLOCK_AMENDMENT` record only with `--council-confirmed <A1 log
     row>` and only when `deals` is null, N is a multiple of 50 with 1000 < N <= len(amended block); it then resolves
     to [964000, 964000 + N). It refuses the record without the reference, with N 900 or 1,300, or with any `deals`
     value. These cases are a checker fixture in `tests/test_shop25_check.py`.
4. **Machines:** the chunk manifest `round25/chunks.tsv` is written and committed before the first Stage B launch. It
   covers all 1,250 deals exactly once, each chunk with one owner and its own output path. The Mac allocation is
   recomputed from the actual launch time (W=12, 91 worker-s per game, tail x1.2): 50-deal chunks from 964000 upwards,
   then 10-deal chunks, all that fit before 14:00 SGT. Linux takes 50-deal chunks from 965249 downwards; its lowest
   chunk takes the remainder (50-99 deals). At the cutoff (or earlier under the power rule) finished Mac chunks are
   reconciled, the unfinished Mac work is stopped, its partial output is kept and marked `excluded`, and each unfinished
   chunk moves whole to Linux with a new output path. After 14:00 SGT the Mac may take only whole, unstarted chunks
   already in the partition, under the power rule (on AC at launch, logged), each reassignment committed before its
   launch. Dispatch uses only completion, timing and availability. The reconciled manifest is passed to Stage B
   validity (`--manifest`).
5. The alternative, **cancel Stage B**: shop25 closes on Stage A alone, which has no verdict (section 4: descriptive
   except stop rule 4), so RR could not replace R as the reference.

## Revisions
- r2 (after Sol r1, DISAGREE, `advisor/shop25_A1_sol_r1.md`): item 3 added (guard and checker path, with tests);
  item 4 made exact (full partition, recomputed allocation, reassignment within the partition); the projection
  labelled as from the recorded start; the spread wording narrowed.

## Questions for the council
- Q1: Accept N = 1,250 with the block 964000-965249, or cancel Stage B?
- Q2: Is the machine arrangement in 4 sound, and the code change in 3 correct (manifest committed first; Mac chunks added after 14:00 SGT only under the
  power rule and written into the manifest before launch)?
