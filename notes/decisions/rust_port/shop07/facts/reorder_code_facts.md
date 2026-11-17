> **Superseded in part (11 Nov 2026, Sol facts r1/r2):** read `notes/decisions/shop07_facts.md` section 6 for the
> corrected claims. Equal swap logits hold only within the first 32 rows; a new feature need not change the input shape
> (other encodings exist); Baseball Card acts at each other Uncommon joker's position, not its own main step.

# shop07 facts: unmasking joker reordering in the shop (code facts, read-only)

Gathered 11 Nov 2026 on the Linux box from branch `jackdaw-rust-upgrade` (HEAD bffd3d8). I only read files: no Python,
tests or builds were run. Paths: `scripts/`, `tests/`, the native crate `native/crates/balatro_native/src/` ("native"),
and the jackdaw source vendored for the crate at `native/third_party/jackdaw/` (commit cb107f4 = 0.2.3 + score API
597d581; "jd" below). The panel route runs the official 0.2.3 wheel. I did not check that the wheel matches this source; the vendored copy adds the score-API commit.

**Main finding.** The engine already lets jokers move. Our action table already holds the swap entries. Only our mask
removes them. That mask lives in **two places**: Python `RunWrapper` (used for evaluation) and Rust `table::wrapper_mask`
(used for training). The Rust one has no switch. A second problem is bigger: the shop head **cannot tell swap actions
apart**. Every swap entry gets an all-zero `shop_actions` row, so all swaps get the same logit.

## 1. Representation, legality, cost

- Type ids: SwapJokersLeft = 15 and SwapJokersRight = 16 (jd `crates/jackdaw-env/src/action.rs:41-42`). Each takes one
  entity index (`action.rs:150-151`, `Targets::Entity`).
- Entity meaning: the index of the joker that moves. Left(i) swaps jokers i and i-1. Right(i) swaps jokers i and i+1
  (jd `crates/jackdaw-core/src/action.rs:395-417`). Left is offered for i = 1..n-1 and Right for i = 0..n-2, so n jokers
  give 2(n-1) entries. Five jokers give 8 entries.
- Engine legality: the engine allows a joker swap at every decision point except game over (jd
  `jackdaw-core/src/action.rs:398-403`). The engine mask offers swaps in BlindSelect, SelectingHand, RoundEval, Shop
  and PackOpening (jd `crates/jackdaw-env/src/mask.rs:157-238`, `joker_swaps` calls at 169, 186, 197, 219, 238). It
  leaves out any swap that moves a pinned joker (`mask.rs:280-291`; `jackdaw-core/src/legal.rs:212-226`).
- Our table (compat edit (b)): types 15-20 come from 42404f6's legality, not from the engine's type mask
  (`scripts/compat_env.py:12`, `:58-59`). `py_idle_entries` lists joker swaps **only in `selecting_hand` and `shop`**,
  and only when there are 2 or more jokers (`compat_env.py:166-177`, shop branch `:174-176`). In `_enumerate_actions`
  they skip the type mask (`compat_env.py:271-282`). The native port does the same (`native/table.rs:133-135`,
  `:147-163`). So with the current table, **pack_opening, blind_select and round_eval have no joker-swap entries**.
- Pinned jokers: neither table builder checks `pinned` (`compat_env.py:174-176`, `native/table.rs:155-160`). If a
  pinned joker ever appeared, the engine would refuse the swap, and our envs raise on a refusal (`on_refusal="raise"`,
  `compat_env.py:190-191`). Red Deck / White Stake should not deal pinned jokers. This is an assumption, not checked here.
- Order in the table: types are enumerated in id order (`compat_env.py:274`, `native/table.rs:145`), so in the shop the
  swap entries come **last**, after Reroll(5) … PickPackCard(14).
- Our mask, Python: `RunWrapper.action_masks` clears every entry whose type is in `IDLE_ACTION_TYPES` = {15..20}
  (`scripts/balatro_wrappers.py:78`, `:258-262`). If that leaves nothing legal, it restores the base mask (`:261-262`).
  The `mask_idle` switch is all-or-nothing: it covers every phase and all six types (`:212`, `:222`).
