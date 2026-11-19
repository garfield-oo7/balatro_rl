# Round 27 (RR78): code and engine facts

20 Nov 2026. Fact-gathering for the RR78 plan (`advisor/next_after_shop25_opus_r1.md`; `shop25_plan.md` sections 3, 6,
8). Read-only. No game, no training, no test run (only `pytest --co`). Paths are relative to the repository root unless
they start with `~` or `/`. Line numbers are at `cf3d45a4d` (branch `round27`). Labels: **measured** (a command's
output), **read** (from the code), **inferred** (a conclusion from reading, not run).

## Blockers and complications first

1. **shop26's code pins cover RR78's files (read).** `shop26_stage_b.CODE_FILES` (`scripts/shop26_stage_b.py:45-55`)
   lists 39 modules, `replacement_rule.py`, `rust_scripted_shop.py`, `rust_shop_panel.py` and `joker_order_rule.py`
   among them. `code_pins()` (`:87-90`) hashes them into every s26 identity (`rust_shop_panel.py:256-263`), and a shop26
   run starts only when that identity equals the committed `expected_identity.json` (`--expect`, `pin_manifest`,
   `rust_shop_panel.py:810-833`). No pinned file changed between the freeze head 97fa9d015 and HEAD (measured:
   `git diff --stat 97fa9d015 HEAD -- scripts/` lists only `build_results_page.py`, `shop25_interim.py` and
   `shop25_record.py`). After any RR78 edit to these files, a shop26 cell started from a head that carries RR78 fails
   `--expect` before its first game. This fails closed and is not silent. shop26 is unaffected while it runs from its
   own copy. `jobs/shop26/run` is not a git worktree (measured: `git worktree list`), so its head rests on the campaign
   log (frozen code 97fa9d015, smoke at 2fb951771 "= 97fa9d015 code"). The route by which an RR78 head reaches shop26
   is a merge: the shop26 branch has merged `origin/jackdaw-rust-upgrade` before (599c31c7b). Only
   `shop26_expected_identity.py:42` recomputes `code_pins()` (measured: grep of the shop26 scripts).
   What K and AO2 take from `replacement_rule` (measured: grep of `rr.` in `copier_trade_rule.py`,
   `joker_order_rule.py`): `Estimator`, `neutral`, `ao_order`, `board_list`, `key_of`, `CLASS_OF`, `CLASSES`,
   `_entry`, `PreflightFail`, `ScorerFail`, the action ids, and for K's config `rr.CONFIG` and `rr.classes_digest`
   (`copier_trade_rule.py:80-84`). None is `ANTES`, `in_scope`, `config()`, `rr_config()` or `fire_rr`, so an additive
   RR78 leaves K's behaviour and its config block unchanged (inferred).
2. **A new module on the play path fails a shop26 test (read).** `tests/test_shop26.py:755-777`
   (`test_code_files_cover_a_played_game`) plays one KkAO2 game in a fresh process and asserts that every imported
   project module is in `CODE_FILES`. `rust_scripted_shop.py` imports its rule modules at module level (`:40-45`), so
   an RR78 module imported there would fail this test. Keep RR78 inside `replacement_rule.py` and
   `rust_scripted_shop.py`.
3. **The shop25 guard refuses the new arm on shop25's deals in every worker (read).** `check_shop25_deal`
   (`rust_scripted_shop.py:253-263`) refuses any arm not in `SHOP25_ARMS[st]` on 963100-963249 and 964000-965249, even
   with the production variable set. It runs in `ShopController.start` (`:768`) and in the panel pre-check
   (`rust_shop_panel.py:731-738`). Stage A (the new arm on the recorded 964000-965249 games) needs its own permission
   here.
4. **`--deal-list` forces the shop26 path (read).** `rust_shop_panel.py:691`: `s26_run = bool(lists) or ...`. A deal
   list alone then requires `--out`, `--expect` and one arm per out, refuses `--record`, and calls
   `s26.check_stage_b_deal` on every deal (`:692-705`). That check allows only 922000-929999 and 972000-972029
   (`shop26_stage_b.py:59-64`). `--shop25-production` checks `--seed-offset`/`--seeds`, not a list (`:725-730`).
   The list reader itself (`read_deal_list`, `:785-803`: per-agent "agent deal" lines) and `run_job`'s list support
   (`:272`, `:359`, `:413-416`) already handle per-copy deal lists.
5. **`test_shop25.py:137` forbids a third `rr`-flag arm (read).** `assert not any(v.get("rr") for k, v in
   rss.ARMS.items() if k not in ("RRAO", "LH2RRAOa4"))`. Reusing the `rr` flag for the new arm breaks this test. A
   distinct flag keeps it green (see Q1).
