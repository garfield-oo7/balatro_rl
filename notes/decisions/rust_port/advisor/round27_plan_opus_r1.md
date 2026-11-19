# Round 27 plan council, Opus seat, round 1 (Opus 5.5, high)

20 Nov 2026. I reviewed `notes/decisions/rust_port/round27_plan.md` (DRAFT r0, branch `round27` at a57cefcab). I made
no edits, ran no games and trained nothing. The diagnostics were three small Python and grep reads on one core, under
`nice`. The built-in advisor (Fable) was consulted twice, before writing and on the draft. Its points are checked below
against the code and data, and its four asked checks were run.

The design is sound, and one fix is needed before the freeze. RR78 is a clean one-change test. Before the first Ante 7
shop, the two arms are the same game. Given that, the zero-fill Stage B design is valid. The plan does not yet say how
the checker knows which treatment games *should* exist in Stage B, and that gap blocks.

## BLOCKING

**B1. Stage B (and Stage A) expected treatment set: re-derive it from the control games and require exact equality.**

**What is wrong.**
- Section 4 gate 1, which Stage B reuses, asks for every expected (copy, deal, arm) "from the committed lists (not by
  agreement between outputs)". Stage B has no committed list. The only list is the one the dispatcher derives from the
  control.
- Section 6 is ambiguous about where that list is pinned: "the list's sha256 in the manifest".
  - If "the manifest" means `round27/chunks.tsv`, "committed before launch", it cannot be done, because the list
    depends on the control's outcome.
  - If it means each out's `manifest.json`, which `pin_manifest` already writes with `list_sha256` and `file_sha256`,
    the list is pinned, but it is still the dispatcher's own output.
  - Under both readings, nothing checks the list against what it should contain.
- Test 5 checks "a missing treatment pair *on the list*". So if the derivation leaves out a pair whose control reached
  Ante 7, every gate passes. That pair is then zero-filled silently, and its real difference is lost.
- The same weakness applies to Stage A, where the list is the facts file `stageA_pairs.tsv`.
- This is the fail-closed core of the efficiency the council is asked to approve, so it must be pinned before freeze.

**Fix (text only, before freeze):**
1. The checker builds the expected treatment set itself from the control games of each chunk: Stage A from shop25's
   archived raw records, Stage B from that chunk's control out.
   - **Criterion:** the control game has an agent shop exit (`phase` shop, `NextRound`, empty `rule`) whose `ante` is
     7 or more. The checker asserts that this agrees with `blinds >= 18` in every game, and a disagreement fails.
   - **Skip-check sample:** add the pairs whose control blinds are 15-17 and whose hash rule selects them
     (`r27skipB`, `% 10 == 0`).
2. The treatment out's (copy, deal) set must equal that expected set exactly. A missing pair fails, and so does an
   extra one. The dispatcher's list file is checked against the expected set too, but it is never the reference.
   - For Stage A, the checker also asserts that the derived set equals the committed `stageA_pairs.tsv` (1,148 rows)
     plus the two committed check samples.
3. Section 6: the pre-launch manifest pins chunk ranges, owners and `--out` paths only. Each chunk's derived list
   (file plus sha256) goes into a per-chunk record written when the treatment job launches: a log row, or a
   `list.json` inside the out, pinned by the run's manifest. Do not claim it sits in the pre-launch manifest.
4. Test 5 gains one fixture: a control game that reached exit 18 but is missing from the dispatcher's list, and the
   checker must fail it.

**Zero-fill ruling (asked explicitly).** I **approve** the Stage B zero-fill design, on condition B1. The fallback
(treatment on every pair) is not required. The reasons:
- Pairs are selected on the control alone. A treatment game reaches its first Ante 7 shop exactly when the control
  does, because the two games are identical up to there.