- Our mask, Rust: `table::wrapper_mask` clears every idle type, with the same fallback, and has **no flag**
  (`native/table.rs:228-242`). `NativeEnv::action_masks` always calls it (`native/native.rs:282-291`), and
  `EnvConfig` has no mask option (`native.rs:19-34`). Training uses this route (`--native`,
  `scripts/train_ppo_baseline.py:291`, `:478-483`). Evaluation uses the Python route (`evaluate.make_env`,
  `scripts/evaluate.py:24-29`).
- Cost of a swap: no money and no RNG draw. The engine only swaps two list entries (`jd jackdaw-core/src/action.rs:415`
  → `area.rs:734-736` `lists[id].swap(i, j)`). It is still a full env step:
  - the base step counter goes up, which counts towards the `max_steps` truncation (`native/env.rs:237-241`);
  - the agent-step and action counts go up (`native/obscompat.rs:472-480`);
  - the wrapper charges r_step = -0.02 (`obscompat.rs:78`, `:500`; Python `balatro_wrappers.py:217`, `:283`).
- Native execution: types 15/16 convert to engine actions through jackdaw's `to_engine` (`native/engine.rs:42-49`; jd `jackdaw-env/src/action.rs:326-327`) and survive the JSON round trip (jd `jackdaw-core/src/action.rs:121-122`, `:172-173`).
- After the swap, `step_in_place` runs `settle()` and `poll_hand_size()` as it does for every action (jd `jackdaw-core/src/action.rs:202-213`). I did not read `settle` in full; a swap queues no event.
- Hand-play score predictions: the Scorer is rebuilt from the live game at every decision (`scripts/honest_view.py:113`; native `bounds.rs:316`), so it sees the new order. The only memo (`DiscardsLeftMemo`, `native/discard.rs:58-63`) acts on PlayHand only.
- ObsCompat: in the shop phase `_reroll_rule` clears its value for any action type (`scripts/obs_compat.py:249-250`). Swaps change no hands or discards, so the H rebuild is unaffected (`:212-221`). The native twin was never parity-tested on a swap step.
- Other effects: none found except the joker order. Jackdaw's upstream env treats swaps as "free moves"
  (`jd jackdaw-env/src/action.rs:98-106`). Its default cap is 10 free moves in a row, "enough to put five jokers in any
  order" (`jd jackdaw-env/src/env.rs:36-38`, `:197-208`, `:248-252`). We turn that cap off (`max_free_moves=None`,
  `compat_env.py:190`). It would not reach our table anyway: edit (b) ignores the type mask
  (`tests/test_rs_cap_refusal.py:35-52`).

## 2. Policy shape and observation of order

- Action space: unchanged. The table already holds the swap entries, and only the mask changes. Discrete(640) stays
  (`--actions 640`, shop04 pre-registration `notes/decisions/rust_port/shop04/preregistration.md:32`). Today's over-cap
  counts already include the masked swap rows (`native/shop.rs:766-786`), so the table length does not change either.
- Observation space: unchanged if we only touch the mask, so shop04c finals load through `MaskablePPO.load(path,
  env=env)` (`train_ppo_baseline.py:373-381`). Any new shop-row feature changes the shape of `shop_actions`
  (32 x 62, `native/shop.rs:28-29`, `scripts/native_env.py:30`, `:51`) and the head's `shop_row` input
  (`scripts/shop_head.py:85`). After that, a plain load fails and the weights need surgery.
- Joker order is visible in the observation. `obs["joker"]` holds the held jokers in board order, 5 rows of 15
  (`MAX_COUNTS` `jd jackdaw-env/src/env.rs:24`). Column 9 is the position i/20 (`jd jackdaw-env/src/observation.rs:927-963`).
  The shop head's context concatenates the flattened joker rows (`shop_head.py:123`), so it can see the order. The pooled
  key embedding is a sum and ignores order (`:120-122`). Jokers beyond the 5th (Negatives) are not in the observation.