6. **The primary's vector raises on skipped pairs (read).** `shop20_check.vec` (`scripts/shop20_check.py:466-468`)
   reads `b[s]` for every deal and raises KeyError on a deal the treatment did not play. The "treatment only where the
   control reached an Ante 7 exit" design needs an explicit fill (difference 0) before `primary`.
7. **No seed collision (measured).** Max shop visits per game is 23 in every shop25 Stage B cell (`visits.csv`,
   6 cells, 7,500 games). Visit is `len(ctrl.visits)` (`rust_scripted_shop.py:804-809`, one per entry into the shop
   from a non-shop phase), so `deal*100+visit` never reaches the next deal.

8. **The recorded control's cross-machine check is narrow (read + measured).** shop25's identity check covered copy
   s1 on 963010-963019 only (log row 819; `shop25_plan.md` section 6: copies 2-3 were never compared across machines).
   shop25 relied on both arms of a pair running on one machine. Stage A breaks that: a replay on one machine is
   prefix-compared with a control recorded on the other. Of the 1,148 Ante 7 pairs, 54 / 60 / 65 (copies 1 / 2 / 3; 179)
   sit in the Linux-recorded chunks B23-B26 (deals 965050+); the other 969 were recorded on the Mac wheel. The
   planned control-rerun gate should sample both platforms and all three copies.

Nothing here blocks RR78. Items 1-6 and 8 are build or plan work.

## Q1. Scope plumbing

**Every use (measured: `rg` over scripts/ and tests/, unfiltered).**
- `replacement_rule.ANTES = (4, 5, 6)` (`scripts/replacement_rule.py:81`). Read in two places: `config()`'s body
  `"antes": list(ANTES)` (`:185`) and `in_scope` (`:207-208`).
- `rao.in_scope(phase, snap.d)` gates the three hooks: R `rust_scripted_shop.py:1477-1478`, RB `:1499-1500`, RR
  `:1520-1521`. Nothing else in R or RR reads the ante for scope: `evaluate` (`replacement_rule.py:434-567`) and
  `fire_rr` (`:1470-1541`) take no scope argument ("the caller checks `in_scope`", `:1472`).
- Tests: `tests/test_shop21.py:63`, `tests/test_shop22.py:218` (`in_scope`); `tests/test_shop21.py:308`,
  `tests/test_shop25.py:306` (`rao.ANTES` in firing counts).
- `config()` (`replacement_rule.py:183-204`) is R's identity, digest 1a1ade4a... `rr_config()` (`:1335-1346`) embeds
  `config(cfg)` and its digest; RR digest c0a5989a... Callers: `rust_shop_panel.py:249, 252, 255`;
  `shop21_check.py:197, 208`; `shop22_check.py:278, 322, 332`; `shop25_check.py:418, 428`;
  `tests/test_shop21.py:106-121`; `tests/test_shop22.py:502-507`; `tests/test_shop25.py:142-150`. Pinned digest
  prefixes: `tests/test_shop25.py:147`, `tests/test_shop22.py:507`.
- `ACTIVE = CONFIG` (`replacement_rule.py:99`), `RR_ACTIVE = RR_CONFIG` (`:1320`). Guards: `rust_shop_panel.py:280-292`
  (R, RB, RR arms refuse a changed config), `shop25_check.py:398`, `shop22_check.py:302`. Tests swap them:
  `tests/test_shop21.py:376`, `tests/test_shop25.py:197, 262`. `copier_trade_rule.py:84` reads `rr.CONFIG`.
- Importers of `replacement_rule` (measured): as `rao` in `rust_scripted_shop.py`, `rust_shop_panel.py`,
  `shop21_check.py`, `shop22_check.py`, `shop25_check.py`, `round24_analyze.py`, `round24_clear.py`,
  `round24_replay.py` and tests `test_shop21/22/25/25_check/26.py`; as `rr` in `copier_trade_rule.py` and
  `joker_order_rule.py` (AO2 only).
- Unrelated `ANTES` constants elsewhere (not R): `joker_order_rule.py:53` (3-8), `shop_search_rule.py:35`,
  `fading_ban_rule.py:30`, `copier_trade_rule.py:49`, `shop26_stage_b.py:27`, `shop20_board_facts.py:76`.

**How the RR arm is wired (read).**
- ARMS: `"LH2RRAOa4": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 4, False, 8), rr=True)`
  (`rust_scripted_shop.py:122`). The comment at `:119-121` sets the pattern "Flag `rr` (never `rao`)".
- Controller: `self.rr = ARMS[arm].get("rr", False)` and `self.rr_tracker = rao.RRTracker()` (`:736-737`).
  `ShopController.start` calls `self.__init__(...)` at every game (`:763-764`), so trackers start fresh.
- Hook (`rust_scripted_shop.py:1520-1544`): at the agent's greedy NextRound in a `shop` phase with `rao.in_scope`,
  before shop26's K/AO2 (`:1545-1576`) and AO (`:1577-1590`). `rr_step` labels swaps `RAO` and rerolls `RR`, and keeps
  rerolls out of the visit stats (`:1523-1532`). Retention watch `:1640-1642`, `:1667-1668`; game end `:1684-1685`;
  row fields and streams `:1723-1724`.
