# shop09 plan: the honest observation fix (obs v2), then a re-evaluation of the shop04c finals

Owner: the shop09 questions thread. Status: r3 + Sol r3 clarifications; Sol plan council AGREE at round 3 (r1, r2
OBJECT; dispositions in section 12). Awaiting the owner's approval. Nothing is built or run before that approval.

Sources: owner round 10 (`owner_questions.md` "Round 10": Q6 = A, fix hidden information first; 6a = A; 6b = A),
the Sol honesty audit `advisor/rust_port/shop09_honesty_audit_sol_r1.md` (leaks L1-L5 = its findings 1-5, S9 = finding
9), Sol plan r1 `advisor/rust_port/shop09_plan_sol_r1.md` (F1-F10; adds L6 = its finding 4), facts
`notes/decisions/shop09_facts.md` section 8.

## 1. What and why

The owner's rule (13 Nov 2026): anything in the observation a player could not see at that moment is fixed before any
other pass. The leaks, all on both routes (training: native Rust env; evaluation: Python wrappers on the official
jackdaw 0.2.3 wheel):

| Id | Channel | Fires when |
|---|---|---|
| L1 | Discard menu (`menu_discard`, `menu_discard_ratio`): simulated redraws index the real, shuffled draw pile with a fixed seed | eligible discard decisions |
| L2 | Score previews use the real joker order while jokers are face down and shuffled | Amber Acorn |
| L3 | Rank/suit tallies (`hand_summary[28:45]`), draw proximity (`global[227:229]`) and outs (`global[230:232]`) count the exact pile, splitting face-down-dealt cards from undrawn ones | The Wheel, The House, The Mark, The Fish |
| L4 | Discard histogram (`global[159:211]`) records cards discarded face down | the same four bosses |
| L5 | Stone cards: hidden base rank/suit in card rows, tallies, outs target, histogram, candidate combos, discard seed, and previews whose effects remove the Stone (e.g. Vampire) | Marble Joker, Standard packs, Stone in hand or pool |
| L6 | Per-instance play counter `times_played` (card row column 11, shop/pack CARD rows) can tell identical-looking copies apart | duplicates (Death, DNA, Cryptid, generated cards) |
| S9 | Table subsampling RNG seeded by the deal number on seeded resets (deal IDs are harness-private) | panel evaluation, hands or target tables above the enumeration budget |

The fix makes the observation depend only on what the player can see, on both routes, as **obs v2**. Everything
recorded so far is **obs v1** and stays as history, labelled. No training this pass (6b A): the shop04c finals
(trained on v1) are re-evaluated under v2 and stay the base unless the 6b rule fires. Retraining under v2 happens at the
next training pass.

## 2. The public-view contract (obs v2): stateless gates, no per-card memory