- **The swap actions themselves are not described.** In shop phases, the logit of index i comes from row i of
  `obs["shop_actions"]` for i < 32, and every later index gets -1e8 (`shop_head.py:5-7`, `:128-141`). `describe` fills a
  row only for types 5..14 and leaves every other row at zero, VALID included (`native/shop.rs:701-745`, skip at
  `:709-711`; Python `scripts/rust_shop_view.py:321-352`, skip at `:328-329`; documented at `scripts/shop_view.py:25`
  "the masked swaps … get an all-zero row"). The TYPE one-hot has 10 slots, one for each of types 5..14 (`shop.rs:42`,
  `:713`), and none for 15/16. So **every swap entry in a decision gets the same logit**: same zero row, same context.
  The head cannot tell Left from Right, which joker moves, or a swap from a padding row past the table.
- Swap entries past row 32 would be legal but get logit -1e8 (`shop_head.py:139-140`). They come last in the table
  (section 1), so they are the first to fall past the cap.

## 3. Does order matter in the simulator's scoring

- Joker-main step in board order: `for id in jokers.iter().chain(consumables…)` applies each joker's +Mult, +Chips and
  then xMult to the running mult, then that joker's edition xMult. After each joker, every joker gets an OtherJoker pass
  (`jd jackdaw-core/src/scoring.rs:517-575`). So **+Mult left of xMult scores more than the reverse order**.
- Per-card (held-card) effects also loop over jokers in board order (`scoring.rs:449-458`), as does the repetition pass
  (`:474-480`).
- Blueprint copies the joker to its right. Brainstorm copies the leftmost joker. Copy depth is capped at jokers + 1
  (`jd jackdaw-core/src/joker/mod.rs:299-321`).
- Ceremonial Dagger destroys the joker to its right when a blind is set and gains 2 x its sell value as Mult
  (`jd jackdaw-core/src/joker/batch_d.rs:99-121`). Its position matters, and it can destroy a joker by accident.
