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

## Changes after the break-it probe, before r4 (26 Nov 2026, about 11:00 SGT)

Before the verification round (amendment A1.1), one fresh Opus child probed the watchdog, `certify` and the I0
admission with break-it probes only (no fixes). It found five blocking holes and three minor ones. Two fixers closed
them (`r33-fix4-run`, `r33-fix4-i0`, merged into round33), each with a red test from the probe first. Where this
section differs from the sections above, it wins.

- **Records only from this OUT's watched segments.** The ledger's `spawn` and `exit` rows hold `lines`: the complete
  checkpoint lines under OUT/ckpt at that moment. `certify` needs segment 1 to start at 0 lines, each later segment to
  start at the previous segment's exit count, and the last exit count to equal `done.json`'s games and the bound
  checkpoint lines. After a segment that ended without its exit row (a crash), the next segment must start with at
  least the crashed segment's start count. That is a weaker check (see "Known limits").
- **Launch registry.** `round33_launches.tsv` beside OUT (columns kind, out, manifest_sha256, utc; append-only). The
  watched `run` of (a), (b1) or (b2) appends its row after admission and the watchdog check, before any game; a resume
  adds no row. Admission, at `manifest` and at `run`, refuses a kind the registry lists under another OUT basename or
  manifest, so a removed or capped OUT is never launched again under a new name. A manifest alone registers nothing,
  so a manifest may be replaced in a new OUT before launch (for example a new W). `certify` of an evidence OUT needs the
  registry beside it listing exactly this OUT for its kind. **Operating rule:** copy the registry with every evidence
  OUT (rsync, archive, backup) and keep the OUT's folder name.
- **No pausing.** The `pause` and `resume` commands and every pause exclusion are deleted. The watchdog never excludes
  an interval on either host: Mac active time is monotonic time while a segment runs, and any stop is charged and
  logged as `oob_pause`. This is the stricter side of A1's Mac interpretation (it excludes nothing). To stop a run,
  terminate it and resume it in the same OUT.
- **Resume gaps.** Each ledger records its host rule (`rule`). On Linux every resume, after a clean stop or a crash,
  charges the gap since the last ledger row as a `gap` row, by `CLOCK_BOOTTIME` with a matching boot id, rounded up;
  with no bound the OUT is unbounded and never certifies. On the Mac a clean stop's gap (exit row written, group gone)
  is not charged, and a crash gap is charged as before (`CLOCK_MONOTONIC_RAW`, `kern.bootsessionuuid`). A watchdog
  refuses to start on an OUT whose last segment exited 0 (finished).
- **Lost watchdog at finalization.** The driver renames `done.json` into place only while its watchdog is still its
  parent; otherwise it exits non-zero without `done.json`. A resumed segment with every game cached re-runs merge,
  verify and the final write. A `done.json` from a segment with no exit row (its watchdog died after the rename) is
  re-verified and republished under the new segment; one whose segment has its exit row still makes `run` fail.
- **One watchdog per OUT.** An exclusive lock on `OUT/watchdog.lock`; a refused second watchdog writes nothing,
  OUT.exit included.
- **One form per checkpoint part.** A part present as both `.jsonl` and `.jsonl.gz` is refused by `certify` and by
  the C2-O reader (a refusal, never an identity failure).
- **Head bound by tree (A1.1).** Manifests record `trees` (git tree ids of scripts/, native/, tests/) beside the
  commit. Admission compares trees for the manifest and the I0 report; the I0 batch's mid-run check compares trees and
  code pins. A notes or log-row commit refuses neither launch nor resume. The clean-tree rule still holds.
- **I0 verdicts recomputed.** The I0 report records each arm's `trace_sha256` ({relative path: sha256} of the
  trace-pass records, kept under `OUT/trace/`). `round33_i0.recheck(folder, arms, report=...)` recomputes every gating
  check (AO1C i; SHAO1C ii; RAO1C and RR78AO1C iii, iv, passes_agree) and the coverage from the I0 folder alone,
  through the same `arm_checks` function the batch uses, with no game played. Admission refuses unless each check the
  run needs is recomputed as passing and equals the report's. A Mac I0 folder travels to Linux with its `trace/`.

- **One rounding for worker-s per game (found by the merged-head dev I0).** `done.json`'s `worker_s_per_game` is
  computed from the recorded (rounded) `worker_seconds` by `round33_run.worker_time`, the same function the I0 price
  check uses. Before, the driver divided the unrounded seconds, so a real I0 could be refused at random
  (106.37249 / 8 gives 13.297; 106.372 / 8 gives 13.296).

**Merged-head checks (a4ea5470b, Linux, fixture deals and the dev list only).** 370 tests pass. The rescue probe:
RESCUE1 capped; RESCUE2 finished and was refused (segment 1 started with 3 lines). The lost-watchdog probe: the
driver wrote no `done.json`; one resume certified. All 19 tamper cases behave as listed (17 refused; `unchanged` and
`done_played_edited` certify, the latter by design, limit 3). A watched fixture smoke certifies, and so do its rsync
copy and its finalized copy. The dev I0 (974000-974011, W=2) exits 2 as designed (RAO1C coverage 1 of 2 trades), and
`recheck` reproduces every verdict and coverage in 2.9 s.

**Ledger format.** The new `lines` and `rule` columns make older ledgers unreadable; every OUT now holds
`watchdog.lock`.

**Known limits, disclosed for r4.**
1. After a crashed segment the next start count is checked as at least the crashed segment's start, not exactly its
   end (the end is unknown after a crash). A deliberate operator action (SIGKILL the watchdog, copy lines in from
   another OUT, resume) could pass it. Games are deterministic by deal seed, so such lines are the same games; what it
   could hide is time spent elsewhere, that is a cap. The spawn row of every segment records its start count, so the
   unwatched growth after a crash is visible in the ledger for the result review.
