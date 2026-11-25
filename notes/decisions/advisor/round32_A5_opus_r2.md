# Round 32 amendment A5, council round 2: Opus seat

**Verdict: AGREE to v2** (`amendment_A5.md`, section "v2"), without changing its text. Sol r1's procedural objection
is real, and v2 must disclose it, which it does. It does not justify a gate that cannot pass for a reason the gate
could test directly. Sol's narrower rule should not replace v2, for two reasons:
- Check 2 already compares against the true-history answer.
- Scoring under v2 is stricter than Sol's rule.

A disclosure about authorship: v2 is my round 1 text. I wrote it without seeing the trigger firing's statistics, and
I have not opened them since. For this round I read only the files listed below.

**Read this round.**
- `A5_council_brief_r2.md` and `A5_council_brief.md`.
- `amendment_A5.md` (v1 and v2).
- `amendment_A3.md` (the header, items 1-3).
- `round32_plan.md` sections 6.1-6.2.
- `facts/phase2_build_facts.md` section 12.
- `disclosure_addendum.md`.
- Both round 1 verdicts.
- The Round 32 rows of `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`, read-only.

I ran no games and no diagnostics. I opened no Phase 1 production, smoke or fixture record, no `rr78_replay20.tsv`
row, and no other firing.

## 1. Has A3's own revision boundary been crossed? No.

A3 lets a reviewed amendment change it until the gate runs:
- A3's header: "Later changes need a new reviewed amendment."
- "Pre-declared before the gate runs": "no reading in A3 or in the map is revised after the gate has run."
- Item 1 freezes the map, checker inputs and comparison rules "once", and bars revising them "after the checker or
  either replay check has run on any Phase 1 state".

Campaign log row 1228 (2026-11-24T23:47:57Z, 07:47 SGT on 25 Nov) says: "Build child held; map not frozen; nothing
run on Phase 1 states". `round32/phase2_map.md` does not exist yet.

The coordinator read one archived record, not a gate result: the firing's comparison data, from the smoke run
disclosed in item 4. So A5 is inside the window A3 left open. Sol's objection is about the spirit of the rule (the
choice of rule depends on gate data), not its letter. I answer it on those terms in section 3.

## 2. v2 changes no score

The first paragraph of v2 differs from A3 item 2's first paragraph in four places.

| A3 v3 | v2 | Effect on a score |
|---|---|---|
| "Within a draw, the same reason applies ..." | "In scoring, within a draw, ..." | None. Draws exist only in scoring, and Check 2 has its own paragraph in v2. |
| "Stop that pair and retain its full draw weight as missing." | "stop both arms of that draw and retain its full draw weight as missing" | None. "Pair" with "draw weight" already meant the control-treatment pair. v2 removes a reading in which "pair" means R's sell/buy pair. |
| "Check these conditions before a decision can depend on the fabricated value." | "In scoring, check these conditions ..." | None in scoring. In Check 2, the comparison with the record replaces the check that ran first. |
| "For Check 2, an evaluation that requires one of these unsupported operations is unscorable under item 3." | Replaced by v2's second paragraph | Check 2 only (see below). |

Every condition A3 makes unscorable in scoring is still unscorable under v2, with the same reason and the same
missing mass:
- held Fortune Teller or Satellite at the anchor;
- either arm acquiring either joker;
- an R trial on a board holding Fortune Teller;
- The Fool, in all four operations.

**v2 relaxes Check 2 in two places, not one.** Under A3's last sentence, both of these were arguably "unsupported
operations" and so unscorable:
1. An R trial on a resulting board holding Fortune Teller (or Satellite).
2. A chosen pair, recorded or reconstructed, that buys Fortune Teller or Satellite. This counts as an acquisition.

v2 compares both on merit under item 3. v2 keeps these Check 2 evaluations unscorable:
- a decision state that holds Fortune Teller or Satellite;
- any operation on The Fool.

Both relaxations are tests, not exclusions:
- The archive was produced with the true `consumeable_usage`.
- The replay checker runs the trial with the empty usage that A3's second paragraph sets.
- A mismatch in outcome, eligible pairs, chosen pair or next resolved action fails the gate.

Neither relaxation removes a comparison, loosens a threshold or admits anything into scoring.

## 3. Sol r1's objections, sorted

Most of Sol r1 argued against option B, the v1 draft that changed scoring. v2 drops that change. The objections
resolve as follows.

| Sol r1 point | Status under v2 |
|---|---|
| R's trial score feeds the pass threshold and the ranking, so a trial can change a required RR78 decision before any trade commits. | **Resolved for scoring.** Scoring keeps A3's trial clause, so no scored draw depends on a Fortune Teller trial. In Check 2 a changed decision is a mismatch and fails the gate. |
| B changes which operations plan 6.1 admits. | **Resolved for scoring.** Plan 6.1's admissions in scoring are unchanged. In Check 2, plan 6.2 says "at every R evaluation k", and v2 restores the comparison there. |
| The Round 24 probe shows only the coverage cost. It does not show that an uncommitted trial cannot change the decision. | **No longer load-bearing.** v2 does not assume that. Check 2 tests it at each affected evaluation, and scoring never relies on it. |
| The trigger came from a known gate member after the freeze. The coordinator saw that firing's statistics, so the choice of rule depends on gate data. | **Open, and weighed below.** |

**Why the timing objection should not keep A3.**

