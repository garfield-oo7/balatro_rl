# shop25 amendment A1 (PROPOSED, 19 Nov 2026, about 07:30 SGT): Stage B size and block

Status: proposed to the council (Sol + Opus). Not in effect until both AGREE and a log row records it.

## Facts (all from committed files)
- Plan `rust_port/shop25_plan.md` FROZEN (sha256 9a830a89). Section 5 sizing, fixed before Stage A data:
  s_plan = max(s_A x 1.0533 x 1.129, 0.933); N = ceil(7.85 s_plan^2 / 0.15^2) up to a multiple of 50, min 400. "If the
  computed integer N exceeds 600, the council confirms before any Stage B game; above 1,000 it decides the block."
  "Confirms means the council accepts the computed N or cancels Stage B; it never picks a smaller N." The early Mac
  exception covers only 600 < N <= 1,000. "For N > 1,000 the block amendment is settled and logged and the production
  guard updated before any production launch."
- Stage A (`round25/stageA/readoutA.txt`): all evidence gates PASS; no stop rule fired. RRAO - RAO +0.591 +/- 0.252
  (CI +0.339 to +0.843), copies +0.44 / +0.72 / +0.61. s_A = 1.5749 (shop21's Stage A was 0.8258: RR diverges at the
  first reroll in 338 of 450 games, so per-deal spread is larger).
- Sizing record (`round25/stageA/sizing.json`, sha256 a6a39127): s_plan 1.8729, raw N 1224, **N = 1250**.
- Identity Linux = Mac PASS with coverage (`round25/stageA/ID.json`). Prices: Mac about 91 worker-s per LH game
  (mean of the two arms), Linux 285.5 (smoke). 1,250 deals = 7,500 LH games. Projection (tail x1.2): the Mac can play
  430 deals before 14:00 SGT today; Linux 820 deals in about 58.5 h; Linux alone about 89 h. After 14:00 SGT the Mac
  can keep working under the power rule (on AC), which would shorten that.
- Deals: 963000-969999 is unseen except shop25's own reservations (963000-963059, 963100-963249, 964000-964999);
  965000-965249 has never been played.

## Proposal
1. **Accept the computed N = 1,250** (the plan's only alternative is cancelling Stage B; no smaller N).
2. **Block:** Stage B plays deals **964000-965249**. The production guard (`rust_scripted_shop.SHOP25_BLOCKS["B"]`) and
   the checker's Stage B block (`shop25_check.STAGES["B"]`) become 964000-965249; test 5 is updated for the new edge
   (965249 refused without the flag, 965250 free). Nothing else changes: arms, primary P, verdict order, exposure
   gate (ceil(0.10 x 1250) = 125 games with an RR-only swap per copy), routes.
3. **Machines:** the chunk manifest `round25/chunks.tsv` is written and committed before the first Stage B launch:
   50-deal chunks, the Mac from 964000 upwards (its last chunks before the 14:00 SGT cutoff 10 deals each), Linux
   from 965249 downwards. At the cutoff (or earlier under the power rule) unfinished Mac chunks are reassigned whole to
   Linux with a new `--out`, as section 6 says. After 14:00 SGT the Mac takes further whole chunks only under the
   power rule (on AC at launch, logged), each written into the manifest before its launch.
4. The alternative, **cancel Stage B**: shop25 closes on Stage A alone, which has no verdict (section 4: descriptive
   except stop rule 4), so RR could not replace R as the reference.

## Questions for the council
- Q1: Accept N = 1,250 with the block 964000-965249, or cancel Stage B?
- Q2: Is the machine arrangement in 3 sound (manifest committed first; Mac chunks added after 14:00 SGT only under the
  power rule and written into the manifest before launch)?
