VERDICT: DISAGREE

# Round 29 plan council, Opus seat, round 2 (Opus 5.5, high)

21 Nov 2026. Read-only review of `round29_plan.md` DRAFT r2 at head 780c54a8f. I played no games. Diagnostics were
stdlib Python or the py-rust023 venv, at nice 19 on one core. I did not open the Sol seat's r2 note. I consulted the
built-in advisor (Fable) twice. Before writing, it agreed that N1 blocks and pointed to N2's ambiguity in step 4,
which I checked myself against `lookahead_hand_rule.py:302-334`. It also asked me to check my fillability test against
brute force (done, below) and to argue reachability from code, not from a synthetic frequency. On the draft, it caught
a wrong claim in my Q7 answer (DNA can split The Mark's run) and asked for the edits applied below.

r2 resolves all four of my round-1 blocking items as written. One defect comes from the merge: the per-run sampler from
my B4 now meets Sol's fail-closed rule (N1). One ambiguity sits in the step 4 text that r2 took from Sol (N2). **These
two edits are the whole distance to AGREE.** Everything else below is should-fix.

## Status of my round-1 blocking items

| r1 item | Status | Where in r2 |
|---|---|---|
| B1 samples relabel Π, every card in its area, D_s of the live length, sort ids hidden | **RESOLVED** | 3.4 step 1 keeps M places in the discard pile and asserts that \|D_s\| equals the public draw-pile size. 3.6 uses synthetic ids and one stand-in per public key. 3.2 "Never used" lists sort ids. H1 (a)-(c) and H2 match. Should-fix 4 below is about id collisions. |
| B2 frozen streams | **RESOLVED** | 3.5: identity `[.., s, 0]`, batch permutation `[.., s, 1]` (one per sample, shared by every candidate), continuation `[.., s, 2]` fresh per (candidate, sample), NOPEEK context `seed_base(LH_SEED + 29, k)`, evaluation order fixed. These ranges are disjoint from LH v2's `seed_base(LH_SEED, k)`. |
| B3 a defined outcome when constraints admit no assignment | **RESOLVED** by Sol's history guard plus fail-closed (Q7). The merge with my B4 sampler adds a new defect, N1. | 3.3 |
| B4 use hand order | **RESOLVED** under the guard (Q2). The description of the engine's key is wrong (should-fix 1), but the rule stays sound because LHF's key is coarser. | 3.3, H5, 3.7 identity |

## New blocking items

### N1. The per-run sampler can fail on a feasible hand, and fail-closed turns that into an invalid stage

**Defect.** 3.3 fills the face-down runs one run at a time, top down. Each run draws uniformly from the members whose
key lies between its two neighbours, and an equal key is allowed on either side. Two adjacent runs can therefore compete
for members whose key equals the face-up card between them. The upper run can take a member that the lower run needs
even when a full assignment exists. 3.3 then says: "Under an active guard, a sample that cannot meet a constraint is an
invariant failure: the game raises". One raise fails completeness, so the whole stage becomes INVALID EVIDENCE. In
Stage B that burns fresh deals.

**Why it blocks under the convergence rule.** A legal game cannot complete under the frozen rule, so the stage gate
cannot pass on honest play. The cause is the sampler, not an engine path or a guard gap.

**If Q2 falls to "decline".** Without order intervals only the Mark filter is left. Every unknown place then has the
same eligible set, so the sampler fails only on a true count shortfall, and the existing raise is correct. N1 then
lapses.

**Reachable, from the code.** `nominal()` (jackdaw `card.rs:247-257`) gives a Stone `mult = -1000` on its suit
nominal, so every Stone sorts below every non-Stone. The highest, a Stone Ace of Diamonds, is about 1.4; the lowest
non-Stone is about 2.01. LHF treats all Stones as one key. Neither suppress set covers a Stone bought in a pack, made by
The Tower before the blind, or added by Marble Joker. `STONE_SUPPRESS` holds Vampire and Midas Mask, and `TALLY_SUPPRESS`
holds Steel Joker, Stone Joker and Driver's License (`public_view.py:45-47`). So such games reach the hidden path at The
Wheel, The House and The Fish. An example hand, top to bottom, is: 3♣ face up, X face down, a Stone face up, Y face down.
Y must be a Stone. X may be a 2, a 3 up to 3♣, or a Stone. If Π holds exactly one Stone, the top-down sampler gives it
to X with probability 1 / (number of X's eligible members), and Y then cannot be filled. Duplicate rank-and-suit cards
(Standard packs, DNA, Cryptid) give the same pattern without Stones.

In a synthetic version of that hand (Π = 2♥, 2♠, 3♦, one Stone and 30 higher cards), the r2 sampler failed in 2,489 of
10,000 samples. A feasibility-preserving sampler failed in 0 of 10,000. I measured no real frequency. The point is
that the frozen rule can raise on a legal state.

**Replacement texts (four places, one edit):**

*3.3, hand-order bullet.* Replace the sentence "Under the guard, runs are filled from the top of the hand down: … and
places them in the run in descending key order." with:

> Under the guard, each face-down hand slot is a place whose interval is its run's: between the two neighbours' keys,
> with an equal key allowed on either side and an open end at the top or bottom of the hand. Each M place has the
> unbounded interval. So does every hand place while the order constraint is off. While the Mark constraint applies,
> only J, Q and K members (Stones excluded) are eligible for any place. The places are filled one at a time: the hand
> runs from the top of the hand down, then the M places. For each place, the sampler draws uniformly from the sample's
> identity stream (3.5). It draws one member of Π that is not yet taken, lies in the place's interval, and leaves the
> remaining places fillable. Fillability is decided by an exact test. Take the remaining places in order of increasing
> upper bound, and give each the eligible member left with the smallest key. The places are fillable if and only if
> every place gets a member. Within each run, the drawn members are placed in descending key order, with equal keys in
> descending `public_key` order.

*3.3, public-history-guard bullet.* Replace "Under an active guard, a sample that cannot meet a constraint is an
invariant failure: the game raises and is not written as complete" with:

> Under an active guard, the game raises (an invariant failure) only when the fillability test fails at the start of a
> sample, that is, when no assignment of Π to the places meets the constraints in force. The game is then not written
> as complete

Leave the rest of that sentence as it is.

*3.4 step 1.* Replace "(constrained places first: hand runs top down, then M places)" with:

> (places filled as in 3.3: hand runs top down, then M places, each draw keeping the remaining places fillable)

*H5.* Replace "under an active guard an unfillable run raises" with:

> a hand where filling one run at a time from the top can fail but an assignment exists is always filled (a face-down
> slot between a face-up 3 and a face-up Stone, a face-down slot below that Stone, one Stone left in Π); under an
> active guard an infeasible constraint set raises; the fillability test agrees with brute force on random small
> instances with repeated keys

### N2. Name the continuation's draw count

**Why it blocks under the convergence rule.** The text has two readings, so the frozen behaviour cannot be built or
reviewed against one meaning.

**Defect.** 3.4 step 4 says "Call LH v2's depth-one value …" and then "Use one draw per continuation option". LH v2's
`value` at depth 1 calls `options`, which loops `self.draws` times per option (`lookahead_hand_rule.py:302-334`).
`self.draws` is 8 for this arm (`lh_var = (8, 2, 4, False, 8)`). One reading keeps 8 draws per continuation option.
The other uses 1. The two readings can choose different actions, and the cost differs several-fold. The code review
cannot check a build against either one. Two related gaps: changing `look.draws` on the wrapped player would change the
non-F decisions (T1), and the order of the remaining draw pool decides which cards `rng.choice` picks
(`rust_baselines.py:320-327`).

**Replacement for 3.4 step 4's sentence "Call LH v2's depth-one value on the resulting hand, remaining draw pool,
counters and need. Use one draw per continuation option, with the same sample-specific continuation RNG reset at the
start of each root candidate.":**

> Call the depth-one `value` of a separate `LookaheadV2(1, 1)` instance on the resulting hand, the remaining draw pool,
> the counters and need. That instance runs LH v2's value code with `draws` = 1, so every continuation option takes one
> draw. It is never the wrapped player's `look`, whose `draws` stays 8. The remaining pool is D_s minus the batch, kept
> in public-key order. The instance's `rng` is the sample's continuation generator of 3.5, created afresh at the start
> of each (candidate, sample).

I would also accept `draws` = 8 (LH v2's own depth-one value, unchanged), if it is written as explicitly as above.

**Consequential:** sections 7 and 12 state which reading their Δ range prices. My round-1 proxy, which the 100-130 s
upper end comes from, assumed LH v2's 8 draws inside each candidate's value. With 1 draw, each candidate's continuation
costs about one-eighth of that (inferred from the loop structure, not measured). The smoke reprices it either way.

## Should-fix

1. **The engine's sort key (3.3).** r2 says "all Stones count as equal; no unique-value term" as a fact about the
   engine. It is not one. `card.rs:247-257` adds `suit_nominal_original × 0.0001` and `0.000001 × unique_val`, with
   `unique_val = 1 − sort_id / 1,603,301` (`card.rs:925-932`). It also orders Stones among themselves by their hidden
   base. Replace "The key is (non-Stone above Stone, rank by nominal plus face nominal, suit nominal); all Stones count
   as equal; no unique-value term." with:

   > LHF's key is (non-Stone above Stone, rank by nominal plus face nominal, suit nominal), with all Stones equal. The
   > engine's sort key is finer. It adds `suit_nominal_original` and a sort-id term, and it orders Stones by their
   > hidden base, every Stone still below every non-Stone (`card.rs:247-257`, `:925-932`). LHF treats these as ties.
   > Its constraint is therefore a coarsening of the true order, and the true hand always meets it.

   N1's "raise only when infeasible" rests on this sentence.
2. **Guard events on every step (3.3).** Observe Pareidolia and consumable use on every step of the blind, from blind
   entry, before and after each action, not only at routed decisions. Two cases need it: a Pareidolia sale between two
   decisions, and an Invisible Joker sale that creates Pareidolia. Also drop the order constraint for the rest of the
   blind once the face-up hand cards are not in non-increasing key order, which is a public check. DNA emplaces its
   copy with no sort (`joker/batch_d.rs:340-342`). The next draw re-sorts the hand (`flow.rs:357-383`), so this matters
   only when no draw follows, but it costs one line.
3. **`lh_draw_*` wording (3.1, T1).** `LookaheadHandV2Var.choose` calls `_check_draws` before the step-aside, so the
   control counts F-blind checks, and 3.1 forbids LHF from calling it there. Per-game counters therefore differ in games
   with an F decision. Section 5 already strips them. Replace "so non-F decisions and the per-game `lh_draw_*` counters
   are byte-identical (test T1)" with "so non-F decisions and their `lh_draw_*` increments are byte-identical (test T1);
   per-game totals differ by the control's F-blind checks and are stripped (section 5)". In T1, apply "`lh_draw_*`
   counters equal" to games with no F blind. The next non-F check is unaffected, because its blind key always differs
   from the F blind's.
4. **Synthetic ids (3.6).** Make them disjoint from every real sort id on the board, and above the game's id counter.
   The scorer's pool is keyed by sort id (`rust_score.py:553`), and a clone that creates a card during scoring must not
   reuse a synthetic id.
5. **3.3's "Q2 for Sol r2" text** should move to the identity block and section 14 once Q2 is settled.

## Sol's texts: objections checked

- **B3, exact complements of `keep_sets_v2` (asked).** It is buildable. `keep_sets` and `keep_sets_v2` pad every keep set
  until the discard has at most `MAX_DISCARD` = 5 cards and skip empty discards (`hand_combos.py:110-118`,
  `public_view.py:254-262`). So every complement has 1 to 5 cards. `offered_disc` is keyed by `tuple(card_target)`
  (`lookahead_hand_rule.py:379`). Its entries come from `combinations` of the sorted legal cards (`compat_env.py:76-82`),
  so a sorted complement tuple looks up directly, as LH v2 already does (`rust_baselines.py:451`). A complement is
  missing only when the action list exceeds the 640-slot table and `_subsample` drops entries (`compat_env.py:328-329`).
  This assumes every discard entry is masked in when discards are left (inferred).
  An 8-card hand needs 218 + 218 card entries, which leaves about 200 slots for other actions (inferred). The real risk
  is hands of 9 or more cards. Those were 1.3% / 1.3% / 0.8% of LH rows at Antes 4-7 in the Round 27 Stage B RR78 world.
  That count is a proxy from non-F rows (`lh_decisions.csv` `n_hand`), and even in those hands only the dropped entries
  are lost. Forced cards do not occur at the four bosses. The loss is small, and the rule removes LH v2's gap between
  the valued keep set and the executed discard. **No objection.**
- **B1, B2, B4-B6, applied verbatim.** No objection beyond N1 and should-fix 2-4.

## Answers to the plan's questions

- **Q2: ACCEPT the guard as written**, with N1 and should-fix 1-2. The channel is public in vanilla, and the network
  already sees it. I found three in-blind paths in jackdaw that put a hand card out of key order without a re-sort.
  Consumables (`consumables/hand.rs:217`, `:284`) are covered by the guard. The sort actions are masked
  (`IDLE_ACTION_TYPES`, `balatro_wrappers.py:78`). DNA is not covered by the guard: should-fix 2 adds the public
  out-of-order check for it. Draws, hand-size draws (`cards.rs:375-380`) and Certificate (`batch_d.rs:322`) all
  re-sort.
- **Q6: two defects, N1 and N2.** No defect in the merged streams of 3.5. The plain path of 3.1 has none either. When
  no hand card is face down and M is empty or the blind is disabled, Π is the draw-pile multiset. `player_view_v2`
  cannot raise then, and LH v2's `(LH_SEED, k)` streams are the ones the control would have used. The path is chosen on
  public facts. Its `pick_discard` mapping is LH v2's own behaviour, which is right for a path defined as "LH v2's
  procedure".
- **Q7: ACCEPT, conditional on N1.** Under the guard (no Pareidolia during the blind, no consumable used), I found no
  jackdaw path that leaves a non-face card face down at The Mark. The Mark flips on `is_face(true)`, which ignores
  debuffs. No joker changes a hand card's rank. Rank and Stone changes come only from consumables, and the guard
  catches those. Under The Mark, the face-down cards usually form a single run (face-up Aces above, face-up 10s and
  below underneath). DNA can split that run: it emplaces a face-up copy of a single played card
  (`batch_d.rs:340-342`, `area.rs:866-871`), so a played Jack leaves a face-up Jack in hand. N1's general rule covers
  that case. I did not check the facing of Certificate's new card. Fail-closed is right once a raise can only mean "no
  assignment exists".

## What I verified

- **Plan r2, both r1 notes, code facts Q1-Q8.** Section 15's change list against the text of 3.1-3.7, 4, 5, 7 and 10.
- **LH v2 code.**
  - `lookahead_hand_rule.py:205-500`: `scrub`, `player_view_v2`, `step_aside_reason`, `LookaheadV2.value` and
    `options` (the draw loop), `LookaheadHandV2.choose` (the offered maps, seeds, `pick_discard`), and
    `LookaheadHandV2Var` (`_check_draws` and its `_prev` state).
  - `public_view.py:36-60`, `:110-180` and `:180-263`: gates, suppress sets, `public_key`, `keep_sets_v2`.
  - `hand_combos.py:79-119`, `rust_baselines.py:314-330` and `:440-457`, `compat_env.py:67-82` and `:300-330`,
    `balatro_wrappers.py:78`.
- **Engine (`score-api-023`).**
  - `card.rs:59-76`, `:169-186`, `:247-257` and `:915-935`: the sort key, with its sort-id and original-suit terms and
    Stone `mult -1000`.
  - `flow.rs:160-250` and `:350-390`: draws sort, and `sort_hand`.
  - `area.rs:866-910` (emplace), `joker/batch_d.rs:300-350` (Certificate sorts, DNA does not), `cards.rs:370-385`
    (hand-size draws sort).
  - The insertion paths into the hand, found by grep.
- **Data.** `n_hand` distribution of LH rows at Antes 4-7 in `data/round27_rr78_966000/shop_baseline/*RR78*/
  lh_decisions.csv`: 13,280 / 12,998 / 12,824 rows; 9+ cards in 1.3% / 1.3% / 0.8%.
- **Synthetics** (session scratchpad, not kept).
  - `/tmp/claude-1000/-home-lostcase--t3-worktrees-balatro-rl-round29-d0b6d924b04f5652/fb4abced-4228-490c-9c59-bb1a8eb46098/scratchpad/greedy_fail.py`:
    the N1 hand, with 2,489 of 10,000 failures for the r2 sampler and 0 for the feasibility-preserving one.
  - `/tmp/claude-1000/-home-lostcase--t3-worktrees-balatro-rl-round29-d0b6d924b04f5652/fb4abced-4228-490c-9c59-bb1a8eb46098/scratchpad/fillable_check.py`:
    the greedy fillability test agreed with brute force on 600 of 600 random instances (366 feasible) with repeated
    keys.
- **Taken from the facts or round 1, not re-run:** the vanilla Lua line references (checked in round 1), the cost
  timings, and the free status of the Stage B block.
