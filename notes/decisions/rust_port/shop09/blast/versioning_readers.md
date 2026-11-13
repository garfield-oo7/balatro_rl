# shop09 blast radius: versioning, provenance, re-evaluation readout, LH v2 and AO

Scope: `shop09_plan.md` sections 3, 5 and 6 (r3, approved at 4543c98). This is static reading only on the Linux box, at
79fe2c2. No Python, pytest or cargo was run. Every claim cites file:line. Claims marked **(unverified)** come from
reading, with no run behind them.

## 0. Findings the build thread must act on first

1. **Plan correction: `per_seed.csv` has no `+ownshopG0` rows.** Plan section 6 pins "per-deal rows of
   `shop04c_sK+ownshopG0` in `data/jackdaw_0.2.3/per_seed.csv`". That file holds **zero** rows with `ownshop` in the
   agent name (`grep -c ownshop` = 0). `rust_shop_panel.record` never exports arm A (`rust_shop_panel.py:355-356`).
   The v1 arm-A per-deal data is the **plain reevaluate row `shop04c_sK` (greedy)**, 300 rows per copy, deals
   100000-100299. Checked with awk/diff: its (seed, blinds) pairs equal `shop_baseline/shop04c_sK+ownshopG0/runs.csv`
   and `shop_baseline/shop04c_sK+ownshop/runs.csv` for K = 1, 2, 3. The pin must name `shop04c_sK` (per_seed) plus
   the `+ownshopG0` folder (runs.csv, identity.json). The plan text needs a correction row; do not substitute silently.
2. **Silent version drop on the reevaluate route.** `evaluate_row` picks flags out of the ROWS dict by name
   (`reevaluate.py:219`, `:233-235`), and `run_panel` forwards a fixed list to `make_env` (`evaluate.py:49-51`). An
   `"obs_version": "v2"` key in a ROWS dict is ignored there, so v1 games would be written under a `+ov2` name. The
   panel route instead does `make_env(**flags)` (`rust_shop_panel.py:182`), which forwards the key. **Proposal:**
   `evaluate_row` raises on any flag key it does not forward (fail closed), or it passes `**flags` minus its own keys.
3. **Provenance has no home in the CSVs.** `per_seed.csv` is `agent,mode,seed,blinds` (header line 1), with no
   provenance column. `eval_summary.csv` carries provenance only as free text in `note`: the model sha prefix and
   engine label (`rust_shop_panel.py:365-366`, `reevaluate.py:274-275`). `eval_histogram.csv` carries none. The
   reevaluate route writes no identity at all. A version validator can only tie a name to provenance through
   `shop_baseline/<name>/identity.json` (panel `--record`) or `results.json` (panel `--out`). Rule for the validator:
   a `+ov2` name with no identity carrying `eval_obs_version = v2` is refused.
4. **Pin rows, not file bytes.** `record()` rewrites `per_seed.csv`, `eval_summary.csv` and `eval_histogram.csv`
   wholesale (keep + new, `rust_shop_panel.py:369-377`), and so does reevaluate (`reevaluate.py:280-287`). Any later
   `--record` changes the file's sha256 even when the reference rows are untouched. The pin must hash the
   **extracted rows** (agent, mode, seed, blinds for the six reference agents, sorted). `per_seed.csv` is CRLF
   (`\r\n`, csv module default; seen with `cat -A`), and so is `runs.csv` (`od -c`), so the canonical form must strip
   `\r` or parse with `csv`.
5. **The arm-A export must be opt-in (flag or v2-only), never unconditional.**
   - `record()` already receives arm-A jobs from `shop07_check.cmd_g0` (`shop07_check.py:133`), `cmd_same` (`:159`),
     `tests/test_rs_shop_panel.py:81`, `:118`, `:121`, `tests/test_shop06_recorder.py:307`, `:325`,
     `tests/test_panel_compare.py:31`, `:110`, `:113` and `tests/test_shop07_ao.py:671`.
   - `tests/test_rs_shop_panel.py:82-83` asserts that `eval_summary.csv` holds only `shop02_s1+shopC`. An
     unconditional export breaks it.
   - `summarize()` reads `r["interest"]`, `r["visits"]`, `masked_taken` and `dead_end` (`rust_shop_panel.py:267-280`).
     The minimal rows in `tests/test_rs_shop_panel.py:113` (no `interest`, `masked_taken`, `dead_end`) would raise
     KeyError if summarize ran for arm A **(unverified: derived from reading)**.
   - `arm_a_check` (`rust_shop_panel.py:381-398`), called before any record (`:440-445`), needs a recorded plain row
     with the **same agent name**. A `shop04c_sK+ov2` agent has none, so `--record` refuses with "nothing recorded".
     Once arm A is exported under that name, a later run would compare against the panel's own earlier export rather
     than against an independent reevaluate row.
   - The build must decide: (a) skip `arm_a_check` for v2 agents and export arm A as `shop04c_sK+ov2`; or (b) run
     `reevaluate.py --agents shop04c_sK+ov2` first (needs finding 2 fixed), so the check has an independent row.
     The plan (section 6: "from the panel's own export") implies (a).