- Streams: `RR_STREAMS = ("rr_log", "rr_track")` (`rust_shop_panel.py:116`), added by `arm_streams` for `rr` arms
  (`:131`), kept out of other arms' merges (`:426`), summarized (`:498-505`), written as CSVs by `record` (`:583-586`).
- Identity: `out["rr"] = rao.rr_config()` for `rr` arms (`rust_shop_panel.py:253-255`).
- Guards: `run_job` refuses an `rr` arm unless `ACTIVE == CONFIG` and `RR_ACTIVE == RR_CONFIG` (`:288-292`).
  `--shop25-production A|B` (`:680-682`, `:725-730`) sets `SHOP25_PRODUCTION`, read by `check_shop25_deal` in every
  worker. Blocks: A 963100-963249, B 964000-965249 (`rust_scripted_shop.py:237`).

**Smallest additive way (inferred; the build chooses).**
- `replacement_rule.py`: add `ANTES_78 = (4, 5, 6, 7, 8)`; give `in_scope` a keyword `antes=ANTES` (default keeps every
  caller); add `rr78_config()` = a new block `{version, "rr": rr_config(), "rr_digest", "antes": [4..8], owner}` with
  its own digest. `config()` and `rr_config()` stay untouched, so 1a1ade4a / c0a5989a stay (their bodies list fields
  explicitly; a new module constant enters neither).
