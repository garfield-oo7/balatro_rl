DISAGREE

Claude Fable 5.2 seat, council round 3 (the last) on `notes/decisions/rust_port/shop26_plan.md` v3 (commit fddec741f),
19 Nov 2026. Fresh read of the project rules, owner decisions 0a-0g, facts F1-F7, both round-2 reviews, v2 and v3, and
the code v3 names. Read-only; no builds, training or games; I did not read the Sol seat's round-3 file.

**Short answer.** v3 closes nine of the eleven round-2 must-fixes outright, and the stage design is sound. The other
two (Sol 4 in one part, Fable 5) meet in one gate line that is still wrong: the C1 "(kept)" line. It is the line
section 8 relies on against "buys copiers then sells them", and as written Brainstorm alone can pass it while every
Blueprint is resold. The fault is in my own round-2 wording, which v3 took over word for word. The repair is a change
to plan text in sections 4, 10 and 11 (MUST-FIX 1 below). With that text applied as written I have no open objection,
and the plan can go to the owner. Everything else is a should-fix for the build thread's freeze.

Line numbers `plan:N` are v3. "Estimator" is rule R's board scorer (`scripts/replacement_rule.py:257-314`).

## Status of the 11 round-2 must-fixes

| # | Round-2 must-fix | Status | Where in v3, and what I checked |
|---|---|---|---|
| Sol 1 | Replay lists from each comparison's own baseline; what V averages | CLOSED | `plan:107-124`: frozen block, extension rule on exposure counts alone, shadow recorder in the scan, AO2 on the union, K's exits read from the AO2 games, prefix identity for every game, unit = eligible game clustered by deal, all-scan effect, O2 on its own cohort (`plan:127`). One wording point: S7 |
| Sol 2 | Executable AO2 and K, and what the estimator sees | CLOSED | `plan:62-104`. `scores_in_order` is buildable: `Estimator.scores` passes a joker list straight to `ShopBoard.best`, which numbers the jokers in list order (`replacement_rule.py:304-310`, `rust_score.py:1012`). State seed, joint targets, live order and AO's order as candidates, no cache, optional sale, cash only, Negative direct buy, the `Kk` mask hook with its empty-mask route, K never replaces a copier |
| Sol 3 | Blueprint routing in place of the pooled veto | CLOSED | `plan:127-140`: O2 has a count floor, a point rule and a harm tolerance; V by copier; HOLD / STOP / C1; Brainstorm never clears the gate; `KfAO` cut. The STOP at a point estimate at or below 0 is stricter than Sol's wording, but it returns to the owner with a split report (`plan:57-58, 136-137`), so I accept it |
| Sol 4 | An auditable teacher and a gate on the whole trade and keeping | **OPEN in one part** | Teacher, loader, split, bank hash, path probe, switch by update count, tests: closed (`plan:143-163, 272-273`). Open: "define the missing or zero-exposure route". The (kept) line is "read when they hold at least 30 acquisitions" and no route says what happens below 30, or for "took, stayed, not bought" (`plan:186-196`). Repaired by MUST-FIX 1 |
| Sol 5 | C2 cohort independent of C1; lane stop rules | CLOSED | `plan:215-216, 226-231` (30 new copies, one contrast, one evaluation reorder, estimator and scope stated), `plan:164-169` (stops and readouts named, absolute keep steps), `plan:244-246` (`shop26_check.py`) |
| Fable 1 | AO2 moved copiers off targets the estimator cannot score; seed in training | CLOSED | `plan:79-83` (paired lower bound and the class R guard; the list matches `replacement_rule.py:130-132`), `plan:64-67` and `plan:204-210` (state seed, stateless layer), `plan:85-86` (class R count), tests `plan:260-262, 271-272`. The guard is one-directional, and that is enough: AO's table already values every class R joker it holds as triggered (`joker_order_rule.py:130, 147-148`), so AO itself already prefers them |
| Fable 2 | K chose the sale with a scorer blind to whole classes | CLOSED | `plan:94-98` (classes S and D, never a copier, eternal or Negative; ties; `no_sale`; both copiers; "a list of what the scorer can see, not a ranking"), tests `plan:262-263`. One phrase reads two ways: S1 |
| Fable 3 | Exposure, prefix identity and unit defined for arm AO only | CLOSED | `plan:110-122`, and `plan:129` for V when AO2 fails its gate |
| Fable 4 | Three-outcome gate; C2 able to see the implied effect | CLOSED | `plan:37-41` (size in plain words), `plan:123-124` (smallest visible V logged), `plan:134-140`, `plan:217-229` (primary deals where a copier is offered). The 20% rule does less than it should: S4 |
| Fable 5 | A keep line in the C1 gate; "stayed" against the same lineage | **CLOSED on the letter, reopened** | v3 took my round-2 text as written (`plan:186-188`). Read fresh, that text does not test what section 8 says it tests. MUST-FIX 1 |
| Fable 6 | Lane gates under retention; stop rules for the teacher arm | CLOSED | `plan:164-169`. Checked: `--keep-ckpt-at` keeps the first complete save at or past each named step (`train_ppo_baseline.py:311-332`), so the four named steps survive the pruner. See S9 for a saving |

