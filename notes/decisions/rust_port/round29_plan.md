# Round 29 plan: LHF, the reference hand player plays the face-down-card boss blinds from public information (fixed shop13c finals, obs v2, no training) — DRAFT r1

Round 29 = LHF, fixed by Round 28's plan section 8 (`round28_plan.md`); no choice-of-lever council. Council notes that
chose and conditioned it: `advisor/next_after_round27_{sol,opus}_r{1,2}.md`. Facts (read these, not this summary):
`round29/facts/code_facts.md` (Python side), `round29/facts/engine_facts.md` (jackdaw, the real game's Lua, boss
selection; probe `engine_probe.py` / `.out`), `round29/facts/data_facts.md` (recorded games; `data_facts.py` / `.out`).
Baseline: **LH2RR78AOa4** (Round 27 HELPS, entry 66; Round 28 B1 not adopted, entry 67). Everything this plan does not
change is as frozen in `round27_plan.md` sections 2-3 and, through it, `shop25_plan.md` sections 3 and 7. Draft by the
Round 29 thread (Opus 5.5, high), 21 Nov 2026. Review: council of Sol (codex gpt-6.2-sol, xhigh, priority) + Opus
(claude-opus-5-5, high); passes when both AGREE with no open objection, at most 3 rounds; after 3 rounds the more
conservative option is taken and logged (AGENTS.md, Autonomy). Nothing is trained, so nothing can enter a reward.

## 0. The blocking conditions and where this plan meets them
| Condition (Sol r2; Round 28 plan section 8; Opus r1/r2) | Where |
|---|---|
| A public unseen pool | Section 3.2: the real game's own "Remaining" deck view (Balatro 1.0.1o), with its source lines |
| No face-down discard identities | Section 3.2 (face-down discards stay in the pool), 3.6 (stand-ins), section 4 tests H1-H4 |
| A proved deal screen or full controls | Section 6: **full controls**; the no-play boss list is a per-game check only |
| Judge one live action across hidden hands, never a per-sample choice | Section 3.4 |
| Opus r1 premise 1: candidates on face-down cards | Section 3.4 (slot actions; candidates from samples, scored on every sample) |
| Opus r1 premise 2: the boss stream in `select.rs` | Engine facts C7-C9; section 6 |
| Opus r1 premise 3: the deck list under gate F is public in the real game | Engine facts A1-A3; section 3.2 |
| Opus r1: LH v1's 8 points are not an honest upper bound | Section 1 (not used as a forecast) |
| The Mark's flip rule constrains the sample | Section 3.3 |

## 1. Question and why it matters for the win rate
**Question.** When the reference hand player LH v2 also plays The Wheel, The House, The Mark and The Fish at Antes 4-7
from public information, instead of stepping aside, do the fixed shop13c finals beat more blinds?

**Why (data facts Q1, Q4; measured on 6,450 baseline games: Round 27 Stage B, Round 27 Stage A world, panel).**
- LH v2 writes 0 decisions in 3,033 face-down boss fights (F fights) at Antes 4-7 (13,378 plays and discards). The
  network plays them alone. At other bosses LH decides every play and discard and changes at least one network choice
  in 86-88% of fights (measured on Round 27 Stage B, Antes 4-7).
- F fights are lost 11.3% / 29.5% / 45.5% / 57.4% at Antes 4 / 5 / 6 / 7, against 4.3% / 15.5% / 31.7% / 38.5% at
  other bosses (The Wall, The Needle and The Water set aside). The House is the worst boss at every ante.
- 2,638 of 6,450 games (41%) meet an F fight at Ante 4 or later; 1.23 such games per deal across three copies. A lost
  first F fight ends the game; a won one is followed by +6.4 / +5.1 / +4.5 / +3.3 more blinds on average (upper bounds
  for a saved fight, which is a marginal one). 65% of lost Ante 4 first F fights reached 0.75 of the target.
- Without LH the F gap is already 7-10 points (the bosses themselves); with LH the gap widens because LH helps
  elsewhere (Opus r1 point 2, reproduced). The difference in gaps is not a causal estimate (Sol r2).

**Forecast (heuristic, not a bound).** A 3-6 point cut in the first-F-fight loss share, at about +3.5 to +5 blinds per
saved game, gives about +0.04 to +0.10 blinds per deal (1.23 F games per deal / 3 copies). LH v1's old 8-point drop is
not used: it read the draw pile from a leaky view on older copies and compares different reached fights (Sol r2).
This plan sizes for **+0.06 blinds** (section 8). Wins are a declared descriptive secondary.

