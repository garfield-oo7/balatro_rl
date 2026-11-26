# Round 34 pre-registration facts

Written 27 Nov 2026, about 04:10 SGT, by the Round 34 design sub-agent (Opus 5.5, high). Brief:
`round34/prereg_brief.md`. Agreed text: `round34/lever_decision.md`. Head `cf9375e2a` (branch `round34`).

Marks: **[read]** = read from the file and line given. **[run]** = this seat ran a read-only check (single process,
`nice`, plain Python, Linux). The scratch scripts were in the session scratchpad, which does not last, so their
outputs are quoted here in full. Nothing was edited, played or trained.

## 1. Route admission

### 1.1 How LHF2RR78AOa4 is admitted today

- **The arm.** `ARMS["LHF2RR78AOa4"]` = `lh=2, ao=True, lh_var=(8, 2, 4, False, 8), rr78=True, lhf=True`
  (`scripts/rust_scripted_shop.py:132-133`). It sets `ao`, so the AO rule is met. [read]
- **Three places refuse an LHF game today** [read]:
  1. **Worker, every game.** `check_deal` (`rust_scripted_shop.py:724-743`) runs `check_round29_deal`, which refuses
     any LHF game, and any game on the reserved 980000-982499, outside a verified Round 29 admission (`:477-487`).
     The Round 29 check is skipped only when a Round 30, 31 or 32 admission admits that exact (arm, copy, deal)
     (`:738-740`). `ShopController.start` and the panel's precheck call `check_deal`.
  2. **Panel CLI.** `rust_shop_panel.py:970-971`: "LHF2RR78AOa4 plays only on a Round 29 route (--round29-head)", unless
     a Round 29 or Round 30 flag is given.
  3. **`--record-from`.** The CLI's reserved-block loop (`rust_shop_panel.py:1017-1019`) runs `check_deal(any_copy=True)`
     on every deal before the `--record-from` branch (`:1020`). So recording LHF panel rows also needs an admission.
- **Round 32's pattern is the closest precedent** (`rust_scripted_shop.py:661-721`). Route S replays LHF2RR78AOa4 on
  the shop13c copies on the copy-deals of one committed list file. The worker reads the file and requires its bytes to
  hash to a pin in code and in the admission. While the admission is set, every other game is refused, and the
  admission refuses itself if another round's admission is also set. Round 32 played through its own dispatcher
  (`round32_dispatch.Dispatcher` subclasses `round31_dispatch.Dispatcher`, `round32_dispatch.py:328`), whose workers
  call `rust_shop_panel.run_job` directly (`round31_dispatch.py:455`), so it never met the CLI gate (2). Round 33's
  driver also calls `run_job` directly (`scripts/round33_run.py:797-808`). [read]
- **What the archive comparison needs recorded.** `rust_shop_panel.route_records()` (`:370-382`) turns on hand-event
  steps on Round 29-32 routes, and the per-step trace and post-reset hash on Round 31-32 routes only. Round 29's
  archive was recorded with hand-event steps on. A Round 34 replay must record the same streams to compare equal, so
  `route_records` needs one Round 34 line. [read]

### 1.2 What a new Round 34 route needs (new code, small)

| Piece | Content | Precedent |
|---|---|---|
| Arm | `LHF2RR78AOa4` only; no new arm | Round 32 `ROUND32_ARMS` |
| Copies | `shop26c2p1_s{1,2,3}+ov2` (candidate), `shop13c_s{1,2,3}+ov2` (parent) | Round 33 `SLOT1` |
| Lists | Committed list files, one per stage and arm, in `round31_list_text` form (`"<agent> <deal>\n"` in dispatch order), each pinned by sha256 in code | `ROUND31_LIST_SHA256`, `ROUND32_LIST_SHA256` |
| Admission | One env admission naming the stage and its list(s); the worker admits only listed (agent, deal) games; every other game refused while set; refuses itself beside another round's admission | `round32_admits`, `check_round32_deal` |
| `check_deal` | Round 34 admission bypasses the Round 29 refusal for its admitted games only (one more `or` at `:738-739`); a new `check_round34_deal` at the end | `:738-743` |
| Reservation | Refuse every arm on 927000-928499 without the Round 34 fresh admission (the block is unguarded today, section 5) | `ROUND30_RESERVED` |
| Panel stage | Admitted only with the logged fresh HELPS receipt's sha256 | Round 29/30 panel routes |
| Records | `route_records()` turns on hand-event steps (and the trace and post-reset hash, for later replays) under the Round 34 admission | `:370-382` |
| Pins | The six `final.zip` and six `manifest.json` sha256 (1.3); code pins; git trees of `scripts/`, `native/`, `tests/`; host id | `round33_run.py` `MODEL_PINS`, `HOST_PINS`, `git_trees` |
| Tests | A new `ROUND34_ARMS` constant is picked up automatically by `tests/test_ao_rule.py` (it scans every `*_ARMS` constant of `rust_scripted_shop`, `:52`); adding it to `PINNED_ROUTES` (`:22-24`) is optional | Round 33 |

