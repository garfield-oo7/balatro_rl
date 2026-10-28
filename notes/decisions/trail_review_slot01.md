# Trail review: slot01 (28 Oct 2026)

Reviewer: a sub-agent that did not do the work. Read: `slot01_campaign.tsv` (rows 04:14Z to 12:26:45Z), the frozen
pre-registration, the four advisor notes, entry 34, the README row, `per_seed.csv`, `eval_summary.csv`,
`data/slot01/*.json`, the readout-4 texts, `logs/slot01_seeds23.log`, `runs/teacher01bc*_s*/bc_log.json`, and
transcript `6748e07e…jsonl` (grepped). Nothing else edited; no training, panels or units.

## What checks out

- **Freeze.** sha256 of `slot01_preregistration.md` is `72bdcf87…99e03dd`, as in the freeze row; the only commit
  touching it is 7c0b71b; no working-tree change.
- **Numbers.** Every paired figure in entry 34, the README row and the verdict row recomputes from `per_seed.csv`
  (mean, 1.96·sd/√300): −0.68 ± 0.52 / −1.36 ± 0.53 / −0.56 ± 0.50 vs run07 + C; +0.50 ± 0.53 / +0.83 ± 0.56 /
  +0.49 ± 0.51 vs teacher01bc + C; copies-mean +0.61 ± 0.42, −0.87 ± 0.38, −2.51 ± 0.48; readout 6 −0.77 ± 0.50;
  zero-blind games 7 / 7 / 6. The agreement JSONs, map-check counts and readout-4 texts match the rows. README
  own-shop 2.72–2.82 and mean ante 3.98–4.11 match `eval_summary.csv`. The verdict WORSE is correct.
- **Tests.** The transcript shows `test_slot_head.py` red then 10 passed, regressions 29 and 45 passed, and red/green
  for each later test. The last whole-file run had 10 tests; I re-ran all 12: **12 passed**. After the
  `play_seed` change (07:21:12Z) only the new test was run; I re-ran `test_scripted_shop.py`: 22 passed.
- **Pre-stated prediction (10:15:48Z).** Committed in 6ef5756 at 10:15:48Z; `clone s2` finished at 11:05:05Z.
  It was written before seeds 2 and 3 trained, though after seed 1's +0.50 was known.
- **Failure analysis of seed 1 only.** The pre-registration does not ask for one, and protocol step 7 asks for "a
  failure analysis". Running only seed 1 is a reasonable cost call.

## What the owner should know

**The "baseline clone" in readout 1 is not the baseline recipe.** teacher01bc_sK are the frozen 20-epoch clones
(lr 3e-4, no best-epoch selection). slot01 uses the amended recipe (lr 3e-3, 70 epochs, `--keep-best`), whose
only copy is teacher01bca_s1. So +0.61 ± 0.42 measures the head plus three training changes. The error started in
the draft review (`slot01_draft_review.md` line 51: "differ only in the head"). It then passed into the frozen
readout and through all three advisor notes, and nobody caught it. Entry 34 says "a per-slot head on the same data
and settings adds about 0.6 blinds", which is wrong as worded. It leaves out the one clean comparison, slot01_s1
minus teacher01bca_s1: **+0.79 ± 0.50**. The head probably does help: on seed 1 the amended recipe alone was
−0.29 ± 0.57 against bc_s1. But only one seed measures it cleanly. The agreement gains are also overstated, because
the 20-epoch clones are under-trained. Against bca_s1, scored plays rise 0.767 → 0.818, not 0.650 → 0.818.
Zero-menu plays *fall* 0.047 → 0.026, and zero-menu discards fall 0.261 → 0.217. The play-or-discard value loss
is 0.330 vs 0.341, slightly *better*, not "slightly more" as entry 34 says. Two bca clones (about 4 min each)
plus two panels (about 26 min each) would give a clean readout 1 before full01, which assumes the head is worth
building on.

**Advisor estimates.** The ±0.30 three-copy CI assumed independent copies (corrected at 12:19:04Z; measured ±0.42,
copies-mean sd 3.69). Use the measured figure to size full01. "Frozen clones spread 1.1 blinds (9.55 to 10.32)" is
0.77.

**Readout 6's deficit is mostly first-blind losses.** slot01both_s1 lost the first blind on 18 seeds (slot01_s1: 7).
Those 18 seeds account for −0.47 of the −0.77. Zero-blind counts vary 0 to 18 across clones (bca_s1 16, bc_s2 17).
That spread explains part of the copy-to-copy noise, and nobody has looked into it.

## Attention

1. **12:19:04Z, 12:25:22Z, entry 34 "Supported" paragraph (origin: draft review line 51 / pre-registration
   readout 1).** Readout 1 compares against teacher01bc (lr 3e-4, 20 epochs), not the amended baseline. "+0.61, same
   data and settings" overstates the head's attribution. The clean seed-1 figure (+0.79 ± 0.50 vs bca_s1) is missing
   from the notebook. Decide: reword, or clone teacher01bca_s2/s3 first.
2. **12:26:31Z.** The "correction" moved readout 2's seed-1 comparator from bca_s1 (the comparator named in the
   pre-registered prediction) to bc_s1. Against bca_s1, zero-menu agreement went down, and the value-gap comparison
   reverses direction.
3. **05:55:22Z.** The seed-1 clones started before the residuals question was answered. The pre-registration's
   Monitoring list requires the map to match "at every recorded decision" before any clone trains. The acceptance
   at **09:44:46Z** relaxes that precondition but is logged as "no amendment". The practical impact is small
   (0.15%), but it is a process gap. Clone time was estimated as "minutes"; the clones took 56 and 100 min.
4. **09:44:46Z standing instruction.** The owner's only message in the thread was a comment on the Decision-needed
   line: "whenever in doubt, always ask the adisvo and finish this project autonomously". It did not answer
   accept/amend. The thread applied the advisor's recommendation from 07:21 (written 2.5 h earlier) 29 s later. The
   thread now treats an advisor answer as owner approval for amendments, gates and the next experiment. Protocol
   6.4 says plan changes are the owner's call. Confirm the scope, in particular whether full01's pre-registration
   may freeze without you. One advisor agent (a1f0c100) ran all three rounds, so it judged its own earlier proposals
   (full01, its CI estimate).
5. **Entry 34 dropped caveats.** (a) The joker mechanism ("plays whose value comes from jokers…", "a named cause")
   is stated as fact. Row 07:21:12Z says the joker shares came from 8 of 44 games: "a lead, not a measured share".
   (b) The 94–95% best-combo figure is own-shop play in short games with few jokers (advisor `slot01_s1_clone.md`
   §2), but the notebook says "50 panel games". (c) The advisor called the non-tie prediction "weakly met" (about
   1 SE); the notebook drops that. (d) Clone time "38–56 min vs 3.5 min" was measured under a 6-worker load
   (SUPERSEDES row 07:21:12Z). The advisor measured 7.5x per train step, mostly from a fixable latent expansion,
   which matters for full01's cost.
6. **12:13:29Z readout 6.** 18 first-blind losses (vs 7) supply about 60% of the −0.77. This is not reported. It is
   a cheap diagnostic: replay those seeds.
7. **10:15:48Z.** The advisor's ±0.30 three-copy CI was too narrow (measured ±0.42). This is logged at 12:19:04Z.
   Plan full01's power on the measured sd 3.69.
8. **Uncommitted.** The 12:26:45Z self-audit row is in the working tree, not committed.
