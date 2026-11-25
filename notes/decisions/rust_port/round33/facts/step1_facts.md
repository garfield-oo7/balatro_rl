# Round 33 Step 1: facts for the pre-registration

Written 26 Nov 2026, about 02:50-03:10 SGT, by the Step 1 design sub-agent (Opus 5.5) on branch `round33`, head
`63e591a14`. Read-only: no code edits, games or training. The Mac was used only for `pmset`, `ls` and `shasum`. The
Linux diagnostics were single-process scripts of a few minutes each. Scratch: `/tmp/round33_step1_facts/`. That
folder does not last, so every result this note relies on is quoted below.

Tags: **[recomputed]** means this note's own command or script produced the number. **[as read]** means the fact was
read from code, a file or a log row and was not executed.

The agreed text is `round33/lever_decision.md` (T1-T4). Nothing here re-opens it.

## 1. Code on this head

### 1.1 Build base

- **Name the build base as code commit `4f60b4ee2`**, the merge of `jackdaw-rust-upgrade` into `round33`.
  `git diff 4f60b4ee2 HEAD -- scripts native tests` is empty. `HEAD` = `63e591a14` adds one log row only.
  [recomputed]
- Stage C's code, `2c897faea`, is now an ancestor of `HEAD`: `git merge-base --is-ancestor 2c897faea HEAD` succeeds,
  with 391 commits in `2c897faea..HEAD` and none the other way. Opus r3 note 4 ("not an ancestor") was true before the
  merge and is superseded. [recomputed]
- Since `2c897faea` the merge brought Round 32's code into `scripts/rust_scripted_shop.py` and
  `scripts/rust_shop_panel.py`. Examples: the `capture` and `reset_hash` hooks in `_play_seed`, the Round 32 admission,
  and a changed `play_seed` signature. [recomputed: `git diff 2c897faea HEAD -- scripts/rust_scripted_shop.py
  scripts/rust_shop_panel.py`]
- Against the C2-O manifests' 40 code pins (`c2o/manifests/c2o_m1.json` key `code`), exactly two files differ on
  `HEAD`: `rust_scripted_shop.py` and `rust_shop_panel.py`. `replacement_rule.py`, `shop26_stage_c.py`,
  `joker_order_rule.py` and the other 35 files are byte-equal to the C2-O pins. [recomputed]

### 1.2 Arms and flags

All references are to `scripts/rust_scripted_shop.py` on `HEAD`. [as read]

| Name | Definition | Line |
|---|---|---|
| `AO1C` | `dict(scripted=False, money=False, ao=True, ao_antes=jor.ANTES_AO1, s26c="rec")` | 158 |
| `RAO` (shop21) | `dict(..., ao=True, rao=True)` | 113 |
| `LH2RR78AOa4` (Round 27) | `..., rr78=True` | 125 |
| `SHOP26C_ARMS` | `("AO1C", "AO1SC")` | 162 |

- `stage_c_arm(arm)` is true for any arm with `s26c` (lines 165-167). `rr_arm` and `rr_antes` are at lines 170-175:
  `rr78` gives RR the scope `replacement_rule.ANTES_78 = (4, 5, 6, 7, 8)`. R's own scope is
  `replacement_rule.ANTES = (4, 5, 6)` (`replacement_rule.py:81-82`, `in_scope` at 208-209).
- `jor.ANTES_AO1 = (1, ..., 8)` (`joker_order_rule.py:56`). Other `ao` arms use `jor.ANTES = (3, ..., 8)`
  (`joker_order_rule.py:53`).
- `ShopController.__init__` reads the flags independently: `ao_antes` 1223, `rao` 1248, `rr`/`rr_antes` 1252-1253,
  `s26c` with the recorder `GameC` 1272-1276. Nothing in the constructor stops `rao=True` or `rr78=True` from being
  combined with `ao_antes=ANTES_AO1, s26c="rec"`.

### 1.3 The exit block

At the agent's greedy `NextRound` in a shop, `_play_seed` runs these in order. [as read]

1. Stage C recorder `c26.at_decision` (2012-2013), at every decision before any rule acts.
2. OH.
3. **R** (`if ctrl.rao ... rao.in_scope(phase, snap.d)`, 2133-2155). `rao.fire` scores, then executes the chosen pair.
   Its two steps are labelled `"RAO"` in `events`. `steps += r_fired.steps` (2147) does **not** add to `rule_swaps`.
