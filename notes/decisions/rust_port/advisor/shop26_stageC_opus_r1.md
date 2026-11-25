VERDICT: DISAGREE

# shop26 Stage C pre-registration DRAFT v1: Opus seat, council round 1 (24 Nov 2026)

Reviewed: `rust_port/shop26/stageC_prereg.md` at 94ffc840c, against plan v4.1 (`shop26_plan.md`), the Stage C facts
(`shop26/stageC/facts/*`), the owner answers (`shop26/owner_questions.md`), the Stage B records and the three gate
council notes. I checked claims against `scripts/joker_order_rule.py`, `tests/test_ao_rule.py`, `scripts/ao_check.py`,
`scripts/rust_scripted_shop.py` and the campaign log. I ran one small read-only diagnostic on Linux (one core,
`nice -n 19`, about 30 s). It read the 982 Kk side files under `~/personal_projects/balatro_rl/jobs/shop26/run/out` and
played no games (appendix A). I wrote nothing except this file. I did not run the `benchmark-checklist` or `unslop`
skills on this file; each number below names its source or the diagnostic that made it.

Three blocking objections. Each one changes the labels, the build's instrumentation or a gate definition. The rest of
the draft is sound, and the owner decisions are carried correctly: O is required and gets its own verdict, the reorder
is AO1 in training and in every arm's evaluation, AO2 stays out, and there is no reward term anywhere.

## Blocking objections

### B1. About 12% of the teacher's Blueprint labels teach a buy that AO1 leaves idle (AO1-carry)

**Defect.** Section 4 (`stageC_prereg.md:107-109`) fits all 1,336 bank labels. Section 11 (`:230-233`) leaves open
whether they are valid under AO1. They are not all valid. AO v1's score S counts main-stage Mult only
(`joker_order_rule.py:20-30`). Chips, per-card, held-in-hand and money jokers are neutral in S; for example Baron,
Photograph, Hanging Chad, Fibonacci, Blue Joker, Ice Cream, Scholar and Mail-In Rebate are not in `VALUES`. When a board
holds no Mult joker that a Blueprint can copy, every order ties on S. Key M (smallest Kendall distance) then keeps the
current order (`:290-297`). A bought Blueprint enters at the right end, so it stays there and copies nothing at that
exit and into the next blind. (A joker bought later to its right can still make it live.)

**Evidence** (appendix A; the bought copier is placed rightmost, K's AO2-ranked sale is held fixed, and the boards come
from AO2 games):

| Blueprint trades, live target after AO1 | s1 | s2 | s3 | All |
|---|---|---|---|---|
| Fitting, all types | 110 / 130 | 119 / 137 | 126 / 138 | **355 / 405** |
| Fitting, full-board sale-and-buy pairs | 86 / 99 | 96 / 105 | 110 / 118 | 292 / 322 |
| Probe, all types | 44 / 55 | 51 / 58 | 49 / 54 | **144 / 167** |
| Probe, full-board paths | 32 / 36 | 38 / 41 | 37 / 39 | 107 / 116 |

- Under AO2 the same fitting trades were live at exit in 400 of 405 cases (`data_facts.md:66-68`).
- The AO1 failures concentrate in Antes 1-2: 55 of 75 fitting Blueprint trades there are live, against 300 of 330 in
  Antes 3-8.
- Brainstorm is almost unaffected: 305 of 307 fitting and 103 of 103 probe trades are live under AO1. Brainstorm copies
  the leftmost joker, and S places a Mult joker there whenever one exists.
