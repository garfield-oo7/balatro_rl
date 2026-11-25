# Round 33 choice-of-lever council, round 3: Opus seat

Seat: Opus (claude-opus-5-5, high), written 26 Nov 2026. This seat is fresh; the round 1 and round 2 Opus notes were
input, not memory. Brief: `notes/decisions/rust_port/round33/lever_brief_r3.md`. Read-only; no games. Scratch:
`/tmp/round33_lever_opus/` (`c2o_per_seed.csv` from `2c897faea`, `rss_c.py` = `2c897faea:scripts/rust_scripted_shop.py`).
The built-in advisor tool (Fable) reviewed the checks before this note was written and the draft once after; its
points are folded in.

**[recomputed]** marks a number from this seat's own script. **[as read]** marks a code fact read but not run.

## Vote

| Item | Vote |
|---|---|
| T1 Step 1 (a shadow, b1 RAO1C gating, b2 RR78AO1C facts) | accept |
| T2 routing (gates 1-4, union) | accept |
| T3 facts step, 30-hour cap | accept |
| T4 corrections 1-3, ledger recheck | accept |

T1(b1) and T2 gate 3 are this seat's round 2 replacement text, adopted as written. Nothing in T1-T4 measures the wrong
thing or cannot fire, which was the round 2 test for a block. The notes below are calibration and wording points for
the Step 1 pre-registration; the union of the gates absorbs each of them.

## What I checked

1. **The P copy sd [recomputed].** From `2c897faea:data/jackdaw_0.2.3/shop26c/C2O/per_seed.csv` (60,000 rows, 30 copies,
   2,000 deals each), the pooled within-lineage sd of the 15 P copy means is **0.228 on 939000-939999** and **0.233 on
   the other 1,000-deal block**. Sol's round 2 figures hold.
2. **Where gate 2's 264 comes from [recomputed].** The detectable effect at 54 copies per arm (central-t quantile sum,
   t(0.975) + t(0.80) at df 2n-6, quantiles typed in by hand, two-sided 5%, 80% power; Sol's figure is exact) is 0.1241 at sd 0.228 and **0.1268 at sd 0.233**. So Sol's 0.1267 uses sd 0.233.
   `ceil(900 x 0.1267 / (0.40 x 1.08346))` = ceil(263.1) = **264**. Correct.
3. **Gate 3 at Sol's sd [recomputed].** +0.24 was derived at sd 0.201 and 45 per arm. At sd 0.233 and capture 0.5 the
   same rule gives **+0.278 at 45 per arm** and **+0.254 at 54 per arm**. So +0.24 is lenient by 0.01-0.04. It does not
   block: gate 4 recomputes it at the real lane cost, and gate 2 applies too.
4. **Build base [as read].** `2c897faea` is not an ancestor of `round33` (`git merge-base --is-ancestor` fails). This
   branch's `scripts/rust_scripted_shop.py` has `RAO` (line 113) but no `AO1C`, `s26c` or `ao_antes`. At `2c897faea`
   the file has `AO1C` (line 158) and R's exit block (`if ctrl.rao and ...`, line 2025), which runs before RR, K, the
   Stage C scan, AO2 and AO. `replacement_rule.ANTES = (4, 5, 6)` and `ANTES_78 = (4, 5, 6, 7, 8)` in both trees. The
   route build therefore starts from the Stage C code, not from this branch's file.
5. **Disk [recomputed from the archive].** The C2-O archive (`~/balatro_backup/from_mac/shop26c/c2o`) is about 11 GB
   for 60,000 AO1C games, about 0.18 GB per 1,000 games. Step 1's 22,500 acting games come to about 4.1 GB before R
   and RR logs, plus the shadow run.

## Non-blocking notes for the pre-registration

1. **Gate 4's sd floor should be 0.233, not 0.228.** Sol's rule is the larger P spread, and the verdict runs on fresh
   deals, not on 939000-939999. The text says "0.228 (Sol's P-only, 1,000-deal value)"; 0.228 is the 939 block only.
2. **Gate 2 is a proxy and b1 is the measurement.** Gate 2 uses the parents' sizing ratio (1.08 blinds per exposed
   game, shop21) with capture 0.40. That implies a b1 effect of about +0.32 at 264 positives. b1 measures the effect
   directly on these copies. If gate 2 fires while b1's point estimate is at or above +0.317 (0.1268 / 0.40), the stop
   stands, and the close-out records the conflict for the next council.
3. **b1 cross-check against (a)'s every-exit log.** (a) logs R's check at every Antes 4-8 exit, but its gate counts only
   qualifying exits (5+ jokers, $25, no agent trade). R applies the first two itself (`free_slot`, and `reserve`: cash
   after the trade at least $25) but does not skip exits where the agent traded [as read, `2c897faea:scripts/
   replacement_rule.py` lines 8-18, 208-209, 384, 616-640]. Match b1's first trade per copy-deal against (a)'s first R
   pass at any Antes 4-6 exit. Otherwise the no-agent-trade filter creates a remainder that is known in advance.
4. **Name the build base and the run identity.** The pre-registration names the commit the route build starts from
   (the Stage C code at `2c897faea` or its descendant) and checks AO1C identity against C2-O on that build. The
   `rao` + `ao_antes=ANTES_AO1` + `s26c="rec"` combination is still untested.
5. **Disk.** About 4.5 GB is tight against item 5 above. T1 already says to reprice from the identity batch; set the
   disk cap from that batch.

## Checks on Sol's round 2 note

- The sd values (0.228, 0.233), the 264 derivation and the 0.1267 detectable effect hold (items 1-2 above).
- Sol's attainable-support upper bound (787 of 900) and the per-lineage fit/probe maxima were not rechecked. They rest
  on the C2-O checkpoint rows Sol cites.
- I found nothing wrong in Sol's round 2 note.
- T1-T4 against the round 1 hard constraints (`round33/lever_brief.md`): every Step 1 arm keeps AO (AO1C, RAO1C and
  RR78AO1C all set `ao`); no reward term; feasibility comes before any build (gates 1-3); T1 pins a stable host id. No
  conflict found.

VERDICT: AGREE
