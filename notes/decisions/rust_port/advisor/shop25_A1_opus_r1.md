# shop25 amendment A1, council r1: Opus review

Reviewer: Opus 5.5 (claude-opus-5-5, high), council member with Sol. Reviewed at head 1cac3336f, 19 Nov 2026, about
07:30 SGT (23:30 UTC 18 Nov). Read-only: no code edits, no games, no commits. No Fable model consulted.

Read: `round25/amendment_A1.md`; `shop25_plan.md` (sha256 9a830a89, matches the freeze row) sections 4-6 and 9;
`round25/stageA/readoutA.txt`, `sizing.json` (sha256 a6a39127, matches), `ID.json`; the last 10 rows of
`jackdaw_rust_upgrade_campaign.tsv`; `scripts/shop25_check.py` (`STAGES`, `block_of`, `sizing`, manifest checks);
`scripts/rust_scripted_shop.py` (`SHOP25_BLOCKS`, `check_shop25_deal`); `scripts/rust_shop_panel.py`
(`--shop25-production`); `tests/test_shop25.py` test 5 and `tests/test_shop25_check.py` sizing tests;
`handoff.md` deal ledger.

## Facts checked

| A1 claim | Check | Result |
|---|---|---|
| s_A 1.5749 | Recomputed from the raw Stage A results (`jobs/shop25/from_mac/stageA_mac_r2/results.json.gz`, sha256 7a2fb108, the readout's input): 150 deals, per-deal mean over 3 copies of RRAO - RAO, sample sd | 1.5749; P +0.5911; half-width 0.252. Matches |
| s_plan 1.8729, raw N 1224, N 1250 | 1.5749 x 1.0533 x 1.129 = 1.8729 (above the 0.933 floor); 7.85 x 1.8729^2 / 0.15^2 = 1223.8, ceil 1224, up to a multiple of 50: 1250 | Matches |
| Plan clauses quoted | Section 5: "confirms ... never picks a smaller N"; early exception only for 600 < N <= 1,000; "For N > 1,000 the block amendment is settled and logged and the production guard updated before any production launch"; "a block outside 964000-964999 is a logged amendment" | Quoted correctly |
| Exposure gate ceil(0.10 x 1250) = 125 per copy | Arithmetic | Correct. Stage A under AO had 63/65/36 of 150 games with an RR-only swap; copy 3's 24% would give about 300 of 1,250, well above 125 (descriptive; LH may differ) |
| Deals 965000-965249 never played | `handoff.md:90` lists 963000-969999 as unseen; shop25 reservations are 963000-963059, 963100-963249, 964000-964999 (`handoff.md:30`); a grep of `scripts/`, `tests/`, `notes/` finds no other use of 965000-965249; `jobs/shop25` holds only smoke, Stage A and identity outputs; no shop25 unit running | Correct. 964000-964999 is also still unplayed |
| Identity PASS with coverage | `ID.json`: 20/20 matched, 8 RR games with a reroll then scoring, 9 post-reroll swaps, no supplement | Correct |
| Prices and projection | Mac 91 = mean(80.0, 101.9); Linux 285.5 (smoke LH2RRAOa4). 50-deal Mac chunk = 300 x 91 / 12 x 1.2 = 45.5 min; 8 chunks + 3 x 10-deal = 6.52 h; Linux 4,920 x 285.5 x 1.2 / 8 = 58.5 h; Linux alone 89.2 h | Matches `sizing.json` |
| Projection start | `sizing.json` `mac_start` 2026-11-18T23:19:43Z (07:19 SGT) | Already stale: the council and the guard change come first (see SF1) |

## Q1: accept N = 1,250 on 964000-965249, or cancel Stage B?

**Accept N = 1,250 on 964000-965249.**
- N is computed by the rule fixed before Stage A data, and I reproduced it from the raw results. The plan allows the
  council only to accept it or cancel; a smaller N is not an option.
- Stage A is the strongest score-checked shop signal on these finals so far: +0.591 (CI +0.339 to +0.843), every copy's
  CI above 0, all evidence gates PASS, 0 R failures in 20,098 attempts, RR-only buys kept (5% sold within one blind,
  against 16% for R's own buys). Cancelling leaves no verdict (section 4 is descriptive), so RR could not become the
  reference, and the most promising lever would stay untested under the reference hand player.
- At s_plan 1.873 the 95% half-width at N = 1,250 is about 0.104 and the 80%-power effect about 0.148, the plan's design
  point. The cost (7,500 LH games, about 58 h on Linux plus the Mac window) is high but bounded, and nothing is trained.
- The contiguous block keeps the "first N of a fresh block" reading; 965000-965249 is unseen.

## Q2: the machine arrangement

**Sound in principle**, and consistent with section 6 (manifest committed first; Mac from the block start, Linux from
the end; whole-chunk reassignment at the cutoff with a new `--out`; partial Mac output kept and labelled not counted;
the Mac after 14:00 SGT only under the power rule). It needs the precisions in SF1-SF3 so that the manifest stays one
owner per chunk and dispatch never touches outcomes.

## Blocking (must change before any Stage B game)

**B1. A1 does not name the checker changes the Stage B verdict path needs; implemented as written, the checker
refuses Stage B.** A1 says only `STAGES["B"]` changes. But `shop25_check.block_of` (lines 206-216) refuses any sizing
record whose status is not `SIZED` or `COUNCIL_CONFIRM` ("a BLOCK_AMENDMENT needs the amendment and an updated
checker"), requires `deals == [964000, 964000 + N]` while the committed record has `deals: null`, and requires
`N <= N_BLOCK` (1000). A sizing record is never overwritten (`--sizing-out` refuses an existing file). Unless the
change is fixed now, the verdict tool would be edited after Stage B data exist, which the pre-registration exists to
prevent. A1 must state, and the build must test before launch:
1. `STAGES["B"]["block"] = range(964000, 965250)` and `SHOP25_BLOCKS["B"] = (964000, 965249)`.
2. `block_of` accepts status `BLOCK_AMENDMENT` only with `--council-confirmed` naming the A1 adoption log row, takes
   N from the committed `sizing.json` (sha256 a6a39127), and returns `range(964000, 964000 + N)` when
   `N_MIN <= N <= len(STAGES["B"]["block"])` and `N % 50 == 0`; `deals: null` is accepted for that status only.
   `sizing()` keeps `N_BLOCK = 1000` as its classification threshold so the recorded status stays reproducible.
   (Equivalent alternative: a separate amendment record `round25/stageA/sizing_A1.json` that cites the original's
   sha256 and holds `deals: [964000, 965250]`. Either way the original record is not touched.)
3. Tests: the committed `sizing.json` with the A1 reference gives `range(964000, 965250)`; without the reference it is
   refused; an N above the amended block is refused; the existing `SIZED` / `COUNCIL_CONFIRM` cases are unchanged.
   Test 5 (production guard): 964999, 965000 and 965249 reserved for the Stage B arms; 965250 free.

**B2. State that nothing on the game path changes, so the smoke and the identity PASS carry over.** Smoke, Stage A and
identity ran at c816ced66. A1 must require that the Stage B head's diff from c816ced66, outside `shop25_check.py`,
`tests/` and `notes/`, is only the `SHOP25_BLOCKS` constant and its comment / help text (`rust_scripted_shop.py:223`,
`rust_shop_panel.py:626`), checked with `git diff c816ced66..<head> -- scripts/` and quoted in the launch row together
with the unchanged R and RR config digests (1a1ade4a / c0a5989a). Both job copies move to that committed, pushed head,
with the models re-checked against the pins. Any other game-path change means rerunning the identity games.

Both are additions to A1's text plus a small, testable code change; neither alters the design. A round 2 can be quick.

## Should-fix

- **SF1. Reprice the Mac split at the actual launch time.** `sizing.json` priced a 07:19 SGT start. Each 45 minutes of
  delay costs one 50-deal Mac chunk: a 08:00 SGT start fits about 390 deals (7 x 50 + 4 x 10), 09:00 SGT about 320. The
  manifest uses the split computed at launch, not the 430 in the record. The 10-deal chunks put 60 games on 12 workers
  (5 each), so the slowest game dominates; the 1.2 tail factor may be optimistic for them. This affects cost only:
  unfinished Mac chunks go to Linux whole.
- **SF2. The manifest tiles 964000-965249 exactly once.** Linux's share is generally not a multiple of 50 (820 in the
  record). Name the remainder chunk explicitly (at the Mac/Linux boundary) so `manifest_failures` sees an exact tiling.
- **SF3. Post-cutoff rules in one place.** (a) At 14:00 SGT the running Mac job stops, as section 6 says, even when the
  Mac is on AC; the power rule governs only new launches after that. (b) After 14:00 SGT the Mac takes only whole
  chunks already in the manifest that Linux has not launched (owner and `--out` changed, never re-split), each change
  committed or logged with the `pmset` line before launch. (c) A chunk launched on Linux never moves. (d) Dispatch uses
  launch status, completion and timing only, never game outcomes, as in the early-launch clause.
- **SF4. Order of records.** Log the A1 adoption row (with A1's sha256) before the code commit; then tests (test 5 and
  the new `block_of` tests only, per `notes/minimum_tests.md`), push, job copies, the committed manifest, launch. The
  Stage B readout prints the A1 reference beside the sizing record.
- **SF5. Say what the larger N costs.** The frozen plan expected 800-900 deals (54-61 h on Linux alone); A1 commits to
  about 89 h on Linux alone, about 58 h with today's Mac window, finishing around 21 Nov. Disk is about 70 MB compressed
  (shop21: 27 MB per 2,700 games), well within budget.

## Not objections (noted)
- s_A is about twice shop21's because RR changes the shop RNG stream from the first reroll; the 1.129 Stage A to Stage B
  ratio is a shop21 proxy. If the LH spread is smaller, N = 1,250 is generous. The plan allows no extension and no
  reduction, so this changes nothing.
- No early Mac launch is possible here: the section 5 exception covers only 600 < N <= 1,000. A1 correctly does not
  ask for one.

VERDICT: DISAGREE