4. RB.
5. **RR** (2176-2214). `fire_rr` (`replacement_rule.py:1487`): k=0 is R's evaluation, then up to 5 score-checked
   rerolls. Swaps are labelled `"RAO"`, rerolls `"RR"`. It writes `rr_log` and `rr_track`. The stops are `swap`,
   `cap5`, `floor`, `cash_joker`, `illegal`, `failure`, `guard` and `outcome` (`replacement_rule.py:1323`).
6. Stage B K and the Stage C scan (neither runs in these arms), then AO2.
7. **AO / AO1** (2272-2290), with `jor.in_scope(phase, snap.d, ctrl.ao_antes)`.

So R and RR run before AO1. This is the order T1 requires.

### 1.4 How R picks and executes a pair

All references are to `scripts/replacement_rule.py`. [as read]

- `fire` (616-639) reads the sellable jokers from the **base mask** `rw.env.action_masks()`, the inner engine mask
  below `RunWrapper`.
- `evaluate` (435-558) returns these outcomes, in this order: `free_slot`, `no_offer`, `hidden`, `stone`, then
  `no_pass` with **no eligible pair and no scoring** (480-482), `current_fail`, then pair scoring with
  `preflight_fail`, `scorer_fail`, `degenerate` and `pass`/`fail`.
- The chosen pair is `passing[0]`, ranked by mean new score, then lower bound, then held index, then offer slot
  (541-556).
- `execute` (567-613) re-checks the sale and the buy against the base mask.
- The scorer is deterministic per deal and visit: `np.random.default_rng(deal x 100 + visit)`, module docstring.
  Isolation (`rss.isolation_state`) is asserted around the scoring and every pre-flight (`fire`, 630-632).
- The **policy mask** is `env.action_masks()` on the outer stack (`rust_scripted_shop.py:2011`). `RunWrapper.action_masks`
  adds the idle mask, the forced-card filter, the bell guard and the shop08 swap rule on top of the base mask
  (`balatro_wrappers.py:264-291`). For shop sales and buys the two masks may agree, but no code asserts that. The
  shadow's pre-sale and post-sale checks are what measure it.

### 1.5 The isolated copy already exists

- `shop26_stage_b.Rebuilt(flags, d, rebuild)` (`scripts/shop26_stage_b.py:342-375`) builds a fresh evaluation stack
  from a saved snapshot plus `rebuild_state(rw)` (297 on: table RNG, `obs_compat` pickle, step counters).
- `sale_reaches_buy` (278-294) steps a sale on it as a scripted step and compares the result with a saved buy
  decision's observation, mask, table and counters.
- Stage C's probe tool uses the same route (`scripts/shop26_probe.py:163-180`, `saved_state_check`).
- This is the isolated copy T1 asks for: pre-sale policy mask on the live stack, sale stepped on a `Rebuilt` copy, buy
  checked in that copy's post-sale policy mask. [as read]

### 1.6 The Stage C recorder cannot see scripted steps

- `GameC.before_step` and `after_step` (`shop26_stage_c.py:221-306`) run only around **agent** steps
  (`rust_scripted_shop.py:2383-2387`).
- When R or RR sells or buys a copier (Blueprint or Brainstorm), or RR rerolls the shelf, `c_acq`, `c_sales` and
  `c_removed` miss the event. `c_opp`'s fate can be assigned to the agent's next action instead. [as read]

### 1.7 Stage C validity would refuse any R or RR game

`shop26_stage_c.validity` (903-984) requires `steps = engine_steps = agent_steps + rule_swaps`. A game where R traded
has 2 extra steps per trade, and an RR game has `rr_steps`, so validity fails on those games. Round 30's invariant
already has the RR form: `agent + rule_swaps + rr_steps + dc_steps` and `rr_steps = rr_rerolls + 2 rr_swaps`
(`rust_scripted_shop.py:2497-2520`). R alone needs `2 x rao swaps`. [as read]

### 1.8 Route admission

- `rust_shop_panel.py:954-955` refuses any `s26c` arm outside `--stage-c-manifest`.
- `stage_c_admission` (2368 on) refuses arms outside `SHOP26C_ARMS`.
- `shop26_stage_c.check_manifest` (843-895) binds the stage, cells, ordered deal lists, model sha256 and code pins.
  It refuses arms not in `STAGE_BLOCKS[stage]` (404-411: C2O admits only `AO1C` on 939000-939999 + 974000-974999).
- `check_roles` (801-841) admits C2O copies only through the C2-O eligibility receipt and `lane_copy` checks.
- `SAMPLES` (1003-1005) maps (stage, arm) to a record folder.
- `check_deal` (717-736) has no guard on 939000-939999. For a non-`s26c` arm, the generic panel would play these
  deals with no admission at all.

