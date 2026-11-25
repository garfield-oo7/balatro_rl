# Round 33 Step 1: build design (26 Nov 2026, about 04:40 SGT, build-and-runs thread)

The build serves the frozen pre-registration `round33/step1_prereg.md` v3 (sha256 8a2851f0). Where this note and the
pre-registration disagree, the pre-registration wins; report the conflict, never resolve it silently.

**Goal.** Run (a) shadow, (b1) RAO1C and (b2) RR78AO1C on the 15 Stage C P copies over spent deals 939000-939999, with
the identity checks I0-I4, the caps and the T2 gate arithmetic, every arm started by 28 Nov 19:37:48Z.

## What is already established (development checks, off the frozen block, campaign log 26 Nov)

- **Unit 1.** Plain AO1C at head 874ab2f5d replays 14 of 14 archived C2-O games exactly on Linux (copies
  shop26c2p1_s{1,2,3}+ov2, deals 974000-974003, 974500-974502, 974998, 974999), through `rust_shop_panel.run_job`.
  "Exactly" means every archived stream and row field, after the timing fields of prereg section 4 are dropped. The
  identity keys of section 4 are equal. `engine` and `s26c.code` differ, as expected.
- **Unit 2 prototype.** `ARMS["RAO1C"] = AO1C + rao=True` and `ARMS["RR78AO1C"] = AO1C + rr78=True`, added in memory, play 6
  deals each (974000-974005, p1_s1) with no assertion.
  - RAO1C games with no trade equal their archive record on every stream and every archived row field.
  - The new keys are `rao_log`, `rao_track` and `rao_*` row fields. RR adds `rr_log`, `rr_track` and `rr_*`.
  - `identity` gains `rao` (or `rr`, `rr78`); `s26c` differs through `code` only.
  - Steps reconcile as `steps = engine_steps = agent_steps + rule_swaps + 2 * rao_swaps` for R and
    `= agent_steps + rule_swaps + rr_steps` with `rr_steps = rr_rerolls + 2 * rr_swaps` for RR. `ao_swaps == rule_swaps`
    still holds: R and RR do not add to `rule_swaps`.
  - `rao_log` and `rr_log` rows carry `visit`, `ante`, `step`, `events_before`, `blinds_done`, `sell_sid` and
    `buy_sid`. Their scripted events carry `rule` "RAO" (sale and buy) or "RR" (reroll).
  - Scratch scripts: `$SCRATCH/u1/{play,cmp}.py` and `$SCRATCH/u2/{play,look}.py` (not kept; the shapes are above).
- **C2-O archive (control):** Linux `~/balatro_backup/from_mac/shop26c/c2o/c2o/c2o_m{1..4}/ckpt/<agent>_AO1C_part<k>of8.jsonl`
  (may later become `.jsonl.gz`; read both). One JSON line per game. Shards per copy in facts 2.1.
- **Models:** `runs/jackdaw_0.2.3+scoreapi.597d581/shop26c2p<slot>_s<k>/{final.zip,manifest.json}`, copied from
  `~/balatro_backup/from_mac/shop26c/archive/run/runs/jackdaw_0.2.3+scoreapi.597d581/`. sha256 pins in facts 2.3.
- **Python:** Linux `~/.cache/jdvenvs/py-rust023/bin/python`; Mac `~/personal_projects/balatro_rl/.venvs/py-rust023/bin/python`.

## Arms (rust_scripted_shop.ARMS)

| Arm | Flags | Run |
|---|---|---|
| `AO1C` | unchanged | I0(i) and the trace baseline |
| `SHAO1C` | AO1C + `r33sh=True` (shadow) | (a) |
| `RAO1C` | AO1C + `rao=True` | (b1) |
| `RR78AO1C` | AO1C + `rr78=True` | (b2) |

`ROUND33_ARMS = ("SHAO1C", "RAO1C", "RR78AO1C")` joins `tests/test_ao_rule.py`'s `PINNED_ROUTES`. Its Stage C test
(`set(rss.SHOP26C_ARMS) == {stage_c arms}`) becomes `SHOP26C_ARMS + ROUND33_ARMS`. All arms keep `ao=True` and
`ao_antes=ANTES_AO1`. No legacy-set change.

## The shadow (run (a)); prereg section 3(a)

**Same decision path as b1, by construction.** Split `replacement_rule.fire` into `decide(env, rw, seed, step, visit,
cfg=None) -> Firing` (inputs, scoring, isolation assertion, the `step`/`blinds_done` row update) and `fire = decide`
plus `execute` when `outcome == "swap"`. b1's behaviour and logs must not change: a test replays the unit 2 RAO1C games
or equivalent fixtures and gets the same lines.

