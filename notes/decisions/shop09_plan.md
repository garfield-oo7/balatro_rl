# shop09 plan: the honest observation fix (obs v2), then a re-evaluation of the shop04c finals

Owner: the shop09 questions thread. Status: DRAFT for the Sol plan council, then the owner's approval. Nothing is built
or run before that approval.

Sources: owner round 10 (`owner_questions.md` "Round 10": Q6 = A, fix hidden information first; 6a = A; 6b = A),
the Sol honesty audit `advisor/rust_port/shop09_honesty_audit_sol_r1.md` (findings 1-9), facts
`notes/decisions/shop09_facts.md` (section 8 and the follow-up 6b text). Leak numbers L1-L5 and S9 below are the audit's
findings 1-5 and 9.

## 1. What and why

The owner's rule (13 Nov 2026): Balatro is an incomplete-information game. Anything in the observation that a player
could not see must be fixed before any other pass. The audit found five channels, all on both routes (training: native
Rust env; evaluation: Python wrappers on the official jackdaw 0.2.3 wheel), and one suspected channel:

| Id | Channel | Fires when |
|---|---|---|
| L1 | Discard menu (`menu_discard`, `menu_discard_ratio`): simulated redraws index the real, shuffled draw pile | every eligible discard decision |
| L2 | Score previews use the real joker order while jokers are face down and shuffled | Amber Acorn (Ante 8 boss) |
| L3 | Rank/suit tallies (`hand_summary[28:45]`) and outs (`global[230:232]`) count the exact draw pile, which separates face-down-dealt cards from undrawn ones | after The Wheel, The House, The Mark, The Fish deal face down |
| L4 | Discard histogram (`global[159:211]`) records cards discarded face down | discarding face-down cards under those bosses |
| L5 | Stone cards expose their hidden base rank and suit (card rows, tallies, gaps, combo candidates, shop and pack rows) | Marble Joker, Stone cards from Standard packs |
| S9 | Suspected: on seeded resets the action-table subsampling RNG is seeded by the deal seed | evaluation only, hands above 8 cards |

The fix makes the observation depend only on what the player can see (the "public view"), on both routes, and gives
it a version: **obs v2**. Everything recorded so far is **obs v1** and stays as history, labelled. The models are not
retrained in this pass (6b A): the shop04c finals are re-evaluated under obs v2 and stay the base unless the 6b rule
fires. Retraining under obs v2 happens at the next training pass (Q4).

Why this moves toward the goal: a win counts only without a loophole (AGENTS.md goal 2; the Blue Deck bar). Every later
number must come from an agent that plays on public information.

## 2. The public-view contract

One rule, applied at a single sanitising boundary in our own layer on each route (Python: `honest_view.py` and the
wrappers; native: `obscompat.rs`/`native.rs`/`honest.rs`/`discard.rs`/`bounds.rs`/`combos.rs`/`shop.rs`). The official
wheel cannot be patched, so the base encoder's output is sanitised after encoding, as `hide_in_base_obs` already does.

