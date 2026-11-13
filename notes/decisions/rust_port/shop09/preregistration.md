# shop09 pre-registration: obs v2 re-evaluation of the shop04c finals (the 6b A step)

Status: **FROZEN** (Sol freeze review r2 AGREE; gate I.2 passed at 6418284). Frozen at the commit that records the freeze row in
`notes/decisions/jackdaw_rust_upgrade_campaign.tsv`; after that this file is not edited (corrections go in campaign-log
rows and the write-up). Plan: `notes/decisions/shop09_plan.md` (owner-approved 13 Nov 2026 at fc65ff9, recorded at
4543c98, all section-10 decisions as recommended). Section A below copies plan sections 2-6 verbatim; sections B-H are
the build's frozen values, commands, results and disclosures.

## A. Plan sections 2-6 (verbatim from `shop09_plan.md` at fc65ff9)

### 2. The public-view contract (obs v2): stateless gates, no per-card memory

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

### 3. LH (lookahead hand play) v2, a separable step in this pass

LH is the next pass's instrument and reads the same leaks (Sol r1 F6, checked here: `lookahead_hand_rule.py:83-100,
166-188`): its pool is the exact draw pile (gate F), it keeps the real joker order under Acorn (gate J), its canonical
key serialises the whole card dict (Stone bases, `times_played`), and its hypothetical draws and previews are seeded by
the deal (`[deal, k]`, `seed_base(deal, k)`). LH v2: steps aside (the network, on v2, plays) while gate F or J is on, or
in a Stone case covered by the L5 fail-closed rule; canonical key from the section 2 allowlist; seeds from a fixed per-game
constant and k only. LH's recorded shop07 rows are labelled as not honesty-certified (a correction row). AO needs no
change (it fires at shop exit with face-up jokers, `rust_scripted_shop.py:1137-1150`; `joker_order_rule.py:178-189`
reads public board facts); H5 checks it. If LH v2 cannot pass H1-H5 in this pass, the measurement pass is blocked on it.

### 4. Acceptance (all must pass before the freeze)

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

### 5. Versioning, so obs v1 and v2 rows never pair silently (Sol r1 F7)

- `obs_version` ("v1" default, "v2") is a flag on both routes, forwarded by `make_env`, `evaluate.run_panel`,
  `reevaluate`, `rust_shop_panel`, the native/vector constructors and the trainer; tests prove the propagation.
- Result provenance records `eval_obs_version`, a frozen digest of the v2 implementation and config, and
  `trained_obs_version` (v1 for these finals). Both enter the panel cache identity; a cached line with a missing or
  different version is refused (missing never normalises to v2).
- Agent names carry `+ov2`: `shop04c_sK+ov2` (arm A), `shop04c_sK+ov2+shopAO`. A validator in the readout tools checks
  name against provenance and refuses cross-version pairs, with one explicit exception for section 6's readout.
- A post-freeze change to v2 needs an amendment, a new digest and a new cache directory.

### 6. The re-evaluation (the 6b A step) and its rule, fixed now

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

## B. Frozen values

| What | Value |
|---|---|
| Code commit the pins were taken at | `718fa86` (clean clone on the Mac, dirty 0). Between 718fa86 and the freeze the only code change is `scripts/rust_shop_panel.py` (`--record-from`, Sol freeze r1.1), which is outside the v2 digest and leaves every cell identity unchanged; tests and notes are added. Step 0 of C checks this |
| obs v2 digest (`public_view.digest()`: Python v2 sources, the native crate sources, the v2 constants) | `7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357` |
| Expected cell identities (`shop09_check.py expect`) | `notes/decisions/rust_port/shop09/expected_identities.json`, sha256 `aa597138825dd71a6955d978fa7795779ed6028a9063f4c97cf53b48203ad333` |
| Pinned v1 reference manifest | `notes/decisions/rust_port/shop09/v1_reference_manifest.json`, sha256 `b40e4fc65e129a5f4e057f998f00add2e88e231abc71c9751b0553315ad9289c` (baseline commit 44acc66; `verify-manifest` OK) |
| Evaluation engine | official jackdaw 0.2.3 wheel, venv `~/jru/venvs/py-rust023` (`_core` sha a952ccf3, step-1 facts); the engine fields of each cell are pinned in the expected identities |
| Native module (training route only; not used by this pass) | built from 718fa86 in the clean clone, `_native.abi3.so` sha256 `e1bbd96e6e0465a963bdd426dccf3900d63b332bc44b0ef71b3653729a6edba5`. The file hash is not a source pin: two clean builds of identical Rust sources (7b5c60c, 5fb1154) gave different hashes (build directory), and 718fa86 also changed `honest.rs` (the empty-candidate guard). The source is pinned by the v2 digest above; a later training pass records its own module hash |
| Gated bosses (gate F) | bl_wheel, bl_house, bl_mark, bl_fish |
| Stone preview suppression set | j_vampire, j_midas_mask (static audit `stone_audit.md`: no additional member required within the audited single-PlayHand preview scope; runtime sweep in D). Suppression applies when any playing card the player owns (deck, hand, discard, play) is a Stone (blast decision 1, disclosure G10) |
| Tally suppression set (L7, build addition) | j_steel_joker, j_stone, j_drivers_license |
| Frozen Stone candidate, keep-set and discard-cardinality outputs (plan section 2, Sol plan r3 finding 3) | incorporated by reference as a frozen appendix: the hand-derived literals in `tests/test_shop09_stone_frozen.py` at 718fa86, sha256 `33e271714f428b61dc8bcbb242107326e8310d4df9b81da4f770304dc37e460f` (mixed, all-Stone and 11-card hands; plays, keep priority, keep sets, discard sizes; derivations in `build/test_gaps_report.md`) |
| S9 table seed at every v2 reset | 909309 |
| LH v2 (not run in this pass) | `lookahead_hand_rule.LookaheadHandV2`, VERSION_V2 2, LH_SEED 909509 |
| Agents | `shop04c_s1+ov2`, `shop04c_s2+ov2`, `shop04c_s3+ov2` (reevaluate.ROWS: the shop04c finals, flags honest_menu, discard_menu, actions 640, shop_actions, obs_version v2; trained_obs_version v1) |
| Arms | A (own shop) and AO (A plus the shop07 joker-order rule, frozen as in shop07) |
| Deals | the 300-deal panel, 100000-100299, greedy |
| Rule | plan 6b: D = (v2 + AO) minus recorded v1 `shop04c_sK+shopAO`, copies-mean per deal, 95% CI over 300 deals; ESCALATE_TO_OWNER when the lower CI end is strictly below -0.3, else KEEP_BASE |

## C. Commands (the run thread runs them, in order, on the Mac)

```bash
# 0. a fresh clone of the frozen commit (never ~/jru/wt_launch, which stays clean at 4bbcc87). FREEZE is the full
#    commit sha of the freeze row and BUNDLE a git bundle of the branch at that commit, both given by the build thread
R=~/jru/shop09_run; mkdir -p $R && cd $R
git clone -q -b jackdaw-rust-upgrade "$BUNDLE" wt && cd wt
test "$(git rev-parse HEAD)" = "$FREEZE" && test -z "$(git status --porcelain)" || { echo "not the frozen commit"; exit 1; }
test "$(git diff --name-only 718fa86 HEAD -- scripts native logs)" = "scripts/rust_shop_panel.py" || { echo "code differs from the pins"; exit 1; }
mkdir -p runs && ln -s ~/jru/wt_launch/runs/jackdaw_0.2.3+scoreapi.597d581 runs/jackdaw_0.2.3+scoreapi.597d581
P=~/jru/venvs/py-rust023/bin/python; $P scripts/machine.py
# 1. pins: all three must print OK / match before anything plays
$P scripts/shop09_check.py verify-manifest
shasum -a 256 notes/decisions/rust_port/shop09/expected_identities.json            # aa597138...
$P -c 'import sys; sys.path.insert(0,"scripts"); import public_view as pv; print(pv.digest())'   # 7d6e2895...
# 2. the panel: 6 cells x 300 deals, one results.json, a durable checkpoint (resumable; --fresh only on the first launch)
$P scripts/rust_shop_panel.py --agents shop04c_s1+ov2 shop04c_s2+ov2 shop04c_s3+ov2 --arms A AO --workers 9 \
    --out $R/panel --fresh > $R/panel.log 2>&1