- Without any reorder (arm P's training), 0 of 572 bought Blueprints is live at the buy exit. That is the post-mortem in
  plan section 1.

These 50 fitting trades (20 / 18 / 12 by lineage; 9 direct and 41 sale-funded, so 91 labels) are not weak boards. Many hold a joker the engine copies
well (Photograph, Fibonacci, Hanging Chad, Blue Joker). But in an AO1 training game the Blueprint stays idle on them.
So the teacher would push "buy" in states where, in the training environment, the buy costs cash and a sold joker and
returns nothing at that exit or in the next blind. That works against the reward the same arm trains on. The same 50 cases also make the (took) and
(stayed) probe lines partly measure states the training world never rewards.

**Change that resolves it.** Replace the bullets of section 4 and the AO1-carry item of section 11 with:
> "AO1 filter (council r1). A Blueprint or Brainstorm trade is AO1-live when the copier, placed rightmost on the
> post-trade board (the buy label's jokers plus the copier) and ordered by AO1 (`joker_order_rule.target` keys S, P, M,
> R, or the live order on a no-op board), resolves (`joker_order_rule.assignment`) to a key in `joker_order_rule.COMPAT`.
> The teacher fits only the labels of AO1-live trades (sale and buy labels of a pair together). The frozen counts are
> Blueprint fitting trades 110 / 119 / 126 (full-board pairs 86 / 96 / 110) and Brainstorm 305 of 307, with the
> filtered subset's sha256 recorded at freeze. (took) and (stayed) are read on the AO1-live full-board probe paths
> (32 / 38 / 37). The AO1-idle trades (50 fitting, 23 probe) are not fitted; their probe states are printed beside the
> lines as 'AO1-blind' states, descriptive only. V (+0.832) was measured under AO2. V under AO1 is unmeasured. Stage B's
> route 'C1: value confirmed' was a spending gate for C1 and stands as such; every write-up says V is an AO2 number."

Add a post-freeze gate before any training: "The loader recomputes the AO1-live flags with committed code. It refuses
to launch if (a) any count differs from the frozen counts or the filtered subset hash differs, or (b) after filtering,
any lineage is below plan 3.6's floors (40 Blueprint purchases, 20 full-board pairs, 10 full-board probe paths)." The
numbers above pass (b) with room. Before the freeze, the planning thread commits its own facts script for these counts
(appendix A can serve), so the frozen counts come from committed code, not from this review. Add the filter to
section 12 as a difference from plan 3.6 and section 4.

The fix stays inside the owner's R2-1 answer: no change to AO1's value table, and no AO2 anywhere.

### B2. Section 5.3's per-opportunity readout is zero by construction, and its stopping rule is open-ended

**Defect.** Section 5.3 (`stageC_prereg.md:146-150`) reads "on every recorded exit with an eligible Blueprint offer
..., the share the copy buys". Recorded exit rows are written at the agent's greedy NextRound with the copier still on
offer. Offers the agent bought, or rerolled away, never appear in them (`data_facts.md:199-201`). So the share bought
on those rows is zero for every arm. The rule "drawing further deals ... until the count is met" also has no cap, and
section 5.3 does not say what the readout decides.

**Change that resolves it.** Replace section 5.3 with:
> "5.3 Buying per opportunity (council r1). An **opportunity** is a shop visit of Antes 1-8 in which a Blueprint shop
> offer is visible at some agent decision and passes plan 3.3's shared eligibility test at the first decision where it
> is visible (cash or one legal S/D sale funds it). It is counted once per visit. The opportunity is recorded from the
> first visible decision, so a buy before the exit is included (plan section 4, readout 4). Blueprint picks from Buffoon
> packs are counted separately as pack opportunities. One recorder does this in P, O and OT alike.
> The **buy rate** is acquisitions of that Blueprint in that visit divided by opportunities. It is read per copy and per
> arm pooled over its three copies, with a 95% Wilson interval, and printed beside (games).
> (games) passes for a candidate arm when, in each lineage, its buy rate exceeds the matched P copy's, and, as
> approved, its acquisitions and its live-target blind entries per 1,000 games are above P's.
> **Count rule.** As in the plan, the counts are taken over the three O copies and over the three OT copies, not P.
> The plan's one extra block (973000-973999) is played by all nine copies if either candidate arm has fewer than 30
> Blueprint acquisitions or fewer than 100 Blueprint opportunities on 971000-971999. This is decided from those counts
> alone, before any rate, resale share or blinds readout is opened. No further block is drawn. If an arm is still
> under 30 acquisitions, its (kept) line is HOLD, 'too few Blueprints seen'. The mechanism verdict then reports its
> buying result from the buy rate and states that keeping was not measurable."

At the parents' rate, 1,000 deals give about 40 eligible Blueprint offers per copy (598 of 15,000 games,
`data_facts.md:205-218`), so about 120 per arm. The floor of 100 is reachable without the extra block. The recorder is a
build item and goes into section 3's test list. Add a section 12 entry: (games) gains the buy-rate condition.