Plan r1 proposed a per-card ledger; Sol r1 F2 showed it would need a long, fragile transition table (shuffles, disables
that clear the game's `wheel_flipped` flags, temporary consumable flips, copies). r2 replaces it with **gates read from
the current state**, which need no history. They withhold some public information in the gated windows, by design and
disclosed.

In the supported recipe (Red Deck, White Stake), persistent hidden hand identities come only from the four bosses'
`stay_flipped` (`jackdaw-core/src/blind.rs:439-467`; the challenge modifier there is outside the recipe and fails
closed); hidden jokers only from Amber Acorn (`blind.rs:135-140`). Other back-facing cards are ordinary deck/discard
storage (Sol r2 finding 5).

- **Gate F (face-down deals).** F = the current blind's key is The Wheel, The House, The Mark or The Fish, read at
  each settled observation from the live blind (not ObsCompat's remembered columns), disabled or not, including the
  terminal observation of a loss. No release by pile emptiness or hand facing. Sol r2 finding 5 traced the lifecycle:
  `Game::settle` drains round-end events (hand to discard, DiscardToDeck, draws) before the next input, and RoundEval
  resets the key, so the first post-blind observation has the cards back in the pile and F off; a Luchador/Chicot
  disable keeps the key, so F stays on. While F is on: rank/suit tallies (`hand_summary[28:45]`), draw proximity
  (`global[227:229]`) and outs (`global[230:232]`) are zero (the interest bracket `global[229]` is public and kept); the
  discard histogram (`global[159:211]`) is zero; the discard channels are off. Pile sizes stay (`hand_summary[45]`,
  `global` pile counts). Withheld public information: the deck
  view's "remaining" tallies and the known face-up discards during these blinds (about 4.4% of all blinds, 14.5% of boss
  blinds, 10-13% of lost blinds in the recorded shop04c AO games; awk over `blinds.csv`, `blind_key`).
- **Gate J (hidden jokers).** J = any joker is back-facing (Amber Acorn in the supported recipe; it releases when
  Acorn's disable or defeat turns them face up, `blind.rs:498-504, 543-549`). Every score-derived channel is off:
  hand_summary score fields, `menu`, `menu_high`, discard channels. Public channels are computed independently and
  stay: hand gaps and tallies (today's `features_from` returns before the gaps when scores are absent,
  `hand_features.py:142-160`, and `compute_honest_menus` before `menu_hidden`, `honest_view.py:148-159`: both are
  restructured so gaps and `menu_hidden` are still written).
- **Fail closed.** A back-facing hand card while gate F is off raises with diagnostics on both routes (covers the
  challenge modifier in `stay_flipped`, `blind.rs:458-465`, outside this recipe, and anything missed).
- **L1 outside the gates: one shared public card key.** The discard simulator samples from the draw pile sorted by a
  single key used on both routes and by LH: rank and suit (absent for Stone), enhancement, edition, seal, debuff flag
  (The Pillar debuffs by play history, `blind.rs:233-235`, and the deck view shows debuff), and public bonus chips
  (`bonus + perma_bonus`, as an exact number). Never sort_id, `times_played`, original-base metadata, raw ability dicts
  or pile position. **Interchangeability rule:** cards tied under the key must be interchangeable for every trial
  computation that uses them; if a case is found where they are not, the missing public field joins the key or the
  computation is suppressed, never a private tiebreak. sort_ids remain private handles for trial boards. The seed is
  built from public state (as today) with Stone base fields excluded.
- **L5 Stone.** Stone is rankless and suitless at every public boundary: card rows (hand, pack, shop CARD) zero rank,
  suit, nominal chips and face flag; tallies exclude Stones from rank/suit numerators (pool-size denominators keep them);
  the histogram never sets a Stone's bit; draw gaps (`hand_summary[26:28]`), proximity, the outs target and
  scoring-membership column 13 are recomputed from public fields (Stones in no rank or suit group); the discard seed
  reads public fields only.
  **Candidate policy (frozen):** Stones never join a rank or suit group. Plays: non-Stone candidates generated as today
  on the non-Stone cards; each is kept unfilled and also in a variant filled with Stones in visible hand order up to five
  cards or until Stones run out; one all-Stone candidate (up to five, visible order) only when Stones exist; sorted and
  deduplicated in original visible indices. Keep sets (discard menu and LH's search nodes): grouping maps and draw gaps
  exclude Stones; Stones rank below every non-Stone card in the keep priority (public nominal for non-Stones, visible
  order among Stones and for ties); when a keep candidate would discard more than five cards, the highest-priority
  remaining cards are added to the KEEP set until the discard has five (as today's helper, `hand_combos.py:109-119`),
  non-Stones before Stones, ties in visible order; indices map back to the original hand; exact expected
  original-index outputs and legal discard sizes are frozen for mixed, all-Stone and oversized hands; all-Stone and oversized hands covered. Column 13 for all-Stone areas:
  the first visible Stone carries the High Card marker; mixtures use the non-Stone rule. The build freezes these rules
  with expected outputs in the pre-registration. v1 helpers and behaviour are untouched when v1 is selected.
  **Preview fail-closed:** score channels (and discard channels) are off whenever a Stone is in the hand or the draw
  pile and the board (public jokers) holds a member of the suppression set, which starts as **{Vampire, Midas Mask}**
  (Vampire removes the enhancement, `joker/batch_b.rs:542-555`; Midas Mask turns a Stone to Gold under Pareidolia,
  `card.rs:978-983` with `batch_b.rs:525-537`, after which card chips read the hidden base, `card.rs:987-994`; Midas
  suppresses even without Pareidolia, for simplicity). The build adds a static audit of every scoring-time enhancement
  change and indirect base reader (including copy dispatch via Blueprint/Brainstorm), documenting why each other path
  cannot reveal a Stone base; anything unresolved joins the set. Single-joker sweeps on the Mac are regression evidence
  for that argument, not a certificate. The gate reads public board facts only, never whether the hidden base matters in
  a given trial. Public Stone bonus, edition, seal and debuff stay. Disclosed omission: some Stone suit information is
  public in the real game (Tower conversions, the deck screen's suit grouping); v2 withholds all of it.
- **L6.** `times_played` is zeroed in every card row on both routes.
- **S9 contract.** Panel deal IDs are harness-private. On both routes the action-table helper RNG gets a fixed seed per
  game reset, independent of the deal number (not a hash of it, not time or worker dependent), so replays and per-game
  resume stay reproducible. Mask semantics are unchanged; which index subsets are enumerated in hands or target tables
  above the budget can change (an action-slot protocol change, disclosed).
- **Not changed:** the engine, the reward, the action space, mask semantics, AO's rule, the model weights.

## 3. LH (lookahead hand play) v2, a separable step in this pass

LH is the next pass's instrument and reads the same leaks (Sol r1 F6, checked here: `lookahead_hand_rule.py:83-100,
166-188`): its pool is the exact draw pile (gate F), it keeps the real joker order under Acorn (gate J), its canonical
key serialises the whole card dict (Stone bases, `times_played`), and its hypothetical draws and previews are seeded by
the deal (`[deal, k]`, `seed_base(deal, k)`). LH v2: steps aside (the network, on v2, plays) while gate F or J is on, or
in a Stone case covered by the L5 fail-closed rule; canonical key from the section 2 allowlist; seeds from a fixed per-game
constant and k only. LH's recorded shop07 rows are labelled as not honesty-certified (a correction row). AO needs no
change (it fires at shop exit with face-up jokers, `rust_scripted_shop.py:1137-1150`; `joker_order_rule.py:178-189`
reads public board facts); H5 checks it. If LH v2 cannot pass H1-H5 in this pass, the measurement pass is blocked on it.

## 4. Acceptance (all must pass before the freeze)

- **H1 invariance, per leak, per route**, with frozen table RNG and wrapper state so bit identity is meaningful:
  permute only the draw pile (L1); same joker multiset, different hidden permutation under Acorn (L2); exchange a
  face-down-dealt card with an undrawn card respecting the boss's constraint (The Mark: faces), before and after a
  face-down discard and after a Luchador disable (L3, L4); change only a Stone's hidden base: a single fresh Stone, several
  Stones, all-Stone hands, a Standard-pack and a shop state, a Vampire board, a Midas Mask + Pareidolia board with a
  Stone in hand and with a Stone reachable only through a discard trial, values below clipping (L5); exchange two
  identical-looking copies' play counters and private ids (L6); under The Pillar, otherwise identical cards with
  different debuff status, with the pile permuted (key completeness). Every observation key, the full action table and
  the mask must be bit-identical.
- **H1 gate transitions** with expected gate values, pile counts and reopened public channels: first RoundEval after a
  gated blind won, cash-out, first shop, a loss under a gated boss (F stays on at the terminal observation), Luchador
  and Chicot disables, The House after the first play/discard, The Mark with Pareidolia, a consumable mutation, removal
  and copy during a gated blind, a pack open and close after it; Acorn active, disabled and defeated.
- **H1+ positive controls:** known face-up discards outside gate F still set their bits; pool counts correct outside the
  gates; gaps and `menu_hidden` present under gate J; Stone bonus/edition/seal kept; candidate sets non-empty with
  Stones; nonzero unclipped previews where nothing is hidden.
- **H2 route parity:** Python and native give identical obs v2 (all keys, tables, masks) on fixture states covering
  every gate and leak trigger, with the same frozen helper RNG.
- **H3 nothing-hidden identity:** outside gates F and J, with no Stone, obs v2 equals obs v1 except, per a frozen
  column map: the discard channels (L1 sampling), card-row column 11 (L6), and, where the S9 seed changes an oversized
  table, the slot-indexed channels (`menu`, `menu_high`, `menu_hidden`, discard channels, shop-action rows), which are
  compared by semantic action (action type, entity target and ordered card targets): common actions are compared after
  slot remapping; actions present on only one side are validated against that side's table and the declared channel
  exceptions; identical sampled action sets are not required and no whole tensor is exempted. Fixtures include an
  oversized play table and an oversized targeted shop/pack table.
- **H4 flag-off identity:** with v1 selected, today's outputs are unchanged (E_fixtures, shop07/shop08 regression suites).
- **H5 readers:** LH v2 and AO read none of the leaks (section 3): tests for LH's step-aside, key and seed, plus active
  LH invariance (pile order permuted, a Stone's hidden base changed, private metadata swapped, the Pillar debuff case):
  the same best-play score, the same per-option search values keyed by semantic action and the same chosen action under
  frozen helper and wrapper state, including ordinary active search with a harmless Stone; suppression required for the
  dangerous Stone boards; LH's search nodes use the v2 keep-set and candidate helpers.
- **H6 seed contract:** the S9 helper seed is deal-independent on both routes, identical across routes, reproducible
  across chunking and per-game resume.
- **H7 hygiene:** the one normal post-step update (installing the v2 `_scored` cache, `hand_features.py:330-341`,
  native `native.rs:241-267`) is defined separately from pure reads; pure reads, the shadow v1 and counterfactual
  refreshes change nothing in the live game, its RNG, the table, the discard memo or wrapper state (snapshot and restore
  for paired fixtures; injection, which re-enumerates tables, is not used as a pure-read test); repeated reads are
  idempotent; shapes, dtypes, finite values and ranges as v1.

## 5. Versioning, so obs v1 and v2 rows never pair silently (Sol r1 F7)

- `obs_version` ("v1" default, "v2") is a flag on both routes, forwarded by `make_env`, `evaluate.run_panel`,
  `reevaluate`, `rust_shop_panel`, the native/vector constructors and the trainer; tests prove the propagation.
- Result provenance records `eval_obs_version`, a frozen digest of the v2 implementation and config, and
  `trained_obs_version` (v1 for these finals). Both enter the panel cache identity; a cached line with a missing or
  different version is refused (missing never normalises to v2).
- Agent names carry `+ov2`: `shop04c_sK+ov2` (arm A), `shop04c_sK+ov2+shopAO`. A validator in the readout tools checks
  name against provenance and refuses cross-version pairs, with one explicit exception for section 6's readout.
- A post-freeze change to v2 needs an amendment, a new digest and a new cache directory.

## 6. The re-evaluation (the 6b A step) and its rule, fixed now

- **What runs:** `rust_shop_panel.py` on the shop04c finals (sha256 in `rust_port/shop05/start_models.sha256`),
  obs v2, greedy, the 300 panel deals, recorder on, arms A and AO (AO as frozen in shop07), workers from
  `scripts/machine.py`. The A arm's per-seed rows come from the panel's own export (the build adds it where `record`
  skips it today, `rust_shop_panel.py:327-356`), so validity evidence covers both arms.
- **Validity first:** each new cell has 300 games on deals 100000-100299 once each, no masked action taken, no dead end,
  no truncation, correct provenance; AO accounting checks as shop07 (`shop07_check.py:173-200`). An invalid or
  incomplete cell halts the rule; evidence is kept and a rerun needs a reviewed amendment.
- **Readout (6b rule), by a new `scripts/shop09_check.py`:** D = (v2+AO) minus the recorded v1 `shop04c_sK+shopAO`,
  deal-paired: the three copy differences averaged per deal, then the 95% CI over 300 deals (as
  `logs/shop01c_primary.py:64-75`). It requires all three copy pairs and exact deal coverage, and prints D, its CI and
  exactly one of **ESCALATE_TO_OWNER** (lower CI end strictly below -0.3) or **KEEP_BASE**. No HELPS/HURTS labels.
  Tests: equality at -0.3, an interval spanning zero that escalates, missing/duplicate/wrong deals, a missing copy, an
  invalid cell. While ESCALATE_TO_OWNER is open, no measurement pass launches.
- **Pinned historical reference:** the freeze names and hashes the exact v1 inputs (per-deal rows of
  `shop04c_sK+shopAO` and `shop04c_sK+ownshopG0` in `data/jackdaw_0.2.3/per_seed.csv`, their `identity.json` files,
  the baseline commit) and binds each copy to its pinned final-model hash and engine evidence. A narrow adapter labels
  only these reviewed references `eval_obs_version=v1`, `trained_obs_version=v1` (missing versions are never accepted
  on new caches). `shop09_check.py` refuses a changed or missing reference, a copy/model mismatch or a wrong version
  before computing D, and saves the command and input manifest with the readout.
- **What D does and does not mean:** D mixes the information removed, the public information the gates withhold, a
  different discard sample (L1) and inputs the v1-trained weights never saw. It is not a measure of exploitation. The
  interval is about these three copies on these deals. The A-arm difference (v2 A minus recorded v1
  `shop04c_sK+ownshopG0`) is printed as a descriptive readout, not a second rule.
- **Exposure readout (descriptive, recommended):** per copy and arm, per game in the cache line: decisions with gate F,
  gate J or a Stone fail-closed active ("conditions present"); and, from a shadow v1 computed at the same step on a
  frozen copy of the pre-observation state (same table, never acting, `_scored` untouched), the count of decisions whose
  input differs ("input differences on the v2 trajectory"). The causes overlap and a different input is not a different
  action; no per-leak attribution is claimed. Shadow on and off must give identical v2 trajectories (H7); its cost is
  measured on non-panel deals before the freeze.

## 7. Build steps (build thread; compute on the Mac via `ssh mac`, `~/jru/wt_launch` or scratch clones; Linux for git and edits only)

0. **Pick-up:** start row; Mac state (`~/jru/wt_launch` clean at a known commit, shop04c finals and hashes); heartbeat
   armed (about 2 h, a backstop); every long job durable with a completion wake.
1. **Runtime facts (no code change):** the first observation after a gated blind (discard pile empty, pile counts);
   a Luchador disable under each of the four bosses; one example state per leak on non-panel deals; the engine grep for
   Stone base reads.
2. **Blast radius** on: `honest_view.py` (`hide_in_base_obs`, `compute_honest_features`, `compute_honest_menus`,
   `score_bounds`), `hand_features.py`, `discard_menu.py`, `hand_combos.py`, `rust_view.py`, `rust_shop_view.py`,
   `compat_env.py`; native `obscompat.rs`, `honest.rs`, `discard.rs`, `bounds.rs`, `combos.rs`, `shop.rs`, `native.rs`,
   `env.rs`, `table.rs`, `py_vec.rs`; `evaluate.py`, `reevaluate.py`, `rust_shop_panel.py`, trainer manifest;
   `lookahead_hand_rule.py`, `joker_order_rule.py`.
3. **Tests first** (`tdd`): H1-H7 on both routes; version propagation and refusal; `shop09_check.py` branches.
4. **Code:** gates F and J, fail-closed, L1 allowlist, L5 Stone boundary and candidate policy, L6, S9 seed contract
   (Python, then native); `obs_version` plumbing and provenance; the Stone preview sweep and its frozen set; LH v2
   (section 3); the A-arm export; exposure counters; `shop09_check.py`.
5. **Mac module** from a clean clone; E_fixtures, cargo, native suites (H4); H1-H7 on both routes.
6. **Review:** `review-diff`, then a fresh GPT-6.1-Sol code review (xhigh, priority; AGREE with no open objection, at
   most 3 rounds, then the owner).
7. **Pre-registration** `notes/decisions/rust_port/shop09/preregistration.md` (sections 2-6 verbatim, commands, module
   digest, v2 digest, the Stone set, H1-H7 results, measured costs); fresh Sol freeze review; clean-clone regression;
   freeze row.
8. **Runs:** a run thread "shop09 runs" launched by the build thread (one thread per batch): the panel, validity,
   exposure, record pass, `shop09_check.py`; Sol round after the evaluation (campaign protocol step 6); results to the
   build thread.
9. **Record corrections:** entry 48's caveat and the shop08 card on main (the legacy-preview claim); correction rows for
   `shop08_plan.md:48-51`, Sol shop07 code r1 finding 1, shop08 facts r1 finding 9, and LH's shop07 rows (not
   honesty-certified); README note on obs v1 vs v2 (old models and LH rows are not made honest retroactively). Frozen
   pre-registrations are not edited.
10. **Write-up:** lab-notebook entry (the leaks in plain words, the gates and what they withhold, D, exposure, what they
    do not mean), README row, results page, both URLs to the owner; main pushed.
11. **Upstream (goal 3):** a draft jackdaw issue for the base encoder (discard histogram, outs and proximity on the exact
    pile, Stone fields, `times_played`), saved under `notes/decisions/rust_port/shop09/`; posting needs the owner's yes.
12. **Close:** heartbeats deleted; handoff rewritten; Mac checkout clean; close-out review; threads settled after their
    evidence is committed and pushed; a questions thread for the measurement plan (LH v2 + AO on obs v2, all four cells).

## 8. Cost (Mac; projections, actuals recorded before the freeze)

| Item | Projection | Basis |
|---|---|---|
| Build to freeze | 10-20 h, unmeasured | two routes, gates, Stone boundary and sweep, LH v2, versioning, readout tool; shop08 (one width change) took about a day |
| Module build and Mac suites | about 1.5-2 h, again after any Rust change | `shop08_plan.md` section 7 |
| Re-evaluation: 6 cells (A, AO x 3 copies) | about 15-30 min | shop08: 12 cells in 22 min; the shadow v1 adds scoring work, measured before the freeze |

No training in this pass.

## 9. Risks

- A gate window could open early or close late; step 1 checks the end of a gated blind and disables, H1 covers
  disables, and fail-closed raises on any face-down card outside a gate.
- The gates withhold public information during gated blinds; D includes that loss.
- The Stone audit could miss an effect; unresolved effects join the suppression set (section 2), and the Sol code review is asked
  for more.
- Native and Python can drift; H2 covers every trigger.

## 10. Decisions for the owner (in the approval request)

1. **Gates instead of per-card memory** (withholds the deck view's remaining tallies and known discards during the four
   bosses' blinds, about 4.4% of blinds and 10-13% of lost blinds; a per-card memory would keep them but needs a long,
   fragile list of card transitions). Recommended: gates.
2. Stone treated as fully hidden (some suit information is public in the real game). Recommended.
3. LH v2 repaired in this pass (otherwise the measurement waits for a separate repair). Recommended.
4. Version name and suffix (`obs v2`, `+ov2`). Recommended.
5. The upstream jackdaw issue drafted now, posted only after your yes. Recommended.
6. The exposure counters (extra compute at evaluation). Recommended.

## 11. Not in this pass

Training of any kind (option B returns to the owner only through the 6b rule); the LH+AO measurement (next plan; all
four cells rerun on v2); learned reordering (parked, Q2); copies or panel changes (Q5); any reward term.

## 12. Review history and r1 dispositions

- Draft r1 13 Nov 2026 (faf3799). Sol plan r1 OBJECT (`advisor/rust_port/shop09_plan_sol_r1.md`).
- F1 (channel verdicts) accepted: Stone language narrowed (disclosed omission), S9 as a contract.
- F2 (ledger) resolved by replacing the ledger with stateless gates F and J (section 2); built-in advisor (Fable) agreed.
- F3 (Stone) accepted: full boundary, frozen candidate policy, preview fail-closed with a swept set (section 2).
- F4 (`times_played`) accepted as L6; allowlist keys.
- F5 (S9) accepted: seed contract, H6, mask-slot disclosure.
- F6 (acceptance) accepted: H1 with frozen state and boss constraints, H1+ positive controls, H3 column map, H7; LH v2
  (section 3).
- F7 (versioning) accepted (section 5). F8 (readout) accepted (section 6, `shop09_check.py`). F9 (shadow) accepted with
  relabelled counters (section 6). F10 accepted: run thread, durable jobs and wakes, machine.py sizing, owner yes for
  posting.
- Draft r2 249e302. Sol plan r2 OBJECT (`advisor/rust_port/shop09_plan_sol_r2.md`): F1, F2, F4, F5, F7, F9, F10
  resolved; F3, F6, F8 partly. Dispositions in r3:
  - r2.2 (blocking, key omits debuff) accepted: one shared public key with debuff and exact bonus; the
    interchangeability rule; Pillar fixtures in H1 and H5 (section 2).
  - r2.3 (blocking, Midas Mask + Pareidolia) accepted, checked in code (`card.rs:978-994`, `batch_b.rs:525-537`):
    suppression set seeded {Vampire, Midas Mask}, static audit of enhancement changes and indirect readers, sweeps as
    regression evidence only; H1 fixtures in hand and through a discard trial (section 2).
  - r2.4 Stone candidates and keep sets: frozen rules stated (section 2), expected outputs in the pre-registration.
  - r2.5 gate F frozen as the live blind key at settled observations, through disables and the loss terminal; gate J =
    any back-facing joker; the tautological J assertion dropped; transition fixtures added (sections 2 and 4).
  - r2.6 slices fixed (interest `global[229]` kept); H3 by semantic action for table-induced moves; H7 separates the
    normal post-step update from pure reads; active LH invariance in H5 (section 4).
  - r2.7 historical references pinned with a narrow v1 adapter (section 6).
- Draft r3 7245849. Sol plan r3 **AGREE** (`advisor/rust_port/shop09_plan_sol_r3.md`): r2.2, r2.3, r2.5, r2.7, F8
  resolved; r2.4 and r2.6 partly, nonblocking; both clarifications applied (keep-set padding direction with frozen
  expected outputs; H3 semantic identity and one-sided actions; H5 compares scores, option values and the choice).