### 1.3 Models (sha256 [run] on the Linux copies; Round 33 facts 2.3 for the P copies [read])

| Copy | `final.zip` sha256 | `manifest.json` sha256 |
|---|---|---|
| `shop26c2p1_s1+ov2` | 501157b2bb9cd9d7a39f6e3519faeff519a23a6a027faecdb769f6e664238ced | 7447b09d53c82048e7cf1ed1a8f159b2b0913ed2f1c98343052d6a0d4bc0276a |
| `shop26c2p1_s2+ov2` | b7634714a2bd845c2ca73f20349fc8afd88a7078b74993f1e76143a45e94654e | 3ffc29888e0f2eba983285e002233edc1ff1b36abf00025fa2e5073afad991a5 |
| `shop26c2p1_s3+ov2` | ff72003af1cc6a644bc1bb994b9bc76f9e51228d8f044ec60ff1e2ea1d47ae7b | ef65425b73c737c2fdb72a53fb931d6d0078e1d6faad4d082694890564707784 |
| `shop13c_s1+ov2` | 164f0d2cc0358cbb461d181a39eacd54ff9136a05db58c9041a531fd376eaa20 | 7a0bd584f514dd1013d6740980c05b53d8f3ee36a0bfbf1adff5f89592696a99 |
| `shop13c_s2+ov2` | e0a25f7e0112ce558d0700d635a9a056391ad1c06aceb923a2cbbd2e1e174d02 | 0ff1333ae96609da1b5203723e56216ec3fc6f33f4bcabec555edadc16b5ea9a |
| `shop13c_s3+ov2` | 68de30e4347998cc0929ccb4fe9cd1202d3e400f49612e49aae8fd640087e7ce | 83a6cc52f9c22e53358085222c1b4917b4cf51af579deddaa4f73772689a61d6 |

- **Linux** [run]: P copies in `~/balatro_backup/from_mac/shop26c/archive/run/runs/jackdaw_0.2.3+scoreapi.597d581/
  shop26c2p1_s{1,2,3}/` (`final.zip`, `manifest.json`); parents in `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/
  jackdaw_0.2.3+scoreapi.597d581/shop13c_s{1,2,3}/` (both files). Each `final.zip` is about 7.4 MB.
- **Mac** [read]: P copies in `archive/shop26c/run/runs/...` (Round 33 facts 2.3: `jobs/shop26c` is on a removal
  request, so copy from `archive`). Parent `final.zip` in `archive/jru/shop20_work/run/runs/...` (`round29/retention.md`),
  which has **no `manifest.json`**. Round 32's first Mac launch failed for exactly that reason: "every worker refused
  'no training manifest'" (campaign log row 1210). Both copies are in `reevaluate.MANIFEST_BOUND_RUNS`
  (`scripts/reevaluate.py:213-214`), so `identity()` reads the training manifest beside `final.zip`. The build must copy
  each `manifest.json` with its `final.zip` and check both sha256. The Mac source of the parent manifests is not
  checked here (no Mac access); the Linux copies above are a verified source.
- **The candidate builds an LHF identity without a code change** [read]: `agent_row` reads `reevaluate.ROWS`
  (`rust_shop_panel.py:156-162`); `shop26c2p1_s*+ov2` has a greedy obs v2 row (`reevaluate.py:190-195`) and a
  `TRAINED_OBS_VERSION` entry (`:208`). `identity()` (`rust_shop_panel.py:277-320`) builds the block from the arm's
  flags; the only model-dependent step is `check_trained_version` (the manifest beside `final.zip`). No P copy has
  played outside the Stage C route before, so the smoke is the first real check.

### 1.4 Host ids and setup

- Host pins (Round 33 prereg Q11, `round33_run.py` `HOST_PINS`) [read]: Mac `IOPlatformUUID`
  0C954A82-D967-5DA6-9D85-A6A71A8941BC; Linux `/etc/machine-id` ac75ff33f4294166a162f854b16a56d8.