- Baseball Card gives xMult "as the main step reaches it" (`joker/batch_c.rs:473`), so its order relative to +Mult matters.
- Order does not matter for: Swashbuckler (sum of the other jokers' sell values, `batch_b.rs:178`) and Abstract Joker
  (a count, `batch_b.rs:127`). Photograph and Hanging Chad depend on the order of **played cards**
  (Hanging Chad: `batch_c.rs:425`, scoring hand first; Photograph not cited), not on joker order.
- The hand-play menu scores candidate hands on a clone of the live game (native `bounds.rs:1-27`), so it already uses
  the current joker order.

## 4. Every reader of mask_idle / IDLE_ACTION_TYPES / allow_idle / types 15-20, and what "15/16 legal in the shop" does to each

| Place | What it does now | If 15/16 become legal in the shop only |
|---|---|---|
| `balatro_wrappers.py:78`, `:212-262` RunWrapper | clears 15-20 in all phases | needs a new, narrower rule (types 15/16, phase `shop`) beside `mask_idle`; the fallback at `:261-262` is unchanged |
| `native/table.rs:228-242` `wrapper_mask` (+ `native.rs:282-291`, `EnvConfig`, `py_vec.rs:84`, `py.rs:274`) | same rule hard-coded | needs a config flag and the phase (`wrapper_mask` has no phase input today), plus a Rust rebuild on the Mac. The native tree hash goes into the training manifest (`train_ppo_baseline.py:399-412`). The parity fixtures (`tests/data/E_inject.json`, `crates/.../tests/E_fixtures.rs:196`) cover the old rule |
| `compat_env.py:166-177`, `native/table.rs:133-163` | build the entries | no change (shop entries already exist) |
| `train_ppo_baseline.py:39-43`, `:265`, `:478-483` | Python route: `RunWrapper(max_agent_steps=…)` only with shop C; native route: no mask option | needs a CLI flag passed to `NativeVecEnv`. `ACTION_SHARE_TYPES` (`:68-69`) lacks the swap names, so swap shares would **not be logged** unless added |
| `evaluate.py:24-29`, `:40-44`, `:108-110` | `mask_idle`, `--allow-idle` | needs a new make_env kwarg. `run_panel` passes flags **by position**, and so does `reevaluate.evaluate_row` (`reevaluate.py:210`, `:224`), so a new flag must be added there too |
| `reevaluate.py:38-39`, `:125-127` ROWS | run01 has `allow_idle`; shop rows have `{honest_menu, discard_menu, actions 640, shop_actions}` | new rows need the new flag. `allow_idle` is not a `make_env` kwarg, so `rust_shop_panel` (`make_env(**flags)`, `rust_shop_panel.py:161`) would fail on such a row |
| `rust_shop_panel.py:104-129` cache identity | model sha, engine, `flags`, bell_guard, search, af, recorder | a change to RunWrapper's default with the **same flags** would reuse old cache lines silently. A new flag (or a mask version in `identity`) prevents that |
| `rust_scripted_shop.py:656-660`, `:781` (shop C `_decide`) | builds `legal` from the mask, picks by type | never picks 15/16, so arm C is unaffected |
| `rust_scripted_shop.py:861-878` `event` | writes one events.csv row per shop action | swaps get rows with action `SwapJokersLeft/Right` and an empty key. Per-visit action counts in shop analyses will include them |
| `rust_scripted_shop.py:598-603` + `shop_search_rule.py:67-75`, `:113-117` (AM/AR) | AM binds if a legal non-NextRound action exists; every action taken while bound counts towards k (cap 5) | swaps keep AM bound, and **5 swaps would satisfy AM** (counted as "other"). The AM training layer `SearchLayer` likewise |
| `fading_ban_rule.py:10-11` (AF) | steps aside when its mask would be empty | swaps make that rarer; otherwise unaffected |
| `spectral_layer.py:104-115` | picks OpenBooster/Pick by type | unaffected |
| `rust_baselines.py:406-410`, `baselines.py:193` | fall back to the first non-idle table entry | read the table, not the mask: unaffected |
| `blind_recorder.py:25-28`, `:105-113` | records the ordered board at blind entry/end; counts steps | unaffected. It already records order, so it can show whether reordering happens. `steps` grows with swaps |
| `shop_head.py` | see section 2 | swap logits are all equal (no features) |
| Tests that assert the current rule | `test_rs_run_wrapper.py:43-57` (M1 idle never legal), `:115-131` (M5 fallback), `test_wrapper_terminals.py:66`, `test_rs_p1_replay.py:178` (`idle_masked`), `test_shop05_bell_guard.py:69-75` (copies the old mask), `test_native_E_inject.py:133-169`, `test_rs_cap_refusal.py` | they must keep passing with the flag off; add new tests for the flag on. M1 would fail if the default changed |

## 5. Stall protections and run01

- Step cost: r_step -0.02 per agent step (`balatro_wrappers.py:217`; native `obscompat.rs:78`). The note behind it:
  with gamma 0.99, an endless stall discounts to -2, which is worse than a loss at -1 (`balatro_wrappers.py:7-9`;
  `site/lab_notebook.html:261-269`).
- Base step cap: `max_steps` 600 by default (`train_ppo_baseline.py:265`). The native route truncates when
  `step_count >= max_steps` (`native/env.rs:241`). Truncation reward is 0 (`obscompat.rs:79`), and SB3 bootstraps.
  The shop04 lanes do not override it (`scripts/shop04_mac_lanes.sh:162`).
- `max_agent_steps`: used only on the Python route with shop C (`train_ppo_baseline.py:43`). The native route has none.
- Per-visit caps: none for the agent's own shop. The only per-visit counter is AM's k (cap 5, `shop_search_rule.py:35-37`).
  Jackdaw's upstream "10 free moves in a row" cap is off in our envs (section 1).
- Headroom: shop04c_s1 own-shop games on the panel average 104 steps (max 175). Wins are short across the
  three copies (longest win per copy: 175, 165, 164; longest game of any outcome: 175, 189, 188;
  `data/jackdaw_0.2.3/shop_baseline/shop04c_s{1,2,3}+shopAF/game_end.csv`, column `steps`, read with
  awk). So the 600 cap leaves about 400 steps that a swap loop could fill.
- run01 (`site/lab_notebook.html:235`): it trained on jackdaw's shaped reward with idle actions allowed. One greedy
  episode played SelectBlind, three Discards, then `SortHandRank` 396 times until the step limit. Sampled episodes cycled
  Sort/SwapHand actions. Under that reward, a stall cost -0.001 per step (about -0.1 discounted) against -0.2 for a loss.
  Since then the wrapper masks idle actions and charges -0.02 per step (`:256-269`; README.md:64). Note: run01's loop
  was hand sorts/swaps in hand play, not joker swaps in the shop.

## 6. Start models and gradients

- shop04c finals: `runs/jackdaw_0.2.3+scoreapi.597d581/shop04c_s{1,2,3}/final.zip`. sha256 values are in
  `notes/decisions/rust_port/shop05/start_models.sha256` (s1 4ef81db9…, s2 a7967a0a…, s3 1da68d9e…). Step counters:
  s1 3,003,392; s2 3,002,992; s3 3,003,392 (`scripts/reevaluate.py:34`; `shop05/preregistration.md:185`).
- **The models are not on this Linux box.** The Mac holds them (inferred path `~/jru/wt_launch/runs/...`; `notes/decisions/handoff.md:23`,
  `:154`). Linux has only `/tmp/shop05_tb/shop04c_s1` (TensorBoard).
- Training command (shop04 pre-registration `:32`): `--init-from runs/jackdaw_0.2.3+scoreapi.597d581/shop03_sK/final.zip
  --shop-actions --discard-menu --actions 640 --seed-in-prefix --native --native-threads 4 --resume-lr 1e-4
  --resume-ent-coef 0.01 --n-envs 5 --torch-threads 2 --timesteps 3002432 --seed K --run-name shop04c_sK`. shop05 used
  the same flags from shop04c finals, with `--timesteps START+1000000` (`shop05/preregistration.md:186`).
- shop04c finals are the newest models: shop05 step 1 trained nothing and step 2 was not run (handoff.md:55-62).
- Gradient for 15/16: none in any agent since run02, except through the idle-only fallback (`balatro_wrappers.py:261-262`; it fires only when nothing but idle entries is in the table). Every route masks them (sections 1 and 4). sb3-contrib replaces
  masked logits with -1e8 through `th.where` (`…/sb3_contrib/common/maskable/distributions.py:59-61`), and the entropy
  term zeroes masked terms (`:81`). So no gradient flows to a masked logit. In the shop head, the swap logit is the
  head's output on an all-zero row plus the decision's context. The shared weights shaped it while training on the
  other rows, but no loss ever acted on it directly. Its value relative to Reroll/Buy/NextRound is not known (see Open).
  Shop C labels (BC for shop01) contain no swaps (C never picks 15/16, `rust_scripted_shop.py:656-781`).

## Open / not determinable from code

1. The starting probability of swaps: what the shop04c heads give an all-zero row compared with the legal rows.
   This needs a forward pass on recorded shop states, on the Mac.
2. Whether any real shop table puts swap entries past row 32. The estimated maximum is about 33 with 6-7 jokers;
   `shop/table_over_cap/shop` readouts exist but I did not find a summary.
3. Whether pinned jokers can occur on Red Deck / White Stake in jackdaw (they would make a table swap a refused action).
4. How much reordering is worth: how often boards hold Blueprint, Brainstorm, Ceremonial Dagger, or +Mult/xMult pairs
   in the wrong order. This needs `blind_recorder` boards (`entry_board`) or `game_end.csv` boards, not code.
5. Whether training should cap swaps per visit or in a row, and at what number. Jackdaw's own precedent is 10 in a row.
6. Whether hand-play-phase joker swaps (legal in our table during `selecting_hand`) should stay masked. The owner's
   decision says shop only.
7. Shadow shop C (offers check, arm A only) caches its Valuation per (visit, deck size) (`rust_scripted_shop.py:623-630`).
   I did not check whether a board swap inside a visit leaves its board values stale.
8. Sweep coverage: action-type uses were checked in the scripts named in section 4, plus `shop_analysis.py` (counts by
   events `action`; swaps add new keys, `:51`) and `train_bc.py` (`SHOP_TYPES` columns only, `:215`, `:229`).
   I did not inspect `diagnose_shop.py`, `shop_log.py`, `shop06_check.py`, `failure_analysis.py`,
   `record_shop_labels.py` and `shop_in_loop.py` line by line: the grep for type ranges found nothing in them.