- **Public card ledger** (new; per episode, in wrapper state on both routes). For each playing card (by sort_id): its
  public identity (rank, suit, enhancement, edition, seal, bonus chips) once the player has seen it face up, else
  unknown; a Stone card's rank and suit are never public. A card dealt face down stays unknown until it is turned face
  up (the game's `wheel_flipped` rule, `card.lua:4113-4121`; `cardarea.lua:38-42`).
- **Unknown pool** = draw pile + cards dealt face down and not yet revealed (wherever they are now). This is what the
  game's deck view calls "remaining" (`functions/UI_definitions.lua:509-527, 3264`).
- **L3:** tallies and outs count the unknown pool, exactly as the game's deck view counts "remaining": draw pile plus
  every unrevealed face-down-dealt card, each by its rank and suit, Stone excluded (`UI_definitions.lua:509-527`). The
  player's own deck view shows this multiset, so it is public; what leaked was the split between pile and face-down
  cards. The build thread confirms this reading of the Lua against the real game's deck view (step 1) before coding;
  if the real view differs, tallies and outs are blanked while any face-down-dealt card is unrevealed.
- **L1:** the discard simulator samples from the draw pile sorted canonically by public attributes (never by deck
  position or sort_id); sort_ids remain private handles to build trial boards. While any unrevealed face-down-dealt
  card sits outside the draw pile (in hand or discarded), the pile is not the player's pool, so the discard channels
  are off (zeros), extending today's face-down-in-hand gate.
- **L2:** while any joker is face down, every score-derived channel is off: hand_summary score fields, `menu`,
  `menu_high`, discard channels (the hidden-combo flag `menu_hidden` keeps its meaning). Public hand gaps and counts stay.
- **L4:** the discard histogram is rebuilt from the ledger: only discarded cards whose identity is public.
- **L5:** Stone is rankless and suitless at the boundary: card rows (hand, pack, shop CARD fields) get Stone's public
  description with rank, suit, nominal chips and face flag zeroed; tallies, outs, gaps and structural combo candidates
  treat Stone as a card with no rank and no suit (it never joins a rank or suit group). The real game card is not edited.
- **S9:** a runtime check on the Mac first (audit finding 9, "Runtime check needed"). If upheld, the table RNG on seeded
  resets gets a seed independent of the deal (both routes); if not, the result is recorded and nothing changes.
- **Not changed:** the engine, the reward, the action space, the masks (audit finding 8: no mask leak), the shop rows
  apart from L5, AO's rule, the model weights.

## 3. Acceptance (all must pass before the freeze)

- **H1 invariance, per channel, per route** (the audit's checks): permute only the draw-pile order (L1); swap hidden
  joker permutations of the same multiset under Acorn (L2); exchange a face-down-dealt card with an undrawn card, keeping
  the unknown pool, and repeat after a face-down discard (L3, L4); change only a fresh Stone's hidden base, including a
  Standard-pack and a shop state (L5). Every observation key and the mask must be bit-identical. Hand-built states from
  the engine's debug API, on both routes.
- **H2 route parity:** Python and native give identical obs v2 on the same states (the shop08 parity method), on a set
  that includes each leak's trigger.
- **H3 nothing-hidden identity:** on states with no face-down card, no Stone and no hidden joker, obs v2 equals obs v1
  bit for bit except the discard channels (L1 changes which cards are sampled). Measured on recorded non-panel states.
- **H4 flag-off identity:** with obs v1 selected, today's outputs are unchanged (E_fixtures, the shop07/shop08
  regression suites).
- **H5 LH and AO:** a static and test check that LH (`lookahead_hand_rule.py`, used by the next pass) and AO
  (`joker_order_rule.py`) read none of L1-L5 (e.g. LH's search must not draw from the real deck order or count the
  exact pile; AO runs at shop exit where jokers are face up). Any finding is fixed in this pass or listed as a blocker
  for the measurement pass.
- **H6 S9 runtime check** (section 2).

## 4. Versioning, so old and new rows never pair silently

- `obs_version` ("v1" today, "v2") is a flag on both routes and enters the panel cache identity
  (`rust_shop_panel.identity`) and the trainer manifest; a cached line with another version is refused.
- obs v2 agent names carry `+ov2` before any arm suffix: `shop04c_sK+ov2` (plain rows), `shop04c_sK+ov2+shopAO`.
  Existing rows are untouched and are obs v1.
- Every later plan states its observation version. obs v1 and obs v2 rows are compared only in the readout of section 5,
  and labelled as such.

## 5. The re-evaluation (the 6b A step) and its rule, fixed now

- **What runs:** the shop04c finals (sha256 in `rust_port/shop05/start_models.sha256`), obs v2, greedy, the 300 panel
  deals, recorder on, arms A and AO (AO as frozen in shop07). Rows `shop04c_sK+ov2` and `shop04c_sK+ov2+shopAO`.
- **Validity first:** 300 games per cell, no masked action taken, no dead end, no truncation; the identity of
  `obs_version` in every cached line.
- **Exposure readout (descriptive):** per copy, how many decisions had at least one channel changed by each of L1-L5
  (a shadow obs v1 computed at the same step and compared, acting on obs v2 only). This says how often the fix touched
  play.
- **Readout (6b rule):** D = (v2+AO) minus (recorded v1 `shop04c_sK+shopAO`), deal-paired copies-mean difference with
  the usual 95% CI over 3 copies x 300 deals (`logs/shop01c_primary.py`). **If the lower end of D's CI is below -0.3
  blinds per game, the thread stops and brings the owner option B (a +1M continuation under obs v2) before any
  measurement.** Otherwise the shop04c finals under obs v2 are the base for the measurement pass.
- **What D does and does not mean:** D mixes the information removed with a different discard sample (L1 changes the
  sampled cards even where nothing is hidden). It is not a measure of how much the policy exploited the leaks; a
  negative D is consistent with exploitation, with weights tuned to v1's inputs, or both. The A-arm difference
  (v2 A minus recorded v1 A, `shop04c_sK+ownshopG0`) is a secondary readout, descriptive.
- **No other branch:** D is not a HELPS/HURTS verdict on anything; the fix is not optional whatever D shows.

## 6. Build steps (build thread; compute on the Mac via `ssh mac`, `~/jru/wt_launch` or scratch clones under `~/jru/`; Linux for git and edits only)

0. **Pick-up:** start row; Mac state (`~/jru/wt_launch` clean at a known commit, shop04c finals and hashes present);
   heartbeat armed (about 2 h, bound to the build thread).
1. **Runtime facts first (no code change):** what the game's deck view shows for a face-down-dealt card (section 2, L3
   choice), from a jackdaw state and the Lua; the S9 check; one recorded example state per leak (non-panel deals).