2. The registry is per parent folder: a complete fresh rerun of a kind in a different parent folder would certify
   there. The operating rule is one parent folder per Round 33 job copy (`jobs/round33/run/out/`), and the campaign log
   records each launch's OUT path.
3. General certification binds the manifest, results and checkpoints. I0 admission also binds the whole
   `done.json` through the I0 report and evidence manifest. Gate calculations use the certified game records.
4. The watchdog samples disk use. Certification rejects an over-cap sample anywhere in the ledger.
   A temporary write that starts and ends between samples can escape observation.

## Fixes from r4 attempt 1's leads (26 Nov 2026, about 11:30 SGT)

Two r4 attempts (Sol) ended without a verdict: the provider's content filter stopped each one while the reviewer was
running its own fault scenarios. Attempt 1 left its scenario script. Three of its leads reproduced as red tests and are
fixed at f21c21943 (the r4 head had not been reviewed, so it could still move):
- **A watchdog lost between its resume row and its spawn row** (the window holds the checkpoint-line walk) left a
  segment with no spawn row, and `audit` then refused the OUT for ever: a wrongful refusal. A segment without a spawn
  row ran no child, so the line check now skips it and carries the previous baseline on. A segment with child rows
  (start, tick, oob_pause) but no spawn row is still refused.
- **Clock read order.** A row's sample ends a counted interval, so it reads the recovery clock before the active clock;
  a resume starts one, so it reads the active clock first. A delay between the reads is counted twice at worst, never
  missed (before, a delay inside a sample was missed by a later crash tail).
- **Registry race.** The launch registry's read and append hold one `fcntl` lock (`round33_launches.tsv.lock`), so two
  launches of one kind in a parent at once admit exactly one.

Its fourth lead (lines copied in after a crash certify as cached games) is known limit 1 above, unchanged.

**Checks at f21c21943 (Linux):** 375 tests pass. A fresh dev I0 exits 2 as designed. Admission with the real `recheck`
on that dev folder (a scratch harness that swaps only the frozen roster constants for the dev list) admits (a) on the
Linux pinned route; it refuses (b1) for its coverage miss, (b2) for lacking a Mac report, and an altered trace file.
A Linux I0 on the frozen list was not run: its 60 deals are 939xxx, which the prereg plays only in the formal I0.

## Fixes after r4 and the Gemini reviews (owner, 26 Nov 2026)

- I0 admission matches each priced manifest's `scripts/`, `native/`, and `tests/` tree IDs to the report's
  commit. `test_notes_commit_during_i0_preserves_admission` covers all three launch kinds.
- The I0 report pins each priced receipt as `done_sha256`. Admission checks the receipt bytes and pins their
  hashes in the evidence manifest. `test_i0_price_cannot_be_changed_by_editing_receipt` covers both timing fields.
- The watchdog sends its PID to the child. Admission, the worker pool and receipt publication check the
  parent's PID against it. `test_watchdog_lost_during_admission_prevents_play` covers reparenting during admission.
- Recovery and audit use exact decimal values for ledger clock arithmetic. An exact whole-second gap gets the
  next whole second to cover timestamp rounding. `test_rounded_recovery_tail_upper_bounds_true_elapsed` covers it.
- The watchdog checks both caps through shutdown and at exit. A breach changes an operator stop to a cap.
  `test_caps_still_apply_during_watchdog_stop` covers a time cap and two disk cap cases.
- Admission requires `passes_agree` for AO1C and SHAO1C. I0 check (i) requires the full AO1C roster in each pass.
  `test_admission_refuses_a_failed_passes_agree` and `test_i_requires_the_whole_roster_in_both_passes` cover both.
- Certification checks disk samples from every segment and requires the producing exit to be the final ledger row.
  `test_certify_refuses_an_over_budget_or_invalid_disk_sample` and `test_certify_requires_the_producing_exit_to_be_last`
  cover both refusals.
- On resume the driver withdraws stale, uncertified results after verification, then atomically publishes the
  rebuilt file. `test_lost_watchdog_resume_after_results_write_fits_disk_cap` checks disk use at the rename.
- The watchdog rounds each recorded active total up to the next millisecond when needed.
  `test_mac_clean_stop_rounds_active_up` covers the value the next segment loads.
- The driver measures both elapsed durations with `perf_counter()`.
  `test_finish_and_wall_seconds_ignore_backward_wall_clock_step` covers a backward wall-clock adjustment.
- A child that exits zero after a watchdog stop can certify with its new receipt and an uncapped ledger.
  A child killed during the stop can resume in the same OUT and republish the receipt.
  `test_child_exit_zero_after_stop_and_done_certifies` and `test_sigterm_after_done_can_resume_and_republish` cover both.
- A torn first ledger row with no readable recovery clock prevents a child from starting.
  `test_watchdog_refuses_a_torn_first_ledger_row` checks the refusal.
- The changed-part test preserves gzip compression when it truncates a compressed part.
  `test_real_inventory_refuses_a_changed_or_moved_part` covers both the real archive and a synthetic gzip archive.

## Fix after the fix5 reviews (owner, 26 Nov 2026, about 22:30 SGT)

Gemini 4 Neon's fix5 review found one gap in the stop-after-done fix; GLM 5.3's review passed. A systemd stop
(`KillMode=control-group`) signals the watchdog and its child together. When the child dies of the signal while the
watchdog waits on it, the watchdog saw an exit code and did not record the stop, so the segment closed as a plain
exit 143 that no later segment could republish. The watchdog now records any stop it received as a signal stop,
whether or not the child has already exited. A child that exits 0 still records 0.
`test_group_stop_after_done_can_resume_and_republish` covers it. The owner chose to merge this fix with no further
review.