## MUST-FIX

### 1. The (kept) line can pass on Brainstorm alone, and has no branch below 30 acquisitions
**Evidence.**
- The gate's other lines are Blueprint lines: (took) and (stayed) read "the Blueprint path probability", (games) reads
  "Blueprint acquisitions" (`plan:183-185`). (kept) reads "acquired copiers", pooled (`plan:186-188`).
- Plain copies already buy Brainstorm. The nine plain shop19 F copies made 10 to 38 net shop buys of a copier per
  1,000 games at Antes 3-8 (mean 20.7; by lineage about 14, 17 and 31), and Blueprint is 0 or 1 of them
  (`shop26/facts/copy_jokers/sizing.out`; facts F4 item 7). Three copies, one per lineage, therefore hold about 60
  Brainstorm acquisitions in their 3,000 games before the teacher adds anything, and the gate also counts Antes 1-2
  and pack picks. The "at least 30" is met by Brainstorm, and the 25% share is mostly a Brainstorm share.
- Worked case: 60 Brainstorms of which 9 are sold within one blind, and 5 Blueprints of which all 5 are sold. Pooled
  share 14 of 65 = 22%: the first half of the line passes. The second half ("live-target copier entries ... above
  the same lineage's P copy") passes too: the teacher labels Brainstorm trades as well as Blueprint trades
  (`plan:143-145`), so an OT copy holds more Brainstorms than its P copy. (games) passes because 1-2 Blueprint
  acquisitions per copy beat a P copy with 0. So C2, 30 lanes, can be released for an agent that buys Blueprint and
  sells it at once. Section 8 says the (kept) line prevents exactly this (`plan:252`).
- Sol's round-2 rule for Stage B applies here as well: a Brainstorm result must not clear a Blueprint gate.
- Below 30 acquisitions the line is "read when..." and nothing says whether the gate is then met. Routes has no case
  for a copy that took and stayed on the probe but did not buy in its games (`plan:192-197`).

**Replacement text.** Section 4, replace the "(kept)" bullet (`plan:186-188`) with:

> - (kept) read on **Blueprint alone**, pooled over the three OT copies; Brainstorm is printed beside it and never
>   clears or blocks the line. At most 25% of acquired Blueprints are sold within one blind (reference: 50% for
>   rule-bought Blueprints, 10% for R's other buys), and at least half of the blind entries that hold a Blueprint
>   hold it with a live target. The line needs at least 30 Blueprint acquisitions in the three OT copies together.
>   With fewer, all nine C1 copies play one more fresh block (973000-973999; decided by that count alone, before
>   any resale share is read), and (games) and (kept) are both read on the two blocks together. Still fewer than
>   30: the line is **not met**.

Section 4, Routes (`plan:192`), add after "All met: C2 with OT.":

> Took, but (games) or (kept) not met because the copies bought too few Blueprints in their games: no C2; read
> training exposure first, then copier-board training starts (stage D). Any other combination of lines: no C2; the
> council names the route and reports it to the owner.

Section 11 (`plan:293-294`), add "C1 extension for the (kept) line 973000-973999" (unseen and unused by v3:
`handoff.md:121-122`). Section 10, add a row "C1 extension, only if under 30 Blueprint acquisitions: 9,000 games,
about 1.2 h on the Mac, about 1.5 GB" (the same size as the C1 evaluation row).

Two choices in this text are mine and the council may set them otherwise. First, the live-target half is a share of
Blueprint-holding entries, not "more than the P copy": a plain copy holds Blueprint in almost no game, so "more than
P" on Blueprint alone would be met by a single entry. Second, the one-half is a proposal; AO or AO2 places every
Blueprint, so a kept Blueprint with a scorable neighbour should have a live target nearly always.

Why 30 and why the extension: at 30 acquisitions a share near 25% has a standard error of about 8 points, the least
that separates 25% from the 50% reference. If Stage B finds Blueprint eligible in only about 1% of games, 3,000 games
hold about 30 chances, so a count floor with no second block could fail an agent that buys at every chance.

## SHOULD-FIX (for the build thread's freeze)

Items marked **(freeze)** must be settled in the frozen pre-registration; under the autonomy rule the freeze council
adopts them. S3, S4 and S5 do change a stated threshold or rule, so here is why they do not block approval. S3 cannot
release C2 once MUST-FIX 1 is applied: 30 kept Blueprints in the games is a harder test than any probe floor. S4 is
about cost, not bias: the verdict rule stays honest at any power. S5's tilt runs against the taught arm, so it cannot
make a false HELPS. The rest change no guarantee.

- **S1 (freeze). K's eligibility, two phrases (`plan:90-93`).** "R's `hidden` and `stone` gates do not apply" can be
  read as "K ignores those gates". Round 2 asked for the opposite. Write: "neither of R's `hidden` (a face-down joker)
  and `stone` gates holds at this exit; when one does, the exit is not eligible". Also say that "cash only" covers the
  direct buy (`dollars >= cost`), since with Credit Card held the engine allows a buy into debt.
- **S2 (freeze). Three counts in 3.5, 3.6 and 4 do not line up (`plan:107-109, 135, 146-148, 160`).**
  - The extension is taken below 150 Blueprint-eligible games (all lineages together, I assume), but HOLD is per
    lineage "after the extension". A lineage can be short while the total is above 150. Write: "the extension is
    taken if fewer than 150 Blueprint-eligible games exist in the three lineages together, or fewer than 50 in any
    one".
  - The teacher's minimum of 40 Blueprint trades is not tied to the label deals, which are 70% of the block. Write:
    "40 Blueprint trades on the lineage's label deals".
  - The extension's deals are outside the split that is "frozen now". Write: "extension: 927000-929099 labels,
    929100-929999 probes" (the same 70 to 30).
- **S3 (freeze; depends on MUST-FIX 1). "(stayed)" needs an absolute floor (`plan:184`).** The probe is now the whole path, and a plain
  copy's whole-path median is near the parent's 1.4e-7 (F4b, `facts.md:173`). "1 log10 above P" then passes a habit
  that fell from 0.05 to 1e-5. Write: "at +1M still at least 0.005, and at least 1 log10 above the same lineage's P
  copy". The 0.005 (one tenth of the took threshold) is my proposal. Also give the probe lines a minimum: at least 10
  full-board Blueprint probe states in a lineage, else that lineage's probe lines are read pooled with the others.
- **S4 (freeze). The 20% rule for C2's endpoint does not check that C2 can see the effect (`plan:221-225`).** At a
  share of 20% the effect on the primary deals is at most 0.2 x V: 0.10 blinds for V = 0.5 and 0.24 for V = 1.2. My
  arithmetic for the half-width, from shop19's s = 0.144 at 1,000 deals with training noise 0.094 (F6a), gives about
  0.16 at 300 primary deals per copy and 0.27 at 100. So C2 could run 30 lanes for a likely NO MEASURED READING.
  Write: "C2 runs as a blinds confirmation only if share x V (Stage B's point estimate, eligible-weighted over both
  copiers) is at least the half-width expected for C2's primary deals; otherwise the no-harm version". Both numbers
  exist before any C2 lane trains. C1 has one copy per arm and lineage, so it gives no within-cell spread; the
  freeze must say how the half-width is computed. My recommendation: the shop19 formula at the measured count of
  primary deals n per copy, sd of a copy mean = sqrt(0.094^2 + r^2 / n), with r the per-game residual spread of the
  nine C1 copies on their lineage's probe-block eligible deals after removing arm and lineage means (4 df, so
  rough), then 15 against 15 copies at t(24). Also: "affordable at an exit" should
  be "K-eligible at some exit, by the same function", and the text should say that all nine C1 copies play those
  deals (it says the P copies do, then takes the half-width from nine).