# 3. validity (exit 0 PASS, 1 INVALID RUN: stop, keep every file, a rerun needs a reviewed amendment)
$P scripts/shop09_check.py validity --expected notes/decisions/rust_port/shop09/expected_identities.json \
    --results $R/panel/results.json --json-out $R/validity.json
# 4. record (only after validity PASS), from the validated file itself: plays nothing and never rewrites results.json,
#    so its sha256 stays the one validity examined (Sol freeze r1.1). Rows <agent>+shopAO and, for arm A, <agent>
#    (+ov2 only); shop_baseline folders <agent>+ownshop and <agent>+shopAO
shasum -a 256 $R/panel/results.json > $R/results.sha256
$P scripts/rust_shop_panel.py --agents shop04c_s1+ov2 shop04c_s2+ov2 shop04c_s3+ov2 --arms A AO \
    --record --record-from $R/panel/results.json --export-arm-a --entry "shop09 obs v2 re-evaluation" >> $R/panel.log 2>&1
shasum -a 256 -c $R/results.sha256                                                 # unchanged
# 5. the verdict (exit 0 KEEP_BASE, 2 ESCALATE_TO_OWNER, 1 refused)
$P scripts/shop09_check.py verdict --validity $R/validity.json \
    --expected notes/decisions/rust_port/shop09/expected_identities.json --results $R/panel/results.json \
    --per-seed data/jackdaw_0.2.3/per_seed.csv --out $R/readout