6. **Name-agnostic reuse.** `shop07_check.copy_set` hard-codes `COPIES = ("shop04c_s1", "shop04c_s2", "shop04c_s3")`
   (`shop07_check.py:68`, `:71-84`). Every `cmd_*` would therefore refuse jobs named `shop04c_sK+ov2`. Only
   `validity(job, seeds)` (`:173-203`) is name-agnostic and reusable by `shop09_check.py`. The same applies to
   `shop08_check.structure` (fixed `AGENTS`, `shop08_check.py:91`, `:122-155`).

## 1. (a) Versioning: where `obs_version` must be forwarded

### 1.1 Python evaluation route

| Place | Today | Positional callers / risk |
|---|---|---|
| `evaluate.make_env` (`evaluate.py:24-42`) | keyword params, builds RunWrapper, then HandSummaryWrapper, then ShopActionsWrapper | **No positional caller found.** Grep for `make_env(` over the repo (~120 call sites, scripts/tests/notes) shows keywords or `**flags` only. `obs_version` can be appended as keyword-only (`*, obs_version="v1"`). `**flags` callers that forward a ROWS dict: `rust_shop_panel.py:182`, `crash_hunt.py:47`, `shop_offers_check.py:61`, `failure_analysis.py:189`, `:252`, tests `test_rs_shop_panel.py:70`, `test_spectral_layer.py:586`, `test_shop_offers.py:24`, `test_shop06_af.py:403`, `test_shop06_recorder.py:79`, `test_shop07_ao.py:415`. Any non-make_env key put in ROWS flags (e.g. `trained_obs_version`) would crash these (TypeError), the same trap as `allow_idle` (`reorder_code_facts.md:111`) |
| `evaluate.run_panel` (`evaluate.py:45-52`) | flags forwarded by name to `make_env` (`:49-51`) | **Positional callers:** `evaluate.py:125` and `:136` (through `honest_menu`), `reevaluate.py:233-235` (through `actions`; `shop_actions`, `shop_swaps` by keyword), `tests/test_rs_scripts.py:48` (4 positional). Append `obs_version` keyword-only after `shop_swaps`. The CLI `evaluate.py main` has no `--shop-actions`/`--obs-version` (`:104-114`). v2 there is out of scope unless added |
| `reevaluate.evaluate_row` (`reevaluate.py:215-236`) | `row = (agent, model_path, mode, flags)`. Flags read by name | Signature unchanged: `obs_version` travels in `row[3]`. **Positional callers:** `pool.map(evaluate_row, rows, seeds, offsets)` (`reevaluate.py:264`), `tests/test_reevaluate_modes.py:53-54`, `tests/test_shop01_tooling.py:41`. Must add `obs_version=flags.get("obs_version", "v1")` to the `run_panel` call, see finding 2 |
| `reevaluate.ROWS` (`reevaluate.py:36-151`) | 4-tuples. Unpacked as 4 in `rust_shop_panel.py:88`, `reevaluate.py:218`, `logs/shop02/threadcap_replay.py:18`, tests `test_slot_head.py:231`, `test_ft01_tooling.py:28`, `test_rs_first_campaign.py:158`, `test_shop01_tooling.py:23` | **Do not add a 5th element.** Register v2 rows as e.g. `(f"shop04c_s{k}+ov2", f"{SHOP03_RUNS}/shop04c_s{k}/final.zip", "greedy", {honest_menu, discard_menu, actions 640, shop_actions, "obs_version": "v2"})`. v1 rows stay untouched (no `"obs_version": "v1"` key: see 1.4). `trained_obs_version` goes in a separate registry (e.g. `TRAINED_OBS = {model path or agent: "v1"}`), not in flags |
| `rust_shop_panel.agent_row` (`rust_shop_panel.py:85-91`) | returns (path, flags) of the greedy ROWS row | unchanged if `obs_version` is a flags key |
| `rust_scripted_shop.py` | **builds no env.** `play_seed(env, ...)` takes it (`:1015`); no `make_env` call in the file | no change for plumbing. LH v2 step-aside needs the gate signals (section 4) |

