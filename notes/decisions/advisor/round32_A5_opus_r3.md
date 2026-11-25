# Round 32 amendment A5, council round 3 (the last): Opus seat

**Choice: (ii), v2 plus the fresh validation set, as written.** I also accept (i). I do not accept (iii).

I accept (ii)'s text verbatim and propose no tightening. A new text cannot be adopted in this round, so every concern
below is a non-blocking build or reporting note, not a condition on my acceptance.

**Read this round.**
- `A5_council_brief_r3.md`, `A5_council_brief_r2.md` and `A5_council_brief.md`.
- `amendment_A5.md` (v1, v2 and the v3 options).
- `amendment_A3.md` items 1-3.
- `round32_plan.md` section 3.2 (items 3 and 4) and sections 6.1-6.2.
- `disclosure_addendum.md`.
- Sol r2 and my own r2.
- The Round 32 rows of `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (rows 1218-1231), read-only.

I ran no games and no diagnostics. I opened no Phase 1 production, smoke or fixture record, no `rr78_replay20.tsv`
row, and no other firing.

## 1. Why (ii) over (i)

Option (ii) is v2 with one more condition for a pass, so it is at least as strict as (i) in every outcome. A gate that
passes under (ii) also passes under (i). The reverse is not true.

It also answers the part of Sol's objection that v2 left open. Sol r2's point was that the rule admitting the trigger
evaluation was chosen after the coordinator saw that evaluation's Fortune Teller pair statistics. Under (ii), the
exception counts toward a pass only if it also holds on evaluations that:
- nobody has read;
- are chosen by a hash fixed before the selection runs (`round32-a5-fresh-v1:<firing key>:<k>`);
- come from games outside the six replay games.

Any belief the coordinator formed from the trigger's statistics cannot select or shape those members. Sol r2 asked
for "the narrower rule before inspecting a fresh replay set". Option (ii) freezes the exception's text before the
fresh set is drawn or read, so it meets that order.

The fresh set also widens Check 2's evidence where it is thinnest. Thirteen of the 20 frozen firings come from one game
(plan 6.2), and the Round 24 probe found only 13 Fortune Teller evaluations whose pair statistics changed, none with a
changed decision. Twenty more full comparisons from other games test the empty-usage approximation where the Phase 1
baseline uses more Tarots than Round 24 did. Each fresh member is compared on every item: outcome, eligible pairs,
chosen pair, and the next resolved action or exact stop reason. So the set also tests the parts of the reconstruction
that have nothing to do with Fortune Teller.

Option (ii) also keeps v2's scoring boundary. The fresh set "has no other use", and scoring still stops every draw
that would run a Fortune Teller trial.

## 2. Is (ii) feasible from the frozen records? Yes, by the plan's text.

I checked this from the plan, not from the build or any record.
- Check 2 rebuilds each evaluation from the reconstructed public state of its decision row (A3 item 3, plan 6.2).
  It does not use the Check 1 fixtures.
- Plan 3.2 item 4 writes a decision-state artifact for every decision point, including kind (a) proposals and kind
  (b) post-reroll shelves, in every game.
- Plan 3.2 item 3 writes R rows for every pair of every R check, with the reroll count and next decision at each
  evaluation k, for every firing.
- The original deal and visit are capture keys, which the replay checker already reads.

So a fresh member outside the replay games has the same inputs and comparison data as a frozen Check 2 evaluation.
The private replay fixtures exist only for the 20 anchors, and (ii) does not need them.

Phase 1 is closed: campaign rows 1219-1220 fix the snapshot (`8aeb9e31...`) and the v2 digest (`6420081d...`). So
"accepted Phase 1 RR78 evaluations" is a fixed population, and "the first 20 by hash" is fixed before anything runs.

## 3. Why (i) is still acceptable

My r2 reasons stand. Option (i) weakly dominates A3 v3 as a fidelity test, it changes no score, and it puts the
timing of the trigger in the gate report. If Sol accepts (i) but not (ii), I prefer (i) to A3. Under A3, the frozen
gate can only end incomplete at `1:980607:16:111`, whatever the adapter does.

## 4. Why not (iii)

Under A3 v3 the only reachable result at the trigger evaluation is "incomplete". The gate then reports nothing about
fidelity, and plan 6.2's failure branch makes nearly every Phase 2 state unscorable for a reason unrelated to the
adapter. In r2 I said I would not agree to such a rule, and I keep that position. Option (iii) is still the default
if the seats do not both accept (i) or (ii). I am not arguing against the default rule, only declining to choose it.

## 5. What (ii) costs, stated plainly

1. **More ways to end incomplete or failed.** Twenty more evaluations can each fail for a reason unrelated to Fortune
   Teller: a missing row, a use of The Fool (still unscorable), or a real reconstruction mismatch elsewhere. The last
   is a genuine fidelity finding. The first two make the gate incomplete without saying anything about fidelity. I
   accept that cost because it is paid on unseen data.
2. **The residual timing problem.** The trigger evaluation is still judged under a rule adopted after it was seen.
   Option (ii) does not remove that. It makes the exception's validity depend on unseen data as well. The disclosure
   in v2's last two sentences still applies and still binds.
3. **An empty or very small fresh set.** The text says "all qualifying evaluations if fewer than 20". If none
   qualify, the condition holds trivially and adds no evidence. Section 12's base rate (an eligible Fortune Teller buy
   in 1.44% of Round 24 k = 0 evaluations) makes that unlikely across all of Phase 1, but the text does not exclude
   it. See note 1.

## Non-blocking notes (outside the amendment text)

1. The gate report states the fresh set's size and the number of qualifying evaluations it was drawn from (a count
   only, printed after the verdict). If the set is empty or has fewer than 20 members, the report says that the
   fresh condition added little or no evidence.
2. The report flags any fresh member from a game named in the disclosure addendum (copy 1 of deals 980607, 980052
   and 980254). Those captures were read for match counts only, not for Fortune Teller, so a flag does not disqualify
   a member. Settle this in the checker after the verdict, not by opening `rr78_replay20.tsv` now.
3. The freeze row names the population the hash is drawn from: the Phase 1 snapshot and digest above and the
   accepted-games list with its hash.
4. Test the selector before the freeze on synthetic or Round 24 records only. Check the hash order, the exclusion of
   the six replay games, the exclusion of states that hold Fortune Teller or Satellite, the cap of 20, and that no
   selected member's data is printed before the verdict.
5. My r2 build notes stand. The switch that runs Fortune Teller trials is reachable only from the replay checker. A
   test shows that the scoring worker refuses such a trial, and a second test shows that the checker runs it.

A5: (ii)
Also accept: (i)