So a new arm that keeps `s26c="rec"` is refused everywhere until it gets its own stage. That stage needs its blocks,
roles, sample folder and validity variant. [as read]

### 1.9 What has to be built

| Run | Build items |
|---|---|
| (a) shadow | A shadow mode at every Antes 4-8 exit, before AO1: call `rao.evaluate` on the live snapshot (scope `ANTES_78`, never `execute`). If R's chosen pair passes: check its `SellJoker` in the live policy mask, rebuild with `Rebuilt` from `snap.d` + `rebuild_state(rw)`, step the sale as a scripted step on the copy, re-find the buy by sort id and check `BuyCard` in the copy's policy mask. Log every exit (R row, mask results, qualifying filter fields). Keep a compact receipt for the first positive and the first fully scored negative per game. Assert `isolation_state` around the whole shadow call. The game must never act. |
| (b1) RAO1C | `dict(scripted=False, money=False, ao=True, ao_antes=jor.ANTES_AO1, s26c="rec", rao=True)` |
| (b2) RR78AO1C | the same with `rr78=True` instead of `rao` |
| Route admission | A Round 33 stage per run: arms, the pinned deal lists ((a): Sol's 300-deal hash order on the three slot-1 copies; (b1): 939000-939999; (b2): 939000-939499), the 15 pinned P sha256 (section 2.3), code pins, a record sample folder, and the new route constants in `tests/test_ao_rule.py`'s scan. |
| Validity variant | The step reconciliation with R and RR steps (section 1.7). |
| Identity comparator | Each new game against its C2-O ckpt record by deal, every archived stream equal after dropping the timing fields in section 2.2. For acting games, the prefix up to the first `"RAO"`/`"RR"` event. Must read `.jsonl` and `.jsonl.gz` (F1 compression of the Linux archive copy is pending, `stageC/retention.md` F1). |
| Gate script | Section 6 of the pre-registration. |

### 1.10 Untested on this head

1. AO1C on the merged head against C2-O (two pinned files changed, 1.1).
2. `rao` with `ao_antes=ANTES_AO1, s26c="rec"` (Opus r3 note 4).
3. `rr78` with the same.
4. R evaluated without executing, at Antes 7-8 (R's own scope is 4-6).
5. `Rebuilt` on live AO1C exit states. It was used on Stage B and Stage C saved states, not inside a live AO1C game.
6. The `c_*` streams after a scripted trade (1.6).
7. Stage C validity on R and RR games (1.7).

## 2. The C2-O archive

### 2.1 Where it is

Linux `~/balatro_backup/from_mac/shop26c/c2o/c2o/c2o_m{1..4}/`: `manifest.json`, `results.json`, `ckpt/*.jsonl`.
Each copy is in 8 parts (`--chunks 8`). [recomputed: `ls`, `du`]

| Shard | P copies | Other copies | ckpt bytes | results.json bytes | Games |
|---|---|---|---:|---:|---:|
| m1 | p1_s1, p1_s2, p1_s3, p2_s1 | o1_s1-3, o2_s1 | 1,576,916,334 | 1,458,409,852 | 16,000 |
| m2 | p2_s2, p2_s3, p3_s1, p3_s2 | o2_s2-3, o3_s1-2 | 1,567,836,100 | 1,449,329,547 | 16,000 |
| m3 | p3_s3, p5_s2, p5_s3 | o3_s3, o5_s1-3 | 1,375,162,445 | 1,271,470,368 | 14,000 |
| m4 | p4_s1, p4_s2, p4_s3, p5_s1 | o4_s1-3 | 1,378,993,305 | 1,275,300,095 | 14,000 |

The three slot-1 copies for run (a), `shop26c2p1_s{1,2,3}+ov2`, are all in m1.

### 2.2 Streams per game

Each ckpt line is one game. The keys are `thresholds`, `identity`, `row` (45 fields), `events`, `hand_events`,
`blinds`, `hands`, `game_end`, `af_changes`, `af_sales`, `ao_log`, the Stage C streams `c_acq`, `c_sales`,
`c_removed`, `c_entries`, `c_shop`, `c_opp`, `c_visits`, `c_packs`, and `seconds`. [recomputed]

**Timing-only fields** [recomputed: scan of 200 games]:

| Field | Occurrences | Non-zero |
|---|---:|---:|
| top-level `seconds` | 200 | 200 |
| `row.visits[].valuation_seconds` | 2,988 | 0 |
| `row.visits[].decision_seconds` | 2,988 | 0 |

**Provenance fields in `identity`, not timing** [recomputed: one archive line]. The keys are `model_sha256`,
`engine`, `flags`, `bell_guard`, `recorder`, `ao`, `obs` and `s26c`. `s26c` holds `config`, `thresholds`, `code`
(the 40 code pins) and `deps`.
- **Host-dependent:** `identity.engine` (wheel name and sha256) and `identity.s26c.deps` (Python patch version, torch
  local tag). In the 320-game cross-host check these were the only differences (section 3).
- **Build-dependent:** `identity.s26c.code`. On this head it differs from C2-O for every game, because
  `rust_scripted_shop.py` and `rust_shop_panel.py` changed (1.1).
- **Arm-dependent:** the new arms add R or RR config and `rao_*` / `rr_*` row fields that the archive lacks.

An identity comparison against C2-O must therefore:
- compare `model_sha256`, `flags`, `bell_guard`, `recorder`, `ao`, `obs`, `s26c.config`, `s26c.thresholds` and the
  top-level `thresholds`;
- leave `engine`, `s26c.deps` and `s26c.code` to the new route's own manifest pins;
- compare `row` on the archived fields only.

In the new arms, R adds `rao_log`, `rao_track` and the `rao_*` row fields (`rao_log.seconds` and `rao_seconds` are
timing). RR adds `rr_log`, `rr_track`, `rr_*` and `rr_seconds`.

**No per-step trace.** The archive has no per-step state hashes. Identity against it compares the available streams.
The stronger on/off trace (step, action, hash) needs fresh pairs on the run host (Sol r2 S1).

### 2.3 Models: the 15 P finals

`final.zip` sha256, equal in all four places below [recomputed]:
- the C2-O manifests (`models` key);
- Linux `~/.t3/worktrees/balatro_rl/shop26c-run/runs/jackdaw_0.2.3+scoreapi.597d581/`;
- Linux `~/balatro_backup/from_mac/shop26c/archive/run/runs/jackdaw_0.2.3+scoreapi.597d581/`;
- Mac `~/personal_projects/balatro_rl/archive/shop26c/run/runs/jackdaw_0.2.3+scoreapi.597d581/` and Mac
  `jobs/shop26c/run/runs/...` (via `ssh mac shasum`).

| Copy | s1 | s2 | s3 |
|---|---|---|---|
| p1 | 501157b2bb9cd9d7a39f6e3519faeff519a23a6a027faecdb769f6e664238ced | b7634714a2bd845c2ca73f20349fc8afd88a7078b74993f1e76143a45e94654e | ff72003af1cc6a644bc1bb994b9bc76f9e51228d8f044ec60ff1e2ea1d47ae7b |
| p2 | 76cf9dc67b567b27872e6be12fbd18698a282b3a01ee4eaa7e1454f72edaf0a8 | 76040d19414e320ad8ad55a1d06756c8ce4945c24dcb18791281623d0e152f76 | cf17d4da4ae0aeb2db5916804212d2d80a64133b02c71ee555e5b37a70b68f61 |
| p3 | f8b4b9dcc1646a1dece904d3c750f4836449d149d24e67dea6411c78ce3cc9fc | 21d857316e0e8c6d6ec8494bc7b0ca5340e9e2ff1765c7be88151e43fdd9a798 | 409ccc55c2ae0a3fe3050f9d655863ebc2900cd74bfabf74131e7b855927d9c3 |
| p4 | 66adf8eb4e7e77ad07df3ed36c3775c3e5197aa7f5b7042efa508672ea4e30aa | b2d18d366e221b39422e21e60aa4b2148d02d4558ba44df3e144e38ae4b23903 | 14953328410a0dd71378719d4112773675e88ea8b69f29ea1ef17caa8d1de5ff |
| p5 | b08a1e91ad10369d8f85f743f7d43f6000377ffba290d5aeef4d27fdf3580fea | ddf70330948bb76d094cd344b0326f663e38824e8df28a0c011b437cd0118fe6 | 33d6bbd7f671dda8c893c586acfc9da0e2feeb38c6cdd65936136a2f2f3a2215 |

Total 107 MB.

**Which path to copy from.** Mac `jobs/shop26c` is on the Stage C removal request, waiting for Agam's approval
(`stageC/retention.md` "Removal request"). The worktree `shop26c-run` is kept only until the merge (same file, "Kept").
The durable sources are therefore the two `archive` paths: Mac `archive/shop26c/...` and Linux
`~/balatro_backup/from_mac/shop26c/archive/...`. Copy models from those, by explicit copy with sha256. [as read]

## 3. Engine identity across machines

- **C2-O ran on the Mac with the official macOS wheel.** `jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl`, sha256
  `cded1ff5...` (ckpt `identity.engine`). Log row 1313, and row 1316 for the m4 move. [recomputed / as read]
- **`refused_run_compare` is Mac against Mac.** It compares two engine builds (training build `0.2.3+scoreapi.597d581`
  against the official wheel) on the Mac: 18,000 C1 games and all 23 streams identical
  (`shop26/stageC/closeout/refused_run_compare.json`, `retention.md:143`). It is not cross-host evidence. [as read]
- **Cross-host evidence (this note) [recomputed].**
  - Data: the stopped Linux shard `c2o_l1` (official manylinux wheel `07d093d1...`, Python 3.13.16, torch
    `2.14.1+cpu`, Stage C run worktree at `7cbf560a9` code; row 1313) played 320 games of `shop26c2p4_s1+ov2`, a P copy.
  - Comparison: against the Mac's m4 records of the same copy and deals (Python 3.13.14, torch 2.14.1).
  - Result: **320 of 320 games equal on every stream and every row field**, after dropping top-level `seconds` and
    `identity`. Within `identity`, only `engine` and `s26c.deps` differ. 186 of the games are in 939000-939999 and 134
    in 974000-974999.
  - Script `/tmp/round33_step1_facts/xhost_compare.py`. Its output:
    `games compared 320 equal apart from timing/identity 320; row fields that differ {}; streams that differ {}`.
  - **Disclosure:** row 1316 says this partial shard "is never read". That rule kept it out of the C2-O verdict. This
    note read it only as an engine-identity diagnostic, and nothing it holds enters any verdict.
- **Older cross-host evidence for R and RR logs.** Row 819 (shop25): Linux = Mac on 963010-963019, LH2RAOa4 and
  LH2RRAOa4, every stream including `rr_log`, timing keys removed (`rust_port/round25/stageA/ID.json`). [as read]
- **What this decides.** Linux reproduces C2-O games exactly, at the Stage C build, for one P copy. So the identity
  batch and the runs may go on either machine without losing comparability to the archive. The identity batch must
  still run on the chosen host at the build commit, because the merged head has not been checked (1.10 item 1). The
  Mac is preferred for speed (section 5) under AGENTS.md "Use the Mac when it is idle and on charge".

## 4. Deal ledger

From `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (row = file line). [as read]

| Block | Status | Rows |
|---|---|---|
| 939000-939999 | **Spent by C2-O**: 30 copies, Mac, 25 Nov. Facts only from now on. | 1221 (reserved), 1313, 1316, 1352, 1355 |
| 934000-938999 | **Reserved, never played.** Held for the conditional C2 parent scan. No `launch`, `mac-claim` or `evaluation` row after 1221 names it or a C2/C2scan stage (awk over rows >= 1221). C1's route (row 1276) did not open C2. Code still lists it in `STAGE_BLOCKS["C2scan"]` and `["C2"]` (`shop26_stage_c.py:406-408`). | 1221, 1225, 1276 |
| 927000-929999 | **Unspent, unreserved.** Stage B did not extend (row 913); fallback B closed (row 1222). | 913, 1222 |
| 922000-926999 | Spent by Stage B. 925500-926999 replayed by the Stage C probe. | 913, 1221 |
| 944000-949999 | **Held** for the AO2-vs-AO test. "Not used by Stage C: 944000-949999 (the AO2-vs-AO candidate)" (`git show 2c897faea:notes/decisions/rust_port/shop26/stageC_prereg.md`, line 385). | 1062 |
| 980000-980999 | Spent (Rounds 29-32). | 1040 |
| 981000-982499 | **Reserved for Round 29**, unplayed. Code guard `ROUND29_RESERVED = (980000, 982499)` (`rust_scripted_shop.py:433`). | 996, 1040 |
| 983000-985999 and 953000-955999 | **Released unplayed** by Round 30. Still refused by code guards `ROUND30_RESERVED` / `ROUND30_HELD` (`rust_scripted_shop.py:494-495`). | 1105 |

**Step 1 plays only 939000-939999.**

## 5. Cost and disk

### 5.1 Per-game worker-seconds on the Mac

| Item | Measured | Source |
|---|---|---|
| AO1C game | 5.06-5.68 worker-s for copies never paused (m3: 74,311 s over 14,000 games = 5.31; m4: 5.38). Cells caught by the 20:40-22:30 SGT pause read 13-26 s and are excluded. Opus r2's 4.4 used the first ten minutes at W=12 (row 1316); the full run's 5.3 ran with 15 workers busy. | [recomputed] from `c2o_m{1..4}.log` per-copy `seconds` (summed worker time: m3's 4 workers x 5.32 h wall = 76,560 worker-s against 74,311 logged) |
| R | +0.87 to +0.92 s per game (Antes 4-6, shop13c parents, AO). RAO 5.20-5.55 against AO 4.04-4.45 worker-s per game. | `shop21/results/stageA/stageA_readout_v2.txt:10,13,16` [as read] |
| RR (Antes 4-6) | 1.57-2.04 s per game (RRAO 5.50-6.57 worker-s per game) | `round25/stageA/readoutA.txt:11-27` [as read] |
| RR78 (Antes 4-8) | 2.75 s per game (4,543 s over 1,655 games) | `round32/facts/phase2/rr_timing_probe.out` [as read] |

Linux plays AO1C at about 0.5 games/s at W=7, about 14 worker-s per game: about 2.6 times the Mac's cost per game
(row 1316). [as read]

### 5.2 Priced runs

At 11 workers (the Mac's `machine.py` line in `c2o_m1.log`) and 15 workers (what C2-O ran). [recomputed arithmetic]

| Run | Games | Worker-s per game | Worker-h | Mac h at W=11 | Mac h at W=15 | Cap |
|---|---:|---|---:|---:|---:|---:|
| Identity batch | about 100 | about 7 | 0.2 | 0.02 | 0.01 | n/a |
| (a) shadow | 900 | 6.3-7.0 (AO1C + R at 4-8 exits + rebuilds) | 1.6-1.75 | 0.15-0.16 | 0.11-0.12 | 0.5 |
| (b1) RAO1C | 15,000 | 6.2-6.8 | 25.8-28.3 | **2.35-2.58** | 1.72-1.89 | 2.5 |
| (b2) RR78AO1C | 7,500 | 7.3-8.1 | 15.2-16.9 | 1.38-1.53 | 1.01-1.13 | 1.5 |

**At W=11 the upper ends of b1 (2.58 h) and b2 (1.53 h) are over their caps.** The identity batch must reprice b1 on the run host before launch.

### 5.3 Disk

- C2-O raw output is **about 190 KB per game**, ckpt plus `results.json`: m1 (1,576,916,334 + 1,458,409,852) /
  16,000 = 189.7 KB; m3 = 189.0 KB. [recomputed]
- `finalize_panel.py` compresses about 10:1 (F1 frees about 10 of 11 GB, `retention.md` F1). [as read]
- A saved state (snapshot `d` + `rebuild`) is **about 55.6 KB raw**, median of 162 states from Stage B's
  `KkAO2_tranche/side` files, and about 7-8 times smaller gzipped. [recomputed]

| Item | Estimate before `finalize_panel` |
|---|---|
| (a) | 900 x 190 KB = 171 MB panel; up to 900 positive receipts x 2 states + 900 negative receipts x 1 state = 2,700 states x 55.6 KB = 150 MB raw (about 20 MB gzipped); every-exit log about 7 rows per game. About 0.2-0.35 GB, under its 0.5 GB cap only if receipts are compact or gzipped. |
| (b1) | 15,000 x (190 KB + R logs, a few KB) = about 2.9-3.0 GB |
| (b2) | 7,500 x (190 KB + RR logs, about 10-30 KB) = about 1.45-1.65 GB |
| Total | **about 4.6-5.0 GB raw**, about 0.5 GB after finalize. Opus r3 said 4.1 GB before the logs. |
| Free space | Mac 573 GiB, Linux 135 GB (`df`, 26 Nov) |

**The identity batch must reprice** the worker-s per game for each arm and the bytes per game (panel, R/RR logs,
shadow receipts) on the run host. T1 sets the disk cap from those numbers.

### 5.4 Machines

| Machine | Facts |
|---|---|
| Linux | `scripts/machine.py` (`~/.cache/jdvenvs/py-rust023`, jackdaw 0.2.3): "Linux x86_64, 8 physical cores (16 threads), 14.5 GB total, 10.5 GB available -> 8 workers". Up 9 days. [recomputed] |
| Mac | "Darwin arm64, 15 physical cores, 24.0 GB total, 10.4 GB available -> 11 workers" (`c2o_m1.log`, 25 Nov). `pmset -g batt` at about 02:55 SGT 26 Nov: "Now drawing from 'AC Power'". [as read / recomputed] |

## 6. Stable host id (process note rule 5)

- Round 32's driver pinned `socket.gethostname()`. The Mac's name drifted from `Agamjyots-MacBook-Pro.local` to
  `Mac.lan` after a network change, and the driver refused (row 1356). `scripts/round32_p2_campaign.py:254,282-283,351,359`
  and `round32_p2_dlog.py:120,129` still use `gethostname()`. [as read]
- Proposal: pin the **hardware UUID** on the Mac (`ioreg -rd1 -c IOPlatformExpertDevice`, key `IOPlatformUUID`; no
  sudo) and **`/etc/machine-id`** on Linux (readable, checked). Record the host name beside the id for people to
  read, but never compare it. **Unverified:** this note did not run `ioreg` on the Mac (limits: ls, sha256, pmset).

## 7. Allocation and feasibility (process note rule 1)

**Sol's allocation [recomputed].**
- Rule: sort 939000-939999 by ascending `sha256("round33-r-shadow-v1:<deal>")`. Ranks 0-199 are fit, 200-299 probe,
  the same deals for all three slot-1 copies.
- First fit deals: 939207, 939325, 939270, 939291, 939609. First probe deals: 939463, 939736, 939026, 939540,
  939199.
- The 300-row list `rank\tdeal\tsplit\n` (header `rank\tdeal\tsplit`) hashes to
  `2470e6fe4ddd0a4cf9fdbdb670fb0138e7bb330a12a85e72dfd03169df59e809`. Script
  `/tmp/round33_step1_facts/allocation.py`.

**The 787 upper bound [recomputed].** Filter: an Ante 4-6 exit with no `SellJoker` event and `joker_buys` 0 that
visit, at least 5 jokers at the exit (`ao_log.n_jokers`), and at least $25 at the `NextRound` event. Visits join to
`NextRound` events by position; counts agree in every game.

| Copy | Fit any 4-6 | Probe any 4-6 | Fit by Ante 4/5/6 | Probe by Ante 4/5/6 |
|---|---:|---:|---|---|
| p1_s1 | 176 | 91 | 153/140/89 | 81/79/53 |
| p1_s2 | 174 | 92 | 159/139/96 | 78/72/55 |
| p1_s3 | 165 | 89 | 148/134/93 | 82/77/47 |

Pooled: **787**. Every cell equals Sol r1's table. Adding Antes 7-8 adds no copy-deal. This settles the decision
text's "reproduced by both seats" against Opus r3's "not rechecked": the bound now has two independent computations,
Sol's and this note's.

**What the gates need against what history suggests [recomputed arithmetic].**

| Quantity | Share of 900 |
|---|---:|
| Gate 2 threshold: 264 | 29.3% |
| shop21 Stage A: R traded in 130 of 450 games (older copies; any exit, not only qualifying ones) | 28.9% |
| Sol's planning exposure: 180 | 20% |
| Allocation upper bound: 787 | 87.4% |

Both historical figures sit **below** gate 2's 264. At the central forecast the expected outcome is a stop, which
agrees with T3: "Round 33 is a facts step." The gate can pass only if these copies show more R exposure than the
older ones did.

**P copy spread [recomputed]** from `data/jackdaw_0.2.3/shop26c/C2O/per_seed.csv`:

| Block | Pooled within-lineage sd of the 15 P copy means | df | P mean | Mean within-copy deal sd |
|---|---:|---:|---:|---:|
| 939000-939999 | 0.2283 | 12 | 14.7228 | 4.61 |
| 974000-974999 | 0.2328 | 12 | 14.5553 | 4.61 |

## 8. Smaller facts

- `ao_check.refuse` and `finalize_panel` need every arm to have an `ao_log` with at least one `changed` firing. All
  three arms set `ao`. `tests/test_ao_rule.py` scans route constants, so a new route constant must be added to its
  scan. [as read: `scripts/ao_check.py:93`, AGENTS.md]
- The Linux C2-O copy is uncompressed today. If F1 is approved before Step 1, its files become `.jsonl.gz` and
  `results.json.gz` (`retention.md` F1). The comparator must read both forms. [as read]

## Corrections after plan council r1 (26 Nov 2026, about 03:20 SGT)

Added by the Step 1 design sub-agent (Opus 5.5) when it wrote pre-registration v2. Sources: `advisor/round33_plan_opus_r1.md`
(Opus) and `advisor/round33_plan_sol_r1.md` (Sol). The text above is left as written; where it disagrees with this
section, this section wins.

### C1. Section 1.4: the policy mask (Opus)

- **The network does not pick from `env.action_masks()` directly.** It picks from `m` (`rust_scripted_shop.py:2054-2068`):
  `m = ctrl.restrict(snap, phase, mask, table)`, then the Kk restriction if `ctrl.k`, then the AF mask if `ctrl.af`.
  [as read, this section]
- **Under AO1C, `m` equals `env.action_masks()`.** `AO1C` sets `money=False` and no `search`, `k` or `af`
  (`rust_scripted_shop.py:158`; defaults at 1219-1220 and 1269), and `restrict` returns the mask unchanged when
  `not self.money` (1420-1426). [as read, this section]
- **On joker sales and buys, the policy mask equals the base mask under AO1C.** `RunWrapper.action_masks`
  (`balatro_wrappers.py:264-291`) changes the base mask only for idle types (`IDLE_ACTION_TYPES` = 15-20, line 78),
  PlayHand and Discard under a forced card (`CARD_SELECT_TYPES` = 0, 1, line 79), card-targeted UseConsumable (the bell
  guard, 102 on), and the shop08 swap rule. That rule (`shop_swap_rule.agent_mask`, 123-127) is `stateless_mask` (80-97,
  clears types 15-20 and sets `eligible` type-15 entries, 69-77) then `cap_filter` (clears type 15). [as read, this
  section] `check_invariant`, which `agent_mask` also calls, was not read here. BuyCard is type 8 and SellJoker type 9 (`obs_compat.py:69`, `joker_order_layer.py:45`), and
  the 15 other `action_masks` definitions in `scripts/` pass the mask through or belong to other routes, per Opus r1
  section 2 [not re-read here].
- **So 1.4's last sentence is replaced:** "For shop sales and buys the two masks may agree, but no code asserts that"
  should read "by code, the two masks are equal on types 8 and 9 under AO1C's flags". The shadow's mask checks are
  kept as an assertion: a rejection of R's chosen pair is a defect, not a measurement (prereg v2 section 3(a)).

### C2. Sections 5.1 and 5.2: R's price (Sol)

- **0.869-0.923 s per game is the time inside R**, the `R s/game` figure, not the end-to-end cost.
- **The paired end-to-end RAO minus AO worker time** per game, from the same readout
  (`shop21/results/stageA/stageA_readout_v2.txt:10,13,16`) [recomputed: subtraction]:

  | Copy | RAO worker-s | AO worker-s | RAO - AO |
  |---|---:|---:|---:|
  | 1 | 5.546 | 4.040 | +1.506 |
  | 2 | 5.432 | 4.279 | +1.153 |
  | 3 | 5.198 | 4.448 | +0.750 |

  It was measured on older copies (shop13c finals, AO), not on AO1C. Copy 3's end-to-end delta (+0.750) is below its
  time inside R (0.869), so the delta is noisy and b1's lower end below is optimistic.
- **5.2's (b1) row is superseded.** AO1C's 5.06-5.68 worker-s plus +0.750 to +1.506 gives about 5.8-7.2 worker-s per
  game: 2.20-2.72 Mac h at W=11 and 1.61-2.00 at W=15, against the 2.5 h cap. At W=11 b1 fits only at 6.60 worker-s
  per game or less (Sol). [recomputed arithmetic]
- **5.2's (b2) row:** whether RR78's 2.75 s per game (`rr_timing_probe.out`) is time inside RR or end to end was not
  checked. At W=11 b2 fits only at 7.92 worker-s per game or less (Sol).
- **I0's end-to-end price decides the launches**, not these estimates.

### C3. Section 1.1: the head (Opus)

`git diff 4f60b4ee2 HEAD -- scripts native tests` is still empty at `a05fca988` (Opus) and at `9626f1444` (this section,
recomputed). The freeze names the head it freezes at.

### Still open

Section 6's Mac `IOPlatformUUID` is still unverified. It is a pre-freeze action that needs Mac access (prereg v2,
section 13).

### C4. After plan council r2 (26 Nov 2026, coordinator)

- RR78's 2.75 s per game in `rr_timing_probe.out` is time inside `fire_rr` (Sol r2); I0's end-to-end price decides
  the launch (prereg v3 section 7).
- The Mac `IOPlatformUUID` is verified: 0C954A82-D967-5DA6-9D85-A6A71A8941BC (read 26 Nov about 03:25 SGT with
  `ioreg -rd1 -c IOPlatformExpertDevice`); Linux `/etc/machine-id` ac75ff33f4294166a162f854b16a56d8. "Still open"
  above is closed.
- C2's b1 upper end at W=11 is 2.73 Mac h (15,000 x 7.2 / 11 / 3,600 = 2.727), not 2.72.
