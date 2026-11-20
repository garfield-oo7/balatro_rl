# Round 28 (B1): code and engine facts

21 Nov 2026. Fact-gathering for B1 (council notes `advisor/next_after_round27_{sol,opus}_r2.md`). Read-only on code.
No game, no training, no test run. Small diagnostics on recorded data only (stdlib Python plus one `replacement_rule`
import, nice 19, one core). Paths are relative to the repository root unless they start with `~` or `/`.

**Line numbers.** Repo at `f1e93a447` (branch `round28`). Its game code equals the Round 27 build head `2342c2b9f`:
`git diff --stat 2342c2b9f HEAD -- scripts/ native/ requirements*` lists only `build_results_page.py` and
`round27_record.py` (measured). Engine source: `~/personal_projects/jackdaw-wt/score-api-023/crates/jackdaw-core/src/`
at `cb107f4` (written `engine:` below). Round 27's facts (`round27/facts/code_facts.md`, numbered at `cf3d45a4d`) are
cited as `R27 facts` and not repeated. The RR hook has moved since then: it now starts at `rust_scripted_shop.py:1571`.

Labels: **measured** (a command's output), **read** (from the code), **inferred** (a conclusion from reading, not run).

## Surprises first

1. **A second spent pool, twice the size (measured).** Round 27 Stage A's treatment games (LH2RR78AOa4, Mac,
   `2342c2b9f`, spent deals 964000-965249, `~/personal_projects/balatro_rl/archive/round27/from_mac/stageA_treatment/
   results.json`) hold **240 exit-23 floor stops** (copies 78 / 76 / 86) on 173 distinct deals. 93 of them had
   `inel_reserve > 0` (28 / 30 / 35), and 68 were won. Stage B (966000-966599) holds the 113 the council used (40 / 28
   / 45, `inel_reserve > 0` in 16 / 10 / 13, won 9 / 8 / 11). Together: 353 spent forks. Whether to use the Stage A pool
   is a plan decision.
2. **The cheap config route does not exist (read).** Setting `RRConfig.floor_min = 0` leaves the floor at
   `max(0, interest_cap) = 25` (`scripts/replacement_rule.py:1369-1372`). Adding a field to `RRConfig` changes RR's
   digest c0a5989a, because `rr_config()` embeds `**asdict(rrc)` (`:1338`). Adding a stop name to `RR_STOPS` changes it
   too (`:1341`, `"stops": list(RR_STOPS)`), and changes the `rr_stop_*` columns of every RR game row
   (`RRTracker.COLUMNS`, `:1557-1559`). B1 needs its own constants and its own code path.
3. **B1 rows inside `rr_log` would fail shop25's checks (read).** `shop25_check.parse_firings` requires every eval row
   with k > 0 to follow reroll k (`scripts/shop25_check.py:461-464`). A reserve-0 re-check of the same shelf is a
   second eval at the same k and fails there. At k = 0 (19 of the 113 Stage B floor stops) a second k = 0 eval starts
   a new firing instead (`:445-447`), and the failure surfaces in `exit_failures` (two firings at one exit).
   `firing_failures` also fails a reroll whose floor is not
   `max(25, cap)` or whose cash falls below 25 (`:537-540`), a swap with `a < 25` (`:521-523`), and a stop name outside
   `RR_STOPS` (`:489-490`). `exit_failures` requires the events between a firing's `events_before` and the exit to be
   exactly the RR firing's steps (`:645-650`) and counts `RR` / `RAO` labels against the log (`:652-655`).
4. **Five exit-23 `illegal` stops in Stage A (measured).** Copy 1 deals 964348 ($3) and 965237 ($1), copy 2 964381
   ($5) and 964685 ($0), copy 3 964839 ($4), all at k = 0: the Reroll entry was not legal in the mask, presumably
   because cash was below the price (inferred; the price is not logged on eval rows). They are outside the brief's trigger (`floor` only). Stage B has none.
5. **RR78's Ante 7-8 path has never been compared across machines (read, campaign log).** See Q4.

## Q1. RR's firing loop (`scripts/replacement_rule.py`)

**Order in one firing (`fire_rr`, `:1484-1550`, read).** `k = 0` (`:1495`). Each pass of the loop:
1. Snapshot, base mask, legal `SellJoker` indices, gate J (`hidden`), Stone ownership (`:1498-1505`).
2. `evaluate(...)` with `cfg` = `ACTIVE` (`:1490`, `:1507-1508`); estimator seeds `deal*100+visit`, the same at every k
   (`:281-282`). Isolation is asserted around it (`:1509`).
