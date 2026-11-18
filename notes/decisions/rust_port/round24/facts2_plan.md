# Round 24 facts pass 2: shop exit states and a clear-the-target estimate (plan v2, 18 Nov 2026)

Status: DRAFT v3 for Sol plan review r3, the last council round (r1, r2 DISAGREE: `advisor/round24_facts2_plan_sol_r{1,2}.md`;
responses in sections 9 and 10).
The owner delegated approval to the Sol council. This is a **facts pass**: no verdict, no rows in `data/`, no unseen
deals, no page. "Blocking" for this pass means a flaw that would change the reading in section 7.

## 1. Question
At rule R's shop exits (Antes 4-6), does the chance to **clear the target with the round's hands and discards**, as
the engine plays it under a fixed public policy, (M1) predict the coming blind, (M2) rank R's candidate trades
differently from R's one-hand score, and (M3) find trades, from R's set or a wider set, that raise that chance by a
confirmed, useful amount, above all right before Water, Needle and Wall? (M4) At what cost per exit?

## 2. Replay (the only games), Linux
- Agent shop13c_s1+ov2, `final.zip` sha256 `164f0d2cc0358cbb461d181a39eacd54ff9136a05db58c9041a531fd376eaa20`, copied
  with its sha256 checked; arm LH2RAOa4 unchanged; deals **952000-952449** (all of shop21 Stage B for copy 1; spent;
  450 games; 52 resource-boss losses and 199 boss losses in Antes 4-6 in the Mac record, against 15 / 64 in the
  first 150, which is too few to read). Engine: the official Linux wheel jackdaw 0.2.3 (sha256 07d093d1...), python
  `~/.cache/jdvenvs/py-rust023`, source = the pushed head named in the launch row; the run prints `engine_provenance()`.
- Driver `scripts/round24_replay.py` wraps `rust_shop_panel` jobs: **hard allowlist 952000-952449 and arm LH2RAOa4
  only**, checked before `SHOP21_PRODUCTION=B` is set (that flag alone would open 952450-952999, which are unseen);
  `--chunks 16`, 8 workers (`scripts/machine.py`), a new `--out`, one systemd user unit. About 450 x 280 / 8 = 4.4 h.
- Capture: the hook is installed inside each worker (process initializer). It wraps `replacement_rule.fire`: before R
  runs it deep-copies the snapshot dict R reads (`rs3.snapshot_of(rw.cache).d`, memoized, read-only) plus deal, step,
  visit and blinds_done. It asserts unchanged around the copy: `isolation_state(rw)`, the inner step cap, the base and
  agent step counts, the scripted flag, and the action table and mask. Dumps collect per game and are written when the
  game returns, as one atomic per-deal file `exits/<deal>.json.gz` (write then rename). On resume a cached game has no
  dump; the driver lists deals whose game is cached but whose sidecar is missing and replays them into a second
  `--out` (same code), so every deal has exactly one complete sidecar. Check: sidecar rows = the deal's `rao_log`
  rows, same order and steps.
- Identity (reported, not a gate): for all 450 deals, compare the replay's non-timing records to the Mac's committed
  ones (`data/shop21_rao_952000/.../shop13c_s1+ov2+shopLH2RAOa4/`): blinds, hands, events, rao_log (incl. sale/buy
  hashes), ao_firings, lh_decisions (non-timing columns), game_end, runs (non-timing). Report identical deals and, for
  each differing deal, the first differing stream and field. **Every measurement uses the Linux replay's own states and
  outcomes and is labelled "Linux replay"**; equality with the Mac record is a separate finding about cross-machine
  identity, never assumed.

