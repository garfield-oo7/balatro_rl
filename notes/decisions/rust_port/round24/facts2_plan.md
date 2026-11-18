# Round 24 facts pass 2: shop exit states and a clear-the-target estimate (plan v2, 18 Nov 2026)

Status: DRAFT v2 for Sol plan review r2 (r1 DISAGREE: `advisor/round24_facts2_plan_sol_r1.md`; responses in section 9).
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
1. **Sanitize** (once per exit, before any candidate): deck := R's scrubbed public pool (`pool_of`: deck + hand +
   discard, debuffs cleared, face up, sorted by public key, sort ids reassigned); `rng` := `rust_score.fresh_rng(seed)`
   and `run.seed` := seed, with analysis seeds `R24SEL<k>` / `R24CONF<k>` that do not depend on the deal. Probe
   (`round24/probe/engine_round_probe.py`): the dealt hand at blind select depends only on the RNG seed (raw deck order
   reversed or reshuffled: same hand), so the live deck order cannot reach the estimate.
2. **Candidate boards** from the sanitized dict: SellJoker then BuyCard (R's `preflight` on the sanitized copy), and a
   new **buy-only pre-flight** (BuyCard into a free slot; legal in the mask, cash = dollars - cost, joker held). Jokers
   in AO's order. A candidate whose pre-flight step draws on the RNG in a way the public view cannot see (a sale or buy
   whose effect is random, e.g. Invisible Joker's copy) is still built from the fresh seeded RNG, so no live outcome
   leaks; such moves are counted and reported as their own stratum. Face-down jokers (gate J) are excluded from all
   sets, as in R; the Stone exclusions are kept.
3. **Play the round in the engine**: step NextRound and SelectBlind on a copy (the engine applies the blind and its
   setting effects: Needle 1 hand, Water 0 discards, Wall's target, Manacle, Burglar, Chicot, boss debuffs and
   face-down cards, joker carry-over within the round; probe: Needle entered with 1 hand, Water with 0 discards, Wall
   at twice the chips). Then a fixed public policy until the round ends: preview every 1-5 card combo of the visible
   hand (under House, Fish, Wheel and Mark `preview_play` sees through face-down cards; their identities are draws
   from the public pool, not the real game's, so nothing real leaks, but the policy is optimistic there: those bosses
   are reported apart); play the best (ties: fewer cards, then the first) when it clears the rest of the target, or no discard
   is left, or best x hands left reaches the rest; otherwise discard the up to 5 cards outside the best combo, lowest
   rank first (none outside: play). Cleared = phase `round_eval`; lost = `game_over`. One sample = one seed.
4. **Which blind**: at every exit, the **next scheduled blind** (the engine's own `blind_on_deck` after NextRound). The
   ante's Boss is scored only at the exit right before it (after Big), where the next blind is the Boss. No forecasts
   across intervening blinds or shops. The cost of that narrowing, stated: an eligible pair existed before 78% of
   resource losses at some exit, but at the exit right before the boss in 53% (facts F3).
5. Known limits, reported with the results: a weaker hand policy than LH (no lookahead), so p is a policy-specific
   clear rate, not LH's; consumables are not used; a round's money effects are ignored after the round.

## 4. Two sample banks
- **Selection bank**: 32 seeds `R24SEL0-31`, the same for every board at an exit (paired).
- **Confirmation bank**: 128 seeds `R24CONF0-127`, run only on the current board, the no-trade board, R's actual
  choice and the board each set selects; size checked on the smoke (SE of a paired difference); raise to 256 if the
  smoke shows discordant pairs too rare to resolve 0.05.
Every reported gain is the confirmation-bank difference with a deal-clustered interval (bootstrap over deals).
Reported with each: discordant pairs, tied and saturated (p = 0 or 1) shares, failures per board.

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
- **M1 prediction**: p(observed board, next blind) on the confirmation bank against the replayed outcome of that blind.
  AUC and Brier by blind type (Small, Big, boss group; resource bosses each), against the base rate and against the
  records predictor of facts F5 refitted on these 450 deals at the same exits (pre-boss only, 3 deal folds).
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

## 7. Reading rule (for the advisor and Sol, before any experiment)
- M1 predicts about as well as F5 (resource-boss AUC >= 0.75) and confirmed gains >= 0.10 occur before a meaningful
  share of resource-boss encounters (>= 15%): a clear-scorer experiment is a candidate; its plan goes to a new
  questions round.
- M1 predicts well but confirmed gains are rare: single trades at R's exits have little to act on; the next lever is
  elsewhere (more options per shop, economy, the hand player).
- M1 predicts poorly (resource AUC < 0.65): the estimate (this policy) is not trusted; the pass is inconclusive, not
  a null.

## 8. Cost, disk, checks
- Replay 4.4 h (8 workers). Analysis: probe rounds took 0.025-0.045 s without jokers; with full boards assume 0.1 s;
  per exit about 12 boards x 32 + 4 x 128 rounds, about 90 s; about 1,500 exits with an eligible pair or a free slot
  -> about 4.7 h on 8 workers; the smoke measures it and the analysis is cut to the pre-boss exits plus a sample of
  the others if the projection exceeds 8 h (an amendment row).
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