- Flag choice:
  - **(a) A distinct flag, e.g. `rr78=True` (never `rr`)**, as RB did. `tests/test_shop25.py:137` stays green.
    Each `rr` site must also accept it: `rust_scripted_shop.py:736` (e.g. `self.rr = get("rr") or get("rr78")` plus
    the arm's scope) and `:1521`; `rust_shop_panel.py:131, 253-255, 288-292, 505, 583`. Identity: keep
    `"rr": rr_config()` and add `"rr78": rr78_config()`, so the new arm's identity is the control's plus one block.
  - **(b) `rr=True` plus `rr_antes=(4, ..., 8)`.** Fewer sites (the hook's scope, one identity block), but it breaks
    `tests/test_shop25.py:137`, a shop25 test edit.
- Hook change in both cases: `rao.in_scope(phase, snap.d, ctrl.rr_antes)` at `rust_scripted_shop.py:1521`, with
  `ctrl.rr_antes` from ARMS (default `rao.ANTES`).
- Everything else in RR (estimator seeds, reroll executor, trackers, labels, `rr_log` columns) works unchanged at
  Antes 7-8 (Q2).
- Under either option the new arm's embedded `rr.r.antes` still reads [4, 5, 6]: R's block is R's identity, not the
  arm's scope. The new block must state the scope, and a reader must not take `rr.r.antes` as the arm's scope.

## Q2. Does R or RR depend on the ante beyond `in_scope`?

Read, `scripts/replacement_rule.py`:
- **Estimator seeds:** `deal*100+visit` (`:281`), the same at every ante. The board RNG `seed_base = (seed mod 10^6)
  x 1000` (`:302`). Visit max 23 (measured, item 7), so no collision within a deal. Across experiments, deals 10,000
  apart share `seed_base` (e.g. 966000 and 956000). That is frozen R behaviour, not new.
- **Pool:** deck + hand + discard of the current snapshot, debuff cleared, face up, scrubbed (`pool_of`, `:212-224`).
  No ante input.
- **Hand size:** the snapshot's `game.hand_size` (`:300`, `:307-308`); a trade's post-board uses its own.
- **Reserve:** `Config.reserve = 25` (`:93`), checked as `dollars + sell_value - cost >= 25` (`:383`, `:538`).
  No ante.
- **Interest cap / floor:** `rr_floor = max(25, game.interest_cap)` read live (`:1355-1358`).
- **Blind:** `blind_chips_of(d)` = the neutral Small Blind's chips at the current ante (`:252-254`,
  `rust_shop_state.py:228-231`). `ShopBoard.board_dict` replaces the blind with `small_blind_dict(chips)`, key
  `bl_small`, boss False (`rust_score.py:965-970`, `:1021`), and `best` returns `preview_play(...).total`
  (`:1028-1030`). The total is the hand's score, so the blind's chips do not enter it (inferred). The upcoming boss is
  never read.
- **Ante in the row:** `ante = round_resets.ante` is logged only (`:451`). `blinds_done` is logged only (R `:633`, RR `:1480`,
  `:1496`).
- **AO order inside scoring:** `ao_order` (`:241-249`) uses `jor.board_ctx` / `classify` / `target`, no ante.
- **Would it work at the Ante 7-8 shops?** Yes (inferred). Nothing branches on the ante. The shop before the Ante 8
  Boss is `blinds_done` 23, `round_resets.ante` 8. After the Ante 8 Boss is beaten the game is won (24 blinds), so
  no shop follows; an Ante 9 shop never occurs in these games (max 23 visits, measured).
- **Money at 7-8:** entry money is higher ($63 / $93, advisor C2). With base price 5 and no earlier agent reroll in the
  visit, 5 rerolls cost 5+6+7+8+9 = $35 (`calculate_reroll_cost`, below), so `cap5` can bind at Ante 8 where `floor`
  bound at 4-6 (inferred).
- **Shapes seen at 4-6 only (measured, shop25 RR cells):** `rr_log.csv` antes {4, 5, 6}, max visit 17, max
  blinds_done 17 (copy s1). The 7-8 path has never run: no k > 0 row, no swap at `blinds_done` 18-23 exists yet.

## Q3. Ante 8 showdown bosses and Ante 7 bosses in jackdaw

**Where I looked.** The installed engine is the official wheel (measured: `engine_provenance()` = version 0.2.3,
`jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl`, sha256 07d093d1..., `official: True`; `site-packages/jackdaw/`
holds `_core.abi3.so`, no Rust source). The repo's `native/` holds only `crates/balatro_native` and
`fetch_jackdaw.sh` (pins cb107f4); `native/third_party/` is absent here. Source read:
`~/personal_projects/jackdaw-wt/score-api-023`, tag `v0.2.3` (ec7a49f). HEAD there is cb107f4 (v0.2.3 + score API);
its `blind.rs` differs from v0.2.3 in one line (The Wheel, `random` -> `chance`, `blind.rs:447`). `event.rs`,
`shop.rs`, `select.rs`, `cards.rs`, `flow.rs`, `vouchers.rs`, `round.rs` and `jackdaw-data/src/generated.rs` are
identical between the two (measured: `git diff --stat v0.2.3 HEAD`). `~/.cache/jdrust/src` is v0.2.2+2, not the
wheel's source.

**Showdown bosses** (`crates/jackdaw-data/src/generated.rs`, measured by parsing): `bl_final_acorn` Amber Acorn,
`bl_final_leaf` Verdant Leaf, `bl_final_vessel` Violet Vessel (mult 6.0), `bl_final_heart` Crimson Heart,
`bl_final_bell` Cerulean Bell; all `showdown: true`, min/max 10, dollars 8; the others have mult 2.0. Selection
(`get_new_boss`, `crates/jackdaw-core/src/select.rs:161-200`): a showdown boss only when `ante mod win_ante == 0` (Ante 8), a regular
boss only when `boss.min <= ante` and not a showdown ante; least used, then `rng.seed("boss")`.

What each does (read, `crates/jackdaw-core/src/blind.rs` at v0.2.3 line numbers):
- **Amber Acorn:** at the blind start, every joker is flipped face down; with two or more jokers it queues
  `Event::AmberAcorn` (`:135-142`), which queues three `ShuffleJokers` (`event.rs:284-288`). AO's order is undone
  and the jokers are hidden for the boss.
- **Verdant Leaf:** every playing card is debuffed (`:250-253`; `debuffs_no_playing_card` excludes it, `:28-34`);
  selling a joker during the blind disables the boss (`shop.rs:337-350`).
- **Violet Vessel:** blind mult 6.0 (three times a normal boss's 2.0; `generated.rs`); disabling divides chips by 3
  (`blind.rs:533`).
- **Crimson Heart:** on press_play with jokers held, `triggered` and `prepped` are set (`:344-349`). On the next draw
  (`blind_drawn_to_hand`, `:411-432`) every joker's debuff is cleared and one joker, chosen by
  `rng.seed("crimson_heart")` among the jokers not already debuffed (all of them when only one is held), is
  debuffed. `debuff_card` leaves jokers to this rule while the boss is active (`:247-249`).
- **Cerulean Bell:** on each draw, if no hand card is forced, one card chosen by `rng.seed("cerulean_bell")` is set
  `forced_selection` and highlighted (`:392-410`); it cannot be unselected (`action.rs:329-338`).

**Can R's one-hand score see any of these? No (read).** R scores on a neutral `bl_small` blind record
(`rust_score.py:1021`), with the pool's debuffs cleared and cards face up (`replacement_rule.py:215-218`), in the
shop, before the boss starts. Acorn, Leaf, Heart and Bell act only during the boss round; Vessel changes only the
target. R's score neither sees nor prevents them. Note: these bosses act at the boss round, after the last Ante 8
shop, so they cannot disturb R's or RR's live steps (inferred).

**Ante 7 bosses.** All 23 non-showdown bosses have `min <= 7` (The Ox min 6, Serpent 5, Plant 4, Eye 3, Tooth 3, The
Hook 1; `generated.rs`, `select.rs:173-177`), so any may appear at Ante 7. All 23 appear among the recorded Ante 7
encounters below. The Wall has mult 4.0 (twice the target); The Needle
mult 1.0 with one hand (`blind.rs:129-133`); The Water takes every discard (`:124-128`). shop22's probe
(`notes/decisions/rust_port/shop22/facts/facts.md:30-44`, corrected `:73-82`): Wall, Needle and Water are not visible to
any one-hand score; Flint, Psychic, Head, Goad, Club, Window, Plant, Pillar, Manacle, Arm, Hook, Ox and Tooth can
change it.

**Recorded encounters (measured, descriptive; shop25 LH2RRAOa4 cells, 3 copies, `blinds.csv.gz`).** The three copies
play the same deals, so they likely share each deal's boss; the counts are not independent, and n per boss is small.
- Ante 8 boss, encounters / losses: Acorn 103 / 91, Vessel 73 / 70, Heart 79 / 56, Leaf 61 / 21, Bell 57 / 17. Total
  373 encounters, 118 beaten = the 118 wins.
- Ante 7 boss, highest loss shares: Wall 53 / 46, Needle 52 / 42, House 45 / 33, Eye 37 / 24, Water 25 / 16, Fish
  30 / 18; lowest: Pillar 24 / 6, Psychic 30 / 8, Ox 59 / 17.

## Q4. Recorded-control reuse

**The head that played shop25 Stage B (read, campaign log).** `jackdaw_rust_upgrade_campaign.tsv:823`: "Both job
copies at d02654fca; game-path diff from c816ced66 = SHOP25_BLOCKS constant, comment, help text; R / RR digests
1a1ade4a / c0a5989a". `jobs/shop25/run` is a git worktree at d02654fca (measured: `git worktree list`; also
`round25/retention.md:25`). The Mac copy's head rests on the log alone: `identity.json` pins no code head. I found no
later row that moved either copy. The other shas in shop25 rows are council text fixes (8ef1051c6, 716d7e96a) or
shop26 heads (0314a13b2, 2fb951771, 52a73115f). Raw records: `/home/lostcase/personal_projects/balatro_rl/archive/
shop25/from_mac/B01..B22` (Mac wheel) and `out/B23, B24, B25_linux2, B26` (Linux wheel), each `results.json.gz` +
`ckpt/`. `out/B25_linux_965150` is the failed first attempt (log row 840; not counted).

**Commits since d02654fca touching scripts/, native/, requirements\* (measured: 16 commits).** None touches `native/`
or `requirements*`. Files changed: `build_results_page.py`, `copier_trade_rule.py` (new), `joker_order_rule.py`,
`replacement_rule.py`, `rust_scripted_shop.py`, `rust_shop_panel.py`, `shop25_interim.py`, `shop25_record.py`,
`shop26_check.py`, `shop26_expected_identity.py`, `shop26_readout.py`, `shop26_stage_b.py` (new).

| Commit | Play-path files | Can it change LH2RRAOa4 games? |
|---|---|---|
| cc3af6993 | `replacement_rule.py`, `joker_order_rule.py` | No (read). `Estimator.__init__` now calls `_setup(d, deal*100+visit, ...)` with the same seed; `from_state`, `state_seed`, `neutral`, `scores_in_order` added, unused by R / RR; `scores` -> `_score` is code motion. AO2 added beside AO. |
| 2d3debb54 | `copier_trade_rule.py` (new) | No: used only by `k` arms. |
| e846c40ae, e48529bd1, 5cf0ba0e3, 1c19be21d, 673a3f1c2, 1eb9e2757, b536c25d4, da686b445 | `rust_scripted_shop.py`, `rust_shop_panel.py`, `joker_order_rule.py`, `copier_trade_rule.py`, `shop26_stage_b.py` | No (read). New code is behind `s26` / `ao2` / `k` flags (`rust_scripted_shop.py:1407-1408, 1545-1576, 1643-1662, 1714-1717`). New imports `copier_trade_rule`, `shop26_stage_b` (`:44-45`) and per-controller `Game26`, `kr.Tracker` objects (`:738-742`) are inert data. AO's `fire` was split into `fire` + `play_moves` (`joker_order_rule.py:357-434`): the removed lines reappear unchanged (measured: the diff's only removed lines are that block and one `import numpy`). `run_job` iterates `deals`, the same order as the old range (`rust_shop_panel.py:272, 359`). |
| be7150db3, 671b73574 | shop26 checker / readout only | No. |
| 42c71246d, bcf09eeab, 2735d149d, 94a653968 | `shop25_interim.py`, `shop25_record.py`, `build_results_page.py` | No: not imported by a game. |