- So the selection criterion is the same for both arms, and no selection bias enters P.
- I verified that a firing with no step changes nothing:
  - In the code, the RR hook re-resolves `a`, `table` and `snap` only when `q_fired.steps`
    (`rust_scripted_shop.py:1520-1544`).
  - `fire_rr` asserts the full `isolation_state` around every evaluation (`replacement_rule.py:1495`). That state
    covers the live hash, the env's generator, numpy, Python and torch generators, and the counters
    (`rust_scripted_shop.py:1231-1243`).
  - The estimator draws from its own `np.random.default_rng(deal*100+visit)` (`replacement_rule.py:299`).
  - Precedent: shop21's frozen plan required games with no swap to equal a control that ran no R at all, end to end
    (`shop21_plan.md:336`). That is the evidence that an R evaluation alone changes nothing. Taken from the facts
    file, not re-read: shop25's 972 games with no reroll matched end to end (data facts Q7). That proves less here,
    because shop25's control ran R at the same exits.
- Games do not depend on the order in which a worker plays them, so a per-copy list replay is sound.
  `HandModel.start` reseeds LH per game (`rust_scripted_shop.py:1265-1268`; verified). The Round 24 replay that
  matched the records is taken from data facts Q7, not re-read.
- The hash skip-check sample (about 0.085 games per deal, measured below) plus the prefix and whole-game gates on
  every played pair are enough evidence that the build kept this property.

## SHOULD-FIX

**SF1. Bind every Round 27 out to one code head (the gates now have no code pin for these arms).**
- `identity()` adds code sha256s only for `s26` arms (`rust_shop_panel.py:256-263`), so neither LH2RRAOa4 nor
  LH2RR78AOa4 carries a code pin. A checkpoint line is reused whenever the identity matches.
- `pin_manifest` relaxes the git head on a restart for list runs: `loose = ("git", "git_dirty") if lists`
  (`rust_shop_panel.py:853`). It is justified there by "the code pins inside each identity", which LH arms do not
  have.
- `pin_manifest` runs only for list or `s26` runs (`:761-762`). A Stage B control played as a plain range would get
  no manifest at all.
- **Fix:** The new LH list option keeps the git head strict on restart. The control job writes the same manifest,
  either through the same option or a list of its 50 deals. The checker asserts that every Stage A, smoke, check and
  Stage B out has a manifest whose head equals the frozen build head logged at launch, and that the two jobs of a
  chunk share it. A fix during the run means new job copies and new outs, as section 6 already says for a failed job.

**SF2. S1 is too loose for the +0.05 sizing target. Add a futility line or raise S1.**
- To a first approximation, P = exposed share x the mean gain per exposed game, plus whatever rerolls without a swap
  add or lose.
- Games that reach Ante 7 average 20.91 blinds (data facts Q4), so an exposed game has at most about 3 blinds of
  headroom on average.
- At S1's floor of 2% pooled exposure, +0.05 would need about +2.5 blinds per exposed game. shop25's descriptive
  figure was +0.92 per game with an RR-only swap, with three or more antes still to play.
- Low exposure also shrinks s_A, so S5 does not catch this case. N falls to the 600-deal minimum, and Stage B runs
  about 7 Mac hours toward an NMR that is close to certain.
- This cannot produce a wrong verdict; it costs time.
- **Fix: (a), or (a) and (b) together.**
  - (a) Raise S1 to 4% pooled (150 of 3,750) and 40 per copy. At that level +0.05 needs about 1.25 blinds per
    exposed game.
  - (b) Add **S6 futility**: stop if the upper end of D_A's 95% interval is below +0.025, half the sizing target.
- (b) alone misses the case this item is about. At 2% exposure with a true gain near +0.02, s_A is small, so D_A's
  upper end is about +0.035 to +0.047. That is above +0.025, so S6 would not fire. (a) stops that case.

**SF3. No interim looks at outcomes, no partial verdict, and a deadline rule.**
- shop25 wrote that dispatch uses only launch status, completion and timing.
- Add that here: the per-chunk "spot check" in section 6 is validity only (gates, counts, hashes) and prints no arm
  difference, mean or win count. The verdict is computed once, at N. There is no extension and no early read.
- "Waits for AC" has no time limit. Add a re-plan trigger, for example if Stage B is not finished 7 days after
  launch: report to the owner and the council, and never read a partial P to decide.

**SF4. The power rule needs a mechanism inside the dispatcher.**
- A dispatcher that starts chunks in order under `caffeinate -i` launches jobs with no one watching.
- **Fix:** before each job (control and treatment), the dispatcher runs `pmset -g batt` and writes its line into the
  chunk's launch record. It starts the job only on `AC Power`.