2. **Blast radius** on: `honest_view.hide_in_base_obs`, `compute_honest_features`, `compute_honest_menus`,
   `discard_menu`, `hand_combos.structural_combos`/`draw_gaps`, `rust_view.adapt`, `rust_shop_view` CARD fields; native
   `obscompat.rs`, `honest.rs`, `discard.rs`, `bounds.rs`, `combos.rs`, `shop.rs`, `native.rs`, `state.rs`; `make_env`,
   `reevaluate.ROWS`, panel identity, trainer manifest; LH and AO readers.
3. **Tests first** (`tdd`): H1 per channel and route; ledger unit tests (deal face down, reveal, discard, Stone creation,
   Standard pack, new blind, new episode); H3 and H4 harnesses; version refusal in the cache.
4. **Code:** the ledger and public-view boundary (Python, then native mirror); `obs_version` flag on both routes,
   default v1 until the freeze switches the registered rows to v2; `reevaluate.ROWS` entries for the six obs v2 rows;
   the shadow-v1 exposure counters; S9 fix only if upheld.
5. **Mac module** from a clean clone; E_fixtures, cargo, native suites (H4); H1-H3 on both routes; H5.
6. **Review:** `review-diff`, then a fresh GPT-6.1-Sol code review (xhigh, priority; AGREE with no open objection, at
   most 3 rounds, then the owner).
7. **Pre-registration** `notes/decisions/rust_port/shop09/preregistration.md` (sections 2-5 verbatim, commands, module
   digest, H1-H6 results); fresh Sol freeze review; clean-clone regression of the affected suites; freeze row.
8. **Runs** (a run thread launched by the build thread, or the build thread itself if under an hour): plain rows and
   the AO panel on obs v2, validity, exposure readout, record pass, readout D and the 6b rule. Campaign protocol step 6
   with a fresh Sol round after the evaluation.
9. **Record corrections:** entry 48's caveat and the shop08 results card on main (the legacy-preview claim); correction
   rows in the campaign log for `shop08_plan.md:48-51`, Sol shop07 code r1 finding 1 and shop08 facts r1 finding 9 (frozen
   pre-registrations are not edited); README note on obs v1 vs v2.
10. **Write-up:** lab-notebook entry (what the leaks were, in plain words; the fix; D and the exposure counts; what they
    do not mean), README row, results page, both URLs to the owner; main pushed.
11. **Upstream (goal 3):** a draft jackdaw issue for L4 and L5 (the base encoder's discard histogram and Stone fields),
    saved under `notes/decisions/rust_port/shop09/`; **posting needs the owner's yes** (outward-facing).
12. **Close:** heartbeats deleted; handoff rewritten; Mac checkout clean; close-out review; the next questions thread
    (the LH+AO measurement plan on obs v2, which reruns all four cells A, AO, LH, LH+AO; owner Q1/Q3).

## 7. Cost (Mac; projections, actuals recorded)

| Item | Projection | Basis |
|---|---|---|
| Build to freeze | 8-16 h, unmeasured | two routes, a new stateful ledger, five channels, parity; shop08 (one width change, two routes) took about a day |
| Module build and Mac suites | about 1.5-2 h, again after any Rust change | shop05/shop08 (`shop08_plan.md` section 7) |
| Re-evaluation: 6 cells (A, AO x 3 copies) | about 15-20 min | shop08 12 cells in 22 min; the shadow v1 adds scoring work, unmeasured |
| S9 check | under 30 min | a few seeded oversized-hand states |

No training in this pass.

## 8. Risks

- The ledger is new state; a missed transition (e.g. a card returned to the deck by an effect, Death/Cryptid copies, a
  Standard pack card added to the deck) reintroduces a leak or blanks a public card. H1 and the ledger unit tests cover
  the known transitions; the Sol code review is asked to list others.
- obs v2 changes inputs the network was trained on; D measures the combined effect (section 5). A large drop triggers
  option B, not a silent retrain.
- The L3 design rests on reading the Lua deck view (face-down-dealt cards listed among "remaining" by identity); step 1
  confirms it before coding, with blanking as the fallback.
- Native and Python ledgers can drift; H2 parity covers the trigger states.

## 9. Decisions for the owner (in the approval request)

1. The observation version name and suffix (`obs v2`, `+ov2`). Recommended as written.
2. S9 handled in this pass: check, fix only if upheld. Recommended.
3. The upstream jackdaw issue: drafted in this pass, posted only after the owner's yes. Recommended.
4. The exposure counters by shadow obs v1 (extra compute at evaluation, unmeasured). Recommended.

## 10. Not in this pass

Training of any kind; the LH+AO measurement (next plan); learned reordering (parked, Q2); copies or panel changes
(Q5); any reward term.

## 11. Review history

- Draft 13 Nov 2026 (questions thread), after owner 6b = A.
