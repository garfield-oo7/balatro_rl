# Round 29 plan: LHF, the reference hand player plays the face-down-card boss blinds from public information (fixed shop13c finals, obs v2, no training) — FROZEN 21 Nov 2026

Round 29 = LHF, fixed by Round 28's plan section 8 (`round28_plan.md`); no choice-of-lever council. Council notes that
chose and conditioned it: `advisor/next_after_round27_{sol,opus}_r{1,2}.md`. Facts (read these, not this summary):
`round29/facts/code_facts.md` (Python side), `round29/facts/engine_facts.md` (jackdaw, the real game's Lua, boss
selection; probe `engine_probe.py` / `.out`), `round29/facts/data_facts.md` (recorded games; `data_facts.py` / `.out`).
Baseline: **LH2RR78AOa4** (Round 27 HELPS, entry 66; Round 28 B1 not adopted, entry 67). Everything this plan does not
change is as frozen in `round27_plan.md` sections 2-3 and, through it, `shop25_plan.md` sections 3 and 7. Draft by the
Round 29 thread (Opus 5.5, high), 21 Nov 2026. Review: council of Sol (codex gpt-6.2-sol, xhigh, priority) + Opus
(claude-opus-5-5, high); passes when both AGREE with no open objection, at most 3 rounds; after 3 rounds the more
conservative option is taken and logged (AGENTS.md, Autonomy). Nothing is trained, so nothing can enter a reward.
Council r1-r3 and what changed: section 15.

## 0. The blocking conditions and where this plan meets them
| Condition (Sol r2; Round 28 plan section 8; Opus r1/r2) | Where |
|---|---|
| A public unseen pool | 3.2: the real game's own "Remaining" deck view (Balatro 1.0.1o), with its source lines |
| No face-down discard identities | 3.2 (M discards stay anonymous members of Π), 3.4-3.6 (relabelled samples, synthetic ids), tests H1-H5 |
| A proved deal screen or full controls | Section 6: **full controls**; the no-play boss list is a diagnostic only |
| Judge one live action across hidden hands, never a per-sample choice | 3.4 (fixed candidate set of exact table entries, each valued on all 8 samples) |
| Opus r1 premise 1: candidates on face-down cards | 3.4 |
| Opus r1 premise 2: the boss stream in `select.rs` | Engine facts C7-C9; section 6 |
| Opus r1 premise 3: the deck list under gate F is public in the real game | Engine facts A1-A3; 3.2 |
| Opus r1: LH v1's 8 points are not an honest upper bound | Section 1 (not used) |
| The Mark's flip rule constrains the sample | 3.3, with a public-history guard |

## 1. Question and why it matters for the win rate
**Question.** When the reference hand player LH v2 also plays The Wheel, The House, The Mark and The Fish at Antes 4-7
from public information, instead of stepping aside, do the fixed shop13c finals beat more blinds?

**Why (data facts Q1, Q4; measured on 6,450 baseline games: Round 27 Stage B world, Round 27 Stage A world, panel).**
- LH v2 writes 0 decisions in 3,033 face-down boss fights (F fights) at Antes 4-7 (13,378 plays and discards). The
  network plays them alone. At other bosses LH decides every play and discard and changes at least one network choice
  in 88.4% / 86.3% / 88.4% of fights per copy (Round 27 Stage B world, Antes 4-7, non-F bosses; `lh_decisions.csv`
  `changed`, grouped by seed, ante and blind key; reproduced by the Opus seat r1).
- F fights are lost 11.3% / 29.5% / 45.5% / 57.4% at Antes 4 / 5 / 6 / 7, against 4.3% / 15.5% / 31.7% / 38.5% at
  other bosses (The Wall, The Needle and The Water set aside). The House is the worst boss at every ante.
- 2,638 of 6,450 games (41%) meet an F fight at Ante 4 or later; 1.23 such games per deal across three copies. A lost
  first F fight ends the game. Games that won their first F fight went on to +6.4 / +5.1 / +4.5 / +3.3 more blinds on
  average than games that lost it: a descriptive benchmark, not a bound for a marginal rescue. 65% of lost Ante 4
  first F fights reached 0.75 of the target.
- Without LH the F gap is already 7-10 points (the bosses themselves); the difference in gaps is not a causal estimate
  (Sol r2).

**Forecast (heuristic, not a bound).** A 3-6 point cut in the first-F-fight loss share, at about +3.5 to +5 blinds per
saved game, gives about +0.04 to +0.12 blinds per deal (0.409 F games per copy-deal). LH v1's old 8-point drop is not
used. This plan sizes for **+0.06 blinds** (section 8). HELPS promotes on mean blinds for the three fixed copies; paired
wins and the panel stay descriptive.

## 2. Design
- **Agents:** shop13c_s1-s3 finals (+ov2), sha256 164f0d2c / e0a25f7e / 68de30e4, greedy, as Round 27 section 2.
- **One change:** LH's behaviour at gate F (section 3). R, RR, RR78, AO v1, LH v2 everywhere else, the network and the
  wrapper masks are unchanged.
- **Arms:** control **LH2RR78AOa4** (byte-identical code path); treatment **LHF2RR78AOa4**.
- **Order:** draft -> council -> freeze (sha256 + commit in a log row) -> build on branch `round29` (section 11) -> code
  review (fresh Sol, convergence rule) -> minimum tests -> smoke (Mac and Linux, section 7) -> Stage A (Mac, spent
  deals) -> stop rules and sizing record -> Stage B (Mac, Linux by chunk, fresh deals) -> verdict -> result council ->
  write-up and close-out.

## 3. Rule LHF (to FREEZE)
### 3.1 Scope and routing
- LHF uses LH v2's routing unchanged: `routed()` (ante in [4, 8] and the network chose PlayHand or Discard). At every
  routed decision outside an F blind LHF calls LH v2 itself (same object path, same `k`, same `_check_draws`), so non-F
  decisions and their `lh_draw_*` increments are byte-identical (test T1); per-game totals differ by the control's
  F-blind checks and are stripped (section 5).
- **F decision:** a routed decision in a Boss blind whose key is in `GATED_BOSSES` (bl_wheel, bl_house, bl_mark,
  bl_fish) at ante 4-7, disabled or not. There LHF steps aside exactly when gate J is on or the full existing
  `scores_allowed` predicate is false (the F tally rule with Steel Joker, Stone Joker or Driver's License; Stone with
  Vampire or Midas Mask; code facts Surprise 7). The network then plays and the step-aside is logged (3.7). Otherwise
  LHF decides as below. No F decision calls the live-order `_check_draws` diagnostic.