3. One `eval` row: R's row plus `k`, the boundary, `held_bull` / `held_bootstraps` / `held_flash` (`:1512-1516`).
4. The stop decision, in this order:
   - `swap`: execute, record it, stop (`:1517-1522`);
   - `outcome`: R's outcome not `no_pass` / `no_offer` (`free_slot`, `hidden`, `stone`, `current_fail`) (`:1523-1524`);
   - `failure`: any `preflight_fail` or `scorer_fail` (`:1525-1526`);
   - `guard`: `no_offer` with gate J hidden, or a Stone owned and a STONE_SUPPRESS joker held (`:1527-1528`,
     `no_offer_guard` `:1384-1386`);
   - else `reroll_stop(d, k, legal, rrc)` (`:1529-1531`), whose order is (`:1389-1400`):
     `cash_joker` (a class C joker held, `cash_held` `:1379-1381`; class C = `j_bull`, `j_bootstraps`, `:116`), then
     `cap5` (`k >= max_rerolls`, 5, `:1314`), then `illegal` (the Reroll entry not legal in the base mask), then
     `floor` (`dollars - reroll_price(d) < rr_floor(d)`).
5. If no stop: `reroll(...)` (`:1535`), one `reroll` row (`:1539-1543`), `k += 1` (`:1544`), back to step 1.
6. After the loop the firing summary (`firing_evaluations`, `firing_rerolls`, `firing_spend`, `firing_stop`,
   `firing_swap_k`) is written into **every** row of the firing (`:1545-1548`).

```python
            e = _entry(table, REROLL, None)
            out.stop = reroll_stop(d, k, e is not None and bool(base[e]), rrc)
```
(`:1530-1531`)

**`rr_floor` and the reserve are separate (read).** `rr_floor = max(rrc.floor_min, game.interest_cap)`; a snapshot
without `interest_cap` raises (`:1369-1372`). R's trade reserve is `Config.reserve = 25` (`:94`). It enters R twice,
both through `cfg`: the ineligibility reason `reserve` when `dollars + sell_value - cost < cfg.reserve` (`:384-385`),
and the pass test `a >= cfg.reserve` (`:539`). The second is redundant given the first, since `a = dollars +
sell_value - cost` (`:480`) (inferred). So a pair with `a < 25` is counted in `inel_reserve` (`:473-476`) and never
pre-flighted or scored.

**What a reserve-0 re-check of the current shelf does (read, inferred).** `evaluate` with `Config(reserve=0)` admits
exactly the pairs counted in `inel_reserve` that have `a >= 0`. The order of the reasons is `class`, `neg_capacity`,
`unaffordable` (on `spendable_dollars = dollars - bankrupt_at`, `scripts/rust_shop_state.py:234-236`), `reserve`,
`stone` (`:374-388`). Under reserve 0 a pair is still refused as `reserve` when `a < 0`. That can happen only when
`bankrupt_at < 0` (Credit Card). The pairs RR78 already scored keep their scores: the estimator's draws come from
`default_rng(deal*100+visit)` (`:300-302`) and board seeds `NOPEEK{seed_base+k}` per sample (`:303`, `:350`). A fresh
`Estimator` on the same shelf at the same visit gives the same draws. None of them passed (the floor stop requires
`no_pass` or `no_offer`), so any B1 trade is one of the newly admitted pairs. The ranking is unchanged (`:543-545`).

**Reroll price (read).** `reroll_price(d) = current_round.reroll_cost` (`:1364-1366`). The engine sets it to 0 while
free rerolls remain, else `temp_reroll_cost` (set to 0 by the D6 Tag, `engine: tags.rs:377-379`) or `reroll_cost` plus `reroll_cost_increase`
(`engine: cards.rs:403-421`). Free rerolls come from Chaos the Clown: one per held copy at each round start
(`engine: flow.rs:99`), plus one on buying it (`engine: cards.rs:116-118`). The increase resets each round
(`engine: flow.rs:95`) and rises by 1 per paid reroll (`engine: shop.rs:208-212`, `cards.rs:412-414`), the agent's own included. Vouchers
are not redeemed in these games (`R27 facts` Q6; no `RedeemVoucher` in the Round 27 event streams, measured). No
tags exist without a skip, and there are no skips (Q3). Measured: every RR reroll row in Round 27 Stage B has price 5-11
and `interest_cap` / `floor` 25 / 25. Chaos the Clown was on the Ante 8 Boss entry board of 2 Stage A floor-stop
games (measured). A floor stop with a free reroll pending writes no reroll row, so these cases are invisible in
`rr_log`. Under B1's floor 0 a free reroll passes the floor check.

**Reroll count per exit (read).** The local `k` in `fire_rr` (`:1495`, `:1544`) is passed to `reroll_stop` as
`rerolls` (`:1531`); each exit is a new `fire_rr` call, so it starts at 0. The agent's own rerolls in the visit raise
the price but do not count toward cap5. `reroll()` asserts the floor before the step (`:1421-1424`) and after it
(`:1447-1448`) with `rr_floor(d, rrc)`, so a B1 reroll below $25 raises `RerollFail` unless `reroll()` is given another
floor.