1. **Under A3 the gate is not a test of the adapter.** A3 item 3 makes an unscorable evaluation keep the gate from
   passing. The trigger evaluation is unscorable under A3, so the gate fails as incomplete whatever the adapter
   does. Plan 6.2 calls that failure "a single point of failure": "a failed gate leaves nearly every Phase 2 state
   unscorable and every rule unresolved". Keeping A3 does not keep a fidelity test free of data. It keeps a fixed
   result that says nothing about fidelity.

2. **The data the coordinator saw cannot turn a fail into an unearned pass.** Take the two cases for the trigger
   evaluation.
   - The approximation would flip its decision. A3 fails the gate as incomplete; v2 fails it as a mismatch. The
     branch is the same.
   - The approximation would not flip it. A3 still fails the gate. v2 lets that evaluation pass only if the
     reconstruction matches the record on every compared item, including everything unrelated to Fortune Teller.

   So v2 weakly dominates A3 as a test, in every state of the world. What the coordinator saw (true-usage pair
   statistics for five pairs at one k = 0 evaluation) can at most predict whether the Fortune Teller part of one
   comparison will match. It cannot predict the empty-usage result exactly, because AO's placement and the `sd` term
   both move. It also says nothing about the other 48 evaluations.

   Data-dependent rule choice biases a result when the analyst picks, from several real tests, the one that passes.
   Here the only alternatives are no test (A3: certain incomplete) and exclusion (C), which A3 forbids. No set of
   valid comparison rules exists to choose the friendliest from.

3. **A pass does not validate Fortune Teller trials in scoring.** Scoring stops every draw that would run one. The
   v2 text says so: "This exception tests the approximation; it does not license the approximation in scoring."
   This removes the risk I named in round 1: that a pass, after at most a few Fortune Teller trials, would be read
   as validating a scoring path.

4. **The timing is disclosed where readers of the gate will see it.** The gate report must:
   - list every evaluation the exception covers, separately;
   - name `1:980607:16:111` as the case known before the gate ran;
   - state that A5 was adopted after that trigger was seen and after the coordinator saw its Fortune Teller pair
     statistics.

   Together with disclosure item 4 and campaign log row 1228, this is the record Sol asked to keep binding.

5. **The clause was never sized before the freeze.** Section 12.3 puts the chance that it alone makes the
   49-evaluation gate incomplete at about 40-50%, using no gate data. A rule that makes the frozen test uninformative
   about half the time for a reason unrelated to fidelity is a design defect. It came to light through a gate
   member. It is not a result to protect.

**What v2 does not fix.** Held Fortune Teller or Satellite, and The Fool, still make a Check 2 evaluation unscorable.
Section 12.1 puts held Fortune Teller or Satellite at 1.15% of Round 24 k = 0 evaluations. So the gate can still end
incomplete under v2 for a reason that is not about fidelity. That is A3's accepted risk and has not been triggered. I
did not size it on the 20 firings, and nobody should before the gate runs.

## 4. Sol's narrower rule should not replace v2

Sol r1's rule: admit a trial only if the public data determines the usage, or if a public-only proof shows that every
compatible history gives the same R decision and next step.

- **In Check 2 the proof does not make the test stronger.** The record is R's decision under the true history.
  Comparing the empty-usage replay with it tests the approximation at that state directly. A proof over all
  compatible histories asks whether the approximation would hold at histories other than the real one. That matters
  only where no record exists, which is scoring. Scoring under v2 keeps A3's clause, so it admits no Fortune Teller
  trial at all, which is stricter than Sol's rule.
- **It would add new, unreviewed machinery after the freeze.** The proof would need a bound on the hidden Tarot
  count and a monotonicity argument for R's choice. The only public bound I know of is a loose game-length one. R's
  choice is not obviously monotone in Fortune Teller's mult, because of AO's placement and the `sd` term in `lb`. I
  have not checked facts section 8 for a public field that bounds the count, so I do not claim the proof cannot be
  built. Writing and reviewing it would itself be another rule chosen after the trigger, so it would not answer
  Sol's timing objection either.
- **If it can rarely be proved, it reverts to A3.** The gate would again fail as incomplete, not on merit.

Sol's rule could be a future rule that lets scoring admit some Fortune Teller trials. That is a separate amendment
with its own evidence, and nothing here needs it.

## 5. Round 3 positions (the last round)

- **I will AGREE to:**
  - v2 as written.
  - v2 with added disclosure. For example, the gate report could also give the trigger evaluation's Check 2 result
    on its own line, or list the evaluations under each relaxation separately.
  - v2 with a narrower Check 2 exception that still compares the trigger evaluation on merit.
- **I will not AGREE to:**
  - Option B or any text that admits Fortune Teller trials in scoring without new evidence.
  - Option C (exclusion).
  - A rule whose only reachable outcome at the trigger evaluation is "incomplete". In practice that is A3 under
    another name.
- **If round 3 ends without both seats agreeing on one text,** A3 v3 stands under the default. Plan 6.2's failure
  branch follows from whatever the gate finds.

## Non-blocking build notes (outside the amendment text)

1. The switch that runs Fortune Teller trials must be reachable only from the replay checker. Add a test that the
   scoring worker's entry point refuses such a trial, detected from the public eligible pair set before any pair is
   scored, whatever its arguments. Add a second test that the replay checker runs it.
2. The gate report should give, for each evaluation under the exception:
   - whether its decision matched;
   - the pair statistics for its Fortune Teller pairs under empty usage, as diagnostics only, next to the archived
     ones.

A5: AGREE