- **Linux setup** [run]: this worktree has no `.venvs` link, and `~/personal_projects/balatro_rl/.venvs` does not exist.
  The Rust setup is at `~/.cache/jdvenvs/py-rust023/`. The build thread should link it (or record the path it uses).
  No `numpy` in the system Python.

## 2. The archived control

### 2.1 `data/round29_lhf_980000/pairs.csv` [read, run]

- sha256 3dd18b896bdea2e4253a5b5f4c574381485676934ff31686971e89f23af732a2 [run], 3,000 rows: copy 1-3 x deals
  980000-980999.
- Columns: `copy, deal, chunk, source, eligible, exposed`, then `control_*` and `world_*` each with `blinds, won,
  end_ante, end_slot, end_key, f_ante, f_boss, f_lost` (README). **The LHF2RR78AOa4 outcomes are the `world_*`
  columns.**
- **Zero fill.** `source` is `played_eligible` (1,198), `played_skip` (84) or `control_fill` (1,718) [run]. A
  `control_fill` row's world is the LH2RR78AOa4 control game: that game met no F fight, so LHF would not have acted,
  and the plan set the difference to 0 by design. Played on the Mac at build e1bb69cf9.
- **Per-game evidence beyond final outcomes** [run]: the raw outs `~/personal_projects/balatro_rl/archive/round29/out/
  B{00..19}_{control,treatment}/ckpt/*.jsonl.gz` (Linux; also on the Mac, `round29/retention.md`) hold each game's full
  line: `identity`, `row` (blinds, won, steps, engine steps, AO, LH, LHF and RR78 counters, `seconds`), and the streams
  `events`, `hand_events`, `blinds`, `hands`, `game_end`, `ao_log`, `lh_log`, `rr_log`, `rr_track`. A played treatment
  line adds `lhf_exec` and the row fields `lhf_decisions`, `lhf_hidden`, `lhf_plain`, `lhf_asides`, `lhf_live_checks`
  [run: one B00_control and one B00_treatment line opened]. No per-step state trace. So a parent replay can be compared **stream by stream**, not only on
  the final outcome.
- **Reusable comparator** [read]: Round 31/32's `round31_check.end_to_end_failures` (`:138-156`) compares a replay
  with its world record, handling played-LHF references (`lhf_*` fields and `lhf_exec` on both sides) and control
  fills (no LHF activity anywhere) through `round25_check.compare_games` with the timing keys dropped. Round 32 used it
  in `round32_check.archive_failures` (`:130-140`).
- **Not reusable unchanged** [read]: `round32_check.archive_failures` also requires the trace and post-reset hash
  (`round31_check.trace_failures`, `:663`) and checks identity through `round29_check.want_identity` (`:623-625`),
  which pins the obs v2 digest 7d6e2895 from the recorded identity. At this head the digest is c700a58e (section
  2.2). The approved transition exists only in `tests/closed_round_digest.py` (accept c700a58e only while `native/`
  equals 7db4fe359); no script imports it. A Round 34 identity check needs that rule in a script: small new code.

### 2.2 Same engine and code as Round 29?

- **Engine: the same Mac wheel** [read]. Round 29's identity: `jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl`,
  sha256 cded1ff5... (`data/jackdaw_0.2.3/shop_baseline/shop13c_s1+ov2+shopLHF2RR78AOa4/identity.json`). Round 33's
  Mac I0 at W=12 recorded the same wheel and sha256 (`round33/results/i0_w12/i0_report.json`).
- **Code has moved** [run]: `git diff --stat e1bb69cf9 HEAD` on the files a game runs: `native/.../native.rs` (+69),
  `obscompat.rs` (12), `py_vec.rs` (+28), `joker_order_rule.py` (65), `replacement_rule.py` (15),
  `rust_scripted_shop.py` (611), `rust_shop_panel.py` (958). From Round 32's production head cb467126a to HEAD the same
  seven files moved (587 insertions, 63 deletions).
