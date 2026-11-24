AGREE

# Round 31 verdict council, round 1: Opus seat (claude-opus-5-5, high)

Brief: `notes/decisions/rust_port/round31/verdict_brief.md`. Read at head `28324378c` (branch round31). Read-only: no
edits, commits, games, training or Mac jobs. Disclosures are under "Limits kept".

## Verdict

AGREE with "adopt nothing" and the route as written. Both go gates fail, and each fails on its own. (b) has 0 net wins
against a bar of 9. (a) costs 25.33 h at the base values against a limit of 16 h, and it still fails under every
robustness variant I tried (below). The pilot is complete and stops 1-9 are clear. A rerun of the standalone checker
on the Mac gives output identical to the committed `pilot_check.json`. Δ, s, the win count and the paired losses
reproduce from the raw records against `pairs.csv`, with no use of the project's checker.

## Blocking items

None.

## Should-fix items (for the close-out write-up; none changes the verdict)

1. **Bound-route label.** `stageP.md` says "Bound routes over all LD rows: high board 358, static preview 879". Those
   counts come from `bound_failures` (`scripts/round31_check.py:445`). The checker counts one route per bound
   comparison: the supported plain candidate rows through the cut, 1,237 in all. They are not all LD rows. My recount
   over the 3,377 executed LD rows gives preview 2,528 and high 849. Report both, each with its own label. I did not
   reconcile the 1,237 row by row.
2. **The Ante 8 Boss interval.** The deal-cluster 95% interval in `pilot_check.json` is [0, 0]. With zero events it
   is degenerate and says nothing, so the write-up should not use it for inference. Report the exact interval over the
   152 games, 0 to 2.4% (descriptive, since copies share deals). Add a deal-level bound: 0 saves on 107 deals gives a
   Clopper-Pearson upper bound of 3.4% (the rule of three gives 2.8%). The descriptive interval excludes Sol's earlier
   3-8% range, but the deal-level bound excludes it only at about its lower end. The write-up should not claim more
   than that.
3. **"It never cost a blind" is nearly guaranteed by the design.** LD acts only at a blind that the control loses, and
   losing that blind ends the archived game. Later blinds have no control counterpart. So a paired loss can happen
   only when the bound is wrong at the cut, which would mean the control would have cleared. The 0 paired losses in
   1,231 acted games therefore confirm the bound at those cuts, which matches stop 6's 1,237 comparisons. They are not
   separate evidence that LD is safe. The write-up should frame them that way.
4. **The go-rule computation is not a committed file.** `stageP.md` says "the script and its output are in the
   campaign log row". The last row of `jackdaw_rust_upgrade_campaign.tsv` holds only the numbers, and commit
   `b746ecf85` adds only the TSV row, `pilot_check.json` and `stageP.md`. Commit the hand computation, or correct the
   sentence. My independent recomputation is below and agrees.
5. **Δ rests on very few deals.** Only 9 of 1,000 deals have a nonzero difference. One game, copy 3 deal 980481,
   supplies 9 of the 26 blinds (a save at the Ante 5 Boss, then a run to the Ante 8 Boss). Without that game,
   Δ = 0.00567, s = 0.0689, N = 1,160 and H = 20.5 h, which still fails (a). s falls with Δ, so H barely moves. The
   write-up should give the result as "about 26 blinds in 3,000 games, 9 saves", not as a precise effect size.
6. **Close-out storage and AO.** No merged panel has been built yet: `out/pilot` on the Mac has no `panel/`. Step 7
   should run `round31_dispatch.py merge`, then `ao_check.py` and `finalize_panel.py` on the pilot (and on the smoke
   and the shadow as the plan says), then write `retention.md`. The pilot out is 245 MB on the Mac. My read of the AO
   streams: 1,015 changing firings in 521 of the 1,305 games. The 4 games with an empty `ao_log` (copy 2: 980346,
   980744, 980625; copy 1: 980603) died at 2 to 5 blinds, before any in-scope shop exit (Antes 3-8), so an empty
   stream is correct there.

## What the write-up should also say (readouts, question 4)

- **The Ante 8 Boss: 0 of 152, and 0 of 154 LD attempts in all.** Two saved games reached the Ante 8 Boss again
  later, and LD acted there and failed: copy 1 980411 (`bl_final_leaf`) and copy 2 980218 (`bl_final_vessel`). Three
  of the 9 saves went on to reach the Ante 8 Boss, all three ending at 23 blinds: copy 1 980411, copy 2 980218 and
  copy 3 980481. None won. One success falls outside "9 saves": in copy 2 980218, LD dug at the Ante 8 Big after the
  save, and the blind was cleared.