**Where the stop is written (read).** `rr_log` columns are `RR_LOG_COLUMNS = ("kind", "k", *LOG_COLUMNS,
*RR_EVAL_FIELDS, *RR_FIRING_FIELDS, *RR_REROLL_FIELDS)` (`:1323-1328`). The stop is `firing_stop`, one of
`("swap", "cap5", "floor", "cash_joker", "illegal", "failure", "guard", "outcome")`, on every row of the firing.
`RRTracker.add` counts `stop_<reason>` per game (`:1571`). Eval rows log `dollars` (`:452`) but not the price or the
floor; only reroll rows log `price`, `interest_cap` and `floor` (`:1460-1461`).

## Q2. The minimal B1 change

**It must be a continuation after RR78 stops on the floor, not a config (read, inferred).**
- `floor_min = 0` keeps the interest cap in the floor (`:1372`). The reserve lives in R's `Config` (`:94`), apart from
  `RRConfig`.
- A config active from k = 0 at exit 23 would also change firings that end in `cash_joker`, `swap`, `cap5` or
  `outcome`: a reserve-blocked pair at an earlier k could become a trade. B1 must leave those firings byte-identical.
  The trigger (`stop == "floor"`) is known only when RR78's loop has ended (`:1531-1534`).
- Inside the triggering firing, the shelves at k below the stop were rerolled away under RR78's rules. B1 re-checks
  only the current shelf, then continues.

**What must stay byte-identical (read).** RR78's identity and logs are pinned in these places:
- `Config`, `CONFIG`, `ACTIVE` (`:88-100`) and `config()`; digest 1a1ade4acaf6 (measured at HEAD).
- `RRConfig` fields, `RR_CONFIG`, `RR_ACTIVE` (`:1311-1321`) and `rr_config()`; digest c0a5989a4cf8 (measured).
  `asdict(rrc)` enters the digest (`:1338`).
- `rr78_config()` (`:1354-1361`); digest 8c0bc9282171 (measured; equals `data/round27_rr78_966000/shop_baseline/
  shop13c_s1+ov2+shopLH2RR78AOa4/identity.json:630`).
- `RR_STOPS` (in the RR digest, `:1341`, and in the game-row columns `rr_stop_*`, `:1557-1559`).
- `RR_LOG_COLUMNS` (`:1328`), and the firing summary written into every row (`:1545-1548`). If B1 continued inside the
  same `rr_log` firing, the summary of RR78's own rows would change (`firing_rerolls`, `firing_stop`).
- `reroll()`'s floor assertions (`:1423-1424`, `:1447-1448`) and `reroll_stop` (`:1389-1400`). The default path must
  be unchanged. A B1 floor needs an optional argument (default: `rr_floor`) or a separate B1 function.
- Event labels: R's swap steps are labelled `RAO` (`RULE_LABEL`, `:781`), RR's rerolls `RR` (`:1305`), set by the
  hook's `rr_step` (`rust_scripted_shop.py:1574-1583`). Consumers: `shop25_check.exit_failures` (event slice
  `:645-650`, label counts `:652-655`), `shop25_check` prefix (`:715-716`), `round27_check.rule_event` (`:447-448`),
  and `ShopController.record_action` for swap steps (visit stats, `rust_scripted_shop.py:890`, `:1582`).
  Reusing `RR` / `RAO` for B1 steps breaks the label counts unless the checker knows B1. A distinct label, for example
  `B1R` for B1 rerolls and `B1` for a B1 swap, makes the prefix cut "the first event labelled B1*".
- Shop26's pins: any edit to `replacement_rule.py`, `rust_scripted_shop.py` or `rust_shop_panel.py` changes
  `shop26_stage_b.code_pins()` (`R27 facts` item 1), and a new module on the play path fails
  `tests/test_shop26.py:test_code_files_cover_a_played_game` (`R27 facts` item 2). Keep B1 inside existing modules.

**Arm grammar (read).** There is no parser. Arms are keys of `rust_scripted_shop.ARMS` (`:51-131`); behaviour comes
from flags. `rr_arm` is `rr` or `rr78` (`:137-139`), and `rr_antes` gives 4-8 for `rr78` (`:142-144`). Folder names
are `<agent>+shop<arm>`. `--arms` takes free strings (`rust_shop_panel.py:659`). Constraints in tests: `test_shop25.py:137`
forbids a third `rr`-flag arm (`R27 facts` item 5); `tests/test_round27.py:45-46` pins LH2RR78AOa4's dict. A new arm
with `rr78=True` plus a new flag keeps both green (inferred).

**Proposal (no code).** Arm `LH2RR78B1AOa4` = LH2RR78AOa4's dict plus `b1=True`. RR78 runs unchanged through
`rr_arm` and `rr_antes`. After `fire_rr` returns, B1 continues only when all of these hold: `stop == "floor"`,
`blinds_done == 23`, `ante == 8`, and the arm has `b1`. B1 is a separate log stream (`b1_log`) with its own k
continuing from `len(q_fired.rerolls)`, so the total stays at most 5. Its order:
1. Re-evaluate the current shelf with `Config(reserve=0)`, same seeds.
2. On `swap`: execute and stop.
3. On `outcome` / `failure` / `guard`: stop, as RR.
4. Else the gate: `cash_joker`, cap 5 total, `illegal`, floor 0 (`dollars - price < 0`). Then one reroll at floor 0
   and back to 1.

