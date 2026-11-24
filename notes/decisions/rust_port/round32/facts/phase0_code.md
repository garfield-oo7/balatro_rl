# Round 32 Phase 0 facts: code and capture (child C)

Written 24 Nov 2026 by a read-only facts agent (Opus 5.5, high) for the Round 32 pre-registration and build. Brief:
`round32/phase0_brief_code.md`. Agreed text: `round32/lever_decision.md` (items 1-12). Facts only, no plan. Every
recommendation is marked **Recommendation**. Anything not read directly in code or measured is marked **inferred**.

## Summary

The engine already gives Round 32 what it needs to watch every step. `Game.state_hash()` is SHA-256 of the canonical
snapshot, and that snapshot includes the RNG streams. The play loop's `trace` already hashes every engine step,
including RR78 rerolls, R trades and AO swaps. On 1,772 Round 31 records, every RR78 reroll and R trade hash sits in the trace, the trace length always equals
`engine_steps`, and `engine_steps` always equals network steps plus RR steps plus AO swaps. The trace is switched on only under the Round 31 admission, and no
post-reset hash exists (G1). `Game.clone()` gives an exact, independent copy: a stepped clone matched the live game's
hash, and the live game did not change. Continuation with replaced RNG works only through `from_dict` on an edited
snapshot. No API continues the network's whole env stack from a cloned state (G2). The voucher redeem is in the action
table and legal whenever the voucher is affordable. The network never chooses it: 0 redemptions in 4,282 Round 29
games and 0 network redemptions in 369 legal Round 30 voucher slots (G3). The three shop13c finals on Linux match the
code pins. `manifest.json` has no pin in code (G4). Every engine read the recorder needs is `&self` in Rust. Measured
on six states of one deal (none in `pack_opening`, no jokers held), the reads left the live hash, the table generator,
the table and the mask unchanged. One late shop state is about
48.7 KB raw and 4.6 KB gzip. At the first shop the deck is 83% of the raw bytes (36,037 of 43,525). Content dedup pays inside a shop visit, not across visits
(C7a). The missing pieces are a Round 32 admission and route, a capture object with hook points at the shelves, pack
contents, RR78 rerolls and exit, a per-pair R record, and a public-only decision-state writer (C8).

## G1. A post-step engine hash that covers helper steps: yes, with two gaps

- **The hash.** `Game.state_hash()` returns "the SHA-256 hex digest of the canonical snapshot" (wheel:`core/game.py:188-190`).
  The binding is `jackdaw_core::canon::digest(&self.inner.snapshot())` (jd@v0.2.3:`crates/jackdaw-py/src/lib.rs:501`).
  `digest` is `Sha256::digest(encode(v))` (jd@v0.2.3:`crates/jackdaw-core/src/canon.rs:23-26`).
- **It covers the RNG.** The snapshot holds `rng` with `seed`, `hashed_seed` and `streams` (21 streams at the first
  shop of deal 980000, `probe.py`). A step that moves any stream changes the hash.
- **What it cannot see.** It hashes the snapshot only. It misses the runtime that a snapshot does not carry: the
  card-area memo (the deck's limit, the shop's voucher slots, a removed shop's areas) and hand highlights
  (wheel:`core/game.py:103-110`). It also misses all wrapper state: the table generator `_np_rng`, the
  `obs_compat` record, `RunWrapper` counters.
- **Every engine step already gets a hash in the trace.** `play_seed(..., trace=)` appends (step, action, hash after)
  for the main-loop step (`scripts/rust_scripted_shop.py:2251-2252`). It also adds each scripted block's (action, hash)
  pairs with `scripted_trace` (`:1801-1805`):
  - RR78 rerolls (`replacement_rule.py:1435`, `hash_after` at `:1441`, `out.trace.append` at `:1541`);
  - R's sale and buy steps (`replacement_rule.py:582-586`, appended at `:1523`);
  - added to the trace at `rust_scripted_shop.py:2064-2065`;
  - AO swaps (`joker_order_rule.py:425-431`), added at `rust_scripted_shop.py:2137-2138`.
- **Measured on real records** (`g1check.py`, `g1check3.py`; Round 31 shadow 467 + pilot 1,305 games, arms
  LHF2RR78LDsAOa4 / LHF2RR78LDAOa4, same RR78 and AO code as the baseline):

  | Check | Result |
  |---|---|
  | `len(trace) == row.engine_steps` | 1,772 / 1,772 |
  | trace steps are 0..n-1 with no gap | 1,772 / 1,772 |
  | RR78 reroll `hash_after` found in the trace | 18,657 / 18,657 |
  | R `sale_hash` / `buy_hash` found in the trace | 1,705 / 1,705 each |
  | `engine_steps == agent_steps + rr_steps + rule_swaps` (`g1check3.py`) | 1,772 / 1,772 |
  | sum of `ao_log.swaps` == `rule_swaps` | 1,772 / 1,772 |
  | `rr_steps` == reroll rows + 2 x R trades in `rr_log` | 1,772 / 1,772 |

  `ao_log` holds no hashes. AO coverage follows from the rows above: the trace has one entry per engine step, and
  the engine steps are exactly the network steps, the RR steps and the AO swaps. The traces hold 246,721 entries, a
  mean of 139 engine steps per game.
- **Gap 1: the switch.** `run_job` builds the trace only when `route_records()["trace"]` is true. That is true only
  under the Round 31 admission env (`rust_shop_panel.py:344-349`, `:473`). A Round 32 route needs its own switch.
- **Gap 2: no post-reset hash.** The first trace entry is the hash after step 0. Nothing records the hash right after
  `env.reset` (`rust_scripted_shop.py:1838`) **(sub-agent, confirmed by my read of `_play_seed`)**.
- **Cost.** `state_hash` took 1.44 ms per call at the first shop (`probe.py`, Linux, 50 calls). At 139 steps per game
  that is about 0.2 s per game against about 104 s (Mac) or about 281 s (Linux) of play (**inferred**: later states are
  somewhat larger).

## G2. A clone or snapshot API for a same-state continuation: three answers

1. **Exact game clone: yes, measured.** `Game.clone()` and `Game.freeze()` call the Rust clone
   (wheel:`core/game.py:179-186`; jd@v0.2.3:`lib.rs:496`). It took 0.006 ms. In `probe.py`, the first shop of deal
   980000 was cloned and the clone stepped OpenBooster. The live hash was unchanged. Then the live game stepped the same
   action, and the clone's hash equalled the live hash. A clone carries the live RNG, so it continues the **real** game,
   hidden draws included.
2. **Continuation with replaced RNG: only by the dict route.** `Game.from_dict(snapshot)` builds a run from an edited
   snapshot (wheel:`core/game.py:95-97`). Round 24 uses this route: `sanitize` swaps the deck for the public pool and the
   RNG for `fresh_rng(seed)` (`scripts/round24_clear.py:39-53`). In `probe.py`, `from_dict(to_dict())` had an equal hash
   and an equal hash after one OpenBooster step. That is one step only, and the hash cannot see the runtime that
   `from_dict` restarts. `clone().replace_state(edited)` keeps that runtime (wheel:`core/game.py:103-110`;
   jd@v0.2.3:`lib.rs:154-`), but no code or test in the repo uses it for a continuation.
3. **Env-level continuation for the network: no API.** The network acts on the full wrapper stack. Its state includes the
   `CompatGymEnv` table generator, `obs_compat`, the hand memo, and `RunWrapper` counters. The only tool that puts a
   game into an env is `tests/test_rs_support.py:267` `install_game`. It is test-only and writes private fields of the
   0.2.3 wheel. It does not reset `_np_rng` and needs a `record` to seed `obs_compat`. A Phase 2 continuation under a
   named fixed public policy can step a bare `Game`, as `round24_clear.py` does.

## G3. Zero voucher redemptions: never chosen (legal and in the table)

- **Counted.** `vouch.py`: 4,282 Round 29 Stage B games (1,282 LHF2RR78AOa4 treatment, 3,000 LH2RR78AOa4 control) hold
  206,466 shop and pack events: OpenBooster 7,822, PickPackCard 7,504, NextRound 70,460, BuyCard 37,745, Reroll 60,931,
  SellJoker 16,088, UseConsumable 5,302, SkipPack 614. RedeemVoucher 0. **SellConsumable 0** as well.
- **Not absent from the table.** `RedeemVoucher` is action type 12 (`jackdaw.env.action_space.ActionType`). The table
  skips only types 21 (RerollBoss) and 22 (BuyAndUse) (`scripts/compat_env.py:57`, applied at `:279-280`).
- **Not wrapper-masked or rule-masked for this arm.**
  - `RunWrapper.action_masks` masks idle types 15-20, the Bell forced-card combos and the optional shop-swaps rule
    (`scripts/balatro_wrappers.py:264-292`). It never touches type 12.
  - `ShopController.restrict` returns the mask unchanged for an arm with `scripted=False, money=False` and no `search`
    (`rust_scripted_shop.py:1319-1328`). LHF2RR78AOa4 is that arm (`:132-133`).
  - `ctrl.act` returns None when `scripted` is False (`:1360-1363`). This arm has no AF, K, AOV or DC step.
  - The network call is `model.predict(obs, action_masks=m, deterministic=True)` (`:1940`).
- **Legal when affordable, measured.** The Round 30 smoke (24 games, arm LHF2RR78DCAOa4, 980000 range) logs each
  visit entry's voucher slot with its table index and mask bit (`round30_entry`, `rust_scripted_shop.py:656-672`).
  `vouch2.py`: 433 slots; 369 had a table index and were legal; all 369 were affordable at entry; 64 had no index. The
  18 redemptions were all DC's (`rule == "DC"`, Director's Cut). The network redeemed none.
