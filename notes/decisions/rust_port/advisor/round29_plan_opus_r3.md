VERDICT: AGREE

# Round 29 plan council, Opus seat, round 3 (Opus 5.5, high)

21 Nov 2026. Read-only review of `round29_plan.md` DRAFT r3 at head a97fca037. I played no games. Diagnostics were
stdlib Python on one core at nice 19. I did not open the Sol seat's r3 note. I consulted the built-in advisor (Fable)
twice. Before writing, it agreed that nothing I had found blocks. It asked me to rule out one possible blocker: a disabled
blind that leaves a hand card face down, which would send a legal state to the hidden path with a pool that excludes it.
I checked jackdaw and ruled it out (below). It also pointed to the merge seams listed under should-fix 3-5. On the draft, it caught a wrong line cited for
`lh_var` (I had cited another arm's entry) and asked me to check one premise of R2-B4: the ante under which the
post-Boss shop is recorded. That check is below, and it holds.

r3 applies all six round-2 blocking texts as written. The word diff r2 -> r3 shows each one in place and the replaced
r2 sentences removed. The merged sampler is exact with The Mark's filter included (checked by brute force below). The
in-run tie order is Sol's (ascending `public_key`). Mine was descending. Either is a fixed function of public data, so
H1 holds both ways, and I accept Sol's. Nothing left makes a smoke, Stage A or Stage B result wrong or dishonest, so I
AGREE. The should-fix items below are wording. The first one corrects my own round-2 N2 text.

## Status of the round-2 blocking items

| Item | Status | Where in r3 |
|---|---|---|
| Opus N1, the sampler fails on a feasible hand | **RESOLVED** | 3.3 "Sampling places": each pick keeps only members whose removal leaves a complete matching, and raises only when no complete assignment exists. The exact greedy test is appended. The guard bullet raises only on infeasible public constraints. 3.4 step 1 refers to 3.3. H5 carries my 3 / Stone / Stone fixture and the brute-force agreement test. |
| Opus N2, the continuation's draw count | **RESOLVED** | 3.4 step 4 uses a separate `LookaheadV2(1, 1)` (`draws` = 1, depth 1; the signature is `LookaheadV2(draws, depth, seed)`, `lookahead_hand_rule.py:281`). The wrapped `look` keeps 8 draws. The pool is D_s minus the batch in public-key order, and the rng is the `[.., s, 2]` generator made afresh per (candidate, sample). 3.5, the 3.7 identity block ("continuation draws 1") and the section 7 cost note agree. See should-fix 1 for the word "separate … instance". |
| Sol R2-B1, a feasibility-keeping sampler and the DNA drop | **RESOLVED** | 3.3 guard and sampling text verbatim, 3.4 step 1, H5 verbatim. The DNA drop and the out-of-order public check sit in the order guard, separate from The Mark's guard. |
| Sol R2-B2, a public input boundary for the plain path | **RESOLVED** | 3.1 plain-path bullet verbatim, and T1 verbatim. |
| Sol R2-B3, the empty-hand terminal rule | **RESOLVED** | 3.4 step 5 verbatim. The plain path refers to it. |
| Sol R2-B4, the current ante in the pre-F evidence | **RESOLVED** | Section 5 verbatim. The old "through the end of the previous ante" sentence is gone. |

## The merge: consistency checks

- **The sampler and the matching test (3.3, 3.4 step 1, H5).** Within a run, every place has the same interval, so the
  order of picks inside a run does not matter: the run is sorted afterwards. The test leaves unconstrained places out
  of the matching ("remaining constrained places"), while my appended greedy test includes them with the unbounded
  interval. The two are equivalent: |Π| = number of places + |deck|, so once the constrained places are matched, enough
  members are always left for the unconstrained ones.
- **Mark-filtered M places.** The parenthetical calls M places "unbounded", but under The Mark they are filtered to
  J/Q/K. The greedy test stays exact when places are sorted by their nominal upper bound and the Mark filter is part of
  "eligible". The map from a nominal bound to the effective bound min(bound, highest K) never decreases, and the J/Q/K
  band (Stones excluded) is one contiguous range of the rank-sort key. Brute force agrees (below). Should-fix 3 makes
  this one clause explicit.
- **The terminal rule (3.4 step 5) and the plain path.** The rule changes no non-empty node of LH v2's search, so the
  plain path still matches LH v2's procedure (T1) wherever LH v2 does not crash. In LH v2:
  - `value` is entered only with need > 0: the root shortcut catches s ≥ need, and a child gets need − s with s < need.
  - `value` is entered only with hands_left ≥ 1: `options` takes the play branch's child only when hands_left − 1 ≠ 0,
    and discards keep hands_left.
  - `greedy_playout` returns as soon as need ≤ 0 and loops only while hands_left > 0.

  The empty-hand case is new. `structural_combos_v2` returns at least one combo for any non-empty hand (the five
  highest cards, plus the all-Stone candidate when there are Stones). Only an empty hand gives `[]`, and then
  `honest_best_play` would index `combos[0]` (`public_view.py:189-205`, `lookahead_hand_rule.py:123-133`).
- **Depth.** LH v2 runs as `lh_var = (8, 2, 4, False, 8)`, that is draws 8 and depth 2 (the `LH2RR78AOa4` entry, `rust_scripted_shop.py:125`).
  LH v2's root calls `options` at depth 2, whose children call `value` at depth 1. LHF's root candidates also call
  `value` at depth 1. The search shape matches, and only the draw count differs (1 against 8).
- **k and `_check_draws`.** LH v2's `choose` increments k before the step-aside test (`lookahead_hand_rule.py:363-369`),
  and 3.5 counts every routed decision in k, so k stays aligned after F decisions. The treatment skips `_check_draws`
  at F decisions, so its `_prev` is older. The next non-F check is still skipped in both arms, because that decision's
  (ante, blind) key differs from the F blind's key and from every earlier one. Increments match, and only the totals
  differ, as 3.1 and T1 now say.
- **A disabled blind with a face-down hand card (the advisor's question).** This state does not arise. jackdaw's
  `blind_disable` flips every `Back` hand card face up for The Wheel, The House, The Mark and The Fish
  (`blind.rs:498-520`). `stay_flipped` reads `active_boss()`, which returns "" for a disabled blind (`blind.rs:67-72`,
  `:441-453`), so no later draw is face down. So "Π = Deck after a disable" never meets a hidden hand slot, and the
  |D_s| assert cannot fire on that path.
- **The order guard.** The DNA drop, the consumable drop and the public out-of-order check together cover the in-blind
  insertion paths I found in r2. Sort actions are masked. Dropping the guard on any PlayHand while DNA is held is
  conservative, so I did not re-read Sol's `flow.rs:152` zero-sorting-draw claim: the drop is safe either way.
- **R2-B4's premise: the post-Boss shop belongs to the next ante.** Shop events record `round_resets.ante` from the
  shop snapshot (`rust_scripted_shop.py:1289`). jackdaw queues `EaseAnte(1.0)` at the end of a won Boss round, before
  `EndRoundFinal` and so before the cash-out shop (`round.rs:58-75`). The Boss's cash-out shop therefore carries the
  next ante, and "shops through the divergence Boss's ante inclusive" holds only shops played before that Boss. A lost
  Boss ends the game, so no shop follows it.

## Blocking items

None.

## Should-fix (none blocks)

1. **3.4 step 4: the continuation cannot be an unmodified `LookaheadV2`. This traces to my own N2 text.** Section 11
   freezes `lookahead_hand_rule.py` byte for byte. LH v2's `value` and `greedy_playout` call the scorer before any
   terminal test (`:289-310`), so step 5's rule needs an override. The scorer callback receives only
   `(live, hand, combos)`, never the node's pool, so 3.6's exact descendant areas need the pool passed through. The
   node hand alone does not fix the pool: a card drawn at depth 1 and discarded at depth 0 is in neither the root hand
   nor the node hand, yet it has left the draw pile. The behaviour is already frozen by step 5, 3.6 and their tests, so
   this is wording. Replace "Call the depth-one `value` of a separate `LookaheadV2(1, 1)` instance on the resulting
   hand, the remaining draw pool, the counters and need. That instance runs LH v2's value code with `draws` = 1, so
   every continuation option takes one draw." with:

   > Call the depth-one `value` of a separate instance, built with draws 1 and depth 1, of a `LookaheadV2` subclass in
   > `lhf_rule.py`, on the resulting hand, the remaining draw pool, the counters and need. The subclass keeps LH v2's
   > `value`, `options` and `greedy_playout` control flow and its `draw` calls unchanged. It adds only step 5's terminal
   > rule and builds each node's board as 3.6 requires, from the node's hand and pool. Every continuation option takes
   > one draw.

   Add to H2: "including a depth-two node where a card drawn at the first level is discarded or played at the next".
2. **Name the uniform pick (3.3).** "Select uniformly … using sample s's assignment stream" does not name the numpy
   call. Any call is honest. Naming one lets the code review bind it. Suggested: "`rng.integers(len(keep))` indexes the
   kept members listed in canonical order, one call per place".
3. **The Mark filter in the matching test (3.3).** Replace "(M places and order-off places have the unbounded
   interval)" with "(M places and order-off places have the unbounded interval; "eligible" includes The Mark's filter
   when it applies, and places are sorted by their nominal upper bound)".
4. **Mark the hidden-path-only items in 3.5 and 3.7.** 3.5 still says "One independent scorer context per F decision
   with `seed_base(LH_SEED + 29, k)`", 3.6 says "every root and descendant board" with exact areas, and the 3.7 block
   says "continuation draws 1". 3.1 makes all three hidden-path only, and the more specific text there governs. Add "on the hidden path (the plain path: 3.1)" to the 3.5 sentence and to 3.6's first sentence, and
   "(hidden path; the plain path uses the wrapped `look`, draws 8, depth 2)" after "continuation draws 1".
5. **Step-field stripping (5, 7).** "Strip the new step field for archive comparisons" should also name section 7's
   end-to-end comparisons against archived games: the smoke skip pairs, the Stage A control rerun and the Stage A skip
   check.
6. **Section 12's cost line** still gives the r2 range, Δ = 22-130 s. Section 7 now says that the upper end priced 8
   draws, and the same note belongs here. The smoke reprices it anyway.

## What I verified

**Re-checked this round:**
- The word diff of the plan, r2 (780c54a8f) -> r3 (a97fca037). All six texts are applied, and the replaced r2
  sentences are removed (the old run-by-run sampler, the old raise sentence, the old plain path and the previous-ante
  cut).
- `lookahead_hand_rule.py:105-133`, `:268-389` and `:396-500`: the `LookaheadV2(draws, depth, seed)` signature, `value`,
  `options` and `greedy_playout` (the terminal argument above), `choose` (k, the seeds, `look.rng` reset per decision),
  and `LookaheadHandV2Var._check_draws`.
- `rust_baselines.py:75-123` (the `DecisionLive.node` swap model and its live-length deck) and `:313-330` (`draw`,
  `min(k, n)`).
- `public_view.py:116-125` (`public_key` is a totally ordered tuple) and `:187-263` (`structural_combos_v2` and
  `keep_sets_v2`).
- `rust_scripted_shop.py:125` (`LH2RR78AOa4`: `lh_var=(8, 2, 4, False, 8), rr78=True`).
- jackdaw `blind.rs:67-72`, `:441-453` and `:498-520`: disable flips the hand face up, and a disabled blind flips no
  later draw. Engine facts lines 160-170 agree.
- Brute force: `/tmp/claude-1000/-home-lostcase--t3-worktrees-balatro-rl-round29-d0b6d924b04f5652/fb4abced-4228-490c-9c59-bb1a8eb46098/scratchpad/r3/mark_fill.py`.
  It sorts places by nominal upper bound (M and order-off places unbounded) and treats the Mark band as an eligibility
  filter. The greedy test agreed with brute force on 3,000 of 3,000 random instances (1,517 feasible) with repeated
  keys. The r3 sequential sampler (keep only members that leave a complete matching) failed on 0 of 7,585 runs on
  feasible instances.

**Carried from r2, not re-run:** the engine sort key and its coarsening (`card.rs:247-257`, `:925-932`), the DNA and
Certificate insertion paths, the consumable paths, the `keep_sets_v2` complement lookup and its 9+-card table risk, and
the vanilla Lua references.