The trainer's Python route uses a different function with the same name, `train_ppo_baseline.make_env(index, reward_shaping,
max_steps, wrapped, ...)` (`train_ppo_baseline.py:31-33`). **Positional callers:** `train_ppo_baseline.py:489`,
`train_bc.py:130`, `tests/test_shop_in_loop.py:151`, `tests/test_shop02.py:27`, `tests/test_native_F.py:216`,
`tests/test_native_F_bench.py:38`, `tests/test_rs_first_campaign.py:62`. Append keyword-only, or refuse v2 on the
Python training route (the plan names only the native trainer).

### 1.2 Native route

- `native_env.NativeEnv.__init__` (`native_env.py:63-80`) calls `bn.NativeEnv(seed_prefix, actions, max_steps,
  honest_menu, discard_menu, discard_draws, rng_seed, shop_actions, rows, shop_swaps)` **positionally**
  (`:74-75`). `make_native_env` (`:108-112`) forwards by keyword.
- `native_vec_env.NativeVecEnv.__init__` (`native_vec_env.py:115-127`) calls `_native.NativeVecEnv(...)`
  **positionally** (`:122-124`). It also builds one `NativeEnvSlot` per env through `NativeEnv.__init__(**kwargs)`
  (`:106-110`, `:125-127`), which constructs and discards a real `bn.NativeEnv`. `obs_version` must reach both.
- `make_native_vec_env` (`native_vec_env.py:236-243`) **already fails to forward `shop_swaps`**: a precedent for a
  forwarding gap. Add `obs_version` there, plus a propagation test.
- Direct positional caller of the pyo3 class: `tests/test_native_E_live.py:51` (`bn.NativeEnv("NOBSE", a, 600, True,
  name == "run10", 6, 0)`).
- pyo3 signatures: `py.rs:274` (`NativeEnv`) and `py_vec.rs:84` (`NativeVecEnv`). Append `obs_version` **last** with
  a default of v1, so every positional caller keeps working.
- `EnvConfig` (`native.rs:20-37`) gets a field. Struct literals that need it: `py_vec.rs:113`, `py.rs:291`,
  `native.rs:41` (`run07`). `run10`, `shop03` and `tests/F_vector.rs:16` use `..` and inherit it.
- S9 context: the native seeded reset sets `NpRng::default_rng(s)` from the deal (`env.rs:198-202`). The Python twin
  is `compat_env.py:218`.

### 1.3 Trainer manifest

`run_manifest` stores `"args": vars(args)` (`train_ppo_baseline.py:448-453`). A new `--obs-version` argument lands in
every new manifest automatically. `native_provenance` (`:420-433`) records module sha256, native tree and dirty flag,
and is the natural home for a v2 digest of the native route. The native constructor call (`:500-505`) must forward
the flag. **No reader of `manifest.json` `args` exists** (`grep`: only `train_bc` logs are read through
`log["args"]`), so the new key cannot break a reader.

### 1.4 The panel cache identity, its readers and its tests

**Writer:** `rust_shop_panel.identity(model_path, flags, arm)` (`rust_shop_panel.py:116-149`) returns these keys:
- `model_sha256`;
- `engine` {version, wheel, wheel_sha256};
- `flags` (sorted);
- `bell_guard`;
- `recorder`;
- `pack_rules` (AS), `search` (AM/AR), `af` (AF), `ao` (`jor.config()`), `lh` (`lhr.config()`) or `swaps`
  (shop_swaps), depending on the arm.

It holds **no digest of the observation code**, only the flags (the gap `reorder_code_facts.md:112` named). The
on-disk `identity.json` is `{"model": path, **identity, "thresholds": th}` (`:354`). Example:
`shop_baseline/shop04c_s1+shopAO/identity.json` holds model, model_sha256, engine (0.2.3, macOS arm64 wheel, its
sha256), flags {actions 640, discard_menu, honest_menu, shop_actions}, bell_guard 1, recorder v1, ao (v1 config,
values_sha256 80dadaf8...) and thresholds. The `+ownshopG0` files are the same without `ao`.

**Cache check (refusal):**
- `run_job` (`:165-179`) reuses a checkpoint line only when `thresholds == th and identity == ident`. A line with
  equal thresholds and a different (or missing, `d.get`) identity raises "cached games from another model, engine or
  flags". A line with different thresholds is silently skipped (neither reused nor refused).
- The checkpoint file is named `<agent>_<arm><tag>.jsonl` (`:166`), so a `+ov2` agent never shares a file with
  `shop04c_sK`.
- `merge_chunks` refuses chunks whose identity differs (`:247-248`).

**Other readers:**
- `panel_compare.py:108-113`: compares `model_sha256`, `engine` and `flags` with a recorded `identity.json`; extra
  keys are listed, not failed.
- `shop_offers_check.py:49-58`: `{**identity(path, flags), "offers_version": ...}`, whole-dict equality.
- `shop08_check.py:145-153`: reads `identity.flags.shop_swaps`, the presence of `ao` and `model_sha256` per cell.

**Tests of identity/cache:**
- `tests/test_rs_shop_panel.py:91-107`: another model or a missing identity is refused; chunks from different models
  are refused.
- `tests/test_shop06_recorder.py:262-267`: the recorder is in every arm, `af` only for AF.
- `tests/test_shop06_recorder.py:270+`: a cache without the recorder streams is refused.
- `tests/test_shop08_check.py:295` (`j["identity"]["flags"]["shop_swaps"]`).
- `tests/test_panel_compare.py:75-87`: model_sha256 mismatch reported.
- `tests/test_rs_shop_panel.py:110-125`: identity.json content.

**Proposal (H4-safe):**
- In `identity()`, add a block only when `flags.get("obs_version", "v1") != "v1"`:
  `out["obs"] = {"eval_obs_version": "v2", "trained_obs_version": TRAINED_OBS[...], "v2_digest": obs_v2.digest()}`.
- For v1, `identity()` returns exactly today's dict, and v1 ROWS flags carry no `obs_version` key. Then the recorded
  `shop04c_*` identity files (25 folders under `shop_baseline/`, each with identity.json), `panel_compare`'s flag
  equality and every cache line stay byte-identical.
- `TRAINED_OBS` is keyed by **model path** (what `identity()` receives), not by agent name: `identity(model_path,
  flags, arm)` gets no agent name.
- Refusal for v2 is then automatic: a v1 cache line (no `obs`) never equals a v2 identity, so `run_job` raises at
  `:178-179`.
- Add an explicit check: a v2 job whose cached line lacks `obs` or has `eval_obs_version != "v2"` raises with its own
  message ("missing never normalises to v2"). Also cover the thresholds-differ branch: today it silently skips, which
  is safe (no reuse) but should be tested.
- **Never write `"obs_version": "v1"` into flags.** That would change `identity.flags` for v1 and make `panel_compare`
  fail against every recorded baseline (`panel_compare.py:110`).
- `v2_digest`: one function, used by identity and the manifest. It hashes the v2 Python modules on the evaluation
  path (`honest_view.py`, `hand_features.py`, `discard_menu.py`, `hand_combos.py`, `rust_view.py`,
  `rust_shop_view.py`, `compat_env.py`, plus the Stone suppression set and gate config). For the native route, the
  module sha256 from `native_provenance`. **(proposal)**

### 1.5 Agent names and the `+ov2` suffix

- Arm names come from `record()`: arm A = `r["agent"]`, every other arm = `f"{agent}+shop{arm}"`
  (`rust_shop_panel.py:327`).
- Folders: arm A = `<agent><ownshop>` (default `+ownshop`, `--ownshop-name`), others `<agent>+shop<arm>`
  (`:307-309`, `:414`). `+ownshopG0` came from `shop07_check.cmd_g0` (`shop07_check.py:133`), committed in 0e0ea68.
  `+shopAO` came from `--record` in d890475.
- Rows: `--record` writes greedy rows into `data/jackdaw_<version>/` (`reevaluate.data_dir()`, `reevaluate.py:186-189`).
- **So `+ov2` goes in the agent name registered in ROWS**: `shop04c_sK+ov2` gives `shop04c_sK+ov2+shopAO` (row and
  folder), and arm A gives the row `shop04c_sK+ov2` and folder `shop04c_sK+ov2+ownshop`. This matches the plan.
- If v2 were a CLI flag with the agent name unchanged:
  - the AO row `shop04c_sK+shopAO` would **replace the v1 reference rows** in all three CSVs (merge keyed by agent,
    `:370-377`);
  - an arm-A export would replace the reevaluate row `shop04c_sK`.
  - Only the folder guard (`:322-324`, refuses existing folders without `--overwrite`) would stop it.
  - **Recommend:** `run_job` (`rust_shop_panel.py:156-162`, which has the agent name) refuses `obs_version == v2`
    unless the agent name contains `+ov2`, and the reverse. Do **not** put the check in `identity()`: it gets no agent
    name, and tests monkeypatch it with a three-argument lambda (`tests/test_rs_shop_panel.py:96`,
    `tests/test_shop06_recorder.py` near `:273`). `reevaluate.evaluate_row` needs the same name check.
- Results page: `build_results_page.py` matches agents by `re.fullmatch` on fixed patterns (`:73`, `:151`), so `+ov2`
  rows are not picked up by existing panels **(unverified for every panel of the page)**.

### 1.6 Readout tools that pair rows (one home for the cross-version validator)

- `logs/shop01c_primary.py` pairs `--arm`+`--suffix` against `--base`+`--base-suffix` from per_seed.csv alone
  (`:44-75`), with **no provenance input**. `--arm shop04c --suffix +ov2+shopAO --base shop04c --base-suffix
  +shopAO` would print a HELPS/HURTS "VERDICT" across versions today. Required: it refuses any name containing
  `+ov2` unless both sides carry it (name check, since it reads no identity), or it calls the shared validator.
- `scripts/shop07_check.py`: `paired` (`:272-282`) pairs results.json jobs. Name-locked by `copy_set` (`:68-84`).
- `scripts/shop08_check.py`: `read_per_seed` / `panel_rows` (`:434-453`), verdict pairs (`:456-557`), and readouts
  pair against `shop04c_sK+shopAO` (`:591-600`). Name-locked by `AGENTS` (`:91`).
- `scripts/panel_compare.py` (job vs folder, `:108-113`) is the only tool that reads identity.json.
- **Recommendation:** put the validator in one module, e.g. `obs_provenance.py`. Its
  `check_pair(name_a, ident_a, name_b, ident_b, allow=None)` (1) maps `+ov2` in a name to `eval_obs_version == v2`
  in its identity, (2) refuses a cross-version pair unless `allow` is the one pinned section-6 exception, and (3)
  holds the narrow v1 adapter that labels only the six pinned references (section 2) `eval/trained = v1`.
  `shop09_check.py`, `shop01c_primary.py` (name-only mode), `shop08_check.py` and `panel_compare.py` import it.

## 2. (b) The re-evaluation: arm A export and the pinned v1 references

**Why `record` skips arm A** (`rust_shop_panel.py:355-356`; docstring `:314-317`, module doc `:10-12`): arm A *is*
the plain row. `reevaluate.py` records it under the plain agent name, and `--record` first runs `arm_a_check`
(`:381-398`, `:440-445`), which requires the panel's arm A to reproduce that row deal for deal. Exporting arm A
would overwrite the independent row it was checked against (same agent key in the merge, `:370-377`). What adding
the export touches: see finding 5. The CSVs written are `eval_summary.csv`, `eval_histogram.csv` (keyed
`"<agent> greedy"`, `:372`) and `per_seed.csv`. For v2 there is **no name collision** with `shop04c_sK` rows or
`shop04c_sK+ownshop*` folders as long as the agent is `shop04c_sK+ov2`. The summary note (`:365-366`) says "scripted
shop arm ..." and must say obs v2 and arm A.

**Pinned v1 reference inputs** (all on deals 100000-100299, 300 rows per copy, no duplicates; checked with awk):

| Reference | Location | Columns | Rows |
|---|---|---|---|
| AO, v1 | `per_seed.csv` agent `shop04c_sK+shopAO`, mode greedy | agent, mode, seed, blinds | 3 x 300 |
| AO, v1, game rows | `shop_baseline/shop04c_sK+shopAO/runs.csv` | 33 columns: seed ... score_mismatch_unexplained, ao_firings ... ao_noop_baseball, engine_steps, rule_swaps, agent_steps | 3 x 300; (seed, blinds) equal to per_seed |
| A, v1 | `per_seed.csv` agent `shop04c_sK` (the plain reevaluate row), mode greedy; **not `+ownshopG0`** | agent, mode, seed, blinds | 3 x 300 |
| A, v1, game rows | `shop_baseline/shop04c_sK+ownshopG0/runs.csv` | 21 columns (no ao_*/engine_steps) | 3 x 300; (seed, blinds) equal to per_seed `shop04c_sK` |
| identity | `shop_baseline/shop04c_sK+{shopAO,ownshopG0}/identity.json` | model, model_sha256, engine {version 0.2.3, wheel, wheel_sha256}, flags, bell_guard, recorder, [ao], thresholds | 6 files |

identity.json sha256 prefixes (at 79fe2c2): s1 G0 `16929daa1890af67`, s1 AO `6a79aaaf5e59b069`, s2 G0
`c944ccbb15352949`, s2 AO `154c4ac0c0dea8e7`, s3 G0 `8080eef419cc0beb`, s3 AO `1f7f90dd5262ac43`. The model hashes in
them match `rust_port/shop05/start_models.sha256`: s1 `4ef81db9...`, s2 `a7967a0a...`, s3 `1da68d9e...` (checked per
folder). identity.json **holds the model hash and the engine wheel hash**, but no repo commit, obs digest or native
module. "Engine evidence" for the pin is the wheel fields plus the recording commits 0e0ea68 (G0) and d890475 (AO).

**CI convention** (`logs/shop01c_primary.py:28-29`, `:59-75`): per copy, d = arm minus base per deal (over
`sorted(r[base])` after asserting identical 300-deal coverage, `:60-63`). The copies-mean is `np.mean(diffs, 0)` (per
deal, the mean of the copy differences), then mean +/- 1.96 x sd(ddof 1) / sqrt(300). shop09's rule: ESCALATE when
`m - h < -0.3` (strict), else KEEP_BASE. The equality case is KEEP_BASE.

## 3. (c) LH: every read of a leak, and its wiring

**Wiring:**
- Arm `LH = dict(scripted=False, money=False, lh=True)` (`rust_scripted_shop.py:69`; AO is `:68`). `ShopController.__init__`
  creates `lhr.LookaheadHand()` (`:479-480`), and `start(seed)` calls `lh_player.start(seed)` with the **deal**
  (`:501-505`).
- Routing in `_play_seed` (`:1109-1120`):
  - `d_lh = rs3.snapshot_of(rw.cache).d`, the full snapshot (`:1110`);
  - `routed` = phase `selecting_hand`, ante >= 5, network chose type 0 or 1 (`lookahead_hand_rule.py:156-158`);
  - `choose`, then `note` (`:1113-1116`).
- Panel: identity `lh = lhr.config()` (`rust_shop_panel.py:143-145`); stream `lh_log`, then `lh_decisions.csv`
  (`:102`, `:343-345`); summary `lh_*` counters (`:292-293`).
- No CLI flag: LH is selected by `--arms LH`.

**Leak reads:**
- **Exact draw pile (gate F, L3):** `player_view` keeps `v["areas"]["deck"]`, the live undrawn pile, only re-sorted
  (`lookahead_hand_rule.py:99`). `choose` builds `deck = [card(c) for c in view["areas"]["deck"]]` (`:171`) and feeds
  `Lookahead.options` (`:188`). The draws sample it in `Lookahead.draw` (`rust_baselines.py:320-327`), used by
  `greedy_playout` (`:329-340`) and `options` (`:352-374`; play draws `:358-361`, discard draws `:366-372`). Under the
  four bosses the pile excludes the face-down hand cards, so it reveals them by complement.
- **Joker order (gate J, L2):** `player_view` does not touch `areas.jokers` (`:91-100`). Each Scorer board comes from
  the copy (`ViewLive`, `:110-120`; `DecisionLive.node`, `rust_baselines.py:96-120`), and rust_score reads
  `d["areas"]["jokers"]` in stored order (`rust_score.py:380`, `:449`, `:461`, `:628`). rust_score's `facing`
  handling covers **hand** cards only (`rust_score.py:547`, `:609`, `:954`, `:1135`); no joker-facing check exists.
- **Canonical key (L5, L6):** `canonical_key` ends with `json.dumps(rest)` of the whole card dict minus `sort_id`
  (`:83-88`). That covers `base` (Stone's hidden id/suit/value), `base.times_played`, `original_value`, the `ability`
  dict and `costs`. The first tuple elements read `base.id` and `base.suit` directly (`:87`), so they are hidden for
  Stone.
- **Deal-derived seeds (S9-like):**
  - `self.look.rng = np.random.default_rng([self.deal, k])` (`:182`);
  - `rs.rng_context("independent", seed_base(self.deal, k))` (`:183`);
  - `seed_base = deal*10^12 + k*10^7` (`:106-107`);
  - `deal` set by `start(deal)` (`:151-152`) from `ctrl.start(seed)`;
  - documented in `config()["rng"]` (`:65`), so it is in the identity.
- Other reads (public): `rw.forced_card_index()` (`:175`, Cerulean Bell flag); `blind.chips`, `game.chips` and
  `current_round` counters (`:172-174`).
- **Stone in the search:** `hand`/`deck` go through `rust_shop_state.card` and `structural_combos` / `keep_sets`
  (`rust_baselines.py:57`, from `hand_combos`). The Stone treatment there is v1 (`hand_combos.py:109-119` per the
  plan) **(unverified: not read here)**.

**v1 is pinned by tests, so LH v2 must be a versioned variant, not an in-place edit:**
- `tests/test_shop07_lh.py:54` (`seed_base` unique per deal and k);
- `:261-277` (seeding depends on deal and k only);
- `:25-38` (view sorts the deck by the canonical key);
- `:161` (deck order does not change the choice), `:198`, `:219`, `:247` (face-down identities);
- `:332` (Antes 1-4 equal arm A).

`lhr.config()` is in the LH identity, so bump `VERSION` for v2 and keep v1's `config()` byte-identical when v1 is
selected. The v2 step-aside must read **the same gate F/J/Stone function** the observation uses (one source), not a
re-derivation inside LH.

## 4. AO: public reads only, face-up jokers

- **Fires** only in phase `shop`, Antes 3-8 (`joker_order_rule.py:330-331`). The call site requires a NextRound by
  the agent, no scripted decision, and a snapshot (`rust_scripted_shop.py:1137-1150`).
- **Reads:**
  - `board_ctx` (`joker_order_rule.py:178-189`): joker count; dollars; counts of playing cards in deck, hand, discard
    and play; Steel and enhanced counts (enhancement = `center`, public on the deck view); starting deck size;
    Tarots used; the max hand `played` count.
  - `classify` (`:192-215`): joker `center`, edition, pinned sticker, the `ability` value per `VALUES`
    (`:79-150`).
  - `fire` then executes by `sort_id` (`:385-405`), as a handle only, not a decision input.
  - Target: `target(board)` over current indices (`:290`).
- **No deck order, draw pile identity, hand base or Stone base is read** (the counts use `center` only). Whether every
  `VALUES` reader reads only fields the game displays was **not audited per key (unverified)**.
- **Face-up jokers:** `joker_order_rule.py` has **no `facing` check** (`grep -c facing` = 0). "Face-up only" rests on
  scope plus the engine lifecycle: Amber Acorn flips jokers at blind set (`blind.rs:135-140`), and disable and defeat
  flip them back (`blind.rs:498-504`, `:543-549`; `native/third_party/jackdaw/crates/jackdaw-core/src/blind.rs`). So
  no back-facing joker reaches a shop phase. **Recommend for H5:** an assertion in `fire()` that no joker in
  `d["areas"]["jokers"]` has `facing == "back"`, plus a test. The assertion must not alter v1 games, and v1 AO
  identity (`jor.config()`) stays unchanged if the assertion is not part of the config.

## 5. Tests touching this blast radius

- **Requested patterns with no match:** `test_shop07_check*`, `test_joker_order*` and `test_rust_shop_panel*` do not
  exist. The panel tests are `test_rs_shop_panel.py` and `test_panel_compare.py`; the AO tests are `test_shop07_ao.py`
  (which also covers `shop07_check`, `:608`, `:652`).
- `tests/test_rs_shop_panel.py` (`:22`, `:33`, `:41`, `:59`, `:76`, `:91`, `:110`): chunking, agent_row, identity
  refusal, record contents. `:82-83` breaks under an unconditional arm-A export.
- `tests/test_panel_compare.py` (`:35-117`): identity fields, record/resume.
- `tests/test_shop06_recorder.py` (`:262`, `:270`, `:305-327`): identity keys, record refusal, the arm-A folder name.
- `tests/test_shop06_check.py`, `tests/test_shop05_panel_arms.py`, `tests/test_shop05_bell_guard.py`.
- `tests/test_shop07_ao.py` (53 tests: rule, engine firings, `:415` env through `make_env(**flags)`, `:435` null
  firings = arm A, `:608`/`:652` check script and G0); `tests/test_shop07_lh.py` (the v1 pins above).
- `tests/test_shop08_check.py` (24; `:295` identity flag, `:309`, `:422` verdict refusals), `test_shop08_eval.py`,
  `test_shop08_a5.py`, `test_shop08_parity.py`, `test_shop08_layer.py`, `test_shop08_migrate.py`,
  `test_shop08_rule.py`, `test_shop08_calibrate.py`.
- `tests/test_rs_lookahead.py` (LH's search engine, `:120`, `:146`); `tests/test_lookahead_shop_panel.py`.
- Positional callers: `tests/test_reevaluate_modes.py` (`:53-54` evaluate_row), `tests/test_shop01_tooling.py:41`,
  `tests/test_rs_scripts.py:48` (run_panel), `tests/test_native_E_live.py:51` (pyo3 positional).
- `tests/test_native_E_inject.py`, `tests/test_native_spaces.py`, `tests/test_shop_offers.py`,
  `tests/test_spectral_layer.py:586`, `tests/test_crash_capture.py`, `tests/test_rs_first_campaign.py:62`, `:158`
  (ROWS and trainer make_env).

## 6. The one fact v1 safety depends on, and how to prove it

**v1 is never materialised.** With `obs_version` absent or v1:
- no new key appears in any ROWS flags dict, `identity()` or `identity.json`;
- `make_env`, the native constructors and `EnvConfig` take exactly today's code path.

Identity equality alone does not prove the env is unchanged, so the proof is behavioural, on the Mac from a clean
clone of the build commit:
1. Play the panel through the changed plumbing, **one `--out` per arm**:
   `rust_shop_panel.py --agents shop04c_s1 shop04c_s2 shop04c_s3 --arms A --fresh --out <dirA>`, and the same with
   `--arms AO --out <dirAO>`. Use the panel deals, or a pre-registered subset with a subset-aware comparison.
   `shop07_check.copy_set` refuses a results.json that holds other arms (`shop07_check.py:75-77`), so a combined
   `--arms A AO` run fails `g0` as an INVALID RUN.
2. `shop07_check.py g0 --results <dirA>/results.json`. Per `G0_FILES` (`:53-55`) this gates the runs.csv columns of
   every copy, copy 1 byte for byte against `+ownshopG1`, and copies 2-3 against `+ownshop` (DIAG). **It never reads
   `+ownshopG0`.**
3. The pinned `+ownshopG0` folders need their own step. Record `<dirA>` into a temp dir with
   `rust_shop_panel.record(jobs, th, "G0", out=tmp, ownshop="+ownshopG0")`, as `shop07_check.py:133` does, then
   byte-diff each `shop04c_sK+ownshopG0` folder (CSV files and identity.json) against
   `data/jackdaw_0.2.3/shop_baseline/`. `panel_compare --arm A` resolves `+ownshop`, not `+ownshopG0`
   (`panel_compare.py:138`).
4. `panel_compare.py --results <dirAO>/results.json --baseline data/jackdaw_0.2.3/shop_baseline --arm AO --agents
   shop04c_s1 shop04c_s2 shop04c_s3`: the AO jobs against the recorded `+shopAO` folders (`<agent>+shop<arm>`,
   `:138`). Also record `<dirAO>` into a temp dir and byte-diff the folders, including identity.json.
5. The regenerated identity.json files must be byte-equal to the six recorded ones (sha256 prefixes in section 2).
6. The existing suites listed in section 5 plus E_fixtures (H4).

Any difference stops the build: v1 has changed.