### B3. Section 5.1 and section 5.2 define (kept) differently

**Defect.** Section 5.1 (`stageC_prereg.md:124-126`) counts every Blueprint acquisition "sold within one blind", as
plan section 4 does (`shop26_plan.md:234-237`). Section 5.2 (`stageC_prereg.md:139-141`) says that in (kept) "selling a
copier whose target is live under AO1 counts against the arm", so the sale of an idle copier would not count. These are
two different gate lines. The live-only version also needs the board at the moment of the sale. Stage B never saved
that state (`data_facts.md:169-171`), and section 12 does not list the change.

**Change that resolves it.** Keep the approved line as the gate and make the live-only count descriptive. Replace the
second paragraph of section 5.2 with:
> "Owner input (R2-2 answer A, 24 Nov): he almost never sells a Blueprint that copies a strong joker. The (kept) gate
> line stays as approved (plan section 4): at most 25% of the arm's Blueprint acquisitions sold within one blind, all
> sales counted. Beside it, descriptive only: the share of those sales whose Blueprint was AO1-live at the sale
> (AO1's order for the board just before the sale gives the copier a COMPAT target). The recorder saves a snapshot at
> every SellJoker of a held copier, in all three arms alike."

AO1 leaves about 12% of K's bought Blueprints idle at the buy exit (50 of 405 fitting trades, B1). So the all-sales
line will sometimes count a correct sale of an idle copier against the arm. The 25% threshold leaves room for that, and
the descriptive live-sale count shows how much of the line it explains.

## Non-blocking points

1. **The acceptance tests miss plan 9's native-snapshot check.** Add T7: "AO1's decision from the native snapshot
   equals the Python evaluation route's on recorded states of Antes 1-2 and 3-8: `classify` identical, 0 unreadable,
   same permutation." T5 compares whole transitions only on the states the tests choose. Also list plan 9's remaining
   Stage C tests in section 3: the teacher's masked loss and gradients on a sale label and a buy label, no teacher step
   after update 195, one OT smoke (50k steps) with steps/s, the B2 offer recorder, and the B3 sale snapshot.
2. **AO1 needs an ante-scope parameter, and the legacy AO must not move.** `jor.in_scope` hard-codes Antes 3-8
   (`joker_order_rule.py:53, 330-331`), and the evaluation driver calls it directly (`rust_scripted_shop.py:2129`).
   Add a test that every existing `ao=True` arm still fires only at Antes 3-8 and gives byte-identical firings on
   recorded fixtures. An AO1 arm with `ao=True` passes `tests/test_ao_rule.py` (it checks the flags only) and
   `scripts/ao_check.py` (it needs an `ao_log` and a changed row), as section 6 says.
3. **Plan 4's weak-board fixtures were written for AO2.** Under AO1 a "rich Baron board" leaves the Blueprint idle,
   because Baron is not in `VALUES`. The Mail-In Rebate fixture is "unsupported" only in AO2's terms. Re-state each
   fixture under AO1, and add one AO1-blind board (for example Photograph + Hanging Chad) so the readout separates
   "AO1 cannot place it" from "nothing to copy".
4. **The C1 screen deals were selected by AO2 parents.** The probe-block subset for section 6's overlap screen comes
   from the Stage B AO2 family. AO1 reorders every board from Ante 1, so AO1 parent games differ from the first shop.
   Either select the screen deals by an AO1 parent scan of 925500-926999 (4,500 games, about 0.6 Mac h at W=12), or
   say plainly that the screen uses AO2-selected deals and is therefore approximate. I prefer the AO1 scan.
5. **Label states of Antes 1-2 show boards in an order AO1 would not have set.** In AO2 games, Antes 1-2 non-copier
   boards keep the live order. 75 of 405 fitting Blueprint trades are in Antes 1-2. This is a small shift in the input
   distribution, not a label error. Report teacher agreement by ante band (1-2 vs 3-8).
6. **Section 2's comparison "158 vs 41 of 3,236" is AO v1 at Antes 3-8 against AO2.** It is not AO1. Replace it with
   B1's trade-level counts, or label it as AO v1.
7. **Inherited sections.** The draft relies on plan v4.1 for stop rules (lane checks), monitoring, disk use and
   validity. Say so in one line, as `campaign_protocol.md` step 2 lists them as required parts of a pre-registration.
   Add the C1 disk figure (about 1.5 GB of evaluation outputs, 9 x 60 MB of lanes, plus the extra block).
8. **Seeds.** K+80 is clear of every set in `code_facts.md` section 2. The Mac's `runs/` was never searched. Add a
   build-time check that no manifest on either machine names PPO seed 81-83 or prefix `TRAIN81x`-`TRAIN83x`.
9. **Deals.** The campaign log to row 1179 shows no game in 971000-971999, 973000-973999, 934000-939999 or
   944000-949999, and Round 32 plays spent deals only. Re-check the log at the freeze. Reserve any new block
   (item 4 below) by its exact range in the freeze row.
10. **Identity route detail.** The (took) and (stayed) lines need no replay. The probe labels hold the full
    observation at K's sale state and at the buy state (`code_facts.md` section 3), so P(K's sale) x P(buy | sale)
    comes straight from saved observations. `Rebuilt` is needed only for the all-sale P(acquire) and for the
    weak-board exits that saved hashes only. In the fallback at 97fa9d015, the old code writes the rebuilt
    observations to files and the head's probe tool reads them. The probe tool does not exist at 97fa9d015.