- **Plain path (Sol r2 R2-B2, verbatim).** When no hand card is face down and M is empty after any disable reset, use
  the plain path. Construct a canonical public snapshot first. Preserve visible hand slots and the revealed play area,
  fill the deck from Π in public-key order, and reconstruct known out-of-draw cards in canonical order. Use synthetic
  ids for the reconstructed deck and out-of-draw multiset and keep them consistent throughout this decision. The plain
  path uses LH v2's root, shortcut, options and `pick_discard` procedure on this snapshot, with the empty-hand terminal
  rule below. It uses `default_rng([LH_SEED, k])` and `seed_base(LH_SEED, k)`. It uses the LH v2 swap model on the
  canonical snapshot, including its descendant deck-count convention. The exact simulated removal and draw counts of
  §3.6 apply to the hidden path. Both paths use the independent dict score route and pass H1–H2 for their chosen board
  model. The three sample streams and `seed_base(LH_SEED + 29, k)` apply to the hidden path only. 3.4 is the hidden
  path.
- Ante 8 has only showdown bosses (engine facts C7), so "ante 4-7" is all of LH's F scope.

### 3.2 The public view and the unseen pool (the honesty contract)
**Source of "public".** In Balatro 1.0.1o (vanilla Lua unpacked from the owner's `Balatro.exe`, sha256 0d75fe16...;
engine facts A1-A3): a card drawn into the hand face down gets `ability.wheel_flipped = true` (`cardarea.lua:41-43`,
all four bosses alike via `Blind:stay_flipped`). The flag is cleared only when the card flips face up
(`card.lua:4118-4119`: playing it, the disable flip), by `Blind:disable` for every card (`blind.lua:364-373`), and at
`new_round` (`state_events.lua:307-309`). A discard does not clear it (`cardarea.lua:38`: no flip into a discard area).
The deck preview and the View Deck "Remaining" tab, offered during the hand, count a card as unseen when
`card.area == G.deck or card.ability.wheel_flipped` (`UI_definitions.lua:513`, `3264`, `3295`) and show how many are
flagged. Pile order is never shown. The discard pile has no view. Checked by this thread and by both seats.

**The pool, Π (a multiset of public card keys):**
```
Π = Deck (draw pile)  ⊎  { c in Hand : face down }  ⊎  { c in Discard : c ∈ M }
M = opaque ids of hand cards that were face down when discarded, in this blind
If the blind is disabled (Chicot, Luchador): Π = Deck, M is ignored.
```
**Pool and memory (Sol r1 B1, verbatim).** Use the multiset formula above as the simulator's Remaining-view
projection. The live loop keeps M for the treatment only. At each successful Discard in scope, use the final action's
target slots and their pre-step facing to record the identities of the objects as opaque sort ids. Keep only ids still
in the discard area after the step. Reset M at each blind entry and on disable. The policy receives the count of these
discards and Π in canonical key order. It receives neither the ids nor the area of origin of any member. Supply the
face-up hand slots and the revealed play area separately. Supply other known out-of-draw cards as a canonical public
multiset with no discard order or slot association. The public key and canonical reconstruction use visible rank,
suit, enhancement, edition, seal, debuff and chip bonus, with LH v2's Stone scrubbing. Pool construction may read the
raw areas to perform this projection only. M is the selected pool rule. (Council r1, both seats: M accepted; the
stateless coarse fallback and its config branch are removed.)

Ordinary draws, plays, discards and disables give the vanilla Remaining membership described above. In-hand
consumables can reveal a formerly hidden card or copy the flag in vanilla. The jackdaw projection omits those extra
links. This is a loss of information, tested with a consumable-modified hidden card and a visible Cryptid copy.

- **Never used:** the draw pile plus face-down hand alone (it excludes face-down discards by identity: Sol r2's leak);
  pile order; a Π member's sort id (jackdaw builds the starting deck in sort order, `run.rs:636-640`, so an id encodes a
  starting rank and suit); any field of a face-down hand card other than its slot, `facing` and forced flag; any
  discard identity outside Π.
- **The rest of the public view** is what LH v2 reads today (code facts Q2): face-up hand cards scrubbed as
  `player_view_v2` scrubs them, jokers and consumables, need, hands and discards left, the forced card, the legal plays
  and discards from the action table and the agent's mask; plus the public history flags of 3.3.

### 3.3 Other public channels and their guard
- **Public history guard.** The treatment loop observes, on every step of the blind from blind entry (before and
  after each action, not only at routed decisions), these public events: Pareidolia held at any time during this blind
  (including one created by an Invisible Joker sale), any consumable used during this blind, and any PlayHand with DNA
  in the pre-action joker list. The Mark constraint applies only while neither of the first two has happened. **The
  order guard (Sol r2 R2-B1, verbatim)** requires rank sort and no consumable use during this blind. Drop it through
  blind end after any PlayHand with DNA in the pre-action joker list, including when a copier could trigger DNA. Track
  this from public actions and joker keys. Keep The Mark's history guard separate. The order guard also drops for the
  rest of the blind once the face-up hand cards are not in non-increasing key order (a public check; Opus r2). Under an
  active guard, the game raises (an invariant failure) only when the public constraints admit no complete assignment
  of Π to the places. The game is then not written as complete (completeness then fails the stage gate, and the cause
  goes to diagnosis).
- **The Mark (used, guarded; Sol r1 B2).** A draw made with The Mark active and no Pareidolia is face down exactly for
  J, Q or K, with Stones excluded (`card.lua:957-969`, `blind.rs:454`). Under the guard, the unknown hand places and the
  M places are constrained to those keys.
- **Hand order (used, guarded; Opus r1 B4; both seats accept in r2).** Every draw re-sorts the whole hand by the true
  rank-sort key, face-down cards included, in the real game (vanilla `cardarea.lua:577-580`, `card.lua:950-955`,
  `common_events.lua:418-420`) and in jackdaw (`flow.rs:357-383`, `card.rs:925-932`). The player sees the slots, and so
  does the network (code facts Q5). LHF's key is (non-Stone above Stone, rank by nominal plus face nominal, suit
  nominal), with all Stones equal. The engine's sort key is finer. It adds `suit_nominal_original` and a sort-id term,
  and it orders Stones by their hidden base, every Stone still below every non-Stone (`card.rs:247-257`, `:925-932`).
  LHF treats these as ties. Its constraint is therefore a coarsening of the true order, and the true hand always meets
  it while the order guard holds.