- **S5 (freeze). Name the selection tilt in C2's primary block and guard HURTS (`plan:217-220, 235-236`).** Primary
  deals are chosen on the parent's own game (it survived to a shop with the cash or a sale). Both arms play the same
  deals, so the choice is fair to both. But plain copies stay closer to the parent than taught copies do, so they keep
  a little more of the parent's own luck on those deals. The tilt is against the taught arm: safe for HELPS, unsafe
  for HURTS. I expect it to be small; it is not measured. Write: "HURTS is called only if the no-harm block's point
  estimate is also below zero; otherwise NO MEASURED READING, with the tilt named".
- **S6. Two sentences contradict section 6.** `plan:147`: probe deals are "never used for ... any later selection",
  yet section 6 uses them to fix C2's endpoint. Write: "never used for labels, tuning, starts, or the selection of
  labels, models or arms; C1's copies play them for the count and half-width of section 6". `plan:140`: "next to C2's
  half-width" dates from the all-games endpoint. Write: "next to the no-harm block's half-width".
- **S7 (freeze). AO2 and the scan in Antes 1-2 (`plan:74-76, 110-115`).** AO is silent in Antes 1-2, so "AO's own
  order" is undefined there. Say which: AO's target order computed on that board whatever the ante (my
  recommendation), or the live order. Say that the "copier held at some exit" flag covers every shop exit of Antes
  1-8, or the union misses games. And if AO2 fails its gate, a copier K buys in Antes 1-2 is not ordered until Ante
  3: either the fallback reorder also fires on copier boards in Antes 1-2, or V's report names this limit.