- **Why the Ante 8 Boss is out of reach (exploratory; not pre-registered).** I took U/need at each acted game's first
  LD row. At the Ante 8 Boss the median is 0.23 (90th percentile 0.53, maximum 0.86). In the other acted games it is
  0.34. In the 9 saves it is 0.61. Save rate by U/need at the first LD row:

  | U/need | saves / acted games |
  |---|---|
  | 0.0-0.2 | 2 / 361 |
  | 0.2-0.4 | 1 / 403 |
  | 0.4-0.6 | 1 / 297 |
  | 0.6-0.8 | 2 / 129 |
  | 0.8-1.0 | 3 / 41 |

  U is an upper bound. On high-board rows it overstates the control's real score, so the true gap at the Ante 8 Boss
  is at least this large. The usual losing Ante 8 Boss hand reaches about a quarter of the need. A redraw of up to 5
  cards with one hand left cannot close that gap, so the deficit lies in the build, not in last-hand card choice.
- **About 2.7 discards per acted game** (3,377 / 1,231; 3.53 per game at the Ante 8 Boss). This is the frozen
  behaviour: LD acts again whenever the next decision is again a trigger state, so it keeps digging until the
  discards run out. Five games had LD act at more than one blind, all after a save.
- **Declines:** The Hook 13. Twelve are the planned terminal exclusions. The thirteenth is copy 1 980862, at the Ante
  6 Hook after its Ante 5 save. Also: hidden 28, Mr. Bones 4, hidden plus Mr. Bones 1, U at or above need 2 (copy 2
  980283 and 980626). Every candidate where the control cleared was a Mr. Bones row, as pre-registered, and every one
  replayed as archived.
- **Pricing (robustness only; the gate uses the frozen f = 1.42).** With the measured elapsed factor of 1.077,
  H = 19.2 h, which still fails. At the measured s, (a) would pass at 16 h only with Δ ≥ 0.0109, 26% more than
  measured. Since (b) fails on its own, the verdict does not depend on how (a) is priced.
- **Forecast check.** The councils forecast about 2.6 wins and an Ante 8 Boss save rate of about 1.2%. Observed: 0
  wins and 0 of 152. The result fell at or below the low end of the forecast, as the plan said up front.

## Go-rule arithmetic (question 2), recomputed

From `pilot_check.json` `by_group` (my script; Linux python):
- Screen games (groups `hidden_only` and `none`): active 6,663.58 s over archived 6,484.61 s gives r_c = 1.02760, so
  c = 103.01 × r_c = 105.853 s.
- Trigger cells: active 171,644.00 s / 1,245 = t = 137.867 s. This equals the three copies' active total 178,307.58 s
  minus the screen games.
- From the raw records against `pairs.csv` (sha256 3dd18b89..., equal to `PAIRS_CSV_SHA`): per-deal mean over 3 copies
  across all 1,000 deals, with screened-out games at zero. Δ = 0.0086667 (= 26 / 3,000), s = 0.117117.
- N = ceil((2.8 s / Δ)^2); H = 1.10 × (N/1,000) × (3,000 c + 1,245 t) × 1.42 / 43,200:

  | case | N | H (h) |
  |---|---|---|
  | base | 1,432 | 25.33 |
  | Δ × 0.75 | 2,546 | 45.03 |
  | s × 1.25 | 2,238 | 39.59 |
  | t × 1.25 | 1,432 | 27.55 |

  All four agree with `stageP.md`. N ≤ 3,000 in each case, so (a) fails on the hours alone.
- (b): wins gained 0 in each copy (copy 1 0, copy 2 0, copy 3 0), 0 net wins against a bar of 9. Fails.

## The route (question 3)

Section 5's routes: "(a) fails, or the pilot is incomplete or stopped: **adopt nothing**; Round 31 closes with its
facts and pilot readouts." The offer-collection bullet: "if ... either go gate fails ... route the offer collection to
a separate shop-records facts pass". Both apply here. The frozen route is the correct application of section 5. The
"(a) passes and (b) fails" route does not apply, because (a) fails. Note that the (a)-fails route does not name a next
experiment itself. Only the offer-collection bullet sends work to the shop-records pass. So choosing that pass as the
next experiment is a judgment, which I support below.

## What I verified (question 1 and the rest)

**Recomputed from raw records** (Mac `jobs/round31/out/pilot/ckpt/*.jsonl`, first line of each, against
`data/round29_lhf_980000/pairs.csv`):
- 1,305 records. Their (copy, deal) set equals the union of the committed lists `round31/lists/pilot_01..14*.txt` and
  `screen.txt` (1,305 rows). The manifest's list hashes equal the committed files' sha256.