So "no commit since d02654fca changes LH2RRAOa4 games" is **inferred** from the diff. What is **measured** is the
identity: at HEAD, `rao.rr_config()`, `jor.config()`, `rss.lh_config("LH2RRAOa4")`, `pv.digest()`, the bell guard
and `blind_recorder.CONFIG` equal the recorded `identity.json` blocks of `data/shop25_rr_964000/shop_baseline/
shop13c_s1+ov2+shopLH2RRAOa4/` (all True; rr digest c0a5989a4cf8, R digest 1a1ade4acaf6). The proof that games
replay is the planned rerun gate (a random 30-50 recorded pairs).

**What `identity.json` pins (measured, `data/shop25_rr_964000/shop_baseline/shop13c_s1+ov2+shopLH2RRAOa4/
identity.json`):** `model` and `model_sha256`; `engine` (version, wheel, wheel_sha256; per platform);
`engine_by_chunk` (record key: wheel per chunk); `flags` (actions 640, discard_menu, honest_menu, obs_version v2,
shop_actions); `bell_guard` 1; `recorder` (version 1, streams); `ao` (AO VERSION 1 config, values sha256 80dadaf8...);
`lh` (LH v2 variant draws 8, depth 2, from Ante 4 to 8); `obs` (v2 digest 7d6e2895...); `rr` (RR block, digest
c0a5989a...); `thresholds`. No code head, no code file hashes (s26 arms only add those). Built by
`rust_shop_panel.identity` (`:194-264`).