- **S8 (freeze). The state seed needs a stable hash (`plan:65-66`).** Python's `hash()` of a string changes from
  process to process. Name sha256 over the seed string and the blinds-beaten count.
- **S9. The probe checkpoint needs no new save point (`plan:161-162, 167-168`).** The +500k milestone is written
  during rollout 196, at the first step at or past the milestone (`train_ppo_baseline.py:268-308`). Weights change
  only inside `train()`, where the teacher step also runs (`lh_teacher.py:520-522`). So the +500k file already holds
  the weights right after update 195. `--keep-ckpt-at` keeps the first save at or past a step, so "+499,200" and
  "+500k" name the same file. Read the +500k milestone and assert from its sidecar that 195 rollouts had been
  trained. That removes one piece of new code and its test.
- **S10. Order of work in Stage B (`plan:116-117, 123-124`).** The K arms run on the reorder that O2's gate chooses,
  but the sizing tranche runs "every arm" on the first 1,000 deals before that gate is read. Say: the tranche uses
  the AO2 family; if AO2 later fails, the tranche is rerun for `KkAO`. Log only counts and the spread of the paired
  differences from the tranche, and state that no decision is taken from it.
- **S11. C1 seeds and the lane script.** Prelist C1's PPO and deal-stream seeds as C2's are (`plan:215`), unused by
  shop19 (K+20 to K+70), and say whether the three arms of a lineage share them. The lane script today needs a
  `stop_sK_<step>.pass` file for `lane_done` and returns a fired gate from `gates_at`
  (`scripts/shop19_mac_lanes.sh:188-193, 375-382`); the build changes that for all three arms alike, as `plan:166-167`
  says.