11. **Owner decision 22 Nov, item 1** was not relayed (`stageC_prereg.md:19-20`). Before the freeze, confirm with the
    Lab thread that item 1 does not touch Stage C.

## Item rulings

**1. AO1-carry.** The labels are not all valid under AO1; see B1. Fit the AO1-live subset (Blueprint 355 of 405 fitting
trades; Brainstorm 305 of 307) and read (took) and (stayed) on the 107 AO1-live full-board probe paths. Keep the 50 + 23
AO1-idle trades as descriptive "AO1-blind" states. A post-freeze re-check gate is needed: committed code must reproduce
the frozen counts and subset hash, and every lineage must still meet plan 3.6's floors. It fails on any count or hash
mismatch, or on a floor missed. Stage B's route stands as the spending gate for C1. V under AO1 is unmeasured and is
not re-estimated; write-ups call V an AO2 number. The alternative, fitting all labels as the owner's "always buy"
rule, is consistent with his play but not with the AO1 world the agent trains in. I recommend against it.

**2. Question K: K0.** Reasons:
- K1 has almost no states to act on. It needs rollout states that hold a live Blueprint. At the parents' rate that is
  about 23 Blueprint games per +1M steps (section 1 forecast). K1 would only matter after the buy teacher works.
- K1 would make OT differ from O in two ways at once, so (kept) could not say which part worked.
- K2 makes keeping true by construction. It teaches nothing, and the mask would have to stay in every later
  evaluation. That conflicts with the owner's goal 0c, which is for the agent to learn the value.

Add to the routes: "Took, bought more, but (kept) failed: the next step is a keep-teaching arm (K1 form) under its own
amendment, which needs the buy teacher's exposure first." The R2-2 answer enters through B3's descriptive live-sale
count and through that route.

**3. Count rule.** As B2. An opportunity is a shop visit with a visible, eligible Blueprint offer, recorded from the
first visible decision. The floor is at least 100 opportunities and 30 acquisitions in each candidate arm (O and OT;
P is not counted, as in the plan). The plan's one extra block
973000-973999 is triggered by counts alone, and no further block is drawn. (games) gains the per-lineage buy-rate
condition. (kept) is HOLD if acquisitions stay under 30, and the arm still gets a buying verdict.