**Same identity at HEAD for LH2RRAOa4?** Yes for every block compared (measured above). Model and engine blocks come
from the pinned files and the wheel, unchanged. The engine block differs by machine (Mac and Linux wheels); shop25's
identity test found the two machines' games identical (log row 819).

**Recorded control size (measured, `events.csv`).** Pairs (copy, deal) whose LH2RRAOa4 game reached an Ante 7 shop
exit (`phase shop`, `NextRound`, rule '', ante 7): copy 1 388, copy 2 369, copy 3 391, total 1,148. In-scope exits:
Ante 7 1,041 / 1,005 / 1,077 (3,123), Ante 8 385 / 375 / 488 (1,248).

## Q5. Checker reuse (`scripts/shop25_check.py`)

Treatment-only replay against a recorded control, and a Stage B where the treatment plays only the pairs whose control
reached an Ante 7 exit. Read.

**Generalises with small changes:**
- `load_results` (`:230-242`) and `combine` (`:254-286`): multi-file merge, duplicate refusal, identity-beyond-engine
  check. They work if the control's 26 archived files and the treatment's outs are all passed. `arm_rule_streams`
  (`:250-251`) keys on `is_rr` (`RR_ARMS`, `:121, 175-176`): add the new arm.
- `parse_firings` (`:440-466`): no ante assumption.
- `firing_failures` (`:469-544`): sound except `:479-482` rejects rows outside `R_ANTES = (4, 5, 6)` (`:132`).
- `rr_accounting_failures` (`:546-600`): sound except `:577-578` ("RR firings = AO firings at Antes 4-6", `scoped`
  uses `R_ANTES`, `:567`).
- `exit_failures` (`:617-656`): in-scope exits use `R_ANTES` (`:625`); per-arm scope needed.
- `loophole_failures` (`:734-743`): generic.
- `s14.basic_failures`, `s20.lh_scope_failures(n, job, 4)` (`:767-768`): generic.
- Identity compare (`identity_compare`, `compare_games`, `:1344-1443`): generic. `required_games` (`:1316-1321`) and
  the deal ranges `SMOKE`, `IDENTITY_DEALS`, `SUPPLEMENT` (`:123-124`) are shop25's.
- `verdict_b` (`:1149-1159`) order is reusable; its routes are shop25 text (`:146-149`).
- `rr_measures` / `arm_measures` (`:889-982`): `arm_measures` already reports Ante 7-8 money, joker buys and agent
  rerolls (`:897-899`). `rr_measures` reads the control's `rao_log` / `rao_track` / `rao_swaps` (`:916, 929, 937-938`):
  with an RR control these must read `rr_log`. Spend by ante (`:917-919`) is reusable; trades by ante are not
  computed and need adding.

**Assumes shop25's arms, block or Antes 4-6:**
- `STAGES` (`:119-120`) and `block_of` (`:198-227`): fixed blocks, Stage B "first N of 964000", sizing-record rules.
- `structure` (`:300-312`): a production block needs both arms present.
- `chunk_failures` (`:315-335`): every results file must hold the same deal set for every (copy, arm). A
  treatment-only out (control in other files) or per-copy deal lists (the 1,148 pairs differ by copy) fail here.
- `manifest_failures` (`:352-383`): the chunk manifest tiles a contiguous block.
- `cmd_pins` (`:390-433`): asserts `ARMS[new] == ARMS[ref]` minus `rao` plus `rr: True` (`:396`), the `rr` block equals
  `rr_config()` and the `rao` block `config()` (`:418`); `control_identity` (`shop22_check.py:273-280`) reads shop21's
  LH2RAOa4 `identity.json`. RR78's control identity is shop25's recorded LH2RRAOa4 `identity.json`
  (`data/shop25_rr_964000/shop_baseline/*+shopLH2RRAOa4/identity.json`).