**Hook.** In `_play_seed`, at the agent's `NextRound` in a shop, **before** the R block (so before RR and AO1), when
`ctrl.r33sh` and `snap is not None` and the action is `NextRound` and `rao.in_scope(phase, snap.d, rao.ANTES_78)`.
It runs whether or not `decision` is None; it records the **R guard** flag = `decision is None and ante in 4-6` (the
condition of the R block). It never steps the live game.

**One shadow call** (`round33_shadow.shadow_exit`):
1. Save the global numpy, Python `random` and torch generator states; `iso0 = rss.isolation_state(rw)`.
2. `rec = rao.decide(env, rw, seed, steps, visit)`.
3. If `rec.outcome == "swap"` (R's chosen pair passes):
   - pre-sale policy mask: `ctrl.restrict(snap, phase, mask, table)` as the network builds it; assert it equals
     `env.action_masks()` at this exit; the chosen sale's `SellJoker` entry must be legal in it;
   - `Rebuilt(agent_flags, snap.d, rebuild_state(rw))`, step the sale as a scripted step, re-find the buy by sort id in
     the copy's `shop_jokers`, check its `BuyCard` entry in the copy's policy mask and base mask;
   - **assertions that stop the run:** a policy mask rejects the chosen sale or buy (`AssertionError`, mask defect); the
     copy's base mask refuses the buy (`rao.HalfSwap`, as b1's execute would).
4. Restore the three global generator states saved in step 1 (a fresh env may draw from them), then assert
   `rss.isolation_state(rw) == iso0`. Any difference stops the run.

**The every-exit log: stream `r33_log`, one row per shadow call** (the shared data shape; the gate script reads it):

| Field | Meaning |
|---|---|
| `seed`, `visit`, `ante`, `step`, `events_before` | as in `rao_log` (`events_before` = `len(events)` before the call) |
| `r_guard` | 1 when `decision is None` and ante in 4-6, else 0 |
| `dollars`, `n_jokers` | at the exit (the snapshot) |
| `agent_joker_sales`, `agent_joker_buys` | the agent's joker sales and joker buys earlier in this visit |
| `qualifying` | 1 when ante 4-6, `n_jokers >= 5`, `dollars >= 25`, and both agent counts are 0 |
| `outcome` | R's outcome (`free_slot`, `no_offer`, `hidden`, `stone`, `no_pass`, `current_fail`, `swap`) |
| `current_attempt`, `current_fail`, `pairs_legal`, `eligible`, `preflight_fail`, `scorer_fail`, `degenerate`, `passing`, `scored` | R's counts (`eligible` = pairs past `ineligible`; `scored` = pairs with a pass/fail status) |
| `sell_sid`, `sell_key`, `buy_sid`, `buy_key`, `buy_slot` | R's chosen pair (empty unless `outcome == "swap"`) |
| `pre_mask_ok`, `post_policy_ok`, `post_base_ok` | mask results (empty unless `swap`; a 0 in a finished run cannot occur, it stops the run) |
| `sale_action`, `buy_action` | the resolved entries (empty unless `swap`) |
| `fully_scored_negative` | 1 when `outcome == "no_pass"`, `current_attempt == 1`, `current_fail == 0`, `eligible >= 1` and every eligible pair has status pass/fail (no `preflight_fail`, `scorer_fail`, `degenerate`) |
| `receipt` | `""`, or the receipt below on the game's first `qualifying` swap and its first `qualifying` fully scored negative |
| `seconds` | timing only |

**Receipt** (prereg 3(a) Records): `{"kind": "positive"|"negative", "d_gz_b64": base64(gzip(json(snap.d))),
"rebuild": rebuild_state(rw), "obs_sha256": shadow obs digest, "pre_mask_true": [...], "post_mask_true": [...]}` (the
mask lists only for a positive). Inline in the row, gzipped, so (a) stays under its 0.5 GB cap and resume needs no side
files.

The row also gets `r33_calls`, `r33_swaps` and `r33_seconds`.

## Pure functions (`scripts/round33_step1.py`, engine-free, no game imports)

1. **Allocation.** 939000-939999 sorted by ascending `sha256("round33-r-shadow-v1:<deal>")`; ranks 0-199 fit,
   200-299 probe; the text `rank\tdeal\tsplit\n` rows under header `rank\tdeal\tsplit` hashes to `2470e6fe4ddd0a4c...`
   (facts 7). Refuse to run if the hash differs.