- On battery it writes a `WAIT_AC` marker and polls, and the thread's until-loop wakes on that marker to ask the owner
  (with the 5-minute timer).
- I approve the plan's deviation from the fallback (wait for AC rather than run on Linux), because the owner's
  handoff gives Linux to shop26 (`handoff.md:16-18`). It is the conservative choice and breaks neither the battery
  rule nor shop26's machine. It must be logged as a stated deviation at freeze, and the owner must be told it in plain
  words in the first report.

**SF5. Keep `round27_check.py` and `tests/test_round27.py` on branch `round27`.**
- Section 7 allows "new non-play-path files such as `round27_check.py`" onto `jackdaw-rust-upgrade`.
- The checker and the tests will import `rr78_config`, `ANTES_78` and the new arm, which exist only on `round27`. On
  `jackdaw-rust-upgrade` they would not import.
- **Fix:** all of `scripts/` and `tests/` for Round 27 lives on `round27`. Only notes, logs and data go to
  `jackdaw-rust-upgrade`, and `round27` merges `jackdaw-rust-upgrade` in, never the other way, until shop26 agrees.
- The rule itself (build on `round27` until shop26 agrees) is right, and I approve it. `CODE_FILES` hashes
  `replacement_rule.py`, `rust_scripted_shop.py` and `rust_shop_panel.py` (`shop26_stage_b.py:45-55, 87-90`), so a
  merge would make shop26's `--expect` refuse. It would fail closed, but it would still stop shop26.

**SF6. Small text fixes.**
- **Cost.** The Stage B skip sample is about 0.085 games per deal, not 0.03. I measured it on the shop25 RR games:
  106 of 3,750 pairs have blinds 15-17 and `r27skipB % 10 == 0`. That adds about 0.5 s of wall time per deal, about 10
  minutes at N = 1,100. Correct the number.
- **Skip-check wording (Stage A).** "Lost in Ante 6, so all of RR's Ante 4-6 path ran" is true only for 17 blinds. A
  game with 15 blinds had only one Ante 6 exit (exit 15). Say "lost in Ante 6 (every Ante 4-6 exit the game reached
  was a firing)".
- **Mac concurrency.** The section 10 panel row (launched 07:29 SGT) and Stage A must not overlap at W=12 each.
  Stage A starts after the panel's DONE marker, or both are sized from `machine.py`.
- **If Linux is released.** Each chunk's two jobs still run on one machine, as in shop25. Say so in section 6.
- **Lists with no deals.** `read_deal_list` refuses a copy with no deals (`rust_shop_panel.py:799-801`). With about
  15 qualifying pairs per copy per 50-deal chunk this is very unlikely, but the dispatcher should handle it: no
  treatment job for that copy, and the checker expects an empty set.

## Verified (my own checks, not taken from the facts files)

- **Rule plumbing.**
  - `replacement_rule.ANTES = (4, 5, 6)` enters R's `config()` body (`:185`) and `in_scope` (`:207-208`).
  - `rr_config` embeds `config()` (`:1335-1346`). An additive `in_scope(..., antes=ANTES)` and an `rr78` block leave
    the digests 1a1ade4a and c0a5989a unchanged.
  - Nothing in `fire_rr` or `reroll` branches on the ante; `ante` is only logged (`:1470-1541`).
  - The RR hook is the only scope gate for LH2RRAOa4. That arm has `rr=True` and no `rao` (`rust_scripted_shop.py:122`).
- **A firing with no step leaves the game unchanged.** Checked in the code and by precedent; see B1's ruling.
- **No game-path drift since d02654fca for LH2RRAOa4.** `git diff --stat d02654fca HEAD` shows the play-path files
  changed. Every removed line in `replacement_rule.py`, `rust_scripted_shop.py` and `joker_order_rule.py` is either
  the seed line moved into `_setup` or AO's block moved into `play_moves`. The runs-row change adds fields under
  `ctrl.s26` or `ctrl.ao2` only.
  - This is a reading, not a proof. Gate 5 and the 48-pair rerun are the proof, and they fail closed.