- **Evidence that play did not change:**
  - **Round 32** replayed LHF2RR78AOa4 on the shop13c copies at cb467126a: identity 30/30 pairs on the Mac and on
    Linux, then 1,655 of 1,655 production games accepted against the Round 29 archive, no failure (campaign rows 1212,
    1215, 1227) [read]. That head predates Stage C's `native/` change and Round 33.
  - **Stage C's native change** added a scripted step (`step_one_scripted`) and moved the obs v2 digest, which hashes
    the native source files, from 7d6e2895 to c700a58e (`shop26/stageC/build/build_report.md` lines 13, 79-90). Its T8
    test replays five legacy games, including one LH2RR78AOa4 game, byte for byte against a golden written at
    948b553ba (`tests/test_shop26c_t8.py:24`) [read]. It replays no LHF game. Its golden also holds the identity
    hash of all 52 arms, LHF2RR78AOa4 included, with the digest, engine and deps left out, and the test requires them
    equal at head [run: `t8_golden.json` `identities` has LHF2RR78AOa4]: the LHF arm's configuration (LH, LHF, RR78, AO
    blocks) has not changed since 948b553ba.
  - **Round 33's I0** found AO1C at the merged head equal to C2-O on every game played (log row 1437) [read]: a
    different arm.
  - The `replacement_rule.py` change since cb467126a splits `fire` into `decide` plus execution, with the same calls
    (`git diff`) [run].
- **So:** play is probably unchanged, but no LHF2RR78AOa4 game has been replayed at this head. The smoke's 12 parent
  replays, compared stream by stream, are the check.

## 3. The pilot deal list [run]

- Order 980000-980999 by ascending `sha256("round34-fixed-p1-v1:<deal>")` (hex digest); the pilot is ranks 0-299.
- First ten: 980587, 980334, 980050, 980252, 980405, 980168, 980304, 980384, 980125, 980742. Range 980007-980996.
- The list as one deal per line (`"<deal>\n"`, rank order) hashes to
  **5135aaba219c74d8badf19cc82843bcd39456bc53a8496446306acf74bb5514d**. The build's pinned copy-deal files will have
  their own hashes.
- Parent world on these 900 copy-deals: **31 wins** (copies 10 / 7 / 14), **793 games beating at least 9 blinds**,
  **98 reaching the Ante 8 Boss** (98 with world blinds >= 23; 98 ending at Ante 8 Boss). Mean 15.687 blinds. Sources:
  528 control fill, 343 played eligible, 29 played skip. Sol r2's 31 / 793 / 98 reproduced.
- Whole block: 105 wins of 3,000 (3.50%), mean 15.877.

## 4. Stored panel rows [read]

- `data/jackdaw_0.2.3/per_seed.csv` has `shop13c_s{1,2,3}+ov2+shopLHF2RR78AOa4`, 300 rows each (100000-100299,
  greedy). `eval_summary.csv` lines 224-226: mean 15.95 / 15.82 / 16.25, win rate 0.02 / 0.0233 / 0.05 (6 + 7 + 15 =
  **28 of 900**), "played on the Mac at e1bb69cf9" (Round 29's panel, entry 68).
- Per-game streams are in `data/jackdaw_0.2.3/shop_baseline/shop13c_s{k}+ov2+shopLHF2RR78AOa4/` (blinds, hands,
  events, ao_firings, lh_decisions, rr_log, ... `.csv.gz`, plus `identity.json`). The raw out is
  `archive/round29/out/panel_LHF2RR78AOa4` (900 games) [run].

## 5. Deal ledger

| Block | Status | Source |
|---|---|---|
| **927000-928499** | **Unspent, unreserved.** Stage B's extension 927000-929999 was not taken (row 913); Stage C's freeze receipt: "fallback B closed, 927000-929999 stays unreserved" (row 1222). Rows after 1221 that name 927xxx-929xxx: 1222, the Round 33 ledger recheck ("927000-929999 unspent") and 1460 (this lever). No `data/` CSV holds any deal in 927000-928999 [run: every `.csv` and `.csv.gz` under `data/` scanned, 0 files]. No code guard covers it (the guards in `rust_scripted_shop.py:208-502`) [read]; `shop26_readout.py:56-58` names it only as Stage B's unused extension. | log [read]; [run] |
| 980000-980999 | Spent (Rounds 29-32). Pilot and smoke only. | Round 33 facts 4 |
| 981000-982499 | Reserved for Round 29, unplayed; code guard `ROUND29_RESERVED`. | `:440` |
| 934000-938999 | Reserved for Stage C's conditional C2 scan, never played. | Round 33 facts 4 |
| 939000-939999 | Spent by C2-O and Round 33. | Round 33 facts 4 |
| 944000-949999 | Held for the AO2-vs-AO test. | Round 33 facts 4 |
| 983000-985999, 953000-955999 | Released unplayed by Round 30; still refused by code guards. | Round 33 facts 4 |
| 100000-100299 | The panel. | AGENTS.md |

928500-929999 also stays unspent after Round 34.

## 6. Cost, from measured runs

### 6.1 Worker-seconds per game (`seconds` in each ckpt line = one game's time in its worker) [run]

| Source | Host, load | Games | Mean worker-s per game |
|---|---|---|---|
| Round 29 Stage B control, LH2RR78AOa4 | Mac, W=12 | 3,000 | 97.0 (median 90.6) |
| Round 29 Stage B treatment, played LHF games | Mac, W=12 | 1,282 | 118.6 (deeper games: they met an F fight) |
| **Pilot copy-deals' LHF world** (the game behind each `world_*` row) | Mac, W=12 | 900 | **103.4** |
| All 3,000 LHF-world games | Mac, W=12 | 3,000 | 103.0 |
| Round 29 panel, LHF2RR78AOa4 | Mac, W=12 | 900 | 108.4 (sum 27.09 worker-h) |
| Round 27 panel, LH2RR78AOa4 (round28 data_facts:158 table) [read] | Mac, W=12 | 900 | 98.5 |
| shop25 B23-B26, LH2RRAOa4 (same table) [read] | **Linux, W=8** | 600 | **258.6** |

- **Wall time.** The Round 29 panel's 27.09 worker-h at W=12 is 2.26 h of pure work; it ran about 2.5 h (campaign row
  2026-11-22T19:49:44Z, via Opus r2 3.3), a tail factor of about **1.10**.