## 3. The engine estimate of a clear (public information only)
For a board B (a shop snapshot dict) at an exit:
1. **Sanitize** (once per exit, before any candidate; R's base invariants asserted first): deck := R's scrubbed public
   pool (`pool_of`: deck + hand + discard, debuffs cleared, face up, sorted by public key, ties then by
   `played_this_ante` as in `pillar_pool`, sort ids reassigned); `rng` := `rust_score.fresh_rng(seed)`
   and `run.seed` := seed, with analysis seeds `R24SEL<k>` / `R24CONF<k>` that do not depend on the deal. Probe
   (`round24/probe/engine_round_probe.py`): the dealt hand at blind select depends only on the RNG seed (raw deck order
   reversed or reshuffled: same hand), so the live deck order cannot reach the estimate.
2. **Candidate boards**: each move is checked once on the sanitized dict, then **rebuilt per sample** on the sanitized
   dict re-seeded with that sample's seed (so a random sale or buy effect is drawn per sample); a move refused on a
   sample falls back to the no-trade board for that sample, counted. Moves: SellJoker then BuyCard (R's `preflight` on the sanitized copy), and a
   new **buy-only pre-flight** (BuyCard into a free slot; legal in the mask, cash = dollars - cost, joker held). Jokers
   in AO's order. A candidate whose pre-flight step draws on the RNG in a way the public view cannot see (a sale or buy
   whose effect is random, e.g. Invisible Joker's copy) is still built from the fresh seeded RNG, so no live outcome
   leaks; such moves are counted and reported as their own stratum. Face-down jokers (gate J) are excluded from all
   sets, as in R; the Stone exclusions are kept.
3. **Play the round in the engine**: step NextRound and SelectBlind on a copy (the engine applies the blind and its
   setting effects: Needle 1 hand, Water 0 discards, Wall's target, Manacle, Burglar, Chicot, boss debuffs and
   face-down cards, joker carry-over within the round; probe: Needle entered with 1 hand, Water with 0 discards, Wall
   at twice the chips). Then a fixed public policy until the round ends: preview every 1-5 card combo of the visible
   hand **on a copy re-seeded with a decision-indexed seed (`<sample seed>/P<t>`, shared by all combos)**, so a preview never
   sees the roll the stepped action gets from the round's own RNG (Misprint and other chance jokers; test
   `tests/test_round24_clear.py::test_policy_ignores_the_round_rng`: in 3 of 20 made-up states the old preview's choice
   depended on the round RNG, the new one never) (under House, Fish, Wheel and Mark `preview_play` sees through face-down cards; their identities are draws
   from the public pool, not the real game's, so nothing real leaks, but the policy is optimistic there: those bosses
   are reported apart); play the best (ties: fewer cards, then the first) when it clears the rest of the target, or no discard
   is left, or best x hands left reaches the rest; otherwise discard the up to 5 cards outside the best combo, lowest
   rank first (none outside: play). Cleared = phase `round_eval`; lost = `game_over`; a `round_eval` below the target (Mr. Bones) counts as cleared, as in
   the game, and is counted apart. One sample = one seed.
4. **Which blind**: at every exit, the **next scheduled blind** (the engine's own `blind_on_deck` after NextRound). The
   ante's Boss is scored only at the exit right before it (after Big), where the next blind is the Boss. No forecasts
   across intervening blinds or shops. The cost of that narrowing, stated: an eligible pair existed before 78% of
   resource losses at some exit, but at the exit right before the boss in 53% (facts F3).
5. Known limits, reported with the results: a weaker hand policy than LH (no lookahead), so p is a policy-specific
   clear rate, not LH's; consumables are not used; a round's money effects are ignored after the round.

## 4. Two sample banks and the confirmation rule
- **Selection bank**: 32 seeds `R24SEL0-31`, the same for every move at an exit. Each set's selected move = the highest
  selection-bank clear rate; ties to the higher R one-hand `mean(new)` where logged, then the lower held index, then
  the lower offer slot. Selection is fixed before confirmation.
- **Confirmation bank A**: seeds `R24CONFA0-255`, run on the observed board, the no-trade board and each selected move.
  A second fixed bank **B** (`R24CONFB0-255`) is run on the resource cohort only, as a sensitivity check.
- **Paired difference** per exit: d_k = cleared(selected, k) - cleared(reference, k), k over the bank; gain = mean(d);
  SE = sqrt((q - gain^2) / (n - 1)), q = the discordant share. **Confirmed gain >= g** when gain >= g and gain -
  1.645 SE > 0 (one-sided 95%). If the gain is within 2 SE of 0.10 at n = 256, the exit is labelled **unresolved**.
- **Shares** (section 7) carry an interval from a bootstrap that resamples deals and, jointly, confirmation seed indices
  (the same seed index resampled across all exits and contrasts), 2,000 replicates.

## 5. Boards and sets at each exit
- **no-trade**: the sanitized pre-R board (also the board R saw).
- **observed**: the board that actually left the shop: the no-trade board plus R's logged swap (if any) in AO order
  (`execute` asserts the live jokers equal the pre-flight's); checked against the next blind's recorded
  `entry_board` (keys, order) for every exit, mismatches counted.
- **R set**: R's eligible pairs, R's rules. **Wide set**: every sellable held joker x every non-Negative joker offer,
  any key class, affordable; reserve $25 and $0 reported apart; plus buy-only into a free slot. Coverage reported:
  exits, sets of size 0 / 1 / 2+, strata (reserve, buy-only, random-effect moves, Four Fingers / Shortcut / Smeared
  boards, which the engine scores natively here because the policy previews every combo).

## 6. Measurements (Linux replay, 450 deals, Antes 4-6 exits)
- **M1 prediction**: p(observed board, next blind) on confirmation bank A against the replayed outcome of that blind,
  at **every** exit (no filter on offers or free slots). AUC and Brier by blind type (Small, Big, boss group; resource
  bosses pooled and each), with the base rate; the records predictor of facts F5 refitted on the Linux replay's 450
  deals (pre-boss, 3 deal folds) is reported beside it, descriptive only (Sol's Mac refit: Water 0.78, Needle 0.61,
  Wall 0.73).
- **M2 ranking (R set)**: the best pair by p versus the best by R's `mean(new)`; share of exits where they differ,
  among exits with 2+ distinct p values; ties marked. Separately: R's actual pass/no-pass versus "best p - no-trade
  p >= 0.05 confirmed".
- **M3 opportunity**: for each set and each criterion (p, and R's one-hand mean on the same wide set, to separate
  widening from scoring), the selected board's confirmed gain over no-trade **and** over R's actual choice. Shares of
  exits with a confirmed gain >= 0.05 / 0.10 / 0.20, by exit position and next-blind group, on lost and on won blind
  rows; unique deal-ante coverage among resource-boss losses. For a trade selected at an exit after Small or after a
  Boss, its effect on that next (non-boss) blind is the measured gain (a trade may also hurt that blind; reported).
  No summed "extra clears" bound.
- **M4 cost**: seconds per exit (selection + confirmation), mean / q90 / max, per worker core.

## 7. Reading rule (frozen; for the advisor and Sol, before any experiment)
**Resource cohort** = every Ante 4-6 Water, Needle or Wall boss whose pre-boss exit (after Big) is in the replay and
joins to the boss's recorded entry (deal, `blinds_done + 1`, ante, slot, key, target, entry resources all match); about
119 in the Mac record. Exits without an offer or a free slot are in the cohort with no opportunity; failures count as
unknown and are reported as both bounds.
- **M1 (resource AUC)** = AUC of p(observed, boss) against the replayed boss outcome over the pooled cohort.
- **Opportunity share** = share of the cohort with a **confirmed gain >= 0.10 over the observed board** (what R actually
  did) for the wide set's selected move at reserve $25 (the set and reserve that govern; R set, reserve $0 and the
  one-hand criterion are reported beside it). Unresolved exits are counted as no-gain for the point estimate and as
  gain for the upper bound.
Readings:
1. **Candidate**: resource AUC >= 0.70, opportunity share point >= 0.15 and its interval's lower bound >= 0.08: a
   clear-scorer experiment is a candidate; its plan goes to a new questions round.
2. **Little to act on**: resource AUC >= 0.70 and the share's interval upper bound < 0.15: single trades at R's exits,
   for this policy and these candidate sets, have little to act on; the next lever is elsewhere (more options per shop,
   economy, the hand player).
3. **Inconclusive**: resource AUC < 0.70, or the share's interval straddles 0.15 without meeting 1: no conclusion;
   reported as such, not as a null.
High M1 validates prediction on observed boards only; it does not validate the estimate on counterfactual boards.

## 8. Cost, disk, checks
- Replay 4.4 h (8 workers). Analysis: probe rounds took 0.025-0.045 s without jokers; with full boards assume 0.1 s;
  identical boards deduplicated; per exit about 12 moves x 32 + about 4 x 256 rounds; about 2,950 exits (2,414 with a
  joker offer). Projection from the smoke by hand size, boss and bank size before the full analysis. If it exceeds 10 h on
  8 workers: the whole resource cohort is kept, and the other exits are sampled by a deal-independent rule frozen before
  any gain is seen (deal mod 3 == 0), as an amendment row.
- Disk: a job worktree `jobs/round24/run` (git worktree at the pushed head, about 3.9 GB of tracked files), the model
  copy 22 MB, raw panel about 90 MB (compressed by `finalize_panel.py` at close), sidecars estimated from the smoke
  (about 0.2 MB per exit gz -> about 0.6 GB). Free space 292 GB.
- **One smoke** at the final code, on spent deals 952003 (R swapped there) and 952000: 2 workers, 2 chunks; checks:
  wrapped vs unwrapped full action / state-hash traces identical (existing trace hook); sidecar rows = rao_log rows;
  rebuilt no-trade board's R scores equal R's logged `mean_old` where logged; observed board = next `entry_board`;
  entry resources of every replayed blind equal the recorder's; timing; zero masked actions, dead ends, truncations.
- Minimum unit tests (`notes/minimum_tests.md`) once at final code; three small new tests: the sanitized dealt hand
  does not depend on raw deck order; a trivially easy target gives p = 1 and an impossible one p = 0; the deal
  allowlist refuses 952450.
- Log rows: frozen scope (sha256), smoke, launch, completion, results. Wake: the unit runs with a Monitor on its
  status file plus a 2-hour heartbeat bound to this thread. Close-out: finalize, retention list with file lists and
  sha256, archive; removals of the job worktree go to the owner.

## 9. Responses to Sol r1
1. Identity: **narrowed**. Full non-timing stream comparison on all 450 deals, first difference reported (section 2);
   not a gate, because the pass uses the Linux games' own states and outcomes, labelled; Mac equality is not needed for
   the reading. Engine, model and source pinned and printed.
2. Capture: **accepted** (worker-local hook, extra assertions, per-deal atomic sidecars, resume gap replay, multiple
   chunks, allowlist, new `--out`, trace comparison in the one smoke).
3. Round start: **accepted by design change**: the engine itself steps NextRound and SelectBlind and plays the round,
   so blind slot, key, target, resources and blind/joker setting effects are the engine's (section 3).
4. Round transitions: **accepted by design change**: real engine steps carry state, chips, counters, deck and RNG;
   policy fully specified (section 3.3); every combo previewed, so Four Fingers / Shortcut / Smeared are native.
5. Public view: **accepted**: sanitized deck and fresh deal-independent RNG before any candidate step; probe shows the
   dealt hand independent of raw order; random-effect moves a stratum; hidden jokers gated.
6. Observed vs alternatives: **accepted** (observed board, buy-only pre-flight, gains over no-trade and over R's choice,
   both criteria on the wide set, ties). Boss scored only right before it (no conditional forecasts).
7. Noise: **accepted** (paired selection bank, independent confirmation bank, deal-clustered intervals, no summed bound,
   reading rule section 7).
8. Budget: **accepted**, measured on the smoke, projection before the full analysis.
9. Operations: **accepted** (allowlist, pinned env path, retention, log rows, minimum tests once).

## 10. Responses to Sol r2
1. Preview sees the round's roll: **accepted**: previews on a decision-seeded copy (section 3.3), with a test.
2. Cohort and comparator: **accepted**: section 7 frozen (cohort, AUC pooling, threshold, set and reserve, reference =
   the observed board, empty = no opportunity, failures as bounds, inconclusive band).
3. Confirmation: **accepted**: paired SE from discordance, one-sided rule, unresolved band, two fixed banks, joint
   deal and seed-index bootstrap, selection fixed first, per-sample rebuild, refusal fallback counted.
4. Ties: **accepted**: `pillar_pool` tie-break, invariants asserted before the swap of the deck.
5. Entry checks: **accepted**: AO applied to every board (no-trade included), join and match checks, unmatched excluded
   from M1 and the cohort and counted, Mr. Bones counted.
6. Budget: **accepted**: dedup, projection from the smoke, frozen sampling rule if needed.
7. Scope amendment and identity: **accepted**: the 450-deal scope is logged as an amendment at freeze; allowlist on
   every job; launch prints model and wheel sha256, `engine_provenance()`, package versions and the pushed revision.

## 11. Sol r3 (last council round, DISAGREE) and how the pass continues
The council ended DISAGREE after three rounds; this plan is **not council-approved**. Per the advisor (Fable tool) and
the owner's "continue without my help" (18 Nov), the work is split: the replay (no replay-side flaw found in r3 beyond the
verifier) launches after a passing smoke; the scoring runs offline on the saved states and its result goes to a fresh Sol
result review (protocol step 6) together with r3 and the fixes below. Section 7 as amended here was **committed before any
real exit is scored**.
1. Fixed denominator: the resource cohort comes from the replay's own recorder rows (every Antes 4-6 Water / Needle /
   Wall boss); each joins to its pre-boss exit; the observed board's first bank-A sample entry must match the recorder
   on key, target, hands, discards, dollars and the ordered joker keys, else the row is **unknown** (no in the lower,
   yes in the upper bound). M1's 0.70 floor uses the worst-case AUC (missing cleared scored 0, missing lost 1); the
   complete-case AUC is printed beside it. The observed board is the saved post-R state (captured after R's swap), so a
   random trade effect is the one actually played.
2. Confirmation: `|gain - 0.10| <= 2 SE` -> unresolved is checked **first**, then confirmed = gain >= 0.10 and
   gain - 1.645 SE > 0. The same rule in every bootstrap replicate with selection fixed. Lower bound: 2.5th percentile of
   confirmed-only shares; upper: 97.5th percentile of shares counting unresolved and unknown as yes; empty sets are zero
   in both. Bank A governs; bank B is descriptive.
3. Free-slot exits: buy-only and sell-then-buy enumerated independently; R abstains there (not in the R set); exact
   post-move cash checked; reserve $25 and $0 floors on cash after the move.
4. Selector: highest selection-bank rate; ties to the higher raw one-hand mean (R's Estimator on every feasible move),
   then the lower held index (buy-only first), then the lower slot. A set with an unexpected pre-flight error, a failed
   selection bank, or a tie that needs a missing one-hand mean is **unknown**; a legal refusal (PreflightFail,
   IllegalActionError) removes the move; a per-sample refusal falls back to the same-seed no-trade sample, counted. No
   board deduplication (each move scored as itself).
5. Sidecars bound to their replay: verify checks deal coverage once each, agent and arm, every sidecar's deal, its row
   core against the replay's row, its full non-timing R rows against the replay's rao_log, and the snapshot schema; the
   analysis refuses an unverified replay and binds its resume to the sidecars' and scripts' sha256.
6. The Bell's forced card is kept in every play and discard; an unexpected end phase is unsupported. M2 compares the
   clear-rate pick with the raw one-hand pick on R-set moves only.
7. Isolation compares the full action table; model and wheel sha256 and the training manifest are asserted at start;
   a new `--out` is required unless `--resume`.

## 12. Amendment (18 Nov 2026, about 21:40 SGT, before the copy-1 summary exists or is read): copies 2 and 3
The owner made the MacBook available overnight (until 10:00 SGT 19 Nov). It replays and scores **copies 2 and 3**
(shop13c_s2+ov2, shop13c_s3+ov2, final.zip sha256 e0a25f7e... / 68de30e4...) on the same spent deals 952000-952449,
arm LH2RAOa4, with the same code (`round24_clear.py` byte-identical; the replay and analysis scripts gain only a copy
argument and per-platform wheel pins). No training; no unseen deals.
- **Governing reading = the three copies pooled** (about 367 resource-boss encounters instead of about 119; AGENTS.md
  judges a recipe across its copies). Same section 7 thresholds and rules; the bootstrap resamples **deals** (all copies
  of a deal together, since the copies share deals) and seed indices jointly. Copy 1 alone is reported beside it.
- A copy enters the pool only if fully replayed, verified (0 bad) and scored. If copies 2 and 3 do not both finish, the
  governing reading is copy 1 alone, as frozen in section 7, and the partial copies are descriptive.
- Mac/Linux equivalence of scoring is checked first: the 952003 sidecar scored on the Mac must give the same flags as on
  Linux (`smoke/a_952003`). If it differs, Mac scores are descriptive only.
- If the Mac's measured throughput says both copies cannot be scored by about 08:00 SGT, the frozen sampling rule
  `--sample-mod 3` (all resource pre-boss exits kept) applies to the copy that would not finish.