- `heads_of` (`:603-608`): the control is read from `rao_log`; for an RR control both arms parse `rr_log`.
- `exit_failures` (`:647-655`): event labels counted as one `RR` per reroll and two `RAO` per swap. Holds for RR78.
- **`firing_match_failures` (`:663-684`) and `prefix_failures` (`:687-731`) key on `first_reroll` (`:659-660`).** For
  RR78 vs RR the two arms are identical through Ante 6 (same rule there) and diverge at the first Ante 7-8 firing that
  takes any step: a reroll, or a k=0 swap. A k=0 swap at Ante 7 is a divergence too, because the control does not
  fire there. The key becomes "the first firing with `ante >= 7` and steps > 0". The control's `rr_log` has no
  Ante 7-8 rows, so firing match compares firings through Ante 6 one to one, then only checks that the treatment's
  extra firings are at Antes 7-8.
- Prefix for a pair whose treatment took no step at 7-8: the whole game must be identical (`:718-730`); with the
  fill-in design these pairs' differences are 0 by construction and this check guards that.
- `_deal_diff` (`:1079-1086`) uses `s20.vec` (raises on a skipped deal, item 6).
- `compute_a` / `stop_rules` / `sizing` (`:1028-1113`): Stage A of shop25 (RRAO vs RAO, 450 games, N rules). RR78's
  Stage A rules (exposure of 7-8 trades, sized N vs a budget) are new.
- `shop25_record.py` hardcodes `FIRST, N = 964000, 1250` and `ARMS = ["LH2RAOa4", "LH2RRAOa4"]` (`:31-32`), and
  `rust_shop_panel.check_results_for_record` (`:882`) takes a contiguous seed range: recording a treatment-only list
  cell needs its own recorder.

## Q6. Interest cap, vouchers, reroll price

- **Interest cap.** Starts at 25 (`crates/jackdaw-core/src/run.rs:77`). It changes only through Seed Money / Money Tree
  (`vouchers.rs:83-84`). Interest = `floor(dollars/5)` capped at `interest_cap/5` (`round.rs:352`).