- **Round 32 Phase 1** [read, rows 1212, 1227]: 1,655 LHF2RR78AOa4 replays on the Mac at W=10, capture on, 18,337 s
  active (5.09 h), 437 MB. Its Mac replay-to-archive worker-time ratio was **0.966** (identity reprice, row 1212), so
  the archive rates above still price this stack. The sample was weighted to deep games (341 Ante 8 Boss arrivals) and
  the capture added about 9%, so it is an upper reference.
- **Linux vs Mac per game:** 258.6 vs 95.9-98.5, about **2.6-2.7x**, at W=8 against W=12. Round 32's Linux on/archive
  ratio was 4.666 with capture and a busy box (row 1208).

### 6.2 Projections (planning only; the pilot reprices the fresh stage)

Formula: games x worker-s / W x 1.10 tail. Candidate games may be longer if the network survives longer; the "+10%"
column assumes the candidate costs 10% more per game.

| Stage | Games | Mac W=12 | +10% candidate | Mac W=10 | Mac W=9 | Linux W=8 |
|---|---|---|---|---|---|---|
| Smoke | 24 | about 5-10 min (longest game sets it) | | | | about 20-30 min |
| Pilot | 900 candidate | **2.4 h** | 2.6 h | 2.8 h | 3.2 h | about 10.5 h |
| Fresh | 4,500 + 4,500 | **23.7 h** | 24.9 h | 28.4 h | **31.6 h (over 30)** | about 94 h (not feasible) |
| Panel, candidate only | 900 | **2.5 h** | 2.7 h | | | |
| Panel, both arms | 1,800 | 5.0 h | 5.2 h | | | |

- Fresh fit under 30 active Mac hours: W >= 10 at the archive rate (28.4 h); with a 10% dearer candidate W=10 gives
  29.85 h (no margin) and W >= 11 gives 27.1 h. At W=15
  the work is about 19 h, but per-game time rises with load (Round 33 I0: AO1C 3.880 worker-s at W=12, 4.168 at W=15,
  +7%) [read, rows 1429, 1437].