- Blinds gained 26 (copies 10 / 3 / 13), wins gained 0, paired losses 0, dead ends 0. Outcomes: 1,304 lost, 1 won
  (copy 2 980914, a screen game that the world also won).
- 9 saves. Cells by the world's terminal blind: Ante 5 Boss 3 (15 blinds), Ante 7 Boss 2 (6), Ante 6 Big 2 (2), Ante 6
  Boss 1 (2), Ante 7 Big 1 (1). Same as `stageP.md`.
- Executed LD actions (rows with no decline reason): 3,377 in 1,231 games. Every action had a finite U below need, and
  none was at The Hook. Levels: C1 3,368, first-largest 8, C2 1.
- Δ and s as above.

**Reran** (Mac, one `nice -n 10` process, about 10 s): `round31_check.py pilot ../out/pilot --smoke ../out/smoke
--shadow ../out/shadow` at the job copy. The job copy is `c236e8c12`, clean, and its `round31_check.py` sha256
(39251e8f...) equals this branch's. Result `{"games": 1305, "recorded": 1305, "status": "PASS"}`. Its JSON report is
identical, key for key, to the committed `facts/pilot_check.json`. So stops 1-9 are clear by the checker: stop 7 goes
through `repeat_failures` against the smoke, and stop 2 includes the shadow overlap.

**Read only:**
- Manifest: closed `complete`, complete True, pauses [], active 16,007.2 s (cap 8.0 h), head `c236e8c12`, receipt
  `c9ed0b4f...`, W = 12.
- Ledger: 1,305 rows, all `pass`, none with failures. Cells in the frozen order: screen first, then
  `pilot_01_a8_boss` to `pilot_14_a4_big`. `crash/` and `partial/` hold no files.
- Power log: AC at launch and at every cell opening I read.
- The Stage F report and its Sol review, the lever decision, plan sections 4 and 5, amendment A1, and the campaign
  rows. I did not re-audit the checker's stop logic beyond the code paths named above. That logic passed five code
  review rounds.

## Next experiment (question 5)

I agree with the shop-records facts pass, for a reason the pilot itself supplies. The losing Ante 8 Boss hand
typically reaches about a quarter of the need (median U/need 0.23, an upper bound), and no last-hand dig closed that
gap in 154 tries. The wins are lost earlier, in what the build can score. Better hand play at the margin cannot fix
that: LD added about 26 blinds per 3,000 games and no wins. The deficit sits in the shop and the economy, which
`AGENTS.md` already names as the route to a steady win rate. Before designing a shop lever, the project needs a record
of what each shop offered and what was bought or skipped, and that is the shop-records capture. The facts pass should
be scoped by the decision it informs. On the spent 980000-980999 world, with the offer log first passing its on/off
identity check, it should say which offers were available and declined in the antes before the losing Ante 7 and 8
Boss blinds. It should also say how the scoring gap (U/need, or the archived best score over need) at those blinds
relates to the jokers held. That ranks candidate shop levers by the gap they could close, before any lever council.
I would also close this lever family: a last-hand rule's ceiling is now measured, and further variants of LD (a wider
search, more draws) cannot reach the Ante 8 Boss gap.

## Limits kept

- No edits to the repository except this file. No commits, games, training or Mac jobs.
- Mac: read-only ssh, one `nice -n 10` process at a time. The reads were one pass over the ckpt records, the manifest
  and ledger, the AO streams, and the checker rerun above. Two scratch files were written to Mac `/tmp`
  (`/tmp/r31v_opus_rows.json` and `/tmp/round31_verdict_opus_check.json`). Both were copied to Linux and removed at
  once. The Mac job copy is still clean (`git status --short` is empty).
- Linux scratch: `/tmp/round31_verdict_opus/` (row extract `rows.json`, checker copy `mac_check.json`).

## Claims the coordinator should double-check

- The extra LD clear at the Ante 8 Big in copy 2 980218, which "9 saves" does not count.
- 154 LD attempts at the Ante 8 Boss (152 terminal plus 2 after a save), 0 successes.
- The route recount over the executed rows: preview 2,528, high 849.
- The U/need buckets and medians. They are exploratory, computed at each acted game's first LD row.
- The deal-level bound of 3.4% (Clopper-Pearson, 0 of 107 deals) offered in place of the degenerate [0, 0].

RECOMMENDATION: AGREE. Adopt nothing. Close Round 31 with its facts and pilot readouts, after the should-fix wording (bound-route label, the [0, 0] interval, how to read the paired losses, the go-rule script or its sentence) and the step 7 merge, ao_check and finalize. Route the offer collection to the shop-records facts pass, scoped to the Ante 7 and 8 Boss scoring gap.
