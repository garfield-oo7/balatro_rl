# Round 32 A3 v2 and A4 v2: Opus seat, council round 2 (25 Nov 2026)

Seat: Opus 5.5 (high), read-only. Brief: `notes/decisions/rust_port/round32/A3A4_council_brief_r2.md` (questions,
limits and format from `A3A4_council_brief.md`). Drafts judged: `round32/amendment_A3.md` v2 and
`round32/amendment_A4.md` v2 (commit a8badcf7d). Earlier findings: `advisor/round32_A3A4_opus_r1.md`,
`advisor/round32_A3A4_sol_r1.md`.

No game was played. No Phase 2 score, rule effect or per-rule exposure was computed or printed. No Phase 1 record,
fixture, hidden part or result file was opened. I did not look up whether any Check 2 state is a Chaos the Clown,
Fortune Teller, Satellite, The Fool or Ox state.

**Check of "seat text only".** I compared every sentence in the v2 quote blocks with both r1 seat files (a sentence
diff, whitespace-normalised). Every deviation is named in a Source line except one. In A3 item 1, paragraph 2, Sol's
"checks the required source fields and visit facts for completeness" lost "and visit facts". The Source line names
only the paragraph 1 removal. The visit facts are still descriptor inputs (A3 item 5, A4 item 9), so dropping them
also dropped their completeness check. A3 item 1 below restores it. A4 items 2-5 are v1 text, agreed in round 1. I
also ran the reverse check: r1 seat sentences absent from v2. A3 items 2 and 3 are labelled "verbatim" and drop
nothing. The other omissions are the parts each Source line says it did not take (Sol's paid-reroll and Ancient
Joker sentences; Opus r1's items 1, 5 and 7 bodies, the disclosure list, and the replaced A4 item 6 and 8 sentences).
I found none that was dropped without being named.

Each DISAGREE gives the complete replacement item, to be applied verbatim. Changed words are listed above the quote
block. Each is labelled **result-changing** (it can change a score, a scorable set, the gate or a status) or
**consistency-only** (it removes a contradiction between items and cannot move a result if both items are read as
intended).

## The four resolved conflicts

- **A3 item 4 (Ancient Joker's prior suit): Opus's uniform draw stands.** A fresh run sets `ancient_card` to `None`
  and then draws it with `reset_ancient_card` from the fresh run's own seed (`jd:run.rs:340-341`,
  `jd:round.rs:299-312`). The map has not yet fixed which seed builds the fresh base. Two cases follow. If the base is
  built from the per-draw `:run` seed, Sol's prior is itself a uniform draw. Sol's target is then uniform over the
  three other suits, so its marginal is uniform over four, as Opus's is, and the two readings differ only in coupling.
  If the base is built from one fixed template seed, Sol's prior is fixed, and Sol's target never takes that suit.
  Neither reading changes scorability, so "more conservative" does not decide between them. The plan text does: plan
  6.1 says the targets are "drawn from the analysis seed (suffix `:targets`)". Opus's draw comes from `:targets`
  alone. Sol's also depends on whatever seed builds the fresh base. Opus's reading also matches the engine's chain,
  which resets at every round end (`jd:round.rs:214-217`). By a late anchor that chain's state is within about
  (1/3)^k of uniform after k resets. AGREE with the text.
- **A3 item 5 (paid-reroll count): Opus's reading stands.** Plan 6.1 rebuilds private fields "from public state and
  fixed defaults" and makes a state that depends on private history unscorable. Plan 6.2's descriptor inputs are the
  visit ordinal, the firing key, the reroll count and the next decision. A paid-reroll count is none of these. The
  formula is exact at visit entry (`jd:flow.rs:86-100`; facts 11.4). The cost is at most 6 Phase 1 records, and they
  fail closed. Sol r1 itself named this the more conservative reading.
- **A3 item 6 (`most_played_poker_hand`): Sol's Ox rule stands.** The public `hands` path carries play counts
  (`round32_capture.py:61`, `PUBLIC_ALLOWLIST`). The engine sets the field only at a Boss's round end, from those
  counts (`jd:round.rs:43-54`). So the derivation is exact in the shop right after a Boss, and only there. Opus r1's
  reading would admit an approximate value elsewhere whenever the hidden comparison happened to match. That selects
  states on a hidden coincidence, which is different from checking an exact formula. Plan 6.1's "private history ...
  unscorable" supports Sol's rule. **Cost, stated without exposure:** a pair becomes missing, at its full draw weight,
  when either arm reaches an active Ox Boss and the anchor was a shop after a Small or Big blind of that ante. The Ox
  is a non-showdown boss with minimum ante 6, so this affects only horizons that pass through an Ante 6 or 7 Boss
  that is The Ox. That mass enters the missing-data bounds and can leave a rule unresolved. It cannot make one pass.
- **A4 item 8 (timing order): Opus's cross-rule hash order stands.** Plan 6.6 says "the first 20 distinct states in
  the frozen sampling order". The frozen order is the unit hash rank (A4 item 5). Ordering by rule id first would
  draw all 20 timing units from K1. Its 161 selected units are 82 loss and 79 clear (`phase2_roster.md`), so one
  rule's anchors would price the whole forecast.

## A3

### A3 item 1: DISAGREE (result-changing)

Three problems, all from the join.
1. **Dangling reference.** The check list says "`current_round.most_played_poker_hand` where item 6 requires it". Item
   6 as taken (Sol's Ox rule) never asks the checker to compare it. A builder cannot tell where the field is checked.
   Item 6 derives the field exactly only in the shop right after a Boss, so it is an exact field there and belongs on
   the list there. The check can only add refusals, and it costs nothing when the derivation is right.
2. **Visit facts dropped without being named** (see "seat text only" above). Without them, a failed firing-key join or
   a missing visit ordinal at a scoring anchor has no stated consequence.
3. **The firewall has a gap between the freeze and the gate.** The pre-declared paragraph bars revision only "after
   the gate has run". Item 1 lets the checker run on selected anchors right after the freeze. Item 6 requires a
   freeze before the replay checks, but nothing bars a second freeze in between. A builder could freeze, run the
   checker on the sampled anchors' hidden parts, revise the formulas and freeze again before the gate. That is fitting
   to hidden values, the thing the firewall exists to stop. The same holds for the implementing revision and the
   checker, which items 6 and 3 also freeze. The new sentences close it for all of them. The same paragraph should also say
   where the item's own tests run before the freeze, because the rejection test compares a rebuild with a hidden part.

Changes from v2: "at an anchor where item 6 derives it (the shop immediately after a Boss)" replaces "where item 6
requires it"; "and the descriptor's visit facts (item 5)" restored; the last five sentences are new.

> The reconstruction map lists the exact reconstruction formula for each game-level parameter used by the
> continuation or by R. It uses the allowlisted public part and fixed defaults. The check list includes
> `game.hand_size`, `joker_slots`, `consumable_slots`, `bankrupt_at`, `interest_amount`, `probabilities_normal`,
> `round`, `hands_played`, `first_shop_buffoon`, `current_round.voucher`, `current_round.reroll_cost_increase`,
> `current_round.most_played_poker_hand` at an anchor where item 6 derives it (the shop immediately after a Boss), and
> the private `round_resets` fields, including hands, discards, blind ante, base reroll cost and temporary overrides.
> Freeze the exact path list with the map. Declared approximations and analysis draws stay subject to their own rules.
>
> Before dispatch, a separate checker applies the same map to every allocated anchor and all 49 Check 2 states. It
> compares the exact fields to the captured snapshot and checks the required source fields and the descriptor's visit
> facts (item 5) for completeness. A missing input, missing checker result, or unequal exact field makes the state
> unscorable with reason "reconstruction gap". Keep the allocated weight in the missing-data bounds. Only the
> dispatcher receives the verdict and reason. The scoring worker reconstructs the state from the public artifact,
> declared descriptor and analysis draw. No hidden value, failed-field direction or magnitude, or repair enters the
> worker. Test scorer invariance against changes to the hidden partition with the dispatched input held fixed. Test
> separately that changing an exact field in the hidden partition produces a rejection in the checker.
>
> Each formula cites the engine rule it follows (file and line) and holds no per-state value. Before the map is frozen
> (item 6), no rebuild is compared with any Phase 1 hidden part beyond what the facts note already disclosed (pooled
> field-level counts, and the smoke game's probes listed in the disclosure). Formulas are developed on the Round 24
> development states only. The checker first runs on a Check 2 state or a selected unit's anchor after the freeze.
> Before the freeze, the tests in this item run only on the Round 24 development states or on synthetic states. What
> item 6 and item 3 freeze (the map, its implementing revision, the checker inputs and the comparison rules) is frozen
> once. None of it is revised after the checker or either replay check has run on any Phase 1 state. A gap the checker
> finds makes the affected states unscorable and is not repaired. Stage 2 code that changes none of these frozen
> objects may still be added.

### A3 item 2: AGREE

It covers Opus r1's Fool point and adds R trials and later Fool uses. The engine refuses a use of The Fool when
`last_tarot_planet` is unset (`jd:consumables.rs:259-297`), so the control's replay of a recorded Fool use would be
refused anyway. Making the state unscorable at load is the cleaner, fail-closed form. See non-blocking notes 1 and 3.

### A3 item 3: AGREE

It covers Opus r1's points: bank A, draw 0, no rerun, and an unscorable evaluation counted as incomplete with the
consequence of a failure. Sol's additions are sound: both trade legs are compared, "chosen pair" means the committed
swap, and the first verdict is retained. Plan 6.2 compares outcome, eligible pairs, chosen pair and the next stop or
step, and reports pair statistics outside the comparison. That matches the plan.

### A3 item 4: AGREE

See "The four resolved conflicts". Non-blocking note 2 concerns the word "separate".

### A3 item 5: DISAGREE (consistency-only)

"Pass the worker only the visit ordinal and, when applicable, the recorded RR78 reroll count and next resolved
decision" contradicts A4 item 9. A4 item 9 also sends the anchor shape and point kind, the rule id, the candidate
action, the recorded first action and the target cells. In Sol r1 the word "only" referred to the facts joined
through the firing key. The join removed the context that showed this. The fix scopes "only" and points to A4 item 9.
It also ties the visit facts to item 1's completeness check (A3 item 1 above).

Changes from v2: paragraph 2, sentence 2 now reads "Of the facts that join yields, pass the worker only ...; A4 item 9
lists the full descriptor", and a third sentence is added. Paragraphs 1 and 3 are unchanged.

> Build and test reconstruction for the shop anchor shape used by the frozen roster and replay gate. Before scoring,
> verify the shape of every roster frame anchor without changing any frame, allocation or gate member. A pack opened
> from a shop and a pack opened by a tag fail closed as "unsupported" when supplied as an anchor, and the build gate
> checks both refusals. Packs that open after an arm begins are live engine states. Preserve every unsupported
> anchor's allocated weight and count an unsupported replay evaluation as an incomplete check under item 3.
>
> Join the archived firing key inside the dispatcher or replay checker. Of the facts that join yields, pass the worker
> only the visit ordinal and, when applicable, the recorded RR78 reroll count and next resolved decision; A4 item 9
> lists the full descriptor. These visit facts are subject to item 1's completeness check.
>
> The reroll-cost increase is the public reroll price minus `round_resets.reroll_cost` when no free reroll shows, and
> 0 when a free reroll shows (exact at visit entry: `jd:flow.rs:86-100`, `jd:shop.rs:208-212`). Item 1's checker
> compares it. A state where it does not match is unscorable, reason "reconstruction gap". Phase 1 has 6 such records,
> all mid-visit, after a Chaos the Clown was gained.

### A3 item 6: AGREE

See "The four resolved conflicts". The rest is Sol r1 verbatim. It gives the total area order for sort ids, the
rebinding and the freeze by SHA-256 or commit identity. It relies on A4 item 6 for the preview seed. I agree with A4
item 6 below, so that dependency is settled if Sol agrees too. My A3 item 1 replacement makes items 1 and 6 name the
same condition for `most_played_poker_hand`.

### A3 disclosure: AGREE

The joined sentence follows from the sentence before it ("those 5 exits"). It matches plan 6.2 ("Thirteen come from
one game (run order 1)") and facts sections 3 and 11.2. See non-blocking note 6.

## A4

### A4 item 1: AGREE

It is scoped to this one refusal, and it says which clause governs at an RR78 anchor ("RR78 refusal handling ...
retain their frozen treatment"). It keeps every other unsupported cause. That covers Opus r1's points.

### A4 items 2-5: AGREE

These are unchanged v1 text, agreed in round 1. The adopted reporting notes stand.

### A4 item 6: AGREE

The join inserts "(plays and discards)" and closes the counter question. The "same counter convention in both arms"
gives both arms the same preview seed at the same t. The invariance test enforces plan 6.3's "uses the public view".

### A4 item 7: AGREE

The joined stop rule fails closed before timing. I checked `facts/phase2/frames_probe.py`. The frozen rule-level table
comes from plan 6.5's equal-share method. Sol's capped largest-remainder text, if a builder also applied it at rule
level, gives the same numbers. K12 is capped at 26 loss and 52 clear slots. The other seven split the rest evenly,
and the 2 leftover clear slots go to K1 and K2 by the numeric rule-id tie break. The "15 ordinary clear strata"
reproduction is a count of strata, which the probe reproduces.

### A4 item 8: AGREE

See "The four resolved conflicts". Unit hashes contain the rule id, so the tie break by rule id is almost never used.
That is harmless.

### A4 item 9: AGREE

Dropping the paid-reroll clause follows A3 item 5. My A3 item 5 replacement removes the remaining "only" conflict.
Non-blocking note 5 concerns the wording "first resolved decision".

### A4 item 10: AGREE

Restricting "matched non-winner clears" to units whose copy-deal did not win removes the empty Ante 8 Boss set that
Opus r1 raised. It also excludes a winner's earlier clears. The harm conversion matches section 7's E sum (100/3,000
times the cell conversion). The grouped deal resample follows section 3.1. Everything here is a readout.

## Blocking points outside the items

None.

## Non-blocking notes

1. **An accepted risk to the single point of failure.** Under A3 items 2 and 3, any one of these among the 49 Check 2
   evaluations fails the whole replay gate: an R trial that evaluates a board holding Fortune Teller, a held Fortune
   Teller or Satellite, a recorded use of The Fool, or one of the 6 Chaos the Clown mid-visit records (item 5). This
   follows the plan: an unscorable state is incomplete, and an incomplete gate fails. It cannot be looked up before A3
   freezes, and it should not be. The coordinator's report should name it beside the gate's verdict.
2. **A3 item 4, "a separate non-Stone playing card".** The engine picks independently for each target, under its own
   key (`idol`, `mail`, `cas`; `jd:round.rs:227-320`), so two targets can name the same card. The map should record
   independent picks, not distinct cards.
3. **A3 item 2, "needs to test the legality of ... a use of The Fool".** The engine computes the legal-action mask for
   a held Fool at every decision, whether or not any policy reads that entry. I read "needs" as "a policy's decision
   reads it". The map should list which policies (P32, S32, R, AO, the pack selectors) read consumable-use legality.
   If none does, a held Fool alone does not stop a pair.
4. **A3 item 6 and A4 item 6** freeze together. The map uses A4 item 6's preview seed and canonicalisation.
5. **A4 item 9, "first resolved decision".** This means plan 6.2's "next decision" at the anchor point, including a
   kind (b) point with k >= 1. It does not mean the firing's decision at k = 0. A3 item 5 uses "next resolved
   decision" for the same thing.
6. **Disclosure.** The council seats' own pre-freeze reads are listed in their outputs' "Files read". Opus r1 read
   the header and first two rows of `round32/lists/sample.tsv`. The close-out disclosure could point to them.

## Files read

Beyond the brief's list (both drafts, both r1 seat files, the r1 brief):
- `round32/facts/phase2_build_facts.md` sections 1-3, 8, 9, 11.
- `round32_plan.md` lines 296-400 (6.1 end, 6.2) and 455-535 (6.5, 6.6, 7).
- `round32/phase2_roster.md` (all); `round32/facts/phase2/frames_probe.py` (lines 55-140) and `frames_probe.out`.
- `scripts/round32_capture.py` lines 55-90 (`PUBLIC_ALLOWLIST`).
- jackdaw `crates/jackdaw-core/src`: `round.rs` 36-60, 200-222, 225-325; `run.rs` 330-345; `blind.rs` 318-335; greps
  for `reset_ancient_card`, `reset_idol_card`, `fn playing_cards` and `most_played_poker_hand`.
- jackdaw `consumables.rs`: grep for `c_fool` and `last_tarot_planet` (lines 193, 263-264, 427-433);
  `crates/jackdaw-data/src/generated.rs` `bl_ox` (lines 10796-10799: boss minimum ante 6, not a showdown boss).
- `git log` and `git diff --stat` for the two drafts. Sentence diffs in both directions between the v2 quote blocks and both r1
  seat files were run with scratch scripts outside the repository.
- No Phase 1 record, fixture, hidden part or result file was opened.

## Verdict

A3: DISAGREE (items 1, 5)
A4: AGREE