- **Vouchers in LH arms (measured).** 0 `RedeemVoucher` events in the 6 shop25 Stage B cells (7,500 games; actions
  seen: BuyCard, NextRound, OpenBooster, PickPackCard, Reroll, SellJoker, SkipPack, UseConsumable). Those games
  include all 4,371 recorded Ante 7-8 exits. Every one of 26,733 RR reroll rows has `interest_cap` 25 and floor 25.
  RedeemVoucher is action type 12 (`rust_scripted_shop.py:312`, `obs_compat.py:67`) and the code handles a model
  redeem (`rust_scripted_shop.py:1610`, AOV's tracker); whether the agent's mask ever allows it was not checked. No LH
  arm runs the AOV rule (ARMS, `:51-131`). So "the cap stays 25" is measured for these games, not proved.
- **The ante never falls in these games (measured):** 0 decreases of `ante` within a game in the 6 cells' event
  streams (a Hieroglyph voucher would lower it). The divergence key "first firing at ante >= 7" relies on this.
- **Reroll price (read).** `calculate_reroll_cost` (`crates/jackdaw-core/src/cards.rs:403-421`): 0 while free rerolls
  remain, else `round_resets.temp_reroll_cost` or `round_resets.reroll_cost` (base `base_reroll_cost` 5.0,
  `run.rs:83`) plus `current_round.reroll_cost_increase`. `new_round_body` resets the increase to 0 and sets free
  rerolls to the number of Chaos the Clown held (`flow.rs:86-99`), once per round, so the price starts fresh at each
  shop. Each paid reroll adds 1 (`shop.rs:204-212`); the agent's own earlier rerolls in the visit count too.
- **Measured prices** in RR reroll rows: 5 to 10 in all three copies; no 0 (no free reroll) and none below 5.

## Q7. Tests

- **Minimum list** (`notes/minimum_tests.md`): (1) unit tests of the files the pass changed, once at the final code;
  (2) one short smoke of the real job; (3) start models and module pinned; (4) panel validity.
- **shop25 tests** (measured, `pytest --co`): `tests/test_shop25.py` 14 tests (`test_engine_price_is_the_debit`,
  `test_reroll_gate_floor_boundary`, `test_reroll_gate_free_and_escalated`, `test_cash_joker_boundary`,
  `test_no_offer_guards`, `test_rr_arms_identity_and_streams`, `test_shop25_production_guard`,
  `test_panel_flag_limits`, `test_run_job_refuses_a_changed_rr`, `test_null_control_zero_rerolls_is_rao`,
  `test_k0_equals_r_through_the_first_reroll`, `test_rr_accounting_and_logs`, `test_reroll_escalation_is_the_engines`,
  `test_refused_or_ending_reroll_raises`); `tests/test_shop25_check.py` 31 tests (validity fixture, prefix, end-to-end
  identity, firing match, duplicates, partial chunk, manifest, unmatched exit, reroll record, labels, test block, pins,
  stop rules, sizing, projection, verdict, exposure, identity compare, CLI, `test_checker_reads_real_games`).
  Also relevant: `tests/test_shop21.py` (24), `tests/test_shop22.py` (80), `tests/test_shop26.py` (48 incl.
  `test_code_files_cover_a_played_game`). test_shop25, test_shop25_check, test_shop21 and test_shop26 collect 117 tests together.
- **Tests that pin what RR78 must not change:** `test_shop25.py:132-150` (arms, identity blocks, streams, R digest
  1a1ade4a, RR constants), `:137` (no other `rr` arm), `:153-177` (shop25 guard), `test_shop21.py:105-121`,
  `test_shop22.py:502-507`, `test_shop26.py:755-777`.
- **Duration (read, campaign log).** `tests/test_shop25.py` 14 passed in 92 s (row 815, Linux). shop26's pinned command
  (`test_shop26.py test_shop21.py test_shop25.py test_shop07_ao.py`): 184 passed, 15 skipped in 1,250 s on 2 Linux
  cores beside shop25 (row 864). `test_shop25_check.py`: 30 passed, 1 skipped (row 816; the real-games test skipped).
  The shop25 smoke took 14 min on Linux (LH2RRAOa4 285.5 worker-s per game, row 816).
- **Spent deals that reach Ante 7 for copy s1 (measured, archived smoke and identity outputs):** 963000, 963003, 963005,
  963006 (smoke) and 963010, 963014, 963015, 963018, 963019 (identity). These need no production flag
  (`rust_scripted_shop.py:236`) and suit an RR78 test or smoke that must reach a 7-8 exit.

## Touch points for the build

1. `scripts/replacement_rule.py`: `ANTES_78`; `in_scope(..., antes=ANTES)`; `rr78_config()` (new block and digest).
   Do not touch `config()`, `rr_config()`, `CONFIG`, `RR_CONFIG`, `ACTIVE`, `RR_ACTIVE`, `Estimator`.
2. `scripts/rust_scripted_shop.py`: the new ARMS entry (`:122` area) with its own flag; controller scope attribute
   (`:736`); the hook's `in_scope` call (`:1521`); a Round 27 block guard beside `SHOP25_BLOCKS` and a permission for
   the new arm on 964000-965249 in `check_shop25_deal` (`:253-263`) or a new check called from `start` (`:768`).
3. `scripts/rust_shop_panel.py`: identity block (`:253-255`); `run_job` guard (`:288-292`); `arm_streams` (`:131`),
   summary (`:505`), `record` (`:583`) if a distinct flag is used; a list option for LH arms that does not set
   `s26_run` (`:691`), with a production flag that checks lists (`:725-738`). A list run still calls `pin_manifest`
   (`:761-762`), which for lists refuses uncommitted tracked code under `scripts/`, `native/`, `requirements*`
   (`:841-847`), and writes `results.json` with `seed_offset: None` (`:768-769`). No checker reads `seed_offset`
   (measured: 0 hits in `shop25_check.py`, `shop22_check.py`); `--record-from` does (`:742`).
4. Every edit in 1-3 changes `shop26_stage_b.code_pins()`. Log it, and do not start a shop26 cell from a head that
   carries it without regenerating its expected identity through its own process.
5. `scripts/shop25_check.py` or a new `round27_check.py` (a checker is not on the play path, so a new file does not
   touch `CODE_FILES`): per-arm scope in `firing_failures` (`:479-482`), `rr_accounting_failures` (`:567, 577`),
   `exit_failures` (`:625`); divergence key "first Ante 7-8 firing with steps" in place of `first_reroll` for
   `firing_match` and `prefix`; `cmd_pins` against shop25's recorded LH2RRAOa4 identity; `chunk_failures` /
   `structure` / `block_of` for per-copy lists and a recorded control in other files; `rr_measures` reading an RR
   control; trades by ante; the fill-in of skipped pairs before `primary`.
6. Tests: keep `test_shop25.py:137` green (distinct flag) or edit it (option b); add a guard test for the new arm and
   block, an identity test (new identity = control's plus one block, R / RR digests unchanged), an RR78 null test
   (RR78 = RR through Ante 6 on a deal that reaches Ante 7, e.g. 963000), and checker fixtures for the new divergence
   key.
7. Recording: `shop25_record.py:31-32` is hardcoded; a treatment-only list cell needs its own recorder or a
   `check_results_for_record` that accepts lists (`rust_shop_panel.py:882`).