## 2. Design
- **Agents:** shop13c_s1-s3 finals (+ov2), sha256 164f0d2c / e0a25f7e / 68de30e4, greedy, as Round 27 section 2.
- **One change:** LH's behaviour at gate F (section 3). R, RR, RR78, AO v1, LH v2 everywhere else, the network and the
  wrapper are unchanged.
- **Arms:** control **LH2RR78AOa4** (Round 27's treatment, byte-identical code path); treatment **LHF2RR78AOa4**.
- **Order:** this draft -> council (Sol + Opus) -> freeze (sha256 + commit in a log row) -> build on branch `round29`
  (section 11) -> code review (fresh Sol, convergence rule, section 11) -> minimum tests -> smoke (Mac and Linux,
  section 7) -> Stage A (Mac, spent deals, section 7) -> stop rules and sizing record -> Stage B (Mac, Linux by chunk,
  fresh deals, section 8) -> verdict -> result council -> write-up and close-out.

## 3. Rule LHF (to FREEZE)
### 3.1 Scope and routing
- LHF uses LH v2's routing unchanged: `routed()` (ante in [4, 8] and the network chose PlayHand or Discard). At every
  routed decision where LH v2 would decide, LHF calls LH v2 itself (same object path, same `k`), so non-F decisions are
  byte-identical (test T1).
- **Where LHF differs:** a routed decision in a Boss blind whose key is in `GATED_BOSSES` (bl_wheel, bl_house, bl_mark,
  bl_fish) at ante 4-7, disabled or not, where LH v2 returns `gate_f`. There LHF decides from the public view of 3.2
  instead of stepping aside, unless gate J is on (Amber Acorn cannot be in the same blind; kept for safety) or
  `scores_allowed` is false (the F tally rule: a face-down hand card with Steel Joker, Stone Joker or Driver's License;
  code facts Surprise 7). Then it steps aside as today, the network plays, and the reason is logged (3.7).
- Ante 8 has only showdown bosses (engine facts C7), so "ante 4-7" is all of LH's F scope.

### 3.2 The public view and the unseen pool (the honesty contract)
**Source of "public".** In Balatro 1.0.1o (vanilla Lua unpacked from the owner's `Balatro.exe`, sha256 0d75fe16...;
engine facts A1-A3): a card drawn into the hand face down gets `ability.wheel_flipped = true`
(`cardarea.lua:41-43`, all four bosses alike via `Blind:stay_flipped`). The flag is cleared only when the card flips
face up (`card.lua:4118-4119`: playing it, the disable flip), by `Blind:disable` for every card (`blind.lua:364-373`),
and at `new_round` (`state_events.lua:307-309`). A discard does not clear it (`cardarea.lua:38`: no flip into a discard
area). The deck preview and the View Deck "Remaining" tab, offered during the hand, count a card as unseen when
`card.area == G.deck or card.ability.wheel_flipped` (`UI_definitions.lua:513`, `3264`, `3295`), and say how many are
flagged. Pile order is never shown. The discard pile has no view. Checked by this thread at `cardarea.lua:30-50` and
`card.lua:4108-4125` of the vanilla extract.

**The pool LHF uses, Π (a multiset of public card keys):**
```
Π = Deck (draw pile)  ⊎  { c in Hand : face down }  ⊎  { c in Discard : c ∈ M }
M = sort ids of hand cards that were face down at the moment they were discarded, in this blind
If the blind is disabled (Chicot, Luchador): Π = Deck, M is ignored.
```
- This is the multiset the real "Remaining" view shows, card for card (engine facts A3). It contains the face-down
  hand cards' and face-down discards' identities only as anonymous members of Π, never attached to a slot.
- **M is public memory.** The player knows which of the cards they selected were face down. jackdaw keeps no
  `wheel_flipped` flag and writes discards face up (`area.rs:844-851`, `snapshot.rs:740-748`), so one snapshot cannot
  give M (engine facts B6). M is kept by the play loop for the LHF arm only: at every Discard step in an F blind,
  whoever chose it (LHF or the network), it adds the sort ids of the selected hand cards whose `facing` is `back` just
  before the step. It is cleared at each blind start. A card in M never returns to the hand within the blind. This
  departs from shop09's stateless-gate decision (`shop09_plan.md` section 10, decision 1) by exactly this one set;
  **the council is asked to accept it explicitly (Q1).**
- **Fallback, taken by rule if the council does not accept M:** the stateless pool Π_coarse = Deck ⊎ face-down Hand ⊎
  the whole Discard pile (engine facts B6, "P-coarse"). It is a superset of Π (it withholds the face-up discards the
  real player sees greyed) and needs no memory.
- **Never used:** the draw pile plus face-down hand alone (it excludes face-down discards by identity: Sol r2's leak);
  pile order; any field of a face-down hand card other than its slot and `facing`; any discard identity outside Π.

**The rest of the public view** is what LH v2 reads today (code facts Q2): face-up hand cards scrubbed as
`player_view_v2` scrubs them, jokers and consumables (face up: gate J is off), need, hands and discards left, the forced
card, the legal plays and discards from the action table and the agent's mask. Face-down hand cards appear only as
slots marked unknown.

### 3.3 Other public channels
- **The Mark (used).** While The Mark is active and no Pareidolia is held, a card stays face down exactly when it is a
  face card (`card:is_face(true)`: J, Q, K by base id, never a Stone; engine facts A4, `blind.rs:454`). So under that
  condition each face-down hand slot is sampled only from the face-card members of Π. With Pareidolia every draw is
  face down and no constraint applies. Both facts are public (the boss is shown, the jokers are face up).
- **Hand order (declined).** Every draw re-sorts the hand by true rank, face-down cards included, in the real game and
  in jackdaw (engine facts Surprise 2), so a face-down card's slot bounds its rank. LHF does not use it: slots are
  exchangeable in its sampling. Declining a public channel is honest (less informed). The network already sees slot
  positions (code facts Q5) and keeps doing so.
- **Joker side channels** (Mail-In Rebate, Castle, Baron and the like, engine facts A3 last bullet): not used.

### 3.4 The decision rule at an F decision
LH v2 at a non-F decision (code facts Q3): one Scorer over all legal plays gives the best play b and its score s; play b
if s >= need or no discard is left; otherwise compare "play b" with each keep set (discard the rest), each valued by a
depth-1 search averaged over DRAWS = 8 hypothetical draws, and take the best. LHF keeps this structure and replaces the
known hand with S = 8 joint samples:
1. **Samples.** From a generator seeded by `(LH_SEED, k, 29)` (a stream LH v2 never uses), draw S = 8 determinizations.
   Sample s assigns identities to the face-down slots by uniform sampling without replacement from Π (3.3's Mark
   constraint applied first); Π minus the assigned cards is its hypothetical draw pile D_s (a multiset; sorted by the
   public key). The same S samples serve every candidate (common random numbers).
2. **Candidate set C (fixed before any value is compared).** Actions are action-table entries, that is, sets of hand
   slots. C = the union over s of LH v2's own candidates on sample s: its best play b_s and the keep sets
   `keep_sets_v2` builds on sample s's hand. Duplicates are merged; C is ordered by action-table index.
   Sampling to *generate* candidates is honest because every candidate is then *judged* on every sample.
3. **Play shortcut, restated over samples.** For each legal play p, σ(p, s) is its score on sample s (one Scorer per
   sample over all legal plays: S builds). If some play has σ(p, s) >= need on every sample, play the one with the
   highest mean σ (ties: lower action-table index). If no discard is left, play the legal play with the highest
   fraction of samples with σ >= need, then the highest mean σ, then the lower index.
4. **Otherwise, values.** For each c in C and each s, v(c, s) = LH v2's depth-1 value of c on sample s, with sample s's
   hand and D_s and **one** draw from D_s taken from sample s's stream (so S x 1 draws per candidate replaces v2's 8
   draws). V(c) = mean over s of v(c, s). Take the c with the highest V; ties: a play before a discard, then the lower
   action-table index.
5. **The House's all-face-down first hand** needs no special case: every slot is unknown, candidates come from the
   samples and are judged on all of them; the tie order above is the frozen public tie-break.
6. **Future draws** inside the search are treated as face up (under The Wheel, Mark and Fish some arrive face down).
   This is a modelling simplification, not a use of hidden information.

### 3.5 Search budget and seeding
- S = 8 is frozen. No wall-clock budget: a search limit, if the smoke shows one is needed, counts Scorer builds and is
  a dated amendment before Stage A (Mac and Linux records must stay identical).
- All LHF randomness comes from generators seeded by `(LH_SEED, k, ...)` inside the decision; the global numpy, Python
  and torch generators are never touched (`isolation_state`, `rust_scripted_shop.py:1364-1376`). `k` still counts every
  routed decision, as in LH v2, so up to the first F decision both arms see the same `k` (code facts Q4).

### 3.6 Stand-ins on the scoring board
Every scoring board built for a sample uses stand-in card dicts made from the sampled public keys, with `facing:
"front"` and the face-down card's sort id and forced flag only. The true dict of a face-down hand card never reaches a
board, a candidate helper or a log (code facts Q3: `rust_score` looks up node cards by sort id in the view's hand and
deck, and `drop_face_down` would otherwise keep a true dict on the board).

### 3.7 Logging and identity
- LHF writes an `lh_log` row at every F decision it plays (`changed` 0 or 1) with its own extra keys added in its
  `note()`: `lhf` 1, `n_face_down`, `pool_size`, `m_size`, `n_cand`, `seeds`. A step-aside at an F blind writes an
  `lhf_aside` row with the reason (gate_j / suppressed). LH v2's `DECISION_COLUMNS`, `counts` keys and per-game `lh_*`
  fields are not changed (code facts Q6).
- **Identity:** the treatment's identity is the control's plus one block `lhf` = {version 1, S 8, pool
  "remaining_view_v1" (or "coarse_v1" under the fallback), mark_constraint true, order_channel false, stream 29, the
  sha256 of the LHF module's source bytes}. Because no existing identity covers LH's source (code facts Surprise 6),
  the module hash is the binding.

## 4. Honesty tests (part of the minimum tests; any failure blocks the smoke)
- **H1 Invariance.** For fixtures in each of the four bosses (incl. one with M non-empty, one disabled, one Mark with and
  without Pareidolia, The House's all-face-down hand): reassign identities among the members of Π at fixed slots
  (swap a face-down hand card with a draw-pile card, with an M discard, and among face-down slots). The public-view
  object is byte-identical and LHF's action and logged row (minus `seconds`) are identical.
- **H2 No true dict.** Instrument the Scorer board builder in a test: no face-down hand card's true dict (identity
  fields) appears on any board, candidate or log row during an F decision.
- **H3 Pool.** Π equals the real game's Remaining multiset on scripted sequences: draw face down, discard face down
  (stays in Π), discard face up (leaves Π), play face down (leaves Π, revealed), disable (Π = Deck), new blind (M empty).
- **H4 Fallback.** Π_coarse passes H1-H2 too (built and tested so the fallback is ready).
- **T1 Non-F identity.** On recorded non-F decisions (fixtures from `tests/test_shop09_lh.py` and a spent-deal game),
  LHF's action, `k` and row equal LH v2's; LH v2's own tests stay green unchanged.

## 5. Eligibility, divergence, exposure, comparisons
- **Eligible pair:** the control game has a Boss blind row at ante 4-7 whose key is in `GATED_BOSSES` (disabled
  included). Only there can LHF act (3.1). Read from the control's `blinds` stream (`slot`, `ante`, `blind_key` from game
  state; engine facts C8).
- **Divergence:** the treatment's first F-blind `lh_log` row with `lhf == 1` and `changed == 1` (step S*). Rows with
  `changed == 0` keep the games identical (`rust_scripted_shop.py:1570-1572`).
- **Prefix identity (checker):** below S*, equal `lh_log` rows outside F blinds, `hands` rows, `blinds` rows before
  that blind plus its entry fields, `ao_log` / `rr_log` / `rr_track` rows with step < S*; `events` and `hand_events` up
  to the divergence ante's start. **No changed F decision:** the whole game equals the control after removing the four
  `lh_*` counters (`lh_decisions`, `lh_replaced`, `lh_face_down`, `lh_stepped_aside`), the F-blind `lh_log` and
  `lhf_aside` rows and timing keys (code facts Q7).
- **Exposed pair:** at least one changed F decision. Exposure feeds S1 and the HELPS gate.
- **First-F-fight exact pair:** both arms start the pair's first F fight from the same state, so its outcome is an exact
  pair in Stage A and Stage B alike.

## 6. Controls: full controls; the deal screen is a check, not a design input
- A no-play boss list exists and matched all 3,785 recorded (deal, ante) Boss pairs on 966000-966599 (engine facts C9).
  It is **not proved** for these agents: SkipBlind (a Boss Tag rerolls the boss) and redeeming Hieroglyph or Petroglyph
  (ante -1) are legal for the network (engine facts C8; 0 occurrences in 2,425 played games, measured). Masking them
  would change both arms' recipe and identity.
- So **every control game is played** (Sol r2's fallback). Stage B costs about 25-30% more than with a screen
  (section 12).
- The boss list is computed for every Stage B deal before its chunk and committed; the checker reports, per game,
  agreement of every Boss row with the list, and asserts the Small/Big/Boss cycle is unbroken and the ante never falls
  in both arms (a skip or a glyph would show there). A mismatch does not invalidate this design; it is reported, and it
  is evidence for or against a future screen.

## 7. Smoke and Stage A (spent deals; descriptive, sizing and stop)
**Smoke (Mac and Linux, at the final code, once).** 20 F pairs from the Round 27 Stage A world (964000-965249,
recorded LH2RR78AOa4 games; not Stage A's population), ranked by `sha256("r29smoke:<copy>:<deal>")` among eligible pairs,
first 7 / 7 / 6 for copies s1 / s2 / s3, plus 4 ineligible pairs (first by `sha256("r29smokeskip:...")`, control ended
at 15+ blinds). The treatment plays them on the Mac and on Linux through the production route (list option, strict
manifest, finalize, read-back). Gates: prefix identity against the recorded control; the 4 skip pairs equal end to end;
Mac and Linux treatment outs equal on every stream (timing removed: the Linux-Mac identity check of the LHF path);
H-test asserts on (an LHF debug flag that is off in production re-checks H2 live). **Coverage required:** at least one
changed decision at each of the four bosses and one with M non-empty; if missing, the next 20 ranked pairs. Measures
(for repricing only): seconds and Scorer builds per F decision and per game, by machine.

**Stage A population.** The 697 eligible pairs of the Round 27 Stage B world (966000-966599, LH2RR78AOa4 recorded on the
Mac at 2342c2b9f; fills equal their control by construction, data facts Definitions), equal to a committed list
`round29/stageA/pairs.tsv` (checker asserts equality). Every other pair has difference 0 by construction and is filled.
**Why spent deals are acceptable:** Stage A sizes Stage B, checks exposure, honesty and harm; it is never verdict
evidence (Round 27 section 4, Round 28 r1 Sol B1).
- **Archive pin:** the recorded inputs (Round 27 Stage B outs in `archive/round27/`) listed with sha256 in
  `round29/stageA/archive_inputs.sha256`, committed before any Stage A game; the checker reads only those.
- **Two check samples (rule fixed now):** *control rerun* 36 pairs: per copy, rank all 600 pairs by
  `sha256("r29rerunA:<copy>:<deal>")`, take the first 6 eligible and the first 6 ineligible with control blinds >= 12;
  rerun as LH2RR78AOa4 at the build head and compare end to end with the record (timing removed). This covers the
  control arm, which a treatment prefix check does not. *Skip check* 30 pairs: ineligible pairs whose control ended at
  15+ blinds, first 10 per copy by `sha256("r29skipA:<copy>:<deal>")`; the treatment must equal the control end to end.
- **Machine and cost:** Mac (idle and on AC, owner rule 21 Nov), W = 12: 697 x about (98 + Δ) worker-s + 66 x about 100,
  x 1.10 / 12, with Δ the LHF extra per F pair from the smoke (about 22 s at LH v2's cost per decision; up to about 60 s
  if sampling costs 2-3x): **about 2.3-3.0 h**. Linux runs the checker.
- **Evidence gates (any failure: INVALID EVIDENCE, no Stage B, diagnosis to the council):** completeness (the
  expected (copy, deal, arm) set rebuilt from the pinned archive and the hash rules; each game once); pins and code
  binding as Round 27 gate 2 (strict head manifest, no dirty tracked gameplay file, scorer overrides refused, the `lhf`
  identity block and module hash); prefix identity (section 5) on every played pair; the two check samples identical;
  accounting as Round 27 gate 7 (blinds from blind rows = runs row, every win has 24, no ante decrease, no skip);
  honesty counters (no LHF row outside F blinds at ante 4-7; `n_face_down` on every LHF row equals the snapshot's face-
  down count; `m_size` never above the blind's face-down discards).
- **Measures (descriptive, computed once when Stage A is complete):** D_A = per deal the mean over three copies of
  (treatment - recorded control) blinds, zero-filled, mean and 95% interval (1.96 x sd ddof 1 / sqrt(600)), per copy;
  **Δ1** = exact-pair change in first-F-fight loss share (treatment minus control) over the 697 pairs, 95% interval by
  deal cluster (sum per deal of differences over pairs; SE from the deal sums); exposed pairs per copy; F loss share by
  ante and boss per arm; wins gained and lost; seconds and Scorer builds per F decision and per game.
- **Stop rules (valid evidence; every one that fires is reported; any one stops Round 29 before Stage B):**
  - S1 *Exposure:* fewer than 50% of the 697 pairs exposed, or a copy below 40% of its eligible pairs.
  - S2 *Harm:* the upper end of D_A's interval below 0.
  - S3 *Mechanism:* Δ1's point estimate above -0.015 (LHF cuts the first-F-fight loss share by less than 1.5 points).
  - S4 *Futility:* the upper end of D_A's interval below +0.03 (half the sizing target).
  - S5 *Too costly:* the sized N (section 8) above 2,500, or Stage B's projected Mac-equivalent hours (from Stage A's
    measured worker-s) above 40.

## 8. Stage B: confirmation on fresh deals
- **Block:** fresh deals **980000-982499** reserved for Round 29 (no game on either machine: campaign log, handoff,
  committed text on every branch, `data/`, and every `results.json` under `jobs/`, `archive/` and Mac `~/jru` checked
  21 Nov); the first N are played.
- **Arms and pairs:** the control LH2RR78AOa4 plays every (copy, deal). The treatment LHF2RR78AOa4 plays every eligible
  pair (section 5) and a skip-check sample: ineligible pairs whose control ended at 15+ blinds and
  `int(sha256("r29skipB:<copy>:<deal>"), 16) % 10 == 0`. All other pairs are filled with difference 0.
- **Lists:** after a chunk's control job ends, `round29_check.py lists-b` validates it (complete, all streams, pins,
  manifest) and only then derives the treatment list; its sha256 goes into the chunk's manifest row, committed from the
  Linux notes checkout (never a job copy) before the treatment job. At readout the checker rebuilds the expected set
  from every chunk's controls and requires an exact match with the parsed lists and the games played.
- **Primary P = LHF2RR78AOa4 - LH2RR78AOa4**, mean blinds beaten, deal-paired: per deal the mean over three copies of
  the zero-filled arm difference; P the mean over N deals; 95% half-width 1.96 x sd (ddof 1) / sqrt(N). The readout
  prints the actual sd, non-zero deal differences, and planned vs achieved half-width.
- **Sizing (fixed before Stage A data):** s_A = sd (ddof 1) of D_A's 600 per-deal values; s_plan = 1.10 x s_A;
  **N = ceil(7.85 x s_plan² / 0.06²)**, rounded up to a multiple of 50, minimum 600. For scale: the inferred s_A = 0.77
  (data facts Q5d, shop20-like) gives N = 1,600; the measured shop20 value 1.11 would give N = 3,300 (S5 stops).
  Why +0.06: the middle of the forecast, and about the most the Mac (with Linux chunks) plays in about a day and a half.
  N and its projected hours go into a logged sizing record before any Stage B game. N <= 1,800: launch after the record.
  1,800 < N <= 2,500: the council confirms the computed N or cancels; it never picks a smaller N.
- **Evidence gates:** as Stage A, with each chunk's own control instead of the record; the skip-check pairs identical;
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
  Δ1 (exact pair) and F loss share by ante and boss; first-F-fight outcome by boss; LHF step-asides by reason; the
  boss-list agreement count (section 6); seconds per game; the Obelisk line (standing rule).
- **Routes (fixed before data):** HELPS: LHF2RR78AOa4 is the next baseline; a descriptive 300-seed panel row on
  100000-100299 (Mac, about 2.5-3 h). HURTS, or NMR with the upper end below +0.06: the baseline stays LH2RR78AOa4 and the
  next lever goes to a choice-of-lever council. NMR otherwise: recorded, not rerun without a new reason. INVALID
  EVIDENCE or INSUFFICIENT EXPOSURE: no route; diagnosis to the council.
- **Deadline:** if Stage B has not finished 7 days after its first launch, report completion counts only; no partial
  P is read.
- **No interim looks:** per-chunk checks report validity only; the runner's end summary on Round 29 routes prints counts
  and timing only. Each stage's outcome measures are computed once, when the stage is complete.

## 9. Machines, chunks, monitoring
- **Mac first** (owner, 21 Nov: idle and on charge). Before each Mac launch `ssh mac uptime`, no project job running,
  `pmset -g batt` on AC (logged); the MacBook power rule otherwise (ask, 5-minute timer; no answer: wait for AC, as Round
  27; Linux keeps its own chunks running). `scripts/machine.py` printed before each launch on each machine.
- **Linux by chunk:** after the smoke's Linux-Mac identity gate passes, Linux takes every fifth Stage B chunk (chunk
  index = 4 mod 5; its throughput is about a fifth of the Mac's: 8 workers at 2.70x the worker-s). One machine per chunk
  (both arms). The schedule `round29/chunks.tsv` (chunk, deals, machine, outs) is committed before the first launch; a
  reassignment is a dated amendment.
- **Chunks:** 50 deals from 980000 upward. Mac dispatcher under `caffeinate -i` with a per-job power gate and markers
  (Round 27's `stageB_mac.sh` pattern); Linux committer unit pulls each Mac control, derives and commits the list from
  the notes checkout, writes the token, runs the validity check; Linux chunks run as systemd user units. Every script
  creates its own output folders.
- **Wake:** a heartbeat (T3 scheduled task bound to this thread, about 2 h, armed before the first long unit and
  logged) plus a background until-loop on the marker files.

## 10. Deal permissions (frozen)
| Deals | Arms | Launch flag | Notes |
|---|---|---|---|
| 964000-965249 (smoke pairs only) | LHF2RR78AOa4 | `--round29-production smoke` + the committed smoke list (sha256 equal to the logged one) | passes the shop25 / Round 27 block refusals only this way |
| 966000-966599 | LHF2RR78AOa4 (Stage A list), LH2RR78AOa4 (rerun list) | `--round29-production A` + the committed lists | as above |
| 980000-982499 | LH2RR78AOa4, LHF2RR78AOa4 only | `--round29-production B` + the sizing record + the chunk's control or treatment list | every other arm refused; these two refused there without the flag; only the first N deals |
| 100000-100299 | LHF2RR78AOa4 | none, strict head manifest | only after a logged Stage B HELPS verdict |
| everything else | LHF2RR78AOa4 refused | | the control's ordinary use is unchanged |
`--round29-production` is mutually exclusive with the Round 27, Round 28 and shop25 production flags. Older guards and
reservations are unchanged; `ROUND28_RESERVED` stays as is (Round 29 does not use 976200-979999).

## 11. Build, review, tests
- **Where:** branch `round29` (this worktree), merged into jackdaw-rust-upgrade by a plain merge after tests. shop26 is
  not running (handoff); its Stage C must pin the code it rebuilds with. Notes and log rows are committed from a
  detached notes checkout (`~/.t3/worktrees/balatro_rl/round29-notes`) while the build child commits code.
- **Files:** a new module `scripts/lhf_rule.py` (the LHF player: wraps a `LookaheadHandV2Var`, builds the public view
  and Π, samples, scores, logs; imported only when the arm has `lhf`); `scripts/rust_scripted_shop.py` (ARMS entry
  `LHF2RR78AOa4` = LH2RR78AOa4's entry plus `lhf=True`; player choice; the M hook in the play loop, active for `lhf`
  arms only; `lh_config` branch adding the `lhf` block; the permission checks); `scripts/rust_shop_panel.py` (Round 29
  route before the Round 27 route test at `:752-756`, strict manifest, end summary counts and timing only);
  `scripts/boss_list.py` (the no-play boss list from `engine_probe.py`, both methods); `scripts/round29_check.py`;
  `tests/test_round29.py`.
- **Baseline integrity (gates before the smoke):** no byte change to `lookahead_hand_rule.py`, `rust_baselines.py`,
  any `V2_SOURCES` file or `native/` (git diff against the freeze head is empty for them; obs v2 digest 7d6e2895..., RR
  digest c0a5989a, RR78 digest 8c0bc928... and the control's `lh` block equal the recorded ones). The control rerun
  sample in Stage A proves the control path end to end.
- **Code review:** a fresh Sol reviewer of the build head (read-only), then fix rounds by a fresh Opus child. At most
  three review rounds. **Convergence rule for the last round:** r3 may block only on a defect that would make a smoke,
  Stage A or Stage B result wrong (honesty, identity, prefix, list, accounting, permission); everything else is logged as
  should-fix and does not block. The smoke runs once, after the last review round, at the final code.
- **Tests (minimum, `notes/minimum_tests.md` plus):** H1-H4 and T1 (section 4); the M hook (cleared per blind, network
  discards counted, inert for every non-`lhf` arm); the permission table row by row at the CLI and in a worker; the
  identity block and module hash; `boss_list` against the recorded Boss rows of 966000-966599 (fixture); checker
  fixtures (divergence at the first changed F row, eligibility from F Boss rows incl. a disabled one, zero fill with the
  four `lh_*` counters stripped, a missing or extra pair, a prefix mismatch, a skip-check mismatch, a falling ante, an
  empty copy list). Existing: `tests/test_shop09_lh.py`, `test_shop20_arms.py`, `test_shop07_lh.py`, `test_shop11.py`,
  `test_round27.py`, `test_round28.py`, `test_shop25.py`, `test_shop26.py::test_code_files_cover_a_played_game`, once.

## 12. Cost, disk, risks
- **Cost (Mac-equivalent, W = 12, wall factors 1.11-1.42 from data facts Q6d):** per 100 deals, 300 control games x
  93.9 worker-s + about 123 treatment games (1.227 eligible pairs per deal, data facts Q1c) x (97.6 + Δ) + skip checks
  (about 4 x 100). At Δ = 22-60 s: about 67-95 min per 100 deals. N = 1,600: about 18-25 Mac h, about 14-20 h with
  Linux's chunks; N = 2,500: about 28-40 Mac h.
  A proved screen would save about a quarter (section 6). Smoke about 0.3 h Mac and 1 h Linux; Stage A about 2.3-3.0 h.
  Repriced from the smoke in the sizing record.
- **Disk:** job copies (APFS clone on the Mac, git worktree on Linux) about 0.1 GB of code and 22 MB of models each;
  outs about 0.5 MB per game: smoke 0.05 GB, Stage A about 0.4 GB, Stage B up to about 6,900 games at N = 1,600 (3.5 GB;
  5.4 GB at 2,500). Close-out per protocol step 7.
- **Risks:**
  - *Honesty:* the sampling model is the only new input; H1-H3 and the smoke's live H2 check guard it.
  - *Cost per F decision:* LH is 81-88% of game time (data facts Q6e); S x root Scorers and |C| x S values can cost 2-3x
    LH v2 per F decision. The smoke measures it; S5 caps Stage B.
  - *Variance:* s_A sets N; the inferred 0.77 may be low (shop20 measured 1.11 with 80% of pairs changed). S5 stops an
    unaffordable N.
  - *Marginal saves:* a saved F fight is a weak game; +3.3 to +6.4 blinds are upper bounds. Δ1 (S3) tests the mechanism
    apart from the continuation.
  - *The Wheel's stream:* after divergence, `"wheel"` advances per card drawn, so flips differ between arms (expected,
    after S*).
  - *Mac availability:* chunks keep partial work; Linux chunks continue.

## 13. What this round does not do
No change to R, RR, RR78, AO, LH v2 outside gate F, the network, the observation or the wrapper masks; no training; no
reward. No Amber Acorn play (gate J stays), no hand-order channel, no joker side channels, no boss-aware scoring, no
deal screen as a design input. The 300-seed panel is descriptive only.

## 14. Questions for the council (r1)
- **Q1.** Accept the per-blind public memory M (3.2), a departure from shop09's stateless decision by one set, or require
  the stateless fallback Π_coarse?
- **Q2.** Accept The Mark constraint and decline the hand-order channel (3.3)?
- **Q3.** Is the decision rule of 3.4 (candidates from samples, every candidate judged on every sample, S = 8, one draw
  per sample) an honest and adequate "same live action across hidden hands"?
- **Q4.** Full controls rather than masking SkipBlind and the glyph vouchers to prove the screen (section 6)?
- **Q5.** Stage A on the 697 spent pairs of 966000-966599 with the stop rules S1-S5 (section 7), and the sizing target
  +0.06 with the cap 2,500 (section 8)?