```
Workers: 9 on the MacBook (15 cores; the cost projection below assumes 9); the run thread prints
`scripts/machine.py` first and lowers it if the machine is loaded. The recorded rows (`data/jackdaw_0.2.3/`) and the
readout are copied into the Linux worktree and committed there; the clone under `~/jru/shop09_run` is removed at the
close. The exposure readout is the panel summary's `exposure_*` sums (printed by step 2 and stored per game in
results.json and runs.csv), descriptive only.

**Stop rules.** Validity FAIL: stop, keep every file, report; nothing is recorded. Verdict refused (exit 1): stop and
report the reason; no decision is taken. ESCALATE_TO_OWNER: stop and bring the owner option B (+1M continuation under
obs v2) with the numbers; nothing else launches. KEEP_BASE: write up, then the questions thread for the measurement pass.
A crash mid-panel: relaunch step 2 without `--fresh` (each finished game is in the checkpoint and a resumed job gives the
same rows, H6).

## D. Acceptance results (plan section 4), at 718fa86 unless stated otherwise (the Stone sweep and the `--record-from` tests: 76e6648 and 6418284)

| Check | Evidence | Result |
|---|---|---|
| H1 leak pairs, Python route | `tests/test_shop09_h1.py`: 19 fixtures (L1 x2, L2, L3 x2, L4 x2, L5 x9 incl. the decision-1 Stone-discarded-face-down Vampire pair, L6, L7, Pillar); every v1 pair differs on its named keys, every v2 pair bit-identical (all keys, table, mask) | pass |
| H1 native | `tests/test_shop09_native.py`: the same 19 pairs on the native route, plus 4 extra pairs (Stone discard draws, Standard packs) | pass |
| H1 transitions | `tests/test_shop09_transitions.py`: won/lost gated blinds through cash-out and a shop pack, Luchador/Chicot disables, House first play and discard, Mark + Pareidolia, Strength/Hanged Man/Death under The Wheel, Amber Acorn active/disabled/defeated, the AO face-down joker assertion | pass (23) |
| H1+ controls, fail-closed, column 13, frozen Stone outputs | `test_shop09_controls.py`, `test_shop09_stone_frozen.py` (hand-derived literals for mixed, all-Stone and 11-card hands incl. discard cardinality, two hidden bases each, native agrees) | pass |
| H2 Python v2 = native v2 | 46 fixture members (the 19 shared H1 pairs = 38, plus 8 extra members: Stone discard draws, Standard packs), the 2 all-face-down first observations, 12 lockstep games (676 steps: every key, table, mask, reward, info, state hash, table RNG) | pass |
| H3 outside gates equals v1 except the frozen column map | 12 random natural games; model-driven `build/h3_model.py` (shop04c_s2 greedy, 20 deals: 2036 of 2036 clean decisions equal); oversized play and pack tables by semantic action incl. one-sided slots | pass |
| H4 v1 unchanged | `build/golden_py.py` (1360 records) and `build/golden_nat.py` (1582 records) byte-identical to the pre-change baselines (Python: scripts at 4217981; native: the shop08 module) in the clean pass at 718fa86; cargo E_fixtures and all pinned native/mask/shop07/shop08 suites pass | pass |
| H5 LH v2 | `test_shop09_lh.py`: steps aside on F, J, Vampire/Midas Stone boards and L7; active search with play and discard options identical across 7 leak pairs; deal-independent; isolation | pass |
| H6 S9 | per reset (seeded, unseeded, vector autoreset), oversized tables, a game alone = after a whole or an abandoned game (Python route with and without the exposure wrapper; native route without it) | pass |
| H7 exposure hygiene and ranges | shadow on/off identical v2 trajectories; exact decision counts; F, J and clean positive controls; v2 obs inside the v1 space over 12 games and every fixture | pass |
| Versioning and readout | `test_shop09_versioning.py` (propagation, refusals, v1 identities byte-equal to the six recorded ones, +ov2 name/provenance, LH2 needs v2, export refused before writing, the old primary reader refuses a cross-version pair); `test_shop09_check.py` (39: the manifest, the pinned identities, validity, every verdict refusal, KEEP_BASE and ESCALATE paths, -0.3 equality) | pass |
| Stone preview sweep (plan 7 step 4; regression evidence for the static audit, not a certificate) | `build/stone_sweep.py`, `build/stone_sweep_report.md`, `build/stone_sweep_result.json`, `tests/test_shop09_stone_sweep.py` (8-joker subset by default, all 150 with SHOP09_STONE_SWEEP_FULL=1): all 150 jokers of the 0.2.3 wheel (equal to the vendored list), alone, with Pareidolia, with Blueprint, Stone in hand (first hand and after a play) and on the draw pile (one Stone, and every second card), two members differing only in the Stone base over 13 bases: 900 pairs on obs v2 identical; with the suppression set emptied only Vampire and Midas Mask (with Pareidolia) differ (positive control); native variant a identical for all 150 and equal to Python. One pair not exercised (Turtle Bean, one draw-pile Stone: empty menus; covered by the many-Stone variant). Not covered: larger boards, Brainstorm, multi-Stone hands, bosses, multi-step previews, shop and pack states | pass |
| End-to-end smoke on real output | 718fa86: 6 cells x 10 non-panel deals: panel, validity PASS (all six equal to the pin), record (then the old two-call form); verdict refused early, as expected on non-panel deals, so the verdict's hash binding was not reached there. The corrected sequence (validity, record --record-from the same file, verdict) is tested with synthetic panel inputs: the results sha256 is unchanged by the record step and both KEEP_BASE and ESCALATE_TO_OWNER are reached (`test_record_from_keeps_the_validated_bytes_and_reaches_both_decisions`, `test_record_from_reads_without_rewriting`) | pass |

Clean-clone suite totals at 718fa86: native+shop05 151, masks 32 (+1 skip), shop08 219, shop09 native 111, shop09
Python route 233 (+11 native-only skips), shop07 120 (+11 unchanged skips), cargo all.

## E. Measured costs

Panel smoke on non-panel deals (20 games per job, 4 workers): a v2 job 85 s against 47 s for v1 (shadow v1 plus the
exposure counter: about 1.8x). The 718fa86 smoke: 60 games (6 cells x 10) in about a minute on 6 workers. Projection
for 6 cells x 300 deals on 9 workers: 15-25 minutes.

## F. Reviews

review-diff (Standards and Spec sub-agents); Sol code review r1 DISAGREE (3 blocking: the readout pin, the verdict
binding, the old primary reader; 3 should-fix), all six answered (`shop09_code_sol_r1.md` and the campaign-log
responses); Sol code review r2 AGREE, no open objection, all six round-1 findings resolved, no new findings
(`shop09_code_sol_r2.md`, reviewed implementation commit 77ac75f). Sol freeze review of this
file: r1 DISAGREE (`shop09_freeze_sol_r1.md`: blocking 1, the record step rewrote the validated results.json, fixed by
`--record-from`; blocking 2, the Stone preview sweep had no evidence, run and reported in D; should-fix 3-7 and note 8
applied to this file); r2: `shop09_freeze_sol_r2.md`.

## G. Disclosures

1. **L7 (new, found in the build).** The honest board drops face-down hand cards, so the full-deck tallies of Steel
   Joker, Stone Joker and Driver's License read hidden enhancements under gate F. v2 switches the play scores off under
   gate F when a face-down card is in hand and one of these jokers is held (TALLY_SUPPRESS).
2. **All-face-down hands (Sol code r1.4).** With every hand card face down (only under gate F) no play candidate
   exists; v1 wrote best -1 / need there, below the observation space; v2 leaves the score fields 0.
3. **Aura boundary (blast decision 3).** Aura's legality reads whether a hand card has an edition, including a
   face-down card's: its table targets, the mask and sometimes its usable bit show which hand cards are editionless.
   Kept, as the Sol honesty audit (finding 8) classed it: the player can select the card and see whether Use lights up
   without spending Aura. Tested as a boundary in `tests/test_shop09_aura_boundary.py` (only the table, the mask and
   the usable bit differ; every other value is identical).
4. **Hand order is public.** The installed game sorts the hand by nominal after every draw; v2 keeps hand order. This
   qualifies owner decision 2 (no information about face-down cards beyond what the game shows), it does not reverse it.
5. **Arm-A reference correction.** `per_seed.csv` has no `+ownshopG0` rows; the A reference is the plain greedy
   `shop04c_sK` row, which equals the `shop04c_sK+ownshopG0` folder's runs.csv (checked in the manifest).
6. **S9 changes the sampled action set.** On an oversized table the v1 generator (the deal's) and the v2 generator
   (constant) sample different action subsets, so v2 differs from v1 outside the gates in which actions are offered,
   not in the values of common actions (H3 by semantic action).
7. **The evaluation route is Python only.** The panel runs on the official wheel; the native module matters for later
   v2 training. Both routes are equal by H2, with these limits: no test compares `info["score/*"]` across routes on
   the play after a score-suppressed observation (the emptied `_scored` itself is compared); the v1 golden covers the
   shop03 flags only, so run07 (500 actions) and `shop_swaps` at v1 rest on the existing suites, which pass.
8. **The exposure counter** counts every non-terminal observation the stack returns, which on AO includes the rule's
   swap steps.
9. **Process.** Four `python3` invocations happened on the Linux box against the build rule: the Python-route blast
   reader (`python3 -c 1`), the build thread (a heredoc that failed on Perl text), the native worker and the test-gap
   worker (empty input each). No project code ran and no project file or result changed. Every later brief repeats
   the rule.
10. **Stone suppression reads every owned card (blast decision 1).** The plan's contract (section A, L5) says a Stone
   "in the hand or the draw pile"; the build reads every playing card the player owns (deck, hand, discard pile, play
   area), because a Stone dealt and discarded face down under gate F would otherwise switch the suppression off. Cost:
   with Vampire or Midas Mask held, previews stay off while the only Stones sit in the discard pile. LH v2's
   step-aside uses the same predicate.

## H. What this pass does not do

No training of any kind; no reward terms; no new panel deals; LH v2 is built and tested but not run (the measurement
pass, all four cells on v2, is planned next in its own questions thread); the upstream jackdaw issue is drafted only.

## I. Release gates and the run handoff (in this order)

1. **Freeze review:** a fresh Sol freeze review of this file returns AGREE with no open objection (at most 3 rounds,
   then the owner).
2. **Clean-clone regression at the freeze candidate:** on the Mac, a fresh bundle clone of the candidate commit, dirty 0
   before and after; the module built; E_fixtures, cargo, the native, mask, shop07, shop08 and shop09 suites pass; H4
   golden_py and golden_nat identical to their pre-change baselines; `shop09_check.py expect` regenerated in that clone
   is byte-identical to the committed `expected_identities.json` (sha256 `aa597138…` above); `public_view.digest()`
   prints the B digest.
3. **Freeze row:** one campaign-log row with the freeze commit sha, the sha256 of this file and the results of gate 2.
   From then on this file is not edited.
4. **Run thread "shop09 runs":** launched by the build thread (Opus 5.5, medium effort, this worktree) with a full brief
   naming FREEZE, BUNDLE and this file. It runs section C exactly:
   - **Durable launch:** steps 2-5 run in one script started with `nohup` on the Mac, writing a status file (one line
     per step with its exit code, `ALLDONE` at the end), so the panel survives the ssh session. A crash is resumed by
     relaunching step 2 without `--fresh`.
   - **Completion wake:** the run thread watches that status file with a Monitor until-loop over `ssh mac` (or a
     `run_in_background` until-loop) that ends on `ALLDONE` or on the script exiting without it; a detached job with
     no wake signal is not allowed.
   - **Heartbeat:** the run thread arms its own T3 scheduled heartbeat (about 2 h) as a backstop and deletes it at the end.
   - **Stop rules:** as in C. Validity FAIL stops before the record step. Verdict exit 2 (ESCALATE_TO_OWNER) is the
     escalation, not a launch failure. Exit 1 (refused) is a stop with the reason.
   - **After the evaluation:** a fresh Sol post-evaluation round (campaign protocol step 6) on the validity JSON, the
     readout and the exposure sums, before any write-up claim; then the results go to the build thread.