2. **Archive reader.** Index the C2-O ckpt lines of one copy by deal, `.jsonl` or `.jsonl.gz`.
3. **Comparator** (prereg section 4). `compare(new, arch, cut=None) -> list[str]` of differences.
   - Whole game: every archived stream equal; `row` on archived fields only; drop top-level `seconds` and
     `visits[].valuation_seconds`/`decision_seconds`; the identity keys of section 4; ignore new streams and fields.
   - Prefix (`cut` = (events_before, visit, blinds_done) of the first scripted event): `events[:events_before]`;
     `ao_log` rows and `row.visits` of visits `< visit`; `blinds` and `hands` rows of the first `blinds_done` blinds.
   - First scripted event of a game: the first `rao_log` row with `outcome == "swap"` (b1) or the first `rr_log` row with a
     reroll or swap (b2); cross-check it against the first `events` row with `rule` in ("RAO", "RR").
4. **I3.** For each slot-1 copy x 300 deals: b1's first `rao_log` swap (visit, sell_sid, buy_sid) against (a)'s first
   `r33_log` row with `r_guard == 1` and `outcome == "swap"`. Both or neither, and equal.
5. **Validity variant.** `shop26_stage_c.validity` with the step check replaced by the formulas above; all other checks
   kept.
6. **Gates** (prereg section 6): from (a)'s `r33_log` (900 games) compute `P`, `P[l,split]`, `N[l,probe]`, `U` and the
   floors; from (b1) and the C2-O archive compute `D_c`, `D_l`, `D`, `s_w`, `SE`, the t(12) interval; print gates 1-3
   together. `U` per prereg Q1: a copy-deal without a positive where some qualifying exit has `current_fail`, a
   `preflight_fail` or `scorer_fail` or `degenerate` pair. `N`: probe copy-deals with no positive, no qualifying exit
   that could hide one, and at least one `fully_scored_negative` qualifying exit.
7. **I0 game choice.** A deterministic rule over the 200 fit deals, from archive records only: per lineage 8 deals in
   fit-rank order that together cover an agent joker sale, an agent joker purchase, an agent reroll and an AO swap;
   the extension order is fit-rank order beyond those. Committed before any 939xxx game is played.
8. **Archive check of the qualifying filter.** Over the archive, reproduce facts 7 (176/91, 174/92, 165/89; 787).

## Driver and watchdog (`scripts/round33_run.py`, `scripts/round33_watchdog.py`)

- **Manifest and admission** before any game: tool `round33 step1`, run kind (`I0`, `fixture`, `a`, `b1`, `b2`), the
  arm, the agents with their model sha256 equal to the 15 pins, each agent's ordered deal list and its sha256 (for (a)
  also the allocation hash), the code pins (sha256 of `shop26_stage_c.CODE_FILES` plus the new Round 33 files), the
  host id (Mac `IOPlatformUUID`, Linux `/etc/machine-id`, compared with the prereg pins). Deals: (a) the allocation
  list; (b1) 939000-939999; (b2) 939000-939499; `fixture` 989000-989099 only; `I0` fit-list deals only. Any mismatch
  refuses.
- **Run:** one `ProcessPoolExecutor(W)`, jobs = `run_job` over contiguous chunks of each agent's list (many small chunks,
  so W workers stay busy and finish together), `ckpt` under `OUT/ckpt`, resumable by game. At the end, merge into
  `OUT/results.json` in a shape `ao_check` and `finalize_panel.py` accept (read `finalize_panel.check_complete` and the
  list-manifest path), run the validity variant and `ao_check`, and write `OUT/done.json`.
- **Watchdog:** runs the driver as a child in its own process group; keeps `OUT/active_time.tsv` (one line per tick,
  appended and flushed), sums active seconds over every segment (a gap longer than 3 ticks counts as paused or asleep);
  stops the child at the time cap or when `du OUT` exceeds the disk cap, through the final write, and writes
  `OUT/capped.json` with the reason; exit file `OUT.exit` with the exit code.
- **I0 runner:** for the I0 games on the run host: (i) AO1C equals C2-O (whole); (ii) SHAO1C equals AO1C: equal reset
  hash and per-step `(step, action, hash)` trace (pass `trace=[]` and `reset_hash=[]` to `play_seed`); (iii) RAO1C and
  RR78AO1C traces equal AO1C's up to their first rule step; (iv) for each executed R trade, the pre-sale state rebuilt
  with `Rebuilt` and stepped through the sale reproduces the live post-sale observation, mask and table (capture by
  wrapping `on_step` of `rao.execute` in the I0 runner only). It prices each arm: mean end-to-end worker-s per game at
  the launch worker count, and bytes per game (checkpoint plus final results).