- **Recorded control.**
  - 1,250 games per copy. Blinds >= 18: 388, 369 and 391, a total of 1,148, matching `stageA_pairs.tsv` (1,148
    rows).
  - Blinds 15-17: 371, 364 and 318.
  - Linux-recorded chunks: B23-B26 = 965050-965249 (`round25/chunks.tsv`). B25's first attempt was excluded. So the
    rerun sample's "first 4 recorded on Linux" per copy is well-defined.
- **Deal block 966000-968059 is free.**
  - `git grep` over HEAD, `origin/jackdaw-rust-upgrade`, `shop26-run`, `shop26-build` and `origin/shop26-build`
    (campaign TSV, handoff, `scripts/*.py`, `tests/*.py`, `rust_port/*.md`) finds only Round 27 proposals and
    decimals in old advisor notes.
  - shop26's earlier 966000-966999 proposal is withdrawn (`shop26/facts/facts.md:288`).
  - `shop26_stage_b.STAGE_B_DEALS` = 922000-929999 and 972000-972029.
- **The sizing analog.** Recomputed from `per_seed.csv`:
  - 788 pairs reach Ante 7 in both shop25 arms, with mean +0.0685, sd 1.523 and 67.1% tied.
  - The per-deal sd is 0.4383, with 84.6% of deals at zero. Rescaled by sqrt(1,148/788), it is 0.529.
  - At s_A = 0.529, N = ceil(7.85 x (1.1 x 0.529)^2 / 0.05^2) = 1,067, which rounds up to 1,100, as the plan says.
    7.85 = (1.96 + 0.84)^2 is right for 80% power at two-sided 95%.
  - S5 (N > 2,000) fires at s_A above about 0.725.
- **Cost.**
  - Stage A: (1,148 x 142 + 48 x 138 + 30 x 110) x 1.10 / 12 = 15,850 s, about 4.4 h, as stated.
  - Stage B at about 41 s of wall time per deal: about 12.5 h at N = 1,100 and about 23 h at N = 2,000.
  - Both are on the Mac with no battery pauses. Acceptable for a lever forecast at +0.03 to +0.10.
- **Why a spent-deal Stage A is acceptable against Sol r1's fresh 150-deal pilot.**
  - Stage A can only size Stage B or stop it (S1-S5). It never feeds the verdict.
  - It measures exposure on 1,148 games that reach Ante 7, about 8 times the late-game sample a 150-deal pilot would
    give (about 138 such pairs).
  - The control costs nothing.
  - The idea was drawn from these deals' *control* statistics, not from any RR78 game, so even D_A is not
    contaminated by the treatment.
- **Verdict order, routes and exposure gate.**
  - HURTS whatever the exposure, then HELPS with the per-copy exposure gate ceil(0.5 x e_min x N), then NMR: the
    same order as shop25's frozen section 5.
  - The routes are fixed before data. "NMR with the upper end below +0.05" matches the sizing target.
- **Stop rules S2-S4.** Accepted as written. They are shop25 section 4 rules 2-4 restricted to Antes 7-8 (failure
  share above 1%, retention with at least 30 eligible, harm at the upper end below 0). S5 at N > 2,000 matches the
  Opus r1 budget and the size of the block.
- **Stage A design.** Approved. It plays the treatment only on the 1,148 recorded pairs and zero-fills the rest, with
  the same validity argument as Stage B, and the expected set is checked as in B1. The 48-pair control rerun covers
  every copy and both recording platforms (4 Linux and 12 Mac pairs per copy, hash-ranked, fixed before any game).
  It is the direct test of game-path drift since d02654fca. The 30-pair skip check covers the zero-filled side.
- **Machine rule.** Approved, subject to SF4.
- **Code-landing rule.** Approved, subject to SF5.

## Taken from the facts files without re-measuring

- Mac seconds per game (103 / 138 / 142 worker-s) and the 1.10 wall-time factor.
- The cash-joker shares at Antes 7-8.
- The showdown boss mechanics.
- Zero voucher events and the interest cap at 25.
- The ante never falling.

None of these changes a verdict rule. The checker asserts the last two per game (gate 7, section 3 item 5).

VERDICT: DISAGREE