- **Mac worker counts printed recently** [read]: 15 (row 1429, browsers closed), 12 (row 1436), 9-10 (row 1437, browser
  open; 12 kept at the owner's word), 12-14 (row 1357), 10 (rows 1209, 1217).
- **Linux can take the smoke and the pilot only.** The fresh stage cannot fit 30 h there.

### 6.3 Disk [run]

- Raw per game: ckpt line about 148 KB (LH2RR78AOa4 and fills), 178 KB (played LHF games), plus `results.json` about
  146 KB per game (B00_control: 21.9 MB for 150 games). So about **0.30-0.33 MB per game raw**.
- After `finalize_panel.py` (gzip): about 16-20 KB per game (ckpt and results gz together).
- Smoke + pilot (924 games): about 0.3 GB raw. Fresh (9,000): about 2.7-3.0 GB raw, about 0.18 GB finalized. Panel
  (900): about 0.3 GB raw. Models: 6 x 7.4 MB.
- These lines carry no per-step trace or post-reset hash. If the Round 34 route records them (facts 1.2), lines grow;
  the smoke measures bytes per game and reprices the caps.
- **Superseded by prereg section 10 (v4, frozen):** disk caps are fixed at the freeze; the smoke and pilot bytes only
  check them, and the route records hand-event steps only (no trace, no post-reset hash).

## 7. Existing tooling

| Tool | Reuse | Notes |
|---|---|---|
| `rust_shop_panel.run_job` (game loop, per-game checkpoint, resume) | unchanged | Round 32 and 33 drivers call it directly |
| `scripts/round33_watchdog.py` (time and disk caps, active Mac hours, resume segments, `capped.json`) | **unchanged** | Generic: `--out --time-cap --disk-cap -- COMMAND` (docstring `:1-40`) |
| `scripts/round33_run.py` (manifest, model pins, host id, git-tree binding, clean tree, chunked jobs, `results.json` for `finalize_panel`) | **pattern; import its helpers** (`host_id`, `git_trees`, `tree_clean`, chunking) | Its pins, kinds, caps and I0 binding are Stage C / Round 33 specific (`:61-140`). A `round34_run.py` of a few hundred lines |
| `round31_check.end_to_end_failures`, `round25_check.compare_games`, `ao_failures`, `termination_failures` | unchanged | The smoke's parent replay comparison |
| `round32_check.archive_failures` | **not unchanged** | Needs the trace and reset hash and the old digest pin (2.1) |
| `round28_check.interval` (normal 95% interval over deals) and `round29_check.deal_diff` (per-deal copy mean of blinds differences) | unchanged | The win version of `deal_diff` is a few lines |
| `round29_record.py` (pairs.csv build and check) | pattern | A Round 34 pairs export is new, small |
| `scripts/finalize_panel.py`, `scripts/ao_check.py` | unchanged | Minimum tests 4-5 |
| `rust_shop_panel.py --record --record-from` (panel rows) | **needs the Round 34 admission** (1.1 item 3) | Or a small export that calls `record_results` |
| `scripts/raw_files.py`, `scripts/gzip_data_csv.py` | unchanged | Minimum test 6 |
| `scripts/machine.py` | unchanged | Worker count at each launch |

**New code, all small:** Round 34 constants, list pins and admission in `rust_scripted_shop.py` (one `or` in
`check_deal`, one `check_round34_deal`); one line in `route_records`; `round34_run.py` (manifest, stages, launch); a
`round34_check.py` (list builder, smoke comparator with the digest rule, pilot gate, fresh verdict, pairs export).
Nothing in `native/` or the observation code, so no clean-clone regression (minimum tests note; S5).

## 8. Minimum tests that apply (`notes/minimum_tests.md`) [read]

1. Unit tests of the changed files, once, on the Mac, at the final code.
2. One smoke of the real job: the 24-game smoke (it also is the identity check).
3. Start models and module pinned: the six `final.zip` (and `manifest.json`) sha256; the wheel sha256.
4. Validity after each stage: every listed game once, no masked actions, no dead ends, no truncation, identity as pinned.
5. `tests/test_ao_rule.py` passes; `ao_check.py OUT` passes on every output (LHF2RR78AOa4 sets `ao`).
6. `gzip_data_csv.py check` and `tests/test_data_csv_gz.py` before and after recording the panel rows.

## 9. Spread and feasibility [run]

The pilot and fresh designs depend on the per-deal spread of the paired difference (candidate minus parent, averaged
over the three lineages per deal). **No record measures it in the LHF stack**, because no other network has played
LHF2RR78AOa4. Proxies:

### 9.1 Blinds

| Measure | Value |
|---|---|
| shop19 slot triplet minus shop13c, AO arm, panel (Opus r2) | 3-copy-mean SD 2.84-2.98 (six slots) [run: 2.959, 2.844, 2.921, 2.852, 2.969, 2.979] |
| shop13c minus shop10v, LH2AO, panel | 3-copy-mean SD 2.848 (mean +0.364) [run] |
| Between-lineage single-copy difference SD, AO panel / LHF panel / LHF 980000 world | 4.91-5.72 / 5.60-6.04 / 5.50-5.69 [run] |

Scaling the AO figure by the LHF / AO ratio of the between-lineage SD (1.04-1.09) gives **about 3.0-3.2 per deal** for
the pilot's blinds difference. Fresh 80%-power detectable effect at 1,500 deals: 2.80 x 3.1 / sqrt(1500) = **0.22
blinds**. Sol's blinds spread stop (3.46) sits above this range.

### 9.2 Wins: the spread is larger in this stack

The parents win 3.44% of pilot games in LHF2RR78AOa4 against 0.89% in the AO arm (panel). A win difference's variance
grows with the win rates, so the AO-arm proxies (0.08-0.12) understate it here.

- In the AO arm, shop19 minus shop13c: single-copy win-difference variance / (child rate + parent rate) = 0.49-0.73
  (mean 0.63); 3-copy-mean SD / single SD = 0.60-0.73 (mean 0.66); per-deal kurtosis 34-49 [run].
- **Scaled to LHF rates** (parent 3.44%, candidate 3.44-4.44%): 3-copy-mean win SD **about 0.11-0.17, central about
  0.14**; fresh 80%-power detectable lift 0.80-1.26 points (central about 1.0) [run].
- Cross-checks (hand arithmetic on cited numbers): Sol's C2-O slot proxies (0.082-0.092; the 1.9% rate is all 15 P
  copies, 560 of 30,000 C2-O games, README, not slot 1 alone) scaled by the square root of the rate ratio give about
  0.11-0.125. shop13c minus shop10v in LH2AO (two +1M links apart, 25 wins in 1,800 games) has 0.104 at a 1.4% rate
  [run], which would scale to about 0.23; it is noisy and the networks are further apart.