The separate stream is this note's proposal. The brief's other option keeps B1 inside the same `rr_log` firing, with k
continuing. What each breaks:
- **Same firing:** RR78's rows in that firing change (the summary is rewritten into every row, `:1545-1548`). A second
  eval at the same k fails `parse_firings`, and floor-0 rows fail `firing_failures` (Surprise 3). New stop names
  would change `RR_STOPS`, and so RR's digest. Firing match with RR78 then needs a cut inside the firing.
- **Separate stream:** RR78's `rr_log` stays byte-equal, but the event slice before the exit holds B1's events.
  `exit_failures`, the label counts and the step totals need B1-aware versions, plus a new stream in the panel and the
  recorder.

Identity: keep `rr` and `rr78` and add one block, e.g. `"b1": b1_config()` = {version, `rr78` block and its digest,
the R config at reserve 0 and its digest (1751dbeada56, measured), trigger, floor 0, total cap 5, gate order, labels,
owner, digest}. The B1 arm's identity is then RR78's plus one block, as Round 27 did (`tests/test_round27.py:54`).

Files and functions to touch:
1. `scripts/replacement_rule.py`: a frozen `B1Config` plus `B1_CONFIG` / `B1_ACTIVE`; `b1_config()`; `fire_b1(env, rw,
   seed, step, visit, prior: RRFiring, ...)`; a floor argument for `reroll` / `reroll_stop` (default unchanged), or B1
   copies of them; a `B1Tracker` (counters `b1_*`, `b1_log`, a `b1_track` for a B1 swap's retention). Untouched:
   everything in the list above, `Estimator`, `evaluate`, `execute`, `fire_rr`.
2. `scripts/rust_scripted_shop.py`: the ARMS entry; controller attributes beside `:785-787`; the hook after `fire_rr`
   (`:1584-1591`) calling `fire_b1` on the trigger; NextRound re-resolution when RR78 or B1 took a step (`:1592-1595`;
   19 of the 113 Stage B floor stops had 0 RR78 rerolls, so B1 can be the only step); retention watch and finish
   (`:1691-1719`, `:1736`); row fields and streams (`:1774-1775`); a Round 28 deal permission (see Q4) called from
   `ShopController.start` (`:815-820`).
3. `scripts/rust_shop_panel.py`: the identity block (`:256-262`); the `run_job` guard for B1's constants
   (`:295-300`); `STREAMS` / `arm_streams` (`:120-135`), merge (`:433`), summary and `record` (`:592`); the Round 28
   route (Q4).
4. A new `scripts/round28_check.py` (not on the play path) and `tests/test_round28.py` (Q7).

## Q3. The trigger

**`blinds_done == 23` at a shop exit is the last shop before the Ante 8 Boss in these games (read + measured).**
- `blinds_done` = the number of `BlindRecorder` rows (`scripts/owner_habits_rule.py:358-365`). A row is written per
  blind entered and finished (`scripts/blind_recorder.py:5-17`, `:142`). A loss ends the game, so 23 rows at a shop
  means 23 blinds played and beaten.
- A skipped blind writes no row (it is never entered). With a skip, the 23rd beaten blind would be the Ante 8 Boss
  (index 24), which wins and ends the episode (`engine: round.rs:33-35`; the wrapper ends at the win,
  `scripts/balatro_wrappers.py:26-27`). So no shop follows (inferred).
- Measured: in all 3,600 Round 27 Stage B game records (both arms, 3 copies; 2,425 distinct played games, since 1,175
  treatment records are zero-fill copies of control games) `blind_index == blind_no` for every blind row, no index gap
  (no skip) and no ante decrease. The same holds in the 1,178 Stage A treatment games
  (`archive/round27/from_mac/stageA_treatment/results.json`), whose `rr_log` evals also pair `blinds_done` 18-20 with
  ante 7 and 21-23 with ante 8. In the treatment's `rr_log`, every eval with `blinds_done` 18-20 has
  ante 7 and every one with 21-23 has ante 8. One exit-23 firing per game.
- The ante can fall only by a voucher (Hieroglyph): none is redeemed (`R27 facts` Q6, measured again in Round 27's
  event streams). A boss reroll (Director's Cut, Retcon, Boss Tag) needs a voucher or a skip
  (`engine: select.rs:111-136`). The Ante 8 Boss is drawn from the `boss` stream at `reset_blinds` after the Ante 7
  Boss (`engine: select.rs:146-156`, `:161-200`), so it is fixed before exit 23.
- `game.blind_on_deck` is set when the blind-select screen is built (`engine: select.rs:41-52`), on a skip (`:96`)
  and at `reset_blinds` (`:152`), all outside the shop. In the shop it still names the blind just beaten (inferred). Do not use it as the trigger.

**Predicate (read).** The trigger is an `rr_log` firing (eval rows) with `blinds_done == 23`, `ante == 8` and
`firing_stop == "floor"`. All three are written by RR78 before any B1 action (`replacement_rule.py:1510`, `:452`,
`:1545-1548`). Because the B1 arm is RR78 through that firing, the RR78 record (or the B1 game's own `rr_log`) fixes
eligibility before divergence. Notes:
- The last eval row's `k` equals `firing_rerolls`, and `dollars` and `inel_reserve` are on it.
- The price at a floor stop is not logged on eval rows, so a checker cannot re-derive a floor stop from the row alone.
  It reads `firing_stop`.
- Exit 23 is the game's last RR firing (no later shop), so the B1 arm's whole `rr_log` must equal RR78's.

## Q4. Exact-pair replay of spent games on Linux

**What is established across machines (read, campaign log `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`).**
- shop25: Linux = Mac on 963010-963019, copy s1, LH2RAOa4 and LH2RRAOa4, every stream including `rr_log` (row 819).
- Round 27 Stage A: Mac-played LH2RR78AOa4 prefixes matched shop25 controls, 187 of the 1,178 listed pairs on
  Linux-recorded deals 965050+ (measured from `round27/stageA/stageA_treatment.txt`; `LINUX_A`,
  `scripts/round27_check.py:91`). 12 of the 48 Mac control reruns were of Linux-recorded controls and matched end to
  end (`:95`, `:234`; row 945: all 7 gates PASS).
  This covers RR games up to the first Ante 7-8 step, and whole LH2RRAOa4 games.
- **UNKNOWN: RR78's Ante 7-8 path across machines.** The Linux half of Round 27's identity check
  (`~/personal_projects/balatro_rl/archive/round27/out/identity_linux`, 968000-968019 copy s1, both arms; row 942) was
  never compared: the owner cancelled the Mac half (row 943; `round27/retention.md`, "Not used"). No Mac game exists
  on those deals. To settle it, rerun LH2RR78AOa4 on Linux on the pilot pairs and compare end to end with the Mac
  record. The 7-8 rows carry state hashes (`hash_before`, `hash_after`, `sale_hash`, `buy_hash`), so the compare is
  strong.
- Engines: Linux runs the official manylinux wheel, sha256 07d093d1... (measured, `engine_provenance()`). The Stage B
  outs were played on the Mac wheel cded1ff5..., git `2342c2b9f` (measured,
  `archive/round27/from_mac/B01_treatment/manifest.json`).

**Recorded inputs on this box (measured).** Every Stage B out is at `~/personal_projects/balatro_rl/archive/round27/
from_mac/B01..B12_{control,treatment}/results.json` (+ `ckpt/`), alongside `stageA_treatment`, `stageA_rerun`,
`smoke_*` and the panels. Each results job carries `rows`, `events`, `blinds`, `hands`, `rr_log`, `rr_track`,
`lh_log`, `ao_log`, `identity` and more. `jobs/round27/run` (worktree at `2342c2b9f`) still exists on Linux.

**Panel tool support (read).**
- `--lh-deal-list` gives per-copy deal lists for LH arms and skips a copy with none (`rust_shop_panel.py:698-699`,
  `read_deal_list` `:819-840`, jobs `:778-780`). `--list-sha256` binds the file's bytes (`:700-701`, `:862-867`).
- `--round27-head` binds every start to git HEAD, with clean tracked gameplay files and a manifest holding the
  identities, engine wheel and deps; a restart must match it exactly (`round27_manifest`, `:893-929`).
- `round27_precheck` refuses `--record`, `--deal-list`, `--expect`, other production flags, scorer overrides and
  non-LH arms (`:843-890`). Output is counts and timing only (`:802-809`).
- What a Round 28 route needs:
  1. **Permission.** `check_round27_deal` refuses any arm outside `("LH2RRAOa4", "LH2RR78AOa4")` on 966000-967999
     (`rust_scripted_shop.py:259-260`, `:273-286`). `check_shop25_deal` admits 964000-965249 only to those two arms
     under `ROUND27_PRODUCTION=A` (`:298-312`). Both run in every worker (`:815-820`) and in the panel pre-check
     (`rust_shop_panel.py:752-757`). The B1 arm needs its own permission and production variable.
  2. **A head binding.** The `--round27-head` manifest generalised, or a Round 28 copy.
  3. **Mutual exclusion.** `round27_precheck` already refuses the older production flags (`:854-856`). A Round 28 flag
     must be added there, and the Round 27 flags refused on the Round 28 route.
  4. A `--list-sha256`-bound list of the floor-stop pairs, plus a hash-chosen sample of other pairs as skip checks.

**Fork from a saved state instead of replaying whole games? Not worth it (read).**
- Round 24's capture only deep-copies the snapshot dict R reads (`scripts/round24_replay.py:1-13`).
- Its analysis plays a round from that dict under a fixed public policy, with a sanitized deck and a fresh RNG, not the
  agent (`scripts/round24_clear.py:1-11`; `round24/facts2_plan.md` section 3).
- The engine's snapshot does carry the RNG streams (`engine: snapshot.rs:954`, `:1296`, `:1448`), so engine state
  could be restored. But the agent's side has no restore path: the greedy MaskablePPO, LH v2's per-game counter `k`
  (`scripts/lookahead_hand_rule.py:147-182`), the wrapper's step caps and counters, `BlindRecorder`, the controller's
  trackers and the event streams. Grep finds no `game_from_dict` or `from_snapshot` in `rust_scripted_shop.py`,
  `rust_shop_panel.py` or `balatro_wrappers.py`. Building one is new play-path code needing its own identity proof.
- Whole-game replay is cheap (estimate). Linux played RR78 at 183.6 worker-s per game, and LH2RRAOa4 at 173.5 (row
  942). That is a lower bound: those 20 deals include games that end early, while every pilot game reaches the Ante 8
  Boss. On the Mac, the long Stage A games (126.5-147.4 worker-s, row 944) cost 1.3-1.5 times the smoke's 100.0 (row
  938). Scaled the same way: about 15-17 worker-h for 113 pairs x 2 arms (an RR78 rerun plus B1), about 32-36
  worker-h for the 240 Stage A pairs.
- Models on Linux: this worktree has no `runs/`. The shop13c finals are in `~/personal_projects/balatro_rl/jobs/
  round27/run/runs/` (on the proposed-removal list in `round27/retention.md`) and in `~/balatro_backup/from_mac/jru/
  shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/` (measured by `ls`).
- Replaying the RR78 arm on Linux also settles the cross-machine UNKNOWN above. It gives a same-machine control, so a
  B1 pair never compares across machines.

## Q5. Randomness after the fork

**Independent named streams (read).** `Rng::seed(key)` advances only stream `key`, mixed with the hashed run seed
(`engine: rng.rs:1-13`, `:602-621`). A draw on one key does not move another.

**What a reroll draws (read).**
- The reroll itself: pay, then `reroll_body`, which removes the shelf's jokers and creates new ones
  (`engine: shop.rs:198-224`), then the jokers' `RerollShop` hook (`:228-234`).
- `create_card_for_shop` (`engine: shop.rs:108-162`) draws:
  - `cdt8` (`:117`);
  - `illusion`, with the Illusion voucher only (`:124`, `:144-146`);
  - through `create_card(... "sho")` (`:140`): `rarity8sho`, `Joker{r}sho8` and its `_resample{i}` keys
    (`engine: pools.rs:176-218`), the `Tarot` / `Planet` / `Spectral` pools with append `sho`, `frontsho8` for playing
    cards (`:470`), `etperpoll8` for every shop joker (`:481-483`), `ssjr8` with the rental modifier only (`:491-494`),
    and `edisho8` (`:498-503`).
- `soul_` keys only for `soulable` specs; the shop uses `CardSpec::new`, which is not soulable
  (`engine: pools.rs:105`, `:420-453`).
- Creating a To Do List draws `to_do` (`engine: card.rs:839`, via `pools.rs:321-331`).

**What the Ante 8 Boss draws (read).**
- The deck shuffle at each round start uses `nr8` (`engine: flow.rs:120-124`). It sorts by sort id first, then
  shuffles (`engine: area.rs:1031-1058`).
- Amber Acorn uses `aajk` (`engine: event.rs:269-272`); Bell and Heart use `cerulean_bell` and `crimson_heart`
  (`R27 facts` Q3).
- Joker and consumable effects use their own keys, and cards created during the blind use other appends (for example
  Vagabond `vag`, `engine: joker/batch_b.rs:328`).
- None of these is drawn by a reroll (inferred from key construction; the boss-time keys were not enumerated).
- Exception, `to_do`: a reroll that shows a To Do List advances `to_do`, and a To Do List created during the boss would
  draw a different hand. To Do List is common (`rarity: Some(1)`, `jackdaw-data/src/generated.rs:2212-2218`), so
  Riff-raff could make one, but only with a free joker slot (`engine: joker/batch_d.rs:192-200`). The board is full at
  a floor stop (R returns `free_slot` otherwise, `replacement_rule.py:456-457`), so this needs the agent to sell a
  joker before the boss starts. Edge case, not observed.
- The deck shuffle sorts by sort id. Rerolls advance the global sort-id counter (`engine: pools.rs:309-317`), but every
  card created later still sorts after the deck cards, so the shuffle input order is unchanged (inferred).
- Pool flags: shop cards are marked in `used_jokers` on creation (`engine: pools.rs:333-340`). Each removal clears its
  name unless a joker or consumable of that name is held (`engine: cards.rs:232-242`). `leave_shop` removes every
  shop card (`engine: shop.rs:366-385`). So at the boss the flags do not depend on how many rerolls happened, when
  nothing was bought (inferred).

**Channels by which a reroll-only B1 can still change the boss (read).**
1. **Flash Card**: +Mult per reroll (`engine: joker/batch_e.rs:193-203`). Held at 1 of 113 Stage B floor-stop boss
   entries and 0 of 240 in Stage A (measured, entry boards). `held_flash` is logged (`replacement_rule.py:1515`).
2. **Cash in the agent's observation (read, not observed).** The engine encoder's global features include dollars at
   index 12, the interest bracket and money above the interest floor (`/home/lostcase/personal_projects/jackdaw-wt/
   score-api-023/crates/jackdaw-env/src/observation.rs:683`, `:807-846`; documented at
   `site-packages/jackdaw/env/observation.py:28-47`). obs v2 zeroes only listed slices of `global` (159-211, 227-228,
   230-231 under gate F) and says the interest bracket stays (`scripts/public_view.py:8-12`), so index 12 and 233 pass
   through (inferred; the v2 code path itself was not traced). The greedy
   network still makes the boss decisions LH does not route, and all of them where LH steps aside. LH v2's own draws
   are seeded by a per-game constant and its call count `k` (`lookahead_hand_rule.py:220-230`, `:364`), which B1 does
   not change. Lower cash can change the network's choices.
3. **Cash-scaled effects** (Q6).
- Measured, small: 3 recorded pairs (2 in Stage B, 1 in Stage A) whose only Ante 7-8 step was a reroll-only firing at
  exit 23. All 3 have the same Ante 8 Boss `outcome`, `chips`, `hands_played`, `discards_used`, `blind_key` and the
  same hand rows (type, chips, mult, total, debuffed), with different entry cash. All lost, none held Flash Card.
  This cannot bound the effect.
  Round 27 as a whole: 312 games rerolled at 7-8 without a swap went 17 up / 17 down in blinds, wins +1 / -2
  (`advisor/round27_result_opus_r1.md:102`). Most of those rerolls were at earlier shops.

**Buys and sells (read, partial).** `buy_from_shop` and `sell_card` (`engine: shop.rs:254-350`) draw no RNG directly
(grep: the only `rng` calls in `shop.rs` are at `:117-181`). UNKNOWN: the add-to-deck and sell hooks of every joker
R may buy (classes S, C, G, N, K) or sell (S, D). Settle it by grepping `joker/*.rs` for RNG calls in the add and sell
contexts. A B1 trade changes the board, so the boss is expected to differ anyway.

## Q6. Money after exit 23

**Cash-dependent effects in the boss (read).**
- **Bull** (+chips per dollar, including money earned earlier in the hand) and **Bootstraps** (+Mult per `dollars`
  held, the step not read) (`engine: joker/batch_b.rs:166-170`, `:199-206`). The `cash_joker` stop covers both, but only when held at the
  evaluation (`replacement_rule.py:1379-1381`). Gaps:
  - A B1 trade may itself buy Bull or Bootstraps (`BUY_CLASSES` includes C, `:141`). R scores it on the post-trade
    dict, where dollars are exactly `a` (`:406-407`), so the score check sees the low cash.
  - Bull and Bootstraps are uncommon (`rarity: Some(2)`, `jackdaw-data/src/generated.rs:3259-3265`, `:4895-4901`).
    Riff-raff makes commons only (`engine: joker/batch_d.rs:202-208`), so it cannot add them. Judgement or another
    any-rarity maker could, with a free slot (none at a floor stop unless the agent sells first). Not observed.
- **Vagabond**: creates a Tarot on each hand played with dollars <= `extra` = 4 (`engine: joker/batch_b.rs:323-333`;
  `generated.rs:2568-2597`). Not covered by
  `cash_joker`. Held in 0 of the 353 floor-stop boss entries (measured).
- **Agent observation** (Q5 channel 2). Not covered.
- **The Hermit** adds `min(dollars, extra)` (`engine: consumables/run.rs:83-86`; `extra` not read). It matters only
  for Bull or Bootstraps.
- **Credit Card** (`bankrupt_at`) widens `unaffordable` (`rust_shop_state.py:234-236`) but not `reserve` (`:384`).
  Under reserve 0, `a >= 0` still forbids debt. Held on 2 Stage B floor-stop boss entries (measured).
- **Not relevant:**
  - Interest is paid at round end (`engine: round.rs:350-352`). The game ends at the Ante 8 Boss (won or lost).
  - The Ox zeroes cash (`engine: blind.rs:326-331`), but it is not a showdown boss.
  - `chips_dollar_cap` (`engine: scoring.rs:116-120`) is a challenge modifier.
  - Wraith sets cash to 0 (`engine: consumables/run.rs:138-146`), and it does not depend on cash.
  - Money-earning jokers (To Do List, Rocket, Golden and others) add cash; none needs it.
- **The $25 reserve after the last shop.** It protected interest and later shops (R's economy). Neither exists after
  exit 23 (inferred). The remaining cash uses are the four in the list above.

## Q7. Check tooling to reuse

**`scripts/round27_check.py` (read).**

| Piece | Lines | Reuse for Round 28 |
|---|---|---|
| `games_of`, `cell`, `read_out`, `out_jobs` | `:161-192`, `:290-306` | As is |
| `pin_failures` (gate 2) | `:321-342` | Change: the reference is the recorded LH2RR78AOa4 identity (`data/round27_rr78_966000/.../identity.json`), not shop25's LH2RRAOa4; the treatment adds the `b1` block |
| `manifest_failures`, `out_complete_failures`, `set_failures`, `completeness_failures` (gate 1) | `:345-405` | Reuse; the expected set becomes "pairs whose RR78 record has an exit-23 floor stop" plus a hash-chosen skip sample |
| `game_failures` (gates 3, 7) | `:413-437` | Not as is on the B1 arm: `exit_failures` compares the event slice before each exit with RR's steps (`shop25_check.py:645-650`), and B1's events sit in that slice; it needs a B1-aware slice. Reuse the `rr_log` part with scope 4-8 (`scope`, `:145-153`); add B1 accounting: step totals (`shop25_check.py` `engine_steps == agent_steps + rule_swaps + rr_steps`, `:557`) must add B1 steps, and B1 rows have floor 0, reserve 0 and a total cap of 5 |
| `late_steps`, `rule_event` | `:440-448` | Replace: the divergence point is the first B1 event (B1 label or `b1_log` `events_before`), not the first 7-8 RR step |
| `firing_match_failures` (gate 4) | `:451-466` | Change: the B1 arm's whole `rr_log` must equal RR78's, timing removed (exit 23 is the last firing) |
| `prefix_failures` (gate 5) | `:469-505` | Change: cut at the first B1 event; blind rows 1-23 equal; with no B1 step (a trigger whose re-check is `outcome` / `failure` / `guard`, or an immediate floor-0 stop) the whole game equals RR78's |
| `end_to_end_failures` (gate 6) | `:508-512` | As is, for the Linux RR78 reruns vs the Mac record (cross-machine) and for skip-sample pairs |
| `cmd_identity` | `:1037-1083` | Reuse for the cross-machine compare |
| `deal_diff`, `win_diff`, zero fill | `:561-585` | Reuse; for B1 pairs the blind difference equals the win difference (the boss is blind 24) |
| Stage A / B sizing and stops | `:661-690` | Not reusable; the pilot's net-flip rule is new |

**`tests/test_round27.py` (read).** 22 test functions (48 collected with parameters, row 924). The `pair` fixture plays copy s1 on spent deal 963000
(`:24`, `:96-98`). That deal has an **exit-23 floor stop at k = 0 with $20 and `inel_reserve` 8** in Round 27's
smoke treatment (measured, `archive/round27/from_mac/smoke_treatment`). So does 963019 (k = 1, $26, `inel_reserve`
0). Both are in the smoke range, which needs no production flag (`R27 facts` Q7), so a B1 null test and a live test
can use them.
- Reusable patterns: the identity test (`:42-58`), the `run_job` guard test (`:61-64`), the worker and CLI permission
  tables (`:167-330`), the gate-mutation tests (`:125-160`, `:375-455`).
- Round 28 tests to add:
  - B1 digests leave 1a1ade4a, c0a5989a and 8c0bc928 unchanged;
  - B1 equals RR78 when the trigger does not fire (a whole game);
  - on 963000, B1's `rr_log` equals RR78's, and the first B1 event follows RR78's floor-stop firing;
  - the floor-0 and total-cap-5 boundaries;
  - B1 refused outside the trigger.

## Implications for the plan

1. Build B1 as a continuation after RR78's floor stop, in its own stream (`b1_log`) with its own labels and counters.
   Change none of R's, RR's or RR78's constants, columns, stop names or digests.
2. Before freezing, choose the pilot pool: the 113 Stage B forks, the 240 Stage A forks, or both (353). Decide whether
   the 5 exit-23 `illegal` stops stay outside the trigger.
3. Replay whole games on Linux: rerun LH2RR78AOa4 and play B1 on the same listed pairs. The rerun settles the
   cross-machine UNKNOWN (an end-to-end match with the Mac record) and gives a same-machine control. Skip a fork
   facility.
4. A Round 28 route in the panel: a deal permission for the B1 arm on the spent blocks, a head-bound manifest, a
   sha256-bound per-copy list, and mutual exclusion with the Round 27 flags.
5. The net-flip count is two-sided even without a trade. Flash Card, the network's cash feature and Vagabond (by
   reading; none observed in the 3 measured pairs) can move a reroll-only game. Count gains and losses separately and report reroll-only pairs apart from
   trade pairs.
6. The checker is Round 27's with a new divergence point (first B1 event), firing match over the whole `rr_log`, B1
   accounting, and RR78's recorded identity as the pin reference.