## Owners (each in its own worktree, branching from the round33 head named in its brief)

| Owner | Files | Depends on |
|---|---|---|
| Engine | `rust_scripted_shop.py` (arms, hook), `replacement_rule.py` (decide/fire split), new `round33_shadow.py`, `rust_shop_panel.py` (`arm_streams` gets `r33_log`), `tests/test_ao_rule.py`, `tests/test_round33_shadow.py` | none |
| Pure | new `round33_step1.py`, `tests/test_round33_step1.py` | the `r33_log` shape above |
| Driver | new `round33_run.py`, `round33_watchdog.py`, `tests/test_round33_run.py` | engine and pure (the I0 runner last) |

Review per prereg section 12: a fresh Sol full review (at most 3 rounds) of admission, I0-I4, shadow isolation and the
mask assertion, the step reconciliation and the gate arithmetic; one round for input validation.

## Changes after Sol build review r1 (26 Nov 2026, about 06:00 SGT)

`advisor/round33_build_review_sol_r1.md` (FIX, 8 blocking). Each fix landed as a red test, then the fix (branches
`r33-pure-fix1`, `r33-driver-fix1`), merged at `dbec3092d`. Where this section and the text above differ, this section
wins.
- **U** (gate 1-2, prereg Q1): a copy-deal with no positive where a qualifying exit has `current_fail`, or an eligible
  pair's `preflight_fail` or `scorer_fail`, at an exit whose current mean is not degenerate. A `degenerate` exit (finite
  current mean <= 0, so R's relative margin can never pass) does not enter U. The unit 6 text above is superseded.
- **Confirmed negative** (prereg Q2): a copy-deal counts only when every qualifying exit is fully scored. Any R refusal
  before scoring, any failure and any degenerate exit at a qualifying exit disqualify it.
- **Gate 3 and the conflict line** decide on the exact rational effect; floats only for the SE and interval.
- **Identity checks** need their exact frozen roster and write a verdict file `<OUT>.<check>.json` bound to the
  results bytes. **Gates** need certified outputs (`round33_run.py certify`) and passing verdicts (a: I1 and I3; b1: I2
  and I3); anything else is unresolved. `--diagnostic` is never a verdict.
- **Prefix cut** is checked against the firing: the event at `events_before` is the firing's first action, its visit is
  1 + the NextRound events before it, and `blinds_done` equals that visit with blinds 1..visit beaten.
- **Launch binding:** an evidence manifest pins the I0 report's sha256 (and the Mac report's on Linux); admission checks
  git head, code pins, host, runtime engine and deps, and W equal to the report's; caps are derived from the frozen
  values and I0's price and bytes, never typed in. (a) on Linux now needs a Mac I0 report too (stricter than prereg 7's
  pinned-reference route).
- **Fatal error in a chunk** stops all game work for the arm at once and writes `invalid.json`.
- **Watchdog:** active time is the sum of `time.monotonic()` steps (system sleep excluded by the clock), no gap rule;
  a pause counts as paused only through `round33_watchdog.py pause|resume OUT`; a crashed segment adds one tick;
  `OUT.exit` is the watchdog's code (3 capped). Launch as `nohup caffeinate <watchdog> -- <driver>`.
- **I0 runner** (`round33_i0.py`, branch `r33-i0`): priced pass through the driver (kind I0) on the 24 base games, a
  separate trace pass for (ii)-(iv), coverage extension 12 games at a time up to 60 per arm. Exit 0: all arms may
  launch; 2: (a) may launch but b1 or b2 not; 1: none. A failure in AO1C, SHAO1C or RAO1C checks blocks every arm; a
  failure in RR78AO1C or a coverage miss blocks that arm only.

## Interface v2 after Sol build review r2 (26 Nov 2026, about 06:20 SGT)

`advisor/round33_build_review_sol_r2.md` (FIX; ten blocking findings, F1-F10 below). Three fixers work in parallel to
this one text. Where it differs from the sections above, it wins.

- **A. One certifier, bound to the checkpoints (F1).** `round33_run.certify(out)` is the only certifier. `done.json`
  adds `ckpt_sha256` ({file name under OUT/ckpt: sha256 of its decompressed bytes}) and `ckpt_set_sha256` (sha256 of the
  sorted `"<name>\t<sha>\n"` lines). `certify` checks every file under OUT/ckpt (`.jsonl`, or `.jsonl.gz` after
  `finalize_panel`) against that map, and that the map names exactly those files. Importing `round33_run` must not
  import the engine (jackdaw, torch, sb3): engine imports live inside functions.