- Assumption: the share of win variance that cancels within a deal is the same in LHF as in AO. It is not measured.

### 9.3 Pilot gates: pass probabilities

**(a) Normal approximation** (both seats' method): bivariate normal per deal, blinds SD 3.1, blinds-wins correlation
0.26, 300 deals, net wins = 900 x mean win difference, continuity cut at 7.5 and -0.5. Fresh verdicts on 1,500 deals.
Spread stops not modelled. [run, 100,000 draws]

Win SD 0.137 (central):

| True effect (blinds, wins) | Sol >= 8 net | Sol + blinds >= 0 | Opus: blinds >= +0.10 and net >= 0 | Fresh, blinds primary (CI > 0 and win point >= 0) | Fresh, wins primary (CI > 0) |
|---|---|---|---|---|---|
| 0, 0 | 0.15 | 0.10 | 0.19 | 0.02 | 0.03 |
| +0.15, +0.4 pp | 0.29 | 0.26 | 0.47 | 0.42 | 0.21 |
| +0.25, 0 pp | 0.15 | 0.14 | 0.45 | 0.46 | 0.03 |
| +0.25, +0.8 pp | 0.48 | 0.46 | 0.70 | 0.87 | 0.62 |
| +0.30, +1.0 pp | 0.59 | 0.57 | 0.80 | 0.96 | 0.81 |

Win SD 0.110 / 0.165: Sol's null pass 0.09 / 0.19; Opus 0.19 / 0.19. Fresh wins-primary power at +0.8 pp 0.81 / 0.47;
at +0.4 pp 0.29 / 0.15. Blinds-primary power barely moves.

**Pilot and fresh together** (product; the fresh deals are independent of the pilot), win SD 0.137:

| True effect | Sol gate -> wins primary | Opus gate -> blinds primary | Sol + blinds >= 0 -> blinds primary | Opus gate -> wins primary |
|---|---|---|---|---|
| 0, 0 | 0.004 | 0.004 | 0.002 | 0.005 |
| +0.15, +0.4 pp | 0.06 | 0.20 | 0.11 | 0.10 |
| +0.25, 0 pp | 0.004 | 0.21 | 0.07 | 0.01 |
| +0.25, +0.8 pp | 0.30 | 0.61 | 0.40 | 0.44 |
| +0.30, +1.0 pp | 0.47 | 0.77 | 0.55 | 0.65 |

**(b) Simulation on the real parent outcomes, with the spread stops** [run, 4,000 runs per cell]. Each pilot copy-deal
keeps its archived parent win. The candidate wins with a probability that depends on the parent's outcome, set to give
the candidate rate and the variance ratio k1 above; blinds as in (a). Stops: win spread > 0.1383 and blinds spread >
3.46. This conditions on the known 31 parent wins, so the null pass rates are lower than in (a).

| k1 | True effect | Pilot win SD, median [10%, 90%] | P(win SD > 0.1383) | Sol | Sol with stops | Sol + b >= 0 with stops | Opus | Opus with blinds stop |
|---|---|---|---|---|---|---|---|---|
| 0.49 | 0, 0 | 0.109 [0.096, 0.122] | 0.00 | 0.06 | 0.06 | 0.03 | 0.15 | 0.15 |
| 0.49 | +0.25, +0.8 pp | 0.115 [0.102, 0.128] | 0.01 | 0.47 | 0.46 | 0.43 | 0.77 | 0.77 |
| 0.63 | 0, 0 | 0.125 [0.112, 0.138] | 0.09 | 0.08 | 0.05 | 0.03 | 0.15 | 0.15 |
| 0.63 | +0.15, +0.4 pp | 0.128 [0.116, 0.141] | 0.16 | 0.23 | 0.16 | 0.13 | 0.47 | 0.47 |
| 0.63 | +0.25, 0 pp | 0.125 [0.112, 0.138] | 0.09 | 0.07 | 0.06 | 0.06 | 0.43 | 0.42 |
| 0.63 | +0.25, +0.8 pp | 0.131 [0.118, 0.144] | 0.24 | 0.46 | 0.30 | 0.28 | 0.75 | 0.75 |
| 0.63 | +0.30, +1.0 pp | 0.132 [0.119, 0.145] | 0.28 | 0.58 | 0.36 | 0.35 | 0.84 | 0.83 |
| 0.73 | 0, 0 | 0.136 [0.123, 0.147] | 0.39 | 0.08 | 0.03 | 0.01 | 0.14 | 0.14 |
| 0.73 | +0.25, +0.8 pp | 0.142 [0.129, 0.154] | 0.65 | 0.47 | 0.10 | 0.09 | 0.74 | 0.73 |
| 0.73 | +0.30, +1.0 pp | 0.144 [0.131, 0.155] | 0.69 | 0.58 | 0.11 | 0.11 | 0.83 | 0.82 |

The simulation lets lineages vary independently given the parent outcome; the AO data show some extra shared deal
luck (3-mean / single ratio 0.60-0.73 against 0.58 here), so real spreads may sit a little higher.

**The win spread rises with the candidate's win count** (k1 0.63, effect +0.25 / +0.8 pp): median pilot win SD 0.125
at 25-29 candidate wins, 0.130 at 35-39, 0.137 at 45-49, 0.140 at 50-54; the share above 0.1383 goes 0.04, 0.19, 0.41,
0.64. At k1 0.73: median 0.136 at 25-29 candidate wins, 0.138 at 30-34, 0.142 at 35-39, 0.145 at 40-44; share above
0.1383 0.36, 0.46, 0.66, 0.77, so the median crosses at about 32-35 wins. At k1 0.49 the share stays at or under 0.05
up to 54 wins [run].

**Reading.** In this stack Sol's win spread stop (0.1383) fires more often the better the candidate does. At the
central calibration it removes about a third of the wins gate's passes at a real +0.8 to +1.0 point lift; at the high
calibration about four fifths. It does little at zero effect. Under a blinds primary the win spread stop is not needed.

**The blinds spread stop (3.46)** [run]: the shop19 3-copy-mean blinds differences have kurtosis 4.9-8.7. Drawing 300
deals from their pooled standardized shape and scaling to a true SD gives P(pilot blinds SD > 3.46) = 0.011 at 3.0,
0.038 at 3.1, 0.101 at 3.2 and 0.221 at 3.3 (20,000 draws each). So it rarely fires at the central 3.0-3.2, and it
fires about one time in five if the LHF spread is 3.3.

## 10. Smoke deals (illustrative rule, checked against the archive) [run]

A mechanical rule from the hash order's ranks 300-999 (never pilot deals): for each copy k, the first 2 deals whose
pair is `played_eligible` with `exposed` 1 (LHF acted in the archived world) and the first 2 `control_fill` deals with
world blinds >= 9 (so every replay reaches the scripted rules). Without the depth filter the rule picks two 5-blind fills
with no LH, RR78 or AO activity (980631 for copies 2 and 3). Without the filter the first picks were (1, 980562),
(1, 980426), (1, 980258), (1, 980631), (2, 980055), (2, 980426), (2, 980258), (2, 980631), (3, 980562), (3, 980426),
(3, 980631), (3, 980528). Their archived games include RR78 swaps, AO changing firings, LH changes, LHF decisions and
two wins. **With the filter** the 12 parent copy-deals are (1, 980562), (1, 980426), (1, 980258), (1, 980631),
(2, 980055), (2, 980426), (2, 980258), (2, 980562), (3, 980562), (3, 980426), (3, 980528), (3, 980055): six played
LHF games (two wins) and six fills of 14-20 blinds [run]. The build writes this list and pins it. The 12 candidate
games play the P copy of the same lineage on the same 12 deals.