**4. O's blinds design and the C2 precision freeze.**
- **O's blinds.** C1's three copies read about +/-0.33 on 1,000 deals, so C1 gives O's blinds descriptively and
  through the no-collapse line only. The reorder acts in every game, so O's blinds verdict is a separate C2-O test on
  ordinary deals.
  - When: it runs if O passes (no collapse). The mechanism verdict is reported first.
  - Cohort: 5 new copies per lineage per arm (O and P).
  - Deals: 2,000 ordinary deals, 939000-939999 plus 974000-974999, reserved at the freeze. 974000-974999 appears only
    in "unseen" lists (`process_facts.md` section 4, campaign log row 844, `round30_block_rescan.py:151-154`); I found
    no reservation of it in the log, `handoff.md` or `scripts/`. If the freeze check finds one, use 944000-944999
    instead, from the draft's own earmark.
  - Endpoint: equal-lineage mean blinds difference, copies as the unit, pooled within-cell variance, 95% interval.
  - Sensitivity, from shop19's copy sd (`process_facts.md` section 5): at the point value s = 0.144 the copy-mean sd at
    2,000 deals is about 0.12, and the 80%-power detectable difference is about 0.13. At the upper end of its interval
    (s = 0.237) it is about 0.24. The upper end binds, as tau does for C2 below. So C2-O at 5 copies per lineage per
    arm can detect about +0.24 blinds per ordinary deal, and the freeze states that. A smaller effect is reported as
    unresolved. Detecting +0.15 at the upper end would need about 13 copies per lineage per arm (78 lanes); I do not
    recommend that spend.
  - If both C2 tests run, P's new copies serve both. Apply Holm across the two primary endpoints.
- **C2 precision** (OT or whichever arm passes, on parent-selected lists).
  - Smallest worthwhile conditional gain: +0.30 blinds per parent-selected deal, as planned.
  - Power formula: `data_facts.md` section 5, MDE = (t(0.975, df) + t(0.80, df)) x sqrt((sigma_g^2 / m + tau^2) x 2 /
    n / 3), with n copies per lineage per arm and m the list size.
  - Inputs: m from the AO1 parent scan. sigma_g is the larger of 2.45 and the within-deal sd of C1's screen games;
    that sd is read with no means opened. tau = 0.25 binds. That is above the 0.21 implied by the upper end of
    shop19's copy-sd interval (`process_facts.md` section 5), to allow for more spread on opportunity deals.
  - Sizing: n is the smallest value from 5 to 10 that gives MDE at most 0.30. At m = 190 and sigma_g = 2.45, that is
    n = 6 (about 0.297 at 30 df; 36 lanes). n = 5 gives about 0.33 and fails. If n above 10 would be needed, the
    precision screen fails. The safety margin sits in tau (0.25 against 0.21 measured), not in the 0.30 threshold.
  - Fixed before any C1 readout: the overlap counting rule. An earlier qualifying cash-funded Blueprint buy in the
    game counts as an opportunity.
  - I do not endorse n = 5 at tau = 0.2. It passes by 0.01, and 0.2 is below the conservative value.

**5. Brainstorm rows: fit them, with stratified batches.** Brainstorm's buy has a measured value with free resale
(Kf - base +0.56, CI +0.26 to +0.86; `gate.txt`). Owner goal 0c covers copy jokers, not Blueprint alone. Brainstorm is
also nearly untouched by the AO1 filter. Two rules guard the Blueprint gate:
- Each batch holds at least half Blueprint rows when the lineage has them. This stops Brainstorm rows, which are 43%
  of the labels, from crowding out Blueprint.
- Agreement is reported by copier.

Brainstorm keeps its "printed beside, never clears or blocks" status.

**6. Seeds: accept** PPO seed K+80, prefix `TRAIN{K+80}x`, first-reset numeric deals 81-87. They are clear of every
used set (`code_facts.md:105-108`). Add the Mac `runs/` manifest check (non-blocking 8).

**7. Identity route: accept,** with non-blocking 10. New expected identities at the build head. `Rebuilt` must
reproduce every saved label's observation sha256, mask and table (1,336 + 492) and the 116 sale-to-buy steps before any
probe readout. On any mismatch, rebuild at 97fa9d015 in a job copy that writes observation files for the head's probe
tool. As the draft says, this proves the saved states, not AO1. B1's gate covers AO1.