- **S12. "Owner question 2" does not exist (`plan:98`).** `shop26/owner_questions.md` ends at 0g. The plan's default
  is sound (sale candidates are classes S and D). Put the question to the owner in the approval message in full, with
  the recommendation, and record it in the questions file. My recommendation is unchanged: keep S and D. Class E holds
  Mail-In Rebate, the owner's own copy target, and the scorer values it at nothing, so it would be sold first.
- **S13. Small wording.** `plan:136`: "upper end below 0" is already inside "point estimate at or below 0"; keep the
  second. `plan:97-98, 130-131`: when both copiers are eligible, the stratum is the copier K chose. `plan:129`: "idle
  copiers ... fall" should be counted at firings up to the first one where AO2's order differs from AO's, where the
  two games are still the same state. For the owner's approval message, five plain lines: what Stage B measures,
  what stops the campaign, what C1 can and cannot show, what C2 costs, and that Mail-In Rebate copies are not served.

## Notes

**New-defect check of the parts the brief names.**
- *C2's primary block (section 6).* Sound as a comparison: the parent alone selects the deals, both arms of a lineage
  play the same ones, lineage is the block, and the scope sentence limits the claim to these parents and blocks. Two
  weaknesses, neither blocking: power at the 20% threshold (S4) and the tilt against the taught arm (S5).
- *AO2's guard (3.2).* Sound. It keeps AO's order whenever AO points a copier at a class R joker, and AO2 can only
  leave AO's order on a positive paired margin. Not guarded, and stated as a limit: copiers that sit by chance beside a
  money or utility joker (Mail-In Rebate, Space Joker) may be moved to a scored target. The agent cannot place jokers
  itself, so no deliberate placement is undone.
- *K's eligibility (3.3).* Sound once S1's phrase is fixed. K is unconditional by design (the owner's "always buy"), so
  the labels teach buying wherever a copier is fundable. The weak-board control is the right readout for that.
- *Gates in 3.5.* Sound. With about 300-450 Blueprint-eligible games the half-width of V is about 0.3 blinds per
  eligible game (my arithmetic, 3 blinds per changed game), so "value confirmed" needs V near +0.3 or more. If the
  true V is +0.3, the STOP at a point estimate at or below 0 fires about one time in forty at 400 eligible games and
  about one time in ten at the 150-game floor. It returns to the owner and is not an automatic end, which is
  acceptable.
- *Lane checks (section 4).* S1-S3 are readouts in all three arms, so no arm loses copies to a stop rule the others
  do not have. PPO's own KL is measured against the rollout collected after the teacher step, so the health stop is
  not inflated by the teacher.

**Checked in the code.** `Estimator` seeds from `int(deal)` and re-sorts into AO's order (`replacement_rule.py:270,
304`), as v3 says. R's executor asserts two steps (`:571-572`), so K's one-step path is new code, as v3 says. The
exit chain takes a rule before AO the way R sits there (`rust_scripted_shop.py:1459-1535`). The teacher loader exits
below one batch (`lh_teacher.py:516-517`), which v3's `min(256, n)` loader replaces. 195 updates x 2,560 steps =
499,200. Deal blocks 922000-929999, 934000-939999, 971000-972029 are unseen and clear of shop25
(`handoff.md:121-122`).

**Rules.** No reward term anywhere: AO2 and K are scripted steps, the teacher is a loss. The test lists are the
minimum plus what a `native/` change requires. Removed from v2 without loss: the null-control test (prefix identity
for every K game covers it) and `KfAO`.

**Not verified.** Exposure (the scan measures it). The per-game spread used in S4 and in the V half-width: my
arithmetic from shop19, not a measurement of this design. The size of the tilt in S5. How often Brainstorm is resold
within one blind by plain copies (the worked case in MUST-FIX 1 assumes 16%; the defect does not depend on the
figure). That the native snapshot JSON loads in `Game.from_dict` unchanged (v3's parity test covers it).