- **Why an unaffordable voucher has no index.** `probe2.py`, first shop of 980000, $8, voucher $10. The engine's
  `type_mask` omits type 12. `Game.check(RedeemVoucher(0))` returns "can't afford the voucher".
- **Earlier finding.** shop19's money facts found the same on arm AO: 0 redemptions in 900 games although the voucher
  was legal at every affordable Ante 4+ visit (`notes/decisions/rust_port/shop19/facts/money.md:130-138`).
- **Scope of the claim.** "Never chosen" is measured on the DC arm (24 games) and shop19's AO arm. For LHF2RR78AOa4
  itself it follows from the code path above, which no Round 29 record can show directly, because Round 29 did not log
  masks (**inferred**, strongly supported).

## G4. The three shop13c finals

| File | sha256 (full) | Pin in code |
|---|---|---|
| `shop13c_s1/final.zip` | `164f0d2cc0358cbb461d181a39eacd54ff9136a05db58c9041a531fd376eaa20` | `scripts/shop20_check.py:80` |
| `shop13c_s2/final.zip` | `e0a25f7e0112ce558d0700d635a9a056391ad1c06aceb923a2cbbd2e1e174d02` | `:81` |
| `shop13c_s3/final.zip` | `68de30e4347998cc0929ccb4fe9cd1202d3e400f49612e49aae8fd640087e7ce` | `:82` |
| `shop13c_s1/manifest.json` | `7a0bd584f514dd1013d6740980c05b53d8f3ee36a0bfbf1adff5f89592696a99` | none |
| `shop13c_s2/manifest.json` | `0ff1333ae96609da1b5203723e56216ec3fc6f33f4bcabec555edadc16b5ea9a` | none |
| `shop13c_s3/manifest.json` | `83a6cc52f9c22e53358085222c1b4917b4cf51af579deddaa4f73772689a61d6` | none |

- **Linux.** I ran `sha256sum` on `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/
  shop13c_s{1,2,3}/{final.zip,manifest.json}`, and all six match the table. The sub-agent found the same six values in
  the `runs/` folders of five older worktrees (`jackdaw-rust-upgrade`, `round27-…`, `round29-…`, `shop26-build-…`,
  `shop26-run-…`) **(sub-agent)**.
- **Different files with the same name** (smoke runs, **inferred** from the path) **(sub-agent)**:
  `balatro_backup/from_mac/jru/shop13_work/smoke/…/shop13c_s1/` (82922b9d…) and `…/smoke_old/…` (0a43027e…). They
  match no pin.
- **Not on Linux.** `archive/jru/shop20_work/run/runs/…` does not exist on this box. The round32 worktree has no `runs/`.
  The panel loads `ROOT / runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_sK/final.zip` (`rust_shop_panel.agent_row`), so
  a job copy needs the files copied in, with sha256.
- **Mac (from notes only).** `round29/retention.md:3-7` gives Mac `archive/jru/shop20_work/run/runs/...` with final.zip
  164f0d2c / e0a25f7e / 68de30e4 and manifest 7a0bd584 / 0ff1333a / 83a6cc52, as 8-hex prefixes. `round31/retention.md:39-41`
  says the pilot used "the six pinned shop13c files" from Mac `archive/jru/shop20_work/run/runs/` or
  `archive/jru/shop19_work/aov/runs/`, with no hex. `notes/decisions/disk/backup/mac_only.sha256:165-167` lists the full
  final.zip values for the Mac `shop19_work/aov` path, equal to the Linux values **(sub-agent)**.
- **Where they are checked** **(sub-agent)**: `PINS` is re-exported by `shop22_check.py:94`, `shop25_check.py:125`
  and `round29_check.py:152`. It is checked at the Round 29 launch (`rust_shop_panel.py:1590-1591`), the Round 30
  launch (`:2004-2005`), per output (`round29_check.py:638-639`) and per game (`round31_check.py:556`). The game
  identity hashes the model at `rust_shop_panel.py:268`. Code only reads `manifest.json` for `obs_version`
  (`rust_shop_panel.py:218-253`).

## C1. What the route records today, and where each item 4 field comes from

### Streams of an LHF2RR78AOa4 game

`run_job` writes one JSON line per game (`rust_shop_panel.py:491-498`). The streams are `events`, `hand_events`, the
row, and `arm_streams(arm)` (`:181-195`). For this arm:

| Stream | Written by | Holds |
|---|---|---|
| `events` | `event()` (`rust_scripted_shop.py:1582-1600`), appended at `:2155`, and by every rule's `on_step` | one row per shop or pack step, network and rule: seed, ante, phase, action name, key, set, cost, dollars (pre-step), rule label. `step` only under the Round 31 admission (`r31`, `:1848`) |
| `hand_events` | `HandEventWrapper.step` (`rust_shop_panel.py:97-117`) | SellJoker / UseConsumable taken in `selecting_hand`; `step` on Round 29/30/31 routes |
| `blinds`, `hands`, `game_end` | `BlindRecorder` (pinned file) | per blind: entry and end boards (joker JSON strings), dollars, hands and discards, target, outcome; per hand: type, chips, mult, total |
| `af_changes`, `af_sales` | AF tracker | empty in this arm |
| `ao_log` | `jor.Tracker.add` (`joker_order_rule.py:460-467`) | one row per AO firing: step, visit, ante, reason, swaps, changed, board and sort ids before and after, copy targets |
| `lh_log`, `lhf_exec` | LH v2 / LHF | hand play only |
| `rr_log` | `fire_rr` (`replacement_rule.py:1487-1553`) | `eval` rows (R's counts, best pair, outcome, stop) and `reroll` rows (action, price, dollars before and after, interest cap, floor, `hash_after`) |
| `rr_track` | `RRTracker` | retention of RR's buys |
| `offers` | `shop_offers` under `--offer-log` (`rust_scripted_shop.py:1564-1579`, `:1898-1899`, `:2177-2181`) | key, set, cost, sort_id, edition per shelf item at each network `shop` decision, plus a `bought` row. Not written in Round 29 (no `offers` key in the archive line) |
| `trace` | `play_seed(trace=)` | Round 31 route only (G1) |
| row | `_play_seed` end (`:2278-2322`) | counters, `visits` (dollars_in, buys, rerolls per visit), `interest` per round, `engine_steps` |

### Steps that run outside the network's `env.step` call

The network's step is the one `env.step(int(a))` at `rust_scripted_shop.py:2224`. These helper steps call `env.step`
themselves, on the same top env (`HandEventWrapper`), inside the loop iteration of the network's exit proposal:

| Helper | Step call | Called from | Pre-step callback |
|---|---|---|---|
| RR78 reroll | `replacement_rule.py:1435` (`reroll`) | `fire_rr`, `rust_scripted_shop.py:2059-2060` | `rr_step(s, fa)` (`:2048-2058`), via `on_step` (`replacement_rule.py:1432-1433`) |
| R trade (sale, then buy) | `replacement_rule.py:582` (`execute.play`) | `fire_rr` on outcome `swap` (`:1521`) | same `rr_step` (`:579-580`) |
| AO swap | `joker_order_rule.py:425` (`play_moves`) | `jor.fire`, `rust_scripted_shop.py:2130` | none; `exec_relabel` after (`:2131`) |

The R trade check itself (`evaluate`, `replacement_rule.py:435-558`) makes no live step. It reads the snapshot, scores
with the Estimator and runs pre-flights on throwaway copies, with `isolation_state` asserted around each
(`:1501-1510`, `:501-506`). Every helper step passes through `HandEventWrapper.step` (`rust_shop_panel.py:97-117`),
so a hook there sees every engine step. Its Round 30 `exec_row` already logs each executed action with its rule label
and a `scripted` flag (`:124-143`).

The network itself takes every other shop step: buys, rerolls, pack opens and picks, SkipPack, sells, consumable use,
and the exit proposal. `ctrl.act` and `ctrl.restrict` do nothing in this arm (G3).

### Item 4 fields

"R" = recorded now; "H" = a small hook at the named point, reads only; "E" = needs a new engine read. Every "H" below
reads the decision snapshot `d = rs3.snapshot_of(rw.cache).d` (`rust_shop_state.py:321-331`). The loop already reads it
at every `shop`, `pack_opening` and `round_eval` decision (`rust_scripted_shop.py:1877`), memoised per step.

| Field | Status | Where now, or the hook point |
|---|---|---|
| Shelves at entry | H | Main loop, first `shop` decision of a visit: `len(ctrl.visits)` grows in `ctrl.observe` (`:1879`, `:1245-1250`). `d.areas.shop_jokers / shop_booster / shop_vouchers`. `offers` holds keys and costs, but is off on Round 29 routes |
| Shelves after a network reroll | H | The next loop iteration's decision (`:1877`) |
| Shelves after an RR78 reroll | H | `rr_step` sees the pre-step snapshot of each next rule step (`:2048`). The last post-reroll shelf is the snapshot `fire_rr`'s caller re-reads (`:2068-2070`). Inside `reroll`, `after` is that same memo (`replacement_rule.py:1440`). `rr_log` reroll rows hold no shelf today |
| Shelves at the network's proposed exit | H | `snap` at the iteration where the network chose NextRound, before RR (`:2045`) |
| Shelves after the last scripted step | H | `snap` re-read after AO (`:2139-2141`) or after RR (`:2068-2070`) |
| Pack contents | H | `pack_opening` decisions: `d.areas.pack_cards` and `d.pack` (kind, choices_remaining, return_phase), measured in `probe.py`. `offers` skips this phase (`phase == "shop"`, `:1898`) |
| Offer identity | R (partly) / H | `sort_id` in `offers` (off in Round 29) and in R's eval rows (`buy_sid`, `sell_sid`). Every shelf card dict carries `sort_id` |
| Exit reason / offer fate | H | Network exit = the NextRound event with rule `""`. RR78 `firing_stop` and AO `reason` are R. An offer's fate (bought, rerolled away, left at exit) needs a join of shelf sort ids across steps |
| Cash | R / H | `events.dollars` (pre-step), `visits.dollars_in`. Full: `d.game.dollars` |
| Sale values | H | `d.areas.jokers[i].costs.sell_cost`; R's chosen pair `sell_value` is R |
| Interest cap | R (RR rows) / H | `rr_log.interest_cap` on reroll rows; `d.game.interest_cap`, `interest_amount` |
| Interest paid | R (recomputed) | Row `interest`: `rs3.round_interest` on the `round_eval` state at each CashOut (`rust_scripted_shop.py:1283-1284`; `rust_shop_state.py:244-259`). The engine adds interest into one total, `sim.pending_cashout` (blind reward, hands, joker dollars, tags, interest), set by `evaluate_round` (jd@v0.2.3:`round.rs:322-355`) and paid by `cash_out` (`shop.rs:28-32`). No engine field holds interest alone; the formula matches (`round.rs:349-352`) |
| Reroll price, free rerolls | R / H | `events.cost` for Reroll (`rust_scripted_shop.py:1594-1596`); `rr_log.price`. Full: `d.current_round.reroll_cost`, `free_rerolls`, `reroll_cost_increase`, `round_resets.temp_reroll_cost`, `game.base_reroll_cost` |
| Ordered board, editions, counters | R at blind entry and end / H | `blinds.entry_board`, `end_board`; `ao_log` before and after. Per decision: `d.areas.jokers` in order, with `edition`, `stickers`, `ability` (live counters), `debuff`, `facing` |
| Deck summary and card-level deck | H | `d.areas.deck` (plus hand, discard, play). Each card: `base.value / suit`, `center` (enhancement), `edition`, `seal`, `ability.perma_bonus`, `debuff`, `stickers` |
| Hand levels | H | `d.hands[type] = {level, chips, mult, played, played_this_round, visible}` |
| Consumables | H | `d.areas.consumables`; uses are R in `events` (shop) and `hand_events` (hand) |
| Vouchers owned / offered | H | Owned `d.sets.used_vouchers`; this ante's `d.current_round.voucher`; shelf `d.areas.shop_vouchers` |
| Action and decision point | R | `events` (action, key, cost, dollars, rule). The pre-action step only under `r31`. `exec_row` on Round 30 routes |
| Each scripted rule's stop reason | R | RR78 `firing_stop` (cash_joker, cap5, illegal, floor, guard, failure, outcome, swap) and `outcome` per eval (`replacement_rule.py:1323`, `:1519-1534`); AO `reason` |
| Every R pair | R (counts) / H | `rr_log` eval rows hold counts and the best pair only. The per-pair list is `Firing.pairs` (`replacement_rule.py:496-551`, appended at `:507`): sell index and key, buy slot and key, cost, sale value, cash after, status, `mean_new`, `r`, `lb`, `passes`. It is reachable after `fire_rr` returns as `q_fired.evals[k].pairs` (drop the arrays `post` and `new`). Ineligible pairs are counts only (`inel_*`, `:473-475`). Their reason can be recomputed offline: `ineligible(d, i, c, owns_stone, cfg)` is a pure function (`:374-389`) of the recorded snapshot |
| Menu information | H | Sol r1 defines it as enough to tell engine legality from wrapper availability and rule exclusions (`advisor/round32_lever_sol_r1.md:24`). Reads: `rw.action_table`, the base mask `inner.action_masks()`, the network mask `m` (`:1927-1940`), and `inner.last_mask` (C3) |
| Decision-state artifact | H | `d` itself (C7a), keyed to the step, the visit and offer `sort_id`s. Legality: `inner.last_mask` and the table (C3). Targeting state: the table's `card_target`, plus `Game._g.consumable_target_info(area, i)` and `default_targets(area, i)`, both `&self` (jd@v0.2.3:`lib.rs:311`, `:321`). "Continuation inputs" has no definition in the lever briefs or advisor notes (grep); the pre-registration must define it |

No field needs a new engine read. Every field is in `Game.to_dict()`, in a table or mask the wrapper already holds, or
in an existing rule object.

## C2. Engine reads

**Every read the recorder needs is `&self` in Rust.** jd@v0.2.3:`lib.rs`: `snapshot` (`:144`), `scoring_cards`
(`:207`), `view` (`:244`), `env_state` (`:395`), `legal_actions` (`:472`), `bot_view` (`:477`), `last_play_json`
(`:520`), `clone` (`:496`), `state_hash` (`:501`). The Python `Game` card views (`jokers`, `deck`, `shop_*`,
`pack_cards`, `hand_levels`) read `view` (wheel:`core/game.py:237-295`).

**Measured: the reads change nothing.** `probe.py` called, before every step to the shop and at the shop: `to_dict`,
`state_hash`, `legal_actions`, `bot_view`, `clone`, eleven `view`s, `last_mask`, the card views, `hand_levels` and
`snapshot_of(...).raw`. Each time the live hash, the `_np_rng` state, the action table and the mask were unchanged, and
the clone's hash equalled the live hash.

**Reads that move or expose RNG** (never call them, or call them only on a clone):
- `_enumerate_actions` consumes the table generator `_np_rng` when it subsamples, that is when a card-combo set passes
  the budget or the table passes `MAX_ACTIONS` (`scripts/compat_env.py:67-73`, `:97-103`, `:328-329`). Only `reset`
  and `step` call it. `table_for_game` swaps the generator in and restores it (`:346-358`). Under obs v2 every reset
  reseeds it with `S9_SEED` (`:219-221`).
- The Rust `action_table(rng_state)`, `action_mask` and `observation` are `&mut` (jd@v0.2.3:`lib.rs:256-309`). They
  rebuild the env's buffers. The recorder must not call them.
- `Game.check(action)` and `Game.preview_play(cards)` step a clone with the live RNG (wheel:`core/game.py:324-342`).
  The live game is unchanged (`probe2.py`). They are simulator calls under lever item 4, and `preview_play` leaks the
  live rolls.
- `Game.clone()` carries the live RNG (G2). Stepping it reveals hidden draws.

**Where each item lives** (measured on the first shop of 980000, `probe.py`; sections of `to_dict()`):

| Item | Snapshot path |
|---|---|
| Shop jokers and consumables, with prices and editions | `areas.shop_jokers[*]`: `center`, `costs.{cost, base_cost, extra_cost, sell_cost}`, `edition`, `stickers`, `sort_id` |
| Packs, vouchers on the shelf | `areas.shop_booster`, `areas.shop_vouchers` (same card fields) |
| Pack contents after an open | `areas.pack_cards` and `pack = {kind, choices_remaining, dealt, return_phase}`. Before the open, `pack_cards` is empty and `pack` is None |
| Cash | `game.dollars`, `game.bankrupt_at` |
| Interest | `game.interest_cap`, `game.interest_amount`; paid total `sim.pending_cashout` at `round_eval` (C1) |
| Reroll price | `current_round.reroll_cost`, `free_rerolls`, `reroll_cost_increase`; `round_resets.reroll_cost`, `temp_reroll_cost`; `game.base_reroll_cost` |
| Ordered board | `areas.jokers` in order: `center`, `edition`, `stickers = {eternal, perishable, perish_tally, rental, pinned}`, `ability` (live counters such as `extra`, `mult`, `x_mult`), `debuff`, `facing` |
| Deck, card level | `areas.deck` (all cards are in the deck at a shop). Rank `base.value`, suit `base.suit`, enhancement `center`, `edition`, `seal`, `ability.perma_bonus` |
| Hand levels | `hands` |
| Consumables held | `areas.consumables`; slots `game.consumable_slots` |
| Vouchers owned | `sets.used_vouchers` |
| Next blinds | `round_resets.blind_choices`, `blind_states`, `blind_tags` |
| Other | `tags`, `modifiers`, `game.joker_slots`, `game.discount_percent`, `game.inflation` |

**Hidden fields in the snapshot** (open item for the decision-state artifact). Besides `rng` and the deck order, the
snapshot holds state the player cannot always see: `current_round.idol_card`, `mail_card`, `ancient_card`,
`castle_card` (shown only by the matching joker), `sets.used_jokers` and pool flags, `sim.next_sort_id`,
`sim.pending_deck_bottom`. Round 24's sanitizer replaces only `areas.deck`, `rng` and `run.seed`
(`round24_clear.py:39-53`, read by me), so it leaves these in.

**Cost.** Linux, first shop: `to_dict` 3.08 ms, `state_hash` 1.44 ms, `clone` 0.006 ms (`probe.py`, 50 calls each).

## C3. The mask check

**How the mask is built** (shop phase, this arm):
1. The engine's `GameActionMask` (`type_mask`, `entity_masks`, `card_mask`, `forced_card`). `CompatGymEnv` keeps the
   last one as `inner.last_mask` (`scripts/compat_env.py:268-269`).
2. The table: `_enumerate_actions` (`compat_env.py:268-330`) lists engine-legal entries, with five edits
   (`:10-17`). Edit (a) skips types 21 RerollBoss and 22 BuyAndUse (`:57`, `:279-280`). Edit (e) drops sells at
   `round_eval` (`:290-291`). The idle types 15-20 are listed under the old legality (`:281-287`).
3. The base mask is the table prefix: `_MASK_TABLE[min(n, MAX_ACTIONS)]` (wheel:`env/gymnasium_wrapper.py:391-394`).
   Every table entry is "legal" to the base mask.
4. `RunWrapper.action_masks` (`scripts/balatro_wrappers.py:264-292`): masks idle types 15-20 (`mask_idle` is True by
   default, `scripts/evaluate.py:24`, `:35`), the Bell forced-card combos (hand phase), and the shop-swaps rule (not
   set for shop13c, whose flags are `honest_menu, discard_menu, actions 640, shop_actions, obs_version v2`).
5. `ShopController.restrict` returns it unchanged for this arm (G3). The network sees `m` (`rust_scripted_shop.py:1927`).

**Four classes, from reads only** (`probe2.py` shows the first two on the first shop of 980000; the probe's table had
no swap entries, so the wrapper-masked class comes from code, `balatro_wrappers.py:269-272`):

| Class | How to tell, with reads only | Example |
|---|---|---|
| Engine-illegal | The type is off in `last_mask.type_mask`, or the entity is False in `entity_masks[t]` | RedeemVoucher, $10 voucher at $8: type 12 not in `type_mask` |
| Engine-legal but absent from the table | On in `last_mask`, no table entry: types 21 / 22, sells at `round_eval`, a subsampled combo | BuyAndUse: `type_mask` has 22 and `entity_masks[22] = [False, True]`, no table entry |
| In the table but wrapper-masked | Table entry with base mask True and `env.action_masks()` False | SwapJokersLeft/Right in the shop (idle types). The network can never reorder jokers; AO uses the base mask (`joker_order_rule.py:422-423`, the base mask `rw.env.action_masks()`) |
| Rule-excluded | Rule logs | None for the network in this arm. R's pairs: `inel_class`, `neg_capacity`, `unaffordable`, `reserve`, `stone` (`replacement_rule.py:144`, `:374-389`). RR78 stops (`:1323`) |

- `Game.check(action)` gives the engine's refusal text ("can't afford the voucher"), but it steps a clone, so it is a
  simulator call (C2). `last_mask` is the reads-only route.
- Vouchers, consumable use, selling and pack picks are not masked by the wrapper or a rule in this arm. They appear
  whenever the engine allows them.
- Vouchers are never chosen (G3). SellConsumable was never chosen in 4,282 Round 29 games either; Round 29 logged no
  masks, so whether it was legal there is not established.
- Consumable use: a consumable that needs card targets gets its entries from `card_mask` (`compat_env.py:307-319`).
  In the shop the hand is empty, so such a Tarot has no entry there (**inferred** from the code; not probed).

## C4. Admission and deal guards (sub-agent; `rust_scripted_shop.py:416-470` and `:543-643` re-checked by me)

**Round 29** (`rust_shop_panel.round29_precheck`, `:1440`): builds `{"route", "pairs": {arm: {agent: [deals]}}}`
(`:1334-1337`), sets `ROUND29_ADMISSION` (`:1559`, `:1625`) and records its sha256 in the manifest (`:1635-1637`).
`round29_check.admission_sha256` recomputes it (`:652-664`) **(sub-agent)**. No constant pins it in code.

**Round 31** (pinned per list): `ROUND31_LIST_SHA256`, 17 lists (`rust_scripted_shop.py:551-568`). The dispatcher's
`admission()` refuses a list whose bytes miss the pin (`round31_dispatch.py:406-416`) **(sub-agent)**. Workers re-hash
the pairs and require the pin and the doc sha (`round31_admits`, `rust_scripted_shop.py:594-611`). Workers call
`rsp.run_job` directly (`round31_dispatch.py:455`) **(sub-agent)**.

**Where a deal is checked.** `check_deal` (`rust_scripted_shop.py:624-643`), from `admit_deal` (`:1771-1775`) and
`ShopController.admit` before reset (`:1837`), and from `run_job` for every deal before any cached row
(`rust_shop_panel.py:376-377`).

**Deal guards on the 980000 range.**
- `ROUND29_RESERVED = (980000, 982499)` (`:419`). `check_round29_deal` refuses any game there, and any LHF arm anywhere,
  outside a route B Round 29 admission naming (arm, copy, deal) (`:456-466`).
- `check_deal` skips the Round 29 check only when `round30_admits` or `round31_admits` holds (`:638-640`).
- Route P (Round 31) admits only LD arms (`:614-620`). The baseline is refused there (`tests/test_round31.py:542`,
  **sub-agent**).
- So today LHF2RR78AOa4 plays a 980000-980999 deal only under a Round 29 route B admission or a Round 30 route A
  admission (`:482-484`, **sub-agent**).
- `ROUND30_RESERVED` 983000-985999 and `ROUND30_HELD` 953000-955999 stay refused outside Round 30 route B
  (`:480-481`, `:529-541`, **sub-agent**).
- The panel refuses an LHF arm without Round 29 or 30 flags (`rust_shop_panel.py:869-870`) and a pre-set Round 28/29/30
  admission env (`:852-857`). It has no such guard for `ROUND31_ADMISSION` **(sub-agent)**.

**What a Round 32 admission needs at minimum** (**inferred**, by analogy with Round 31):
1. Constants: `ROUND32_ARMS = ("LHF2RR78AOa4",)`, a route on 980000-980999, `ROUND32_ADMISSION_ENV`, a pinned list
   sha256.
2. `round32_admission()`, `round32_admits()` (re-hash the pairs, named copy, in range).
3. In `check_deal`, `round32_admits(...)` added to the Round 29 bypass at `:638`. The Round 31 bypass keys on LD arms,
   and the baseline arm is shared with Rounds 29 and 30, so Round 32 needs its own condition.
4. `route_records()` (`rust_shop_panel.py:344-349`) and `r31` (`rust_scripted_shop.py:1848`) switch on hand-event
   steps, the trace and event steps only for Round 29/30/31 envs. Round 32 needs its own switch. It must not reuse the
   Round 30 env, because `arm_streams` adds `R30_STREAMS` whenever a Round 30 admission is set
   (`rust_shop_panel.py:192`), and the declared streams would then differ from the Round 29 archive.
5. A launch path: a dispatcher calling `run_job` (Round 31's pattern) with model, wheel and pin checks, a manifest
   binding the list sha, and an env guard against a pre-set admission.
6. Tests: `PINNED_ROUTES` in `tests/test_ao_rule.py:22-24`, and a permission table like `test_round31.py:521-560`.

## C5. Identity tooling to reuse (sub-agent, except where noted)

**Archive comparator** (`scripts/round31_check.py`):
- `strip_ld` (`:96-105`) removes `ld_log`, `trace`, `arm`, `file`, `seconds`, `thresholds`, the `ld` identity block,
  `ld_*` row fields, and the `step` of shop and pack events.
- `end_to_end_failures` (`:138-157`) calls `shop25_check.compare_games` (`:1344-1353`): the row and every declared
  stream after `strip_timing` (`shop25_check.py:179-185`). Declared = `events`, `hand_events`, `arm_streams(arm)`,
  `offers`.
- Played LHF treatment games: `played_lhf_failures` (`:160-169`) requires every LHF summary and `lhf_exec`.
- Control fills: `summary_failures` (`:171-174`) requires `lhf_*` absent or 0; `f_activity` (`:182-190`) requires no
  LHF rows in the replay.
- The world record: `round30_check.world()` (`round30_check.py:92-112`) binds `data/round29_lhf_980000/pairs.csv`
  (sha `3dd18b89…`), `readoutB.json` (sha `d99bef1c…`) and the merged `results.json.gz` files. It takes the treatment
  game where played, else the control (LH2RR78AOa4) game as a fill, and requires exactly 3,000 pairs.
- Tests: `tests/test_round31_check.py` (`:84`, `:240`, `:265`, `:332`, `:390`, `:410`); the fixture skips without the
  archive.

**shop05 on/off.** There is no stored action or hash trace under `tests/fixtures/`. The check runs in memory:
`tests/test_shop05_panel_arms.py:103-109` plays arms A, AM, AR with and without the offer log from a stored shop state
(`tests/data/shop05_ante5_shop.json.gz`, installed at every reset through `Install`, `:28-46`, which I read) with a stub
policy. It has no network, RR78, AO or LHF.

**Per-step identity tooling that exists.**
- The `trace` (G1). `round31_check.trace_failures` (`:663-677`) checks one `[step, action, hash]` per engine step and
  the count. `repeat_failures` (`:680-692`) and `overlap_failures` (`:694-713`) compare traces.
- `tests/test_round31.py:846-871` asserts a complete trace with AO steps (arm RRAO). No test asserts an RR reroll
  entry; my G1 check covers that on real records.
- `scripts/round30_golden.py` and `round30/build/control_golden_ref.json` (`tests/test_round30.py:166-177`): two
  LHF2RR78AOa4 games, per-decision obs/mask/table sha and the whole trace as one digest.

**What is missing for the item 5(b) 30-pair on/off check** (**inferred**):
- a runner that plays each pair twice, capture off and on, under one Round 32 admission;
- a post-reset hash (G1);
- a stream comparator that strips only pinned timing, capture-flag and replay-only fields;
- a stored per-step reference for the bare baseline arm;
- shelf rows at RR78 rerolls (C1), which item 5(c) needs ("every RR78 reroll has its shelf").

## C6. The Round 24 estimator (sub-agent; not re-checked unless noted)

- **Snapshot.** Taken live by a hook on `rao.fire`: `copy.deepcopy(rs3.snapshot_of(rw.cache).d)`
  (`scripts/round24_replay.py:74`), and again after an R swap (`:86`). One gz sidecar per deal in `OUT/exits/`.
- **Sanitizer** (`round24_clear.py:46-53`, read by me): refuses a non-shop base (`rao.invariant_failures`), deep-copies,
  sets `areas.deck = rao.pillar_pool(rao.pool_of(s))` (deck + hand + discard, face up, scrubbed, sorted by public key),
  and replaces `rng` and `run.seed` with `fresh_rng(seed)` (`:39-43`). Nothing else changes (C2 hidden fields).
- **What it plays.** One blind. `enter` steps NextRound and SelectBlind on `rs.game_from_dict(board)` (`:60-72`).
  `play_round` runs at most 60 steps until `round_eval` or `game_over` (`:96-116`). The continuation is `policy_step`
  (`:75-93`), a preview-best-play policy with no consumables. No cash-out, no shop, no later blind.
- **AUC.** `round24_analyze.py summary`, pooled over 3 copies (`round24/results/pooled_summary.txt:14-21`). Score = mean
  of 256 bank-A clear flags on the observed board. Label = the replay's next blind outcome. Antes 4-6. Mann-Whitney with
  ties at 0.5. Small 0.962 (n 3,001), Big 0.964 (n 2,976), resource bosses 0.975 (n 367), other bosses 0.910 (n 2,420).
- **`isolation_state`** is defined at `rust_scripted_shop.py:1673-1685` (read by me). It returns the live hash, the
  `_np_rng` state, the global numpy, Python and torch generator states, and four `RunWrapper` counters. Round 24 asserts
  it around its capture hook only (`round24_replay.py:52-57`, `:81`, `:87`); the scorer runs offline on dicts.
- **Timing.** Seconds per exit on one core: Linux 56.4 (copy 1), Mac 21.9 / 19.1 (copies 2 / 3).
- **Extending to reach-and-clear across shops** needs (**inferred**): a cash-out step, a fixed public shop policy, and
  chaining to the next blind. Each later shop is generated from the analysis seed, not the real game's. No named public
  shop policy exists. `ScriptedPlayer.act` buys nothing in a shop (`rust_baselines.py:63`, `:398-411`, read by me).
  The scripted shop arms (C, D, C2...) run through `ShopController`, which takes the env's table and mask, while the
  estimator steps a bare `Game`.

## C7a. Decision-state size

**Early state** (`probe.py`, first shop of 980000, Ante 1, no jokers or consumables; compact sorted JSON):

| Part | Raw | gzip |
|---|---|---|
| Full `to_dict()` | 43,525 B | 3,334 B |
| Without `rng` | 42,892 B | 2,969 B |
| Deck (52 cards) | 36,037 B | 1,441 B |
| Hand levels | 1,128 B | 251 B |
| Shelves | 2,752 B | 425 B |

**Late states** (`latesize.py`: 142 shop-exit snapshots of Antes 4-6 from 20 Round 24 copy-2 sidecars,
`archive/round24/replay_c2/exits/`): full raw mean 48,664 B (max 55,970). gzip per state mean 4,555 B (max 5,063).
Component gzip means: deck 1,457, rng 1,225, rest of the top level 1,336, jokers 439, shelves 430, hands 263,
consumables 29.

**Dedup.**
- Across visits it does not pay. 132 of 142 decks and hand-level tables were distinct, because `times_played` and the
  `played` counters move every round. Component-wise gzip with dedup summed to 701,940 B, against 646,831 B for whole
  states.
- A per-deal gzip stream of the same states took 4,063 B per state. gzip's 32 KB window is smaller than one state, so
  it cannot reuse the previous state (**inferred** from zlib's window size).
- Inside a visit it should pay. After an OpenBooster step, the deck, jokers, consumables, shop jokers and hand levels
  were byte-equal (`probe.py`). A reroll changes only shelves, dollars and RNG (**inferred**). Deck plus hands plus
  board is about 2.2 KB of a 4.6 KB state.
- Round 24's plan estimated 0.2 MB per exit (`round24/facts2_plan.md:140-141`, **sub-agent**). The measured sidecars are 13,486,726 B
  for 450 deals (2,902 exits): about 4.6 KB per exit.

**Disk** (**inferred**). The archive shows 48.2 shop and pack events per game (max 100), 16.5 visits and 9.2 RR78
rerolls (`sizes.py`). Round 32 adds the proposed-exit and post-scripted snapshots, so about 50-65 states per game.
- Full states at about 4.5 KB: about 225-290 KB per game, or 370-480 MB for 1,655 games.
- Within-visit dedup of deck, hands and board: about 2.5 KB per repeated state, roughly 150-250 MB.
- Plus records at the Round 31 rate, 20.8 KB gzip per game: about 34 MB.
Both fit the 1 GB cap. The identity batch should measure it.

## C7. Cost inputs (sub-agent)

- **Round 29 Stage B ran only on the Mac** (`round29/stageB/progress.tsv`: 20 rows `mac`). Per game, W=12, ckpt
  `seconds`: treatment LHF2RR78AOa4 mean 118.64 s (1,282 games, p90 199.6); control LH2RR78AOa4 mean 97.04 s (3,000).
- **Linux / Mac ratio** 2.70, measured on 388 games of another arm (`round29/facts/data_facts.md:220-226`). A
  contended Linux smoke gave 5.81 (load average 31). No clean Linux timing of this arm exists.
- **Wall factors**: Mac W=12 panel 1.11; Mac Round 27 pipeline 1.42; Linux W=8 1.04-1.09; Round 30 Stage A 1.0959;
  Round 31 Stage P 1.077 (`round31/facts/stageP.md:10-13`, `:53`: 1,305 records, 136.6 s per game, LD arm).
- **The 4.30 Mac / 17.59 Linux hours** come from `advisor/round32_lever_sol_r2.md:27` and the uncommitted script
  `/tmp/round32_lever_sol/round2_check.py`: `ws × 1.08 / 12 / 3600` and `ws × 2.70 × 1.09 / 8 / 3600`, with ws =
  172,118 archived worker-seconds over the 1,655 copy-deals (about 104.0 Mac s per game). The 172,118 is cited from
  that note, not recomputed.
- **Bytes per game, gzip**: Round 29 treatment 13,002 B (178,123 raw); control 11,022 B (147,828 raw); Round 31 pilot
  20,759 B (193,340 raw), with the trace.
- **`scripts/machine.py` on Linux**: `Linux x86_64, 8 physical cores (16 threads), 14.5 GB total, 8.8 GB available
  -> 8 workers`.

**Where the recorder's overhead comes from** (mine; **inferred** except the measured unit costs):
- Snapshot reads: none extra at main-loop shop and pack decisions, which already read `snapshot_of` (memoised). At
  RR78 rerolls, `reroll` already reads the post-step snapshot (`replacement_rule.py:1442`), so a hook on the same step
  reuses the memo. One extra `to_dict` (about 3 ms) wherever no snapshot was read, for example a post-AO state with no
  swaps.
- Hashing: about 1.4 ms per engine step if the trace is on; about 0.2 s per game.
- JSON encoding and gzip of about 50-65 states of 48 KB: about 3 MB of JSON per game. This is likely the largest
  overhead; not measured.
- Per-pair R rows: small; the pairs already exist in memory.
Against about 104 s (Mac) or about 281 s (Linux) per game, the expected overhead is under 2%.

**How the identity batch can measure it.** Item 5(b) plays each pair with capture off and on. Each line's `seconds`
(`rust_shop_panel.py:498`) gives a paired on minus off time per game on the same machine, and the side files give bytes
per game.

## C8. Build outline

**Files** (**Recommendation**, smallest set):

| File | Change |
|---|---|
| `scripts/round32_capture.py` (new) | A capture object passed to `play_seed` (as `trace` and `offer_log` are). Per-decision rows, per-pair R rows, and the decision-state writer: public part (no `rng`), deduped by content hash within a game, with the step, visit, offer `sort_id`s and live hash as the key. RNG and hidden fields in a separate part a scorer never loads |
| `scripts/rust_scripted_shop.py` | Round 32 admission constants and functions; the `check_deal` bypass; a `capture=None` parameter with calls at the C1 hook points (`:1877-1899` decision, `:2045` proposed exit, `rr_step` `:2048`, after `fire_rr` `:2059-2070` for `q_fired.evals[k].pairs`, after AO `:2130-2141`, after the main step `:2224`); a post-reset hash after `:1838`. No change to rule modules |
| `scripts/rust_shop_panel.py` | `route_records()` for Round 32 (event steps, trace, capture); write the decision states as a gz side file per deal before the line, as shop26 does (`:427-445`, `:478-484`); resume refuses a different capture flag |
| `scripts/round32_dispatch.py` (new) | `run_job` workers under the admission; launch checks (models, wheel, pins, pre-set env) |
| `scripts/round32_check.py` (new) | (a) archive replay via `round31_check` for both source types; (b) on/off comparator: trace, every stream, minus pinned timing and capture fields; (c) coverage: a shelf at every decision and every RR78 reroll, shelf transitions reconciled, bought rows equal to BuyCard events |
| `scripts/round32_lists.py` (new) | The keyed list (`sha256("round32-shop-records-v1:<deal>")`), the Ante 8 Boss census from `round30_check.world()`, order with the 341 Ante 8 Boss arrivals first |
| `tests/test_round32.py` (new) | See below |

**Smallest test set** (**Recommendation**; `notes/minimum_tests.md` items 1-5 stand):
1. Admission: refuses outside the list, wrong copy, edited list, reserved ranges; admits exactly the list.
2. Reads are neutral: around every capture call, `isolation_state(rw)` (`rust_scripted_shop.py:1673-1685`) is unchanged.
3. On/off identity on one fixture game with an RR78 reroll and an AO swap: equal traces, rows and streams.
4. Coverage: every RR78 reroll has a shelf row; bought rows match BuyCard events.
5. The illegal / absent / wrapper-masked / rule-excluded classes on a fixture shop (item 4 asks this be tested in the
   build), for example the `probe2.py` state.
6. `tests/test_ao_rule.py` with the new route constant in `PINNED_ROUTES`.

**Risks.**
1. **A read that mutates.** Calling `action_table`, `action_mask`, `observation` or `_enumerate_actions` moves buffers
   or the table generator (C2). `Game.check` and `preview_play` are simulator calls. Guard: test 2.
2. **Helper steps bypass loop hooks.** RR78, R and AO steps never return to the loop top (C1). A hook only at
   `:1877` misses every RR78 shelf.
3. **Route switches.** Event steps, hand-event steps and the trace are on only under the Round 29/30/31 envs. Records
   change shape (the `step` key) compared with the Round 29 archive. The comparator must strip it, as `strip_ld` does.
   A Round 30 env adds `R30_STREAMS`.
4. **Pack decisions without a shop visit.** `observe` handles a `pack_opening` that does not follow a shop phase
   (`rust_scripted_shop.py:1253-1255`, for example a tag's pack). Its visit key can be stale. The capture should key
   pack rows by step, not visit alone.
5. **Wrapper counters in the row.** `exposure_*` fields come from `ExposureWrapper` (`rust_shop_panel.py:447-450`,
   `:486-487`), and `CompatGymEnv.hand_reads` counts hand views (`compat_env.py:209-215`). The on/off check compares the
   row, so the capture must not read `Game.hand` through the env memo or touch exposure state.
6. **Hidden fields leak into scorer inputs** (C2): `rng`, deck order, `idol_card`, `mail_card`, `ancient_card`,
   `castle_card`, pool flags. The artifact must keep them apart.
7. **Disk and memory.** About 3 MB of JSON per game in memory before gzip; 150-480 MB on disk (C7a).
8. **Pinned files.** `blind_recorder.py`, `crash_capture.py`, `rust_baselines.py`, `obs_compat.py`,
   `lookahead_hand_rule.py`, `lhf_rule.py`, `native/` and the V2 sources must not change
   (`tests/test_round30.py:147-156`). The rr78 config digest is pinned. `replacement_rule.py` and
   `joker_order_rule.py` are not diff-pinned, but editing them changes the arm's code (**Recommendation**: read the pairs
   from `q_fired` instead).
9. **NaN in rows.** `visits` holds `nan` (`best_vpd`). Any new JSON must keep Python's encoding, or the on/off
   comparison breaks.
10. **The models are not in the worktree.** A job copy needs `runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}`
    copied in with sha256 (G4).

## Sources and runs

**Sources.** Repository paths are relative to the round32 worktree at head 6424a2515. The engine is the official
jackdaw 0.2.3 wheel: `engine_provenance()` on `/home/lostcase/.cache/jdvenvs/py-rust023` prints version 0.2.3,
`jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl`, wheel sha256 `07d093d1...1025a8`, `official: true`. Rust
source lines cite the `v0.2.3` tag of `/home/lostcase/personal_projects/jackdaw-wt/score-api-023` (read with
`git show v0.2.3:<path>`), written `jd@v0.2.3:`. Python wheel files are under
`.cache/jdvenvs/py-rust023/lib/python3.13/site-packages/jackdaw/`, written `wheel:`.

**What I ran.** All on Linux under `nice -n 10 taskset -c 2-3`, scratch in `/tmp/round32_phase0_code/`:
- `probe.py` and `probe2.py`: two read-only probes on spent deal 980000. Each built the shop13c_s1+ov2 env stack
  (`evaluate.make_env(**flags)`), reset deal 980000 **directly, past the admission guard** (no `ShopController.admit`),
  and played a scripted greedy hand player (`rust_baselines.ScriptedPlayer("greedy")`, no network) to the first shop.
  `probe.py` took 6 engine steps (5 to the shop, then one OpenBooster); `probe2.py` took 5. No other deal was touched.
- `vouch.py`, `vouch2.py`, `sizes.py`: counts over the Round 29 Stage B archive (4,282 games) and the Round 30 smoke.
- `g1check.py`, `g1check3.py`: hash and step coverage over the Round 31 shadow and pilot records (1,772 games, Mac backup copy).
- `latesize.py`: late-game snapshot sizes from Round 24 exit sidecars (20 deals, 142 snapshots).

Two read-only sub-agents gathered G4, C4, C5 (one) and C6, C7 (the other). I re-checked the shop13c sha256 values,
the Round 29 / 31 admission code and `check_deal`. Claims I did not re-check are marked **(sub-agent)**.

## Files read

Repository (round32 worktree, head 6424a2515):
- `notes/decisions/rust_port/round32/phase0_brief_code.md`, `lever_decision.md`; grep of `lever_brief_r3.md`,
  `advisor/round32_lever_sol_r1.md`, `round32_lever_sol_r2.md` and the sibling note `round32/facts/phase0_data.md`
  (grep hits at lines 205-206 and 223-224 only)
- `notes/decisions/rust_port/round31/facts/plan_facts_code.md`
- `notes/decisions/rust_port/round29/retention.md` (lines 1-8)
- `notes/decisions/rust_port/shop19/facts/money.md` (lines 126-142); `notes/decisions/handoff.md` (lines 995-1006)
- `notes/minimum_tests.md`
- `scripts/rust_scripted_shop.py` (lines 50, 132-171, 416-470, 543-685, 721, 1061, 1080-1377, 1560-1720, 1796-2335)
- `scripts/replacement_rule.py` (lines 140-160, 423-640, 1300-1560)
- `scripts/joker_order_rule.py` (lines 53, 330-445)
- `scripts/rust_shop_state.py` (lines 244-262, 280-335, 485-500)
- `scripts/rust_shop_panel.py` (lines 76-145, 160-200, 340-505)
- `scripts/balatro_wrappers.py` (lines 78-87, 120-147, 252-300, 405-420)
- `scripts/compat_env.py` (lines 1-110, 185-230, 265-362)
- `scripts/evaluate.py` (lines 24-48)
- `scripts/round24_clear.py` (lines 36-54)
- `scripts/shop20_check.py` (lines 78-83)
- `scripts/rust_baselines.py` (lines 392-430, via `inspect`)
- `tests/test_shop05_panel_arms.py` (lines 20-60); `tests/test_rs_support.py` (lines 109-124, 267-282)
- `tests/test_round30.py` (lines 20-40, 140-160)

Engine and wheel:
- wheel `jackdaw/core/game.py` (lines 69-344); `jackdaw/env/gymnasium_wrapper.py` (lines 391-402)
- jd@v0.2.3 `crates/jackdaw-py/src/lib.rs` (lines 130-160, 240-310, 390-400, 490-505), `crates/jackdaw-core/src/canon.rs`
  (lines 23-35), `round.rs` (lines 300-358), `shop.rs` (lines 20-45); grep of `pending_cashout`

Data (read only):
- `archive/round29/out/B*_{treatment,control}/ckpt/*.jsonl.gz` (all 4,282 games)
- `archive/round30/out/smoke_linux/ckpt/*` (24 games)
- `archive/round24/replay_c2/exits/*.json.gz` (20 deals; directory size)
- `~/balatro_backup/from_mac/round31/out/{shadow,pilot}/ckpt/*.jsonl` (1,772 games)
- `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/` (sha256 only)

The sub-agents' own file lists, for disclosure: G4 / C4 / C5 also read `scripts/round31_check.py`,
`round31_dispatch.py`, `round30_check.py`, `round30_golden.py`, `round29_check.py`, `round29_record.py`,
`round27_check.py`, `round28_check.py`, `shop25_check.py`, `shop22_check.py`, `tests/test_round31*.py`,
`tests/test_shop_offers.py`, `tests/test_shop25.py`, `tests/test_ao_rule.py`, `README.md:67`,
`round30/build/control_golden_ref.json`, `round31/retention.md`, `build_report.md`, `facts/plan_facts_ops.md`. C6 / C7
also read `scripts/round24_clear.py`, `round24_analyze.py`, `round24_replay.py`, `round24/results/*`,
`round24/facts2_plan.md`, `round29/facts/data_facts.md`, `round29/stageB/secondaries.md`, `round31/facts/stageP.md`,
`pilot_check.json`, `advisor/round32_lever_{sol_r2,sol_r3,opus_r3}.md` and `/tmp/round32_lever_sol/round2_check.py`.