**8. Anything else.**
- T1-T6 are the right launch blockers for the owner's three properties plus no reward term. Add T7 and the plan 9 tests
  (non-blocking 1-2).
- The free-move design follows the owner's text: no step cost, off the cap, not in the rollout.
- Readout definitions need B2 and B3.
- Machines: training on the Mac only is right while G6 has never run on Linux. Evaluation goes on the Mac under the
  power rule, with the Linux identity before any Linux game, and claims go through campaign-log `mac-claim` rows.
- Deals: clear (non-blocking 9).
- Storage: copy, not move, with nothing removed and finalisation left for the owner. That follows the standing rules.
- **Section 10 (AO2-vs-AO test) is scoped correctly.** It is a separate file and freeze, on LHF2RR78AOa4, played only on
  deals where the baseline holds a copier, with equality outside them proved on a control sample. Add one sentence:
  AO1 is not a baseline candidate either until its own test passes. AO1 changes every board in Antes 1-2, and its
  test-time effect on the baseline is unmeasured.

## Appendix A: the AO1-carry diagnostic (read-only, about 30 s on one core)

Command (Linux, from the worktree root):
```
nice -n 19 ~/.cache/jdvenvs/py-rust023/bin/python -I ao1_carry.py $PWD/scripts ~/personal_projects/balatro_rl/jobs/shop26/run/out
```
Assumptions: the bought copier lands rightmost; K's AO2-ranked sale is held fixed; the boards come from AO2 games;
`board_ctx` takes n_jokers from the post-buy board; the copier's own edition is ignored. Decision types: direct =
`direct` 1; sale_full = the sale label's board held 5 or more jokers; sale_free otherwise. For Blueprint these reproduce
the Stage B counts exactly (fitting direct 23/22/16, pairs 107/115/122, full-board pairs 99/105/118, probe paths
36/41/39). For Brainstorm the fitting sale_free / sale_full split is off by one (27 / 253 against 28 / 252 in
`data_facts.md` section 1); the Brainstorm totals are unaffected.

```python
import gzip, json, sys, glob, collections, os
sys.path.insert(0, sys.argv[1])
import joker_order_rule as jor
root = sys.argv[2]
cnt = collections.Counter()
for f in sorted(glob.glob(os.path.join(root, "KkAO2_*", "side", "*", "*.json.gz"))):
    x = json.load(gzip.open(f))
    lin = f.split("/")[-2].split("+")[0][-2:]
    deal = int(x["deal"]); split = "fit" if deal <= 925499 else "probe"
    sale = [l for l in x["labels"] if l["kind"] == "sale"]
    for l in x["labels"]:
        if l["kind"] != "buy":
            continue
        d = l["d"]; ante = int(d["round_resets"]["ante"])
        typ = "direct" if l["direct"] else ("sale_full" if sale and len(sale[0]["d"]["areas"]["jokers"]) >= 5 else "sale_free")
        jk = d["areas"]["jokers"]
        ctx = jor.board_ctx(d); ctx = ctx.__class__(**{**ctx.__dict__, "n_jokers": len(jk) + 1})
        board = [jor.classify(c, ctx) for c in jk] + [jor.Joker(sid=int(l["copier_sid"]), key=l["copier_key"], kind="copy")]
        order = board if jor.noop_reason(board) else [board[i] for i in jor.target(board).perm]
        keys = [j.key for j in order]; sids = [j.sid for j in order]
        t = jor.assignment(keys, sids)[int(l["copier_sid"])]
        live = t is not None and dict(zip(sids, keys))[t] in jor.COMPAT
        band = "A1-2" if ante <= 2 else "A3-8"
        for k in [(l["copier_key"], lin, split, typ), (l["copier_key"], "all", split, band)]:
            cnt[k + ("n",)] += 1; cnt[k + ("live",)] += live
for k in sorted({k[:4] for k in cnt}):
    print(k, cnt[k + ("live",)], "/", cnt[k + ("n",)])
```