- **Sampling places (Sol r2 R2-B1, verbatim; the matching test as Opus r2 N1).** Form maximal hidden runs bounded by
  adjacent visible keys or the hand's ends. Both bounds are inclusive. Apply The Mark's rank constraint to hand and M
  places when active. Fill runs top to bottom, then M, one member at a time. At each pick, enumerate the remaining pool
  members in canonical order. Keep the members that fit the current place and whose removal leaves a complete matching
  of the remaining constrained places to the remaining pool. Select uniformly among those members using sample s's assignment stream (`rng.integers(len(keep))` indexes the kept
  members listed in canonical order, one call per place). Members with equal public keys retain their multiplicity. Sort the completed run by descending
  rank-sort key, then ascending public key on ties. With order off, visit unknown hand slots in slot order.
  Unconstrained places accept any key. Raise only if the public constraints admit no complete assignment. The unused
  members form D_s in public-key order. The complete-matching test is exact for these interval constraints: take the
  remaining places in order of increasing upper bound and give each the eligible remaining member with the smallest
  key; a complete matching exists if and only if every place gets a member (M places and order-off places have the unbounded interval; "eligible" includes The Mark's filter when it applies).
  The matching orders upper bounds and eligible members by **rank-sort key**; `public_key` enumerates candidates and
  breaks equal rank-sort keys (Sol r3: the two orders differ for suits).
- **Joker side channels** (Mail-In Rebate, Castle, Baron and the like, engine facts A3): not used.

### 3.4 The decision rule at an F decision with hidden information
1. **Samples (Opus r1 B1 and Sol r1 B1, merged).** Π is listed in public-key order (members with equal keys are
   interchangeable), never in pile, sort-id or area order. Draw S = 8 joint samples. Sample s assigns one member of Π to
   each unknown hand slot, then one to each of the |M| anonymous discard places, under 3.3's constraints, with places filled as in 3.3's "Sampling places" (hand runs top down, then M places, each
   pick keeping a complete matching); the remainder, in public-key order, is D_s. Assert |D_s| equals
   the public draw-pile size. Every card stays in its area: M places stay in the discard pile (they cannot be drawn this
   blind). Hypothetical draws come only from D_s. The same eight assignments serve every candidate.
2. **Candidates (Sol r1 B3, verbatim).** Score every legal play in every sample. Use the live mask and the forced-slot
   filter for both action types. For each sample, its best play is the highest-scoring legal play with ties broken by
   the lower action-table index. Add those plays and the legal discard entries given by the complements of that
   sample's `keep_sets_v2` proposals. Omit proposals with no exact legal entry. Deduplicate by action-table index and
   sort. Require at least one legal play. Each candidate is the exact entry the rule can return.
3. **Shortcuts.** If any legal play reaches need in all eight samples, return the one with highest mean score, then
   lowest index. If the legal discard set is empty, return the legal play with highest sample clear fraction, then
   highest mean score, then lowest index.
4. **Root value.** For every candidate and every sample, a play credits that candidate's root score. Return 1 if it
   reaches need, or 0 if this uses the last hand without reaching need. Otherwise remove its selected slots, use one
   hand and take one hypothetical replacement batch. A discard removes its selected slots, uses one discard and takes
   one hypothetical replacement batch. Use the prefix of the same sample-specific random permutation of D_s for each
   action, up to the number of removed slots or cards remaining. Call the depth-one `value` of a separate instance, built with draws 1 and depth 1, of a `LookaheadV2` subclass in
   `lhf_rule.py`, on the resulting hand, the remaining draw pool, the counters and need. The subclass keeps LH v2's
   `value`, `options` and `greedy_playout` control flow and its `draw` calls unchanged. It adds only step 5's terminal
   rule and builds each node's board as 3.6 requires, from the node's hand and pool. Every continuation option takes one
   draw. It is never the wrapped player's
   `look`, whose `draws` stays 8. The remaining pool is D_s minus the batch, kept in public-key order. The instance's
   `rng` is the sample's continuation generator of 3.5, created afresh at the start of each (candidate, sample). Take the candidate with the highest mean of the eight
   values. Prefer play on ties, then the lower index.
5. **Continuation model.** It sees the sample's concrete identities, including retained unknown cards, and treats
   hypothetical draws as face up. It optimizes separately inside each sample after the fixed root action. This is a
   perfect-information continuation approximation. Never average per-sample optimal root values to select the live
   action. **Terminal rule (Sol r2 R2-B3, verbatim; also on the plain path):** Before scoring any F continuation node or
   greedy playout iteration, return 1 if need is met. With positive need, return 0 if the hand is empty or if no hands
   remain. Such a node consumes no scorer seed. Test a legal all-slot root play with an exhausted draw pile and another
   hand left, and a later greedy play that exhausts its hand.
6. **The House's all-face-down first hand** needs no special case: when the order guard is active the sampler sorts the sampled cards into slot order (3.3), otherwise slots are visited
   in slot order, and every candidate is judged on every sample.
7. **Rule tests.** A score fixture in which the samples favor different root moves; assert the selected table entry
   maximizes its own across-sample value. Include a masked keep-set complement, a last-hand play, no legal discards and
   a short draw pile.

### 3.5 Search budget and randomness (frozen)
- S = 8. No wall-clock budget: a search limit, if the smoke shows one is needed, counts Scorer builds and is a dated
  amendment before Stage A (Mac and Linux records must stay identical).
- **Streams (Sol r1 B3 and Opus r1 B2, merged).** Sample s's identity assignment uses
  `np.random.default_rng([LH_SEED, k, 29, s, 0])`; its replacement-batch permutation of D_s uses
  `default_rng([LH_SEED, k, 29, s, 1])` (one permutation per sample, shared by every candidate); the continuation uses
  `default_rng([LH_SEED, k, 29, s, 2])`, created afresh for each (candidate, sample), and serves every draw inside that
  candidate's depth-one value on s. Zero-based s. One independent scorer context per hidden-path F decision (the plain path: 3.1) with `seed_base(LH_SEED + 29, k)`; assert the existing `SEED_SPAN`. Evaluate roots in sample order and continuations in
  action-table order, then sample order. Count every routed decision, including every step-aside, in k. Keep the
  isolation check around the F decision; the global numpy, Python and torch generators are never touched; LH v2's
  non-F path is intact. Up to the first F decision both arms see the same `k` (code facts Q4).

### 3.6 Scoring boards (Sol r1 B1, verbatim, with Opus r1 B1's area rule)
On the hidden path (the plain path: 3.1), construct every root and descendant board from the permitted public scoring
state and that sample. Build fresh card
dicts from canonical public data. Use deterministic synthetic ids for the anonymous hand, discard and deck cards. **(Sol r3 R3-B1, verbatim:)** On both
F paths, assign fresh deterministic synthetic ids to the reconstructed cards. Allocate them consecutively from the live
snapshot's `sim.next_sort_id` in the board's canonical reconstruction order. Keep each id with its card as it moves
between areas in simulated descendants. Before importing any F preview snapshot, set that snapshot's `sim.next_sort_id`
to the first id after the allocated range. Check that all imported card ids are unique and below that counter. Use the
live counter only as the allocation start and leave the live game untouched. Keep
the public hand slot and forced flag and set stand-in hand cards face up. Keep each card exactly once. Use the sampled
draw pile and sampled out-of-draw cards in their respective areas. At a descendant, move simulated removals out of the
draw pile and remove hypothetical draws from it. Preserve the known draw count at the root and the modelled draw count
thereafter. The existing swap route may be used only with a node snapshot prepared to give these exact areas. Use the
independent RNG dict route. The live game is a clone source only and is replaced before scoring. Candidate helpers,
decision seeds and logs receive only the scrubbed public inputs and sampled state. A stand-in for public key K is the
same dict whichever member of Π carries K (the canonical reconstruction of K). No board carries a Π member's own
pairing of sort id and identity.

### 3.7 Logging and identity
- LHF writes an `lh_log` row at every F decision it plays (`changed` 0 or 1) with extra keys from its `note()`: `lhf` 1,
  `path` (hidden / plain), `n_face_down`, `pool_size`, `m_size`, `n_cand`, `seeds`, `guard_mark`, `guard_order`,
  `v_gap` (best minus second-best mean value, descriptive). Step-asides at F blinds are written into the same treatment
  LH stream with an explicit row kind `lhf_aside` and the reason, so they survive checkpointing and merging; the checker
  separates them from decisions. LH v2's `DECISION_COLUMNS`, `counts` keys and per-game `lh_*` fields are unchanged.
- The play loop independently compares each F row's face-down count with the pre-action hand and M's count with the
  live discard membership, and fails before writing a game as complete on disagreement. No hidden card identity enters
  any log or checker stream.
- **Identity:** the treatment's identity is the control's plus one block `lhf` = {version 1, S 8, pool
  "remaining_view_v1", mark_constraint "guarded", order_channel "guarded", streams 29, continuation draws 1 (hidden path; the plain path uses the wrapped `look`, draws 8, depth 2), the sha256 of the LHF module's source bytes}. No existing identity covers LH's source (code facts Surprise 6);
  the module hash is the binding.

## 4. Honesty tests (part of the minimum tests; any failure blocks the smoke)
- **H1 Invariance (both seats).** Fixtures in each of the four bosses: M non-empty, disabled, Mark with and without
  Pareidolia, The House's all-face-down hand. Keep the public view, Mark constraints, guard state and network proposal
  fixed and change the hidden state by: (a) exchanging hidden identities among eligible hand, deck and marked discard
  places (an incoming hand key within its run interval when the order guard is active); (b) permuting the deck; (c)
  relabelling Π's opaque ids by a bijection consistent with M. Require byte-identical public inputs, sampled boards,
  action and decision row with timing stripped.
- **H2 Provenance.** Capture the scorer inputs on the root and descendants. Require canonical keys, synthetic ids and
  the assigned identities in each anonymous area, with correct counts and unique cards. Every card dict is a face-up
  card's own scrubbed dict or a stand-in from the factory (by object identity). Check the dict route and verify the
  scorer sees no raw hidden card object, live hidden identity-to-slot binding or live pile order. A sampled key may coincide with the true key. **(Sol r3 R3-B1, verbatim:)** On both F paths, import a root and a
  descendant through the real dict scorer with at least one synthetic id at or above the live `sim.next_sort_id`.
  Require successful import and a preview counter above the largest imported id. Verify that the live counter is
  unchanged. Also (Opus r3): a depth-two node where a card drawn at the first level is discarded or played at the next.
- **H3 Pool.** Membership and memory after a face-down draw, face-down discard, face-up discard, revealed play,
  removal, disable and new blind; a network-chosen discard; a valid F decision with no hidden hand slot but anonymous
  discards present; the consumable cases of 3.2.
- **H4 Mark.** With and without Pareidolia, a hand changed by a consumable, a sale of Pareidolia (guard drops). The
  public action, its candidate values and the next RNG stream are identical under the hidden permutations of H1.
- **H5 Order.** Scripted hands with face-down runs between face-up cards: every sample's hand is in descending key
  order; equal keys at run ends; the guard drops after a consumable. **(Sol r2 R2-B1, verbatim:)** H5 includes two runs
  that compete for one endpoint key, an actually infeasible input, and an unsorted DNA insertion with zero sorting
  draws. Across all fixture sample streams the feasible hand must complete, and the DNA insertion must drop only the
  order guard. Also (Opus r2 N1): a face-down slot between a face-up 3 and a face-up Stone and one below that Stone,
  with one Stone left in Π, is always filled; the matching test agrees with brute force on random small instances with
  repeated keys.
- **T1 Non-F identity (Sol r2 R2-B2, verbatim).** No F path calls `_check_draws`. T1 compares LH v2 and LHF's
  actions, k, logs and draw diagnostics on common non-F decisions. Compare entire draw counters on a game with no F
  decisions. In a game that routes F decisions, apply the three draw-counter exclusions in §5. Compare the plain-path
  choice with LH v2's procedure on the same canonical fixture and run H1 with deck order and opaque ids varied on the
  plain path. LH v2's own tests stay green unchanged.

## 5. Eligibility, divergence, exposure, comparisons
- **Eligible pair:** the reference control game has a Boss blind row at ante 4-7 whose key is in `GATED_BOSSES`
  (disabled included), from the control's `blinds` stream (game-state `slot`, `ante`, `blind_key`).
- **Divergence:** the treatment's first F `lh_log` row with `lhf == 1` and `changed == 1` (pre-action step S*).
- **Prefix identity (Sol r1 B4, verbatim).** Locate S* in the treatment's F decision log. Require that the log's target
  matches a masked-in action and that its changed flag matches the network and chosen table entries. Compare non-F LH,
  AO and RR action rows with pre-action step < S*, and hand score rows with post-action step <= S*. Compare completed
  earlier blind rows and the divergence blind's entry fields. Compare RR acquisitions at step < S* and retention updates
  only when their own recorded step is < S*. Strip the final progress field from that prefix. **(Sol r2 R2-B4, verbatim:)** Compare ordered shop and pack events through the divergence Boss's ante
  inclusive. Under the progression gate these shops precede the Boss, and its cash-out shop belongs to the next ante.
  For new Round 29 games record a pre-action step on hand events in both arms, using the same engine-step count as LH.
  In Stage B compare hand events with step < S*. For smoke and Stage A compare the complete archived hand-event prefix
  through Boss entry using earlier antes and the same ante's non-Boss records. For the divergence Boss itself compare
  treatment hand events with step < S* against the same-length leading sequence of archived Boss hand events. Strip the new step field for archive comparisons (including section 7's end-to-end comparisons against archived games:
  the smoke skip pairs, the Stage A control rerun and the Stage A skip check). Report the archive check as an ordered partial check for that Boss, since
  the old rows lack step. For no-change games compare the entire stream under the same schema normalization. Require a
  matched first-F entry on both arms before computing Δ1. Compare entry fields and the shop and hand-event prefix
  through that entry even if S* is in a later blind. Test an Ante 6 shop mismatch before an Ante 6 F Boss, a Boss hand
  event before S*, and one after S* in a fresh control. For no-change games, compare the full shared game after stripping the named timing fields, F-only log
  rows, the four LH fields `lh_decisions`, `lh_replaced`, `lh_face_down`, `lh_stepped_aside` and the three
  draw-diagnostic fields `lh_draw_checked`, `lh_draw_back` and `lh_draw_front`. Keep `lh_changed` in the comparison.
  Test a cut after a common play and before the next action, and an RR buy retained until after the cut.
- **Exposed pair:** at least one changed F decision. Exposure feeds S1 and the HELPS gate.
- **First-F-fight exact pair:** both arms start the pair's first F fight from the same state.
- **Δ1 (Sol r1 B6, verbatim).** Let Y_d be the sum of paired loss-indicator differences (treatment minus control) for deal d and m_d its eligible
  copy count. The estimate is sum(Y_d) / sum(m_d). Let U_d = Y_d − Δ1 × m_d. Use a 95% half-width of 1.96 ×
  sqrt(n × var(U_d, ddof=1)) / sum(m_d), with all n deals included. Apply the same definition in Stage A and Stage B.
  Use unrounded values for the stop rules.

## 6. Controls: full controls; the boss list is a diagnostic
- A no-play boss list matched all 3,785 recorded (deal, ante) Boss pairs on 966000-966599 (engine facts C9). It is not
  proved for these agents: SkipBlind (a Boss Tag rerolls the boss) and redeeming Hieroglyph or Petroglyph (ante -1) are
  legal for the network (engine facts C8; 0 occurrences in 2,425 played games). Masking them would change both arms'
  recipe. So **every control game is played** (both seats r1, Q4).
- **(Sol r1 B6, verbatim.)** Compute the no-play list as a diagnostic. It supplies no admission, eligibility or zero
  fill. A boss-key mismatch alone is report-only. Independently check the actual blind sequence against the complete
  Small/Big/Boss progression from Ante 1 and check for an ante decrease or glyph redemption. A skip, a glyph
  redemption, or invalid game accounting fails the evidence gate for the stage. Keep the control mask and every
  attempted pair. Do not drop the affected pair or replace the deal.

## 7. Smoke and Stage A (spent deals; descriptive, sizing and stop)
**Smoke (Mac and Linux, at the final code, once).** Reference: the Round 27 Stage A world (964000-965249), played
LH2RR78AOa4 games only (the 1,148 eligible-at-Ante-7 pairs and the 30 skip pairs of `archive/round27/from_mac/
stageA_treatment`; shop25-era fills are not used). Initial list: among those played games that are LHF-eligible, rank by
`sha256("r29smoke:<copy>:<deal>")` (ASCII, copy as decimal 1-3, deal as a decimal integer), first 7 / 7 / 6 for copies
1 / 2 / 3; plus 4 skip pairs, the first by `sha256("r29smokeskip:<copy>:<deal>")` among the 30 played Round 27 skip
pairs that are LHF-ineligible. The treatment plays them on the Mac and on Linux through the production list route
(strict manifest, list finalization, compressed read-back, an empty-copy list case). Gates: prefix identity against the
reference; the skip pairs equal end to end; Mac and Linux treatment outs equal on every stream with timing removed (the
Linux-Mac identity check of the LHF path); the live H2 check under a debug flag that is off in production. **Coverage:**
a scored hidden-path decision at each of the four bosses and one with M non-empty. If missing, one ranked extension (the
next 20 by the same hash, same copy split); if still missing, stop for diagnosis. Measures (for repricing only):
seconds, Scorer builds and |C| per F decision and per game, by machine.

**Stage A population.** The 697 eligible pairs of the Round 27 Stage B world (966000-966599): 310 have a played
LH2RR78AOa4 game as reference, 387 a Round 27 control fill (an LH2RRAOa4 game equal to the RR78 game by Round 27's
validated zero-fill rule). Committed as `round29/stageA/pairs.tsv` (the checker asserts equality). Every other pair has
difference 0 by construction and is filled. **Why spent deals are acceptable:** Stage A sizes Stage B, checks exposure,
honesty and harm; it is never verdict evidence.
- **Archive pin and checks (Sol r1 B4, verbatim).** Pin both arms of all twelve Round 27 Stage B chunks and the Round 27
  final readout and fill provenance, with exact file hashes. Rebuild the complete 1,800-pair RR78 world using its
  validated played treatment where present and the Round 27 control only where Round 27 validated a structural fill.
  Require that every pair is covered once and validate identities using the source arm of each record. Use the rebuilt
  world to determine eligibility and to compare with smoke and Stage A where it supplies the reference. Pin the corresponding Round 27 Stage A input records used for smoke before launch and reconstruct that reference
  world under Round 27's rules (the selected smoke references are all played RR78 games, so shop25-era fill pins are not
  on the smoke's comparison path; Sol r2 should-fix). All three copies use the full model hashes, recorded gameplay identity, thresholds and
  pinned platform wheels. For new outs require exact manifests, dependencies and arm/copy/deal sets. Check RR78
  accounting, termination, all required streams, prefix identity and both check samples.
- **Two check samples (rule fixed now):** *control rerun* 36 pairs: per copy, rank all 600 pairs by
  `sha256("r29rerunA:<copy>:<deal>")`, take the first 6 eligible and the first 6 ineligible with reference blinds >= 12;
  rerun as LH2RR78AOa4 at the build head and compare end to end with the reference (timing removed; a fill reference is
  compared under Round 27's equality rules, identity block and arm label excepted). *Skip check* 30 pairs: ineligible
  pairs whose reference ended at 15+ blinds, first 10 per copy by `sha256("r29skipA:<copy>:<deal>")`; the treatment must
  equal the reference end to end.
- **Machine and cost:** Mac (idle and on AC), W = 12: 697 x (98 + Δ) worker-s + 66 x about 100, x 1.10 / 12. Δ is the
  LHF extra per F pair: about 22 s at LH v2's cost per decision, up to about 100-130 s if |C| grows as the Opus seat's
  synthetic proxy suggests (2-7x without the order channel, about 3.4x with it). That upper end priced 8 draws inside
  each candidate's continuation; with the frozen 1 draw it is likely lower (inferred). The smoke reprices it. **About 2.3-4.5 h.** Linux runs the
  checker.
- **Evidence gates (any failure: INVALID EVIDENCE, no Stage B, diagnosis to the council):** completeness (the expected
  (copy, deal, arm) set rebuilt from the pinned archive and the hash rules; each game once); pins and code binding as
  Round 27 gate 2 plus the `lhf` block and module hash; prefix identity (section 5) on every played pair; the two check
  samples identical; accounting as Round 27 gate 7 and section 6 (blinds from blind rows = runs row, every win has 24,
  complete blind progression, no ante decrease, no skip, no glyph redemption); the honesty counters of 3.7. The Round 27 RR and blind accounting are kept; the
  treatment's LH scope check is adapted (Sol r2 should-fix): the existing `lh_scope_failures` rejects every face-down
  decision, so `lhf_aside` rows are excluded from scored-row counts, the remaining rows reconcile to `lh_decisions`,
  `lh_replaced` and `lh_changed`, and the F counts are checked against the live assertions.
- **Measures (descriptive, computed once when Stage A is complete):** D_A = per deal the mean over three copies of
  (treatment - reference) blinds, zero-filled, mean and 95% interval (1.96 x sd ddof 1 / sqrt(600)), per copy; Δ1
  (section 5); exposed pairs per copy; F loss share by ante and boss per arm; wins gained and lost; seconds, Scorer
  builds, |C| and `v_gap` per F decision; guard drops by boss.
- **Stop rules (valid evidence; every one that fires is reported; any one stops Round 29 before Stage B with a
  descriptive spent-deal result and the baseline unchanged):**
  - S1 *Exposure:* fewer than 50% of the 697 pairs exposed, or a copy below 40% of its eligible pairs.
  - S2 *Harm:* the upper end of D_A's interval below 0 (implied by S4; kept as a separate harm label).
  - S3 *Mechanism:* Δ1's point estimate above -0.015.
  - S4 *Futility:* the upper end of D_A's interval below +0.03 (half the sizing target).
  - S5 *Too costly (Sol r1 B6, verbatim):* stop if N exceeds 2,500 or N × (3 × c + e × t + q × u) × 1.42 / (12 × 3600)
    exceeds 40 Mac-equivalent hours. Here c is the mean worker-seconds across the 1,800 archived Mac reference games, t
    is the measured Stage A Mac mean for eligible LHF pairs and u is its measured mean for skip games. Use e = 697 / 600
    and q = 0.10 times the count of Stage A reference pairs that are ineligible and end at 15+ blinds, divided by 600.
    The 1.42 factor is the observed matching chunk-pipeline overhead. c, t and u use the per-game checkpoint `seconds`
    (not a merged job's elapsed time divided by rows). Print all inputs and measures in the sizing
    record. Use the smoke's timings for the pre-pilot estimate.

## 8. Stage B: confirmation on fresh deals
- **Block:** fresh deals **980000-982499** reserved for Round 29 (no game on either machine: campaign log, handoff,
  committed text on every branch, `data/`, and the `seed_offset` of every `results.json` under Linux and Mac `jobs/`,
  `archive/` and Mac `~/jru` checked 21 Nov; a dated freeze-time rescan covering compressed results and partial
  checkpoints is logged at freeze). The first N are played.
- **Arms and pairs:** the control LH2RR78AOa4 plays every (copy, deal). The treatment LHF2RR78AOa4 plays every eligible
  pair (section 5) and a skip-check sample: ineligible pairs whose control ended at 15+ blinds and
  `int(sha256("r29skipB:<copy>:<deal>"), 16) % 10 == 0` (about 9 games per 100 deals). All other pairs are filled with
  difference 0.
- **Checker inputs:** the raw checkpoint or merged JSON streams (they keep hand-event steps and LHF row fields; the
  fixed CSV headers omit them).
- **Lists:** after a chunk's control job ends, `round29_check.py lists-b` validates it and only then derives the
  treatment list; its sha256 goes into the chunk's manifest row, committed from the Linux notes checkout (never a job
  copy) before the treatment job. At readout the checker rebuilds the expected set from every chunk's controls and
  requires an exact match with the parsed lists and the games played.
- **Primary P = LHF2RR78AOa4 - LH2RR78AOa4**, mean blinds beaten, deal-paired: per deal the mean over three copies of
  the zero-filled arm difference; P the mean over N deals; 95% half-width 1.96 x sd (ddof 1) / sqrt(N). The readout
  prints the actual sd, non-zero deal differences, and planned vs achieved half-width.
- **Sizing (fixed before Stage A data):** s_A = sd (ddof 1) of D_A's 600 per-deal values; s_plan = 1.10 x s_A;
  **N = ceil(7.85 x s_plan² / 0.06²)**, rounded up to a multiple of 50, minimum 600: nominal 80% power for a two-sided
  5% normal test at +0.06 with the assumed sd. For scale: s_A = 0.77 (inferred, data facts Q5d) gives N = 1,600; the
  measured shop20 value 1.109 gives N = 3,250 (S5 stops). N and its projected hours go into a logged sizing record
  before any Stage B game. N <= 1,800: launch after the record. 1,800 < N <= 2,500: the council confirms the computed N
  or cancels; it never picks a smaller N.
- **Evidence gates:** as Stage A, with each chunk's own control instead of the reference; skip-check pairs identical;
  each chunk counts only when both its jobs are complete and checked, ran on one machine with that machine's pinned
  wheel and the frozen build head.
- **Verdict, in this order (strict inequalities):**
  1. Any gate failure: INVALID EVIDENCE.
  2. P, its interval and per-copy differences are always reported, with exposed pairs per copy.
  3. **HURTS** = upper end below 0.
  4. **HELPS** = lower end above 0 **and** every copy has at least `ceil(0.5 x e_min x N / 600)` exposed pairs (e_min =
     the lowest copy's Stage A exposed pairs), frozen in the sizing record. A positive interval without it is
     INSUFFICIENT EXPOSURE: no promotion, diagnosis to the council.
  5. Otherwise NO MEASURED READING (NMR).
- **Secondaries (declared now, descriptive):** paired win-rate difference with interval, wins gained and lost per copy;
  Δ1 and F loss share by ante and boss; first-F-fight outcome by boss; LHF step-asides by reason and guard drops; the
  boss-list agreement count (section 6); seconds per game; the Obelisk line (standing rule).
- **Routes (fixed before data):** HELPS: LHF2RR78AOa4 is the next baseline; a descriptive 300-seed panel row on
  100000-100299 (Mac, about 3-4 h with LHF's time). HURTS, or NMR with the upper end below +0.06: the baseline stays
  LH2RR78AOa4 and the next lever goes to a choice-of-lever council. NMR otherwise: recorded, not rerun without a new
  reason. INVALID EVIDENCE or INSUFFICIENT EXPOSURE: no route; diagnosis to the council.
- **Deadline (Sol r1 B6, verbatim).** At seven days from the first Stage B launch, if the full stage is incomplete,
  report checked counts only and pause further launches. The council may close the stage as incomplete or approve a
  dated extension for the original N and rules. The readout requires all scheduled pairs and gates. An invalid or
  incomplete stage issues no promotion or panel admission.
- **No interim looks:** per-chunk checks report validity only; the runner's end summary on Round 29 routes prints
  counts and timing only.

## 9. Machines, chunks, monitoring
- **Mac first** (owner, 21 Nov: idle and on charge). Before each Mac launch `ssh mac uptime`, no project job running,
  `pmset -g batt` on AC (logged). On battery: ask the owner and start the 5-minute timer; without a yes, move a whole
  unstarted chunk to Linux and log the reassignment; a partial chunk stays on its original machine and waits for AC.
  `scripts/machine.py` printed before each launch on each machine.
- **Linux by chunk:** after the smoke's Linux-Mac identity gate passes, Linux takes every fifth Stage B chunk (index =
  4 mod 5). Elapsed time is about `max(Mac share, Linux share x 2.70 x 12 / 8)` before chunk rounding and pauses; the
  80/20 split puts Linux at about 0.81 of the Mac's elapsed time. One machine per chunk (both arms). The schedule
  `round29/chunks.tsv` is committed before the first launch; a reassignment is a dated amendment.
- **Chunks:** 50 deals from 980000 upward. Mac dispatcher under `caffeinate -i` with a per-job power gate and markers
  (Round 27's `stageB_mac.sh` pattern); Linux committer unit pulls each Mac control, derives and commits the list from
  the notes checkout, writes the receipt, runs the validity check; Linux chunks run as systemd user units. Every script
  creates its own output folders.
- **Wake:** a heartbeat (T3 scheduled task bound to this thread, about 2 h, armed before the first long unit and
  logged) plus a background until-loop on the marker files.

## 10. Deal permissions (frozen)
| Deals | Arms | Launch flag | Notes |
|---|---|---|---|
| 964000-965249 (smoke pairs only) | LHF2RR78AOa4 | `--round29-production smoke` + the committed smoke list | passes the shop25 / Round 27 block refusals only this way |
| 966000-966599 | LHF2RR78AOa4 (Stage A list), LH2RR78AOa4 (rerun list) | `--round29-production A` + the committed lists | as above |
| 980000-982499 | LH2RR78AOa4, LHF2RR78AOa4 only | `--round29-production B` + the sizing record + the chunk's control or treatment list | every other arm refused; these two refused there without the flag; only the first N deals |
| 100000-100299 | LHF2RR78AOa4 | strict head manifest + the HELPS receipt | only after a logged Stage B HELPS verdict |
| everything else | LHF2RR78AOa4 refused | | the control's ordinary use is unchanged |
`--round29-production` is mutually exclusive with the Round 27, Round 28 and shop25 production flags. Older guards are
unchanged; `ROUND28_RESERVED` stays as is (Round 29 does not use 976200-979999).

**Admission and receipts (Sol r1 B5, verbatim).** Reserve 980000–982499 in the handoff at freeze and in the CLI and
worker before gameplay. All Round 29 routes use `--round29-head` and the strict manifest. The panel precheck verifies the
committed list and gate-artifact hashes, the admitted arm/copy/deal set and the logged build head before passing the
verified admission to each worker. Worker start checks the named copy, arm and deal. A verified smoke or A admission
bypasses only the corresponding shop25 and Round 27 block refusals for those exact games. Reject other rounds' route
flags and pre-set admission state.

Stage A requires the passed smoke receipt. Every Stage B job requires the passed Stage A sizing record bound to the
build, with all S rules clear, a valid N and the approved chunk schedule. For N > 1,800 require the council's logged
approval of that exact N. The control list contains all three copies on the exact 50-deal chunk. The treatment list
requires a passed control receipt bound to the chunk, control output, machine, wheel, head, sizing record and treatment
list hash. An independently rebuilt empty list completes the chunk after control validation. Launch zero treatment
games for it. A copy with zero listed games gets no job. The panel route requires a final HELPS checker receipt bound to
the completed Stage B readout and build. Export it only after the panel output passes the panel validity gate.

**Finalization.** Extend the verified finalizer for list outputs. Require the expected pairs from the pinned manifest
and verified list to equal the results and checkpoint pairs exactly. Check the stored list hash. Preserve the existing
contiguous-range path. Compare pair multiplicity as well as membership. Exercise list finalization and
compressed read-back in the smoke, including an empty copy list (a nonempty smoke list with an empty copy entry, or a
fixture). Exercise the panel receipt on both launch and `--record-from` export.
Test that a missing or stopped sizing record, wrong arm or copy, stale chunk receipt and non-HELPS verdict all refuse
before games.

## 11. Build, review, tests
- **Where:** branch `round29` (this worktree), merged into jackdaw-rust-upgrade by a plain merge after tests. shop26 is
  not running; the edits to `rust_scripted_shop.py` and `rust_shop_panel.py` change shop26's code identity, so its
  Stage C must pin the code it rebuilds with (handoff). Notes and log rows are committed from a detached notes checkout
  (`~/.t3/worktrees/balatro_rl/round29-notes`) while the build child commits code.
- **Files:** new `scripts/lhf_rule.py` (the LHF player: wraps a `LookaheadHandV2Var`, builds the public view, Π and the
  samples, boards, values, logs; imported only when the arm has `lhf`); `scripts/rust_scripted_shop.py` (ARMS entry
  `LHF2RR78AOa4` = LH2RR78AOa4's entry plus `lhf=True`; player choice; the M and guard hooks in the play loop, active for
  `lhf` arms only; the 3.7 live count checks; `lh_config` branch adding the `lhf` block; the permission checks);
  `scripts/rust_shop_panel.py` (Round 29 route tested before the Round 27 route at `:752-756`, `--round29-head`, strict
  manifest, admission and receipts, end summary counts and timing only); `scripts/finalize_panel.py` (list outputs);
  `scripts/boss_list.py` (the no-play boss list from `engine_probe.py`, both methods); `scripts/round29_check.py`;
  `tests/test_round29.py`.
- **Baseline integrity (gates before the smoke):** no byte change to `lookahead_hand_rule.py`, `rust_baselines.py`,
  any `V2_SOURCES` file or `native/` (git diff against the freeze head is empty for them; obs v2 digest 7d6e2895..., RR
  digest c0a5989a, RR78 digest 8c0bc928... and the control's `lh` block equal the recorded ones). The Stage A control
  rerun sample proves the control path end to end.
- **Code review:** a fresh Sol reviewer of the build head (read-only), then fix rounds by a fresh Opus child. At most
  three review rounds. **Convergence rule for the last round:** r3 may block only on a defect that would make a smoke,
  Stage A or Stage B result wrong (honesty, identity, prefix, list, accounting, permission); everything else is logged as
  should-fix. The smoke runs once, after the last review round, at the final code.
- **Tests (minimum, `notes/minimum_tests.md` plus):** H1-H5, T1 and the 3.4 rule tests; the M and guard hooks (reset
  per blind, network discards counted, inert for every non-`lhf` arm); the permission table and the admission/receipt
  refusals row by row at the CLI and in a worker; list finalization; the identity block and module hash; `boss_list`
  against the recorded Boss rows of 966000-966599 (fixture); checker fixtures (divergence at the first changed F row,
  the prefix cut after a common play and before the next action, an RR buy retained past the cut, eligibility from F
  Boss rows incl. a disabled one, zero fill with the stripped fields, a missing or extra pair, a prefix mismatch, a
  skip-check mismatch, a skip or ante decrease, an empty copy list). Existing: `tests/test_shop09_lh.py`,
  `test_shop20_arms.py`, `test_shop07_lh.py`, `test_shop11.py`, `test_round27.py`, `test_round28.py`, `test_shop25.py`,
  `test_shop26.py::test_code_files_cover_a_played_game`, once.

## 12. Cost, disk, risks
- **Cost (Mac-equivalent, W = 12, wall factors 1.11-1.42):** per 100 deals, 300 control games x 93.9 worker-s + about
  123 treatment games x (97.6 + Δ) + about 9 skip games x 100. At Δ = 22-130 s: about 67-115 min per 100 deals (the upper end priced 8 continuation draws; the frozen rule uses 1,
  so it is likely lower).
  N = 1,600: about 18-31 Mac h (about 0.8 of that with Linux's chunks); N = 2,500: about 28-48 Mac h, so S5's 40-hour
  cap can fire below the 2,500-deal cap. Smoke about 0.3-0.5 h Mac and 1-1.5 h Linux; Stage A about 2.3-4.5 h.
  Repriced from the smoke and then from Stage A (S5). A proved screen would have saved about a quarter (hypothetical).
- **Disk:** job copies about 0.1 GB of code and 22 MB of models each; outs about 0.5 MB per game: smoke 0.05 GB,
  Stage A about 0.4 GB, Stage B up to about 6,900 games at N = 1,600 (3.5 GB; 5.4 GB at 2,500). Close-out per protocol
  step 7.
- **Risks:** honesty (H1-H5, the live H2 smoke check, the 3.7 count checks); cost per F decision (smoke and S5);
  variance (s_A sets N; S5); marginal saves (Δ1, S3); selection noise in V (`v_gap` reported); The Wheel's stream after
  divergence (expected after S*); Mac availability (chunks keep partial work; Linux chunks continue).

## 13. What this round does not do
No change to R, RR, RR78, AO, LH v2 outside gate F, the network, the observation or the wrapper masks; no training; no
reward. No Amber Acorn play (gate J stays), no joker side channels, no boss-aware scoring, no deal screen as a design
input. The 300-seed panel is descriptive only.

## 14. Questions for the council (r3)
None open. Round 2 settled Q2 (hand order used under the guard: both seats accept), Q6 (the three hidden-path streams:
both accept; the plain path fixed by Sol r2 R2-B2) and Q7 (the Mark history guard with fail-closed only on infeasible
public constraints: both accept). Round 3 checks that the r2 blocking items are resolved as written.

## 15. Council r1 (21 Nov 2026) and changes in r2
Sol r1 DISAGREE (`advisor/round29_plan_sol_r1.md`), 6 blocking, all taken, mostly verbatim: B1 anonymous pool through
scoring (3.2 pool and memory, 3.4 step 1, 3.6, H1-H4); B2 Mark guard (3.3); B3 exact executable candidates, root value,
continuation and streams (3.4 steps 2-5, 3.5); B4 prefix identity and the rebuilt Stage A reference world (5, 7); B5
admission, receipts, list finalization (10, 11); B6 boss list diagnostic with accounting gate, the Δ1 formula, S5's
single cost formula, the deadline (5, 6, 7, 8). Should-fix taken: nominal power wording and the 3,250 example; about 9
skip games per 100 deals; the two-machine elapsed formula and battery fallback by whole unstarted chunk; smoke bounded
to one ranked extension with stated hash encoding; forecast +0.04 to +0.12 and the continuation called a benchmark; the
shop26 code-pin note; the freeze-time rescan.
Opus r1 DISAGREE (`advisor/round29_plan_opus_r1.md`), 4 blocking: B1 samples relabel Π with every card in its area and
D_s of the live length, sort ids hidden (taken, merged with Sol B1); B2 frozen streams (taken, merged with Sol B3); B3
fallback when constraints admit no assignment (resolved by Sol B2's history guard with fail-closed, Q7); B4 use hand
order (taken under the guard, Q2). Should-fix taken: cost repriced to Δ up to 100-130 s, Stage A 2.3-4.5 h, Stage B
67-115 min per 100 deals; the 387 control fills named (7); `lhf_aside` in the treatment LH stream; candidates as exact
table entries (via Sol B3, which replaces the `pick_discard` mapping); `lh_draw_*` counters in T1; `v_gap` reported;
S2 kept as a label; the 86-88% cited. Not taken: should-fix 3 (stale-constraint rule beyond the guard; the guard covers
consumables and Pareidolia), should-fix 4 (M places preferentially face cards under The Mark: the guard already
constrains M places to face keys).
Both seats accepted M (Q1) and full controls (Q4); the coarse fallback is removed (Sol), which Opus did not require.

Council r2 (21 Nov 2026). Sol r2 DISAGREE (`advisor/round29_plan_sol_r2.md`): r1 B3-B6 resolved; 4 blocking, all
applied verbatim: R2-B1 a feasibility-keeping sampler and the DNA order-guard drop (3.3, 3.4 step 1, H5); R2-B2 the plain
path's canonical public snapshot, seeds and board model (3.1, T1); R2-B3 the empty-hand terminal rule (3.4 step 5);
R2-B4 same-ante shops and hand-event steps in the prefix check (5). Should-fix taken: the adapted LH scope check (7),
Δ1 direction, per-game `seconds` in S5, shop25 pins off the smoke path, receipt on launch and `--record-from`,
multiplicity at finalization. Opus r2 DISAGREE (`advisor/round29_plan_opus_r2.md`): r1 B1-B4 resolved; 2 blocking:
N1 the sampler fails on feasible hands (applied, merged with Sol R2-B1; the exact greedy matching test is Opus's), N2
the continuation draw count (applied: a separate `LookaheadV2(1, 1)`, 1 draw). Should-fix taken: the engine sort-key
wording, guard events on every step, `lh_draw_*` wording, synthetic ids disjoint, the Q2 text moved. One tie order
differed (Opus: descending `public_key`; Sol: ascending); Sol's verbatim text is used; either is honest (H1).

Council r3 (21 Nov 2026, last round). Opus r3 AGREE (`advisor/round29_plan_opus_r3.md`): N1, N2, R2-B1..B4 resolved;
6 should-fix, all applied as text (the continuation as a `LookaheadV2` subclass in `lhf_rule.py`, the numpy pick, the
Mark filter in the matching test, hidden-path marks in 3.5-3.7, step stripping in section 7's archive comparisons, the
cost note). Sol r3 DISAGREE (`advisor/round29_plan_sol_r3.md`): all six round-2 items resolved; one new blocking item,
R3-B1 (a preview snapshot needs its own `sim.next_sort_id` above the synthetic ids: checked by this thread at jackdaw
`snapshot.rs:1355-1360`, which rejects `next_sort_id <= max sort id`), with exact text. After 3 rounds the more
conservative option is taken (AGENTS.md, Autonomy): Sol's R3-B1 text is applied verbatim to 3.6 and H2; Opus raised no
objection to anything in it. Sol's should-fix also applied (rank-sort order in the matching, hidden-path wording, the
House sort under the guard, checker inputs from raw streams). **FROZEN 21 Nov 2026** (sha256 in the campaign log row
`freeze`).