- **B. Verdicts and gates read certified records (F1).** `round33_step1` calls `round33_run.certify` and has no
  certifier of its own. Every identity verdict (`<OUT>.<check>.json`) and the gate computation record `ckpt_set_sha256`
  (both sides for I3) and `archive_sha256`: sha256 of the sorted `"<relative path>\t<sha256>\n"` lines of the C2-O
  archive files they read. Gates refuse unless every verdict's `ckpt_set_sha256` equals the certified one, and the
  `archive_sha256` of I1, I2 and gate 3's control are equal over the same copies.
- **C. `r33_log` gains `current_mean` (F9):** the finite mean of R's current-board scores at that exit (`rec.old`),
  or `""` when the current board was not scored. A qualifying exit could hide a positive only when `current_fail`, or
  when `current_mean > 0` and an eligible pair has `preflight_fail` or `scorer_fail`. An exit with `current_mean <= 0`
  cannot hide one (R's relative margin needs a positive current mean) and is not fully scored, so its copy-deal is never
  a confirmed negative.
- **D. I0 report (F2, F5-F7).** Top level adds `tree_clean` (no tracked-file change under `git status --porcelain` at
  the start and at the end of the batch) and `optimize` (`sys.flags.optimize`, must be 0). `i0_list_sha256` must equal
  `round33_step1.I0_SHA256`; the list is committed as `round33/i0_list.tsv` (sha256 60364ca0...). Each `arms[arm]` adds
  `roster_sha256` (sha256 of the `i0_text` of the rows played for that arm, in order: the 24 base rows, then a prefix of
  the extension rows), `priced_games` (every game of the arm, base and extension, all played through the priced
  driver pass), `finish_seconds` (the driver's final-write seconds for that arm's priced output), `coverage_pass`,
  `checks` ({name: {"pass": bool, ...}}) and `error` (a string or null; an exception confined to RR78AO1C becomes its
  `error` and fails b2 only). `price_worker_s` and `bytes_per_game` are over all `priced_games`.
- **E. Admission of an evidence launch (F2, F3).** Checks the report as D says, plus: `round33/i0_list.tsv` has the
  pinned hash; the arm's roster is its base rows plus an extension prefix and `priced_games` equals its length; the
  checks AO1C `i`, SHAO1C `ii`, RAO1C `iii`, `iv`, `passes_agree` all pass (they block every arm); for b1 also RAO1C
  `coverage_pass`; for b2 RR78AO1C `iii`, `iv`, `passes_agree` and `coverage_pass`; the launch tree is clean; the run
  refuses `sys.flags.optimize != 0` (or `not __debug__`) in admission and in every worker.
- **F. Cap fit (F7, F8).** Mac: `games x price_worker_s / W + games x finish_seconds / priced_games <= cap_seconds`.
  Linux: `Mac games/s = W_mac / price_mac`, or the pinned reference 11/7.0 for (a) only when no Mac report exists;
  `Linux games/s = W_linux / price_linux`; Linux cap = ceil(Mac cap x Mac games/s / Linux games/s); a Linux launch needs
  `Mac cap x Mac games/s >= games`, the Linux fit formula above to hold under the rounded Linux cap, and the disk
  projection under the disk cap.
- **G. Watchdog accounting (F10).** Active time starts at the monotonic time taken just before the child is spawned. The
  driver writes `OUT/driver_tick.tsv` (wall time and monotonic time) every 10 s. On resume after a crashed segment the
  unrecorded tail is `max(0, driver's last tick wall time - the watchdog's last tick wall time) + one tick`; when
  `driver_tick.tsv` is missing or unreadable, the tail is the resume wall time minus the watchdog's last tick wall time.
  The ledger records the tail and its source.
- **H. I0 (iii) and (iv) (F4, F5).** The first rule step is found from the live execution: in the trace pass, the
  trace indices that R's or RR's scripted block appended (recorded when the firing's steps join the trace) mark the
  rule steps; the logged row's step, action and hash must agree with the first marked entry, and every earlier entry is
  compared. (iv) checks every executed R trade in RAO1C and RR78AO1C (RR's swaps go through `replacement_rule.execute`).
  `passes_agree`: per game, the priced and the traced records are equal apart from timing, including the trade roster.
