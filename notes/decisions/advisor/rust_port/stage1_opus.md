# Stage 1 council round 1: Opus 5.5 review (env layer of the jackdaw Rust port)

Reviewer: Claude Opus 5.5 (`claude-opus-5-5`), independent of the Sol review (`stage1_sol.md` was not opened). Brief:
`stage1_brief_r1.md`. Reviewed commit **b2cb0c6**. Linux, core 7 only (`taskset -c 7`, `OMP_NUM_THREADS=1`). Game seeds
used: only the existing Stage 1 tapes and fixtures (710001-710090, 710101-710411 via the suite, 710203). No panel or pilot
seed. The built-in advisor tool (Fable) was consulted once, before writing; every claim below was checked against code or
data first.

## Verdict

**AGREE WITH CHANGES. No objection is BLOCKING.** The plan row's tests are present and pass, or are deferred by a
recorded decision I accept. Four changes are needed. Two are record and evidence fixes for the admission list
(objections 1 and 2). Two are small code fixes in Stage 1's own deliverables (objections 3 and 4); each can land as a
recorded obligation with a named deadline. Objections 5-8 are refinements.

## Objections

**1. G182 is mislabelled "unconfirmed against vanilla". Admit it now and correct the record. (REFINEMENT; record fix)**
- Evidence: upstream commit `11580aa` ("G182 confirmed live", 23 Oct 2026, an ancestor of v0.2.3:
  `git merge-base --is-ancestor 11580aa v0.2.3`) changed the G182 row of
  `docs/parity/gaps.md` (line 130 at 11580aa) to: "Confirmed live since: To Do List's hand, drawn over this order when the
  joker is made, is the simulator's on all 12 seeds tried (G182T000-G182T011, BalatroBot `add` at the first blind)". The
  v0.2.3 source keeps it: `crates/jackdaw-core/src/hand_eval.rs:62-66` ("the game's own LuaJIT 2.0.5 on
  `init_game_object`'s `hands` constructor ... Confirmed live: To Do List's hand matches the game's on every seed tried").
  So `stage0.md:164, 247` and `stage1.md:74` ("unconfirmed against vanilla, Stage 0") are out of date. Stage 0 seems to
  have read the pre-11580aa comment ("to confirm with a live capture").
- The tapes3 $4 payouts are downstream of the To Do List hand. `build/out_7/repro_7.txt` `G182_payout_downstream` shows
  both engines pay the same from the same (42404f6) hand.
- Exact change: in `stage1.md` (divergence table and admission paragraph) and as a correction note to `stage0.md`, cite
  `11580aa:docs/parity/gaps.md:130` and `v0.2.3:hand_eval.rs:62-67`. Admit G182 (hand order, and the payout as its
  consequence) at this gate. The live capture is upstream's, not ours; say so.

**2. G12-obs was admitted against the coordinator's own R7. Build the transferred-state reproducer now (cheap), or hold
G12-obs as a candidate to Stage 2. (REFINEMENT; it does not block, because the effect is one observation column for one
step and is pinned in `OBS_ALLOW`)**
- R7 (`stage1.md:23-27`) admits a T rule fix "only with source line and a transferred-state reproducer, else an owner
  question". `stage1.md:84-85` admits G12-obs with native evidence only.
- The rule itself is right, and I confirmed the event. Deep tape `w710035_b218_a640`: t=19-20 shop with the beaten
  `bl_hook` still in 42404f6's `blind`; t=21 `blind_select`, action `SellCard jokers 3` (Luchador); t=22 42404f6's
  `blind.disabled` = True. Vanilla empties the blind at defeat (`blind.lua:336`, `self:set_blind(nil, nil, true)` in
  `Blind:defeat`). Luchador disables only a blind whose `get_type()` is 'Boss' (`card.lua:2355-2358`, `blind.lua:346-353`:
  an empty name is not a boss). Rust empties at defeat (`blind.rs:543-545`: `blind_defeat` queues `Event::BlindReset`). Upstream's own row is G12 (`11580aa:
  docs/parity/gaps.md:32`, "selling Luchador in the shop 'disables' The Manacle and gives a permanent +1 hand size",
  test `test_g12_selling_luchador_in_the_shop_disables_nothing`). Passing [123] through is the correct encoder outcome
  (i). Copying 42404f6's disable would reproduce the G12 bug on top of the class-B copy.
- A transferred-state reproducer can be built now with the existing machinery (`build/repro_7.py` already applies dict
  edits, e.g. the "blind chips to 1" fixture step). Convert 42404f6's state at 710035 b218_a640 t=21. Replace `blind`
  with the empty blind that Rust's `blind_defeat` leaves: this is the class-B mapping the Stage 2 converter will make.
  Then sell Luchador on both engines. Expected: 42404f6 sets `disabled` = True on the stale Hook; Rust has no boss to
  disable.
- Note for the record: what is admitted is **G12**, and [123] is only its first observed case. On 42404f6, G12 has real
  game effects with The Manacle (+1 hand size for good), The Water and The Needle. Those ride on the Stage 2 converter B/C
  obligation already recorded (`stage1.md` open item 3).

**3. The [21] reroll-price rule misses a Chaos the Clown added or removed by a consumable in hand play. (REFINEMENT; must
land before Stage 3's T)**
- `scripts/obs_compat.py:160` re-reads the round's reroll fields only after `SelectBlind` (type 2) or `SellJoker`
  (type 9). 42404f6 recomputes `current_round.reroll_cost` on every Chaos add and remove (`engine/card.py:779-787` add,
  `:849-853` remove, both via `shop.calculate_reroll_cost`, which takes `round_resets.reroll_cost` + increase once
  `temp_reroll_cost` is cleared, `run_init.py:414-417`). In hand play a `UseConsumable` (type 11) can add Chaos (Judgement,
  Wraith, The Soul, Ankh) or destroy it (Hex). While the D6 Tag's `temp_reroll_cost` is set in Rust, the layer would then
  keep a stale `_rr`. Example: jokers `[Joker, Chaos (foil)]`, Hex used. 42404f6's [21] goes 0 -> 0.5; the layer stays at
  0. T did not reach this case (it needs a D6 skip and such a consumable in the next round). By source reading, the layer
  is not exact here.
- Exact change: also re-read when `action_type == 11` and `self._rr_read` (or whenever the joker key tuple differs from
  the one at the last read), plus one stand-in-game test in `test_rs_obs_compat.py` written first and seen failing.
  Note: the working tree changed `obs_compat.py` during my review (see Disclosures). I reviewed b2cb0c6 only and did not
  read that diff.

**4. `run_dir` breaks `--resume` into the same run folder, which is the campaign's crash-recovery path. (REFINEMENT; fix
before Stage 4 makes the script runnable)**
- `scripts/train_ppo_baseline.py:325-326` now calls `run_dir(args.run_name)`, which refuses an existing folder
  (`scripts/balatro_wrappers.py:354`, `mkdir(exist_ok=False)`). 42404f6 used `mkdir(parents=True, exist_ok=True)`.
  `--resume` is documented as "same run folder and TensorBoard log" (`train_ppo_baseline.py:216`). The protocol says
  "Resume each unfinished seed from its last 50k checkpoint with `--resume` into the same run name"
  (`notes/campaign_protocol.md:45`). On 0.2.3 that path raises `FileExistsError`. It is not reachable yet (open item 4:
  `reevaluate.jackdaw_commit()` raises first), but it is a Stage 1 deliverable that differs from 42404f6.
- Exact change: `run_dir(name, root=RUNS_ROOT, *, resume=False)` -> `out.mkdir(exist_ok=resume)` (with `resume=True`
  requiring that the folder exist), and `run_dir(args.run_name, resume=bool(args.resume))`. Test both branches in
  `test_rs_scripts.py` and extend `test_train_ppo_baseline_uses_run_dir`.

**5. T harness hole (Q5): a Stage 3 obligation, not Stage 1. (REFINEMENT)** Plan section 5 (plan:390-392) asks to
"compare step by step to the first divergence; classify it". Stage 1 already goes further (onsets after re-gating). The
"cheap close" is not cheap: open issue 4 in `build/notes_7.md` (rank matching after a lost or created card cascades)
makes onset labels inside an ungated stretch noisy. Exact change: record a Stage 3 obligation. Stage 3's T for greedy + C
and lookahead + C, which reach Antes 7-8, labels every onset inside ungated stretches with the matched diff. Unlabelled
onsets there block.

**6. `install_game` docstring over-claims. (REFINEMENT, test-only)** `tests/test_rs_support.py:240-270` says it
rebuilds "RunWrapper's cache and counters". It resets cache, `_max_ante`, `_prev_phase`, `_last_obs` and `_won`, but not
`_blinds`, `_agent_steps`, `_action_counts` or the base env's `_episode_blinds_beaten`, and it returns `_build_obs`
without `_output`. Every current caller resets first, so no test is wrong. Either reset them or narrow the docstring.

**7. Two weak assertions. (REFINEMENT)** (a) `compare_case`'s `aura_exact` branch (`test_rs_support.py:152`) does not
compare the generator state or the MaskablePPO mask, which the `equal` and `aura_budget` branches do. (b)
`test_r6_agent_step_cap_counts_only_agent_steps` asserts only `trunc or term` and `<= 5`. I ran it: it does truncate at
exactly 5 agent steps (seed 710203), so assert `trunc and agent_steps == 5` to pin it.

**8. Record nit. (REFINEMENT)** `build/notes_7.md:120` gives the G13 event as t=77; `out_7/repro_7.txt:12` gives t=76.
These are the action step and the state after it. Say which one.

## Answers

**Q1 Gate.** The row's tests are present and pass. Masks M1-M5; tables (12,067 states, four configs, oversized,
forced, Aura-only differences, round eval under (e), `consumable_target_info`, types 21/22 never in a table); rewards
and terminals R1-R7 with Ante 8 win and loss fixtures (`test_r3`: raw `Game.won` True, `game_state().won` False); cap and
refusal (C1 plus the upstream-cap control; a refused Bell combo raises with `to_dict()` unchanged); cache K1/K2; Aura;
T on three tape sets strict; base obs; `evaluate.py`; speed; the Stage 0 obligations (edit (e), Sixth Sense). Deferred by
recorded decision, accepted: `shop_view` row content and head cap with the expansion (R4, Stage 3: those modules are
Stage 3 inventory); the four `raw_state` tests (decision 3, plus the Stage 6 obligation). Weaker than the row: T reaches
Ante 6 at most (open item 1; Ante 8 only by fixtures). This is acceptable because Stage 3's T is the deep test. Nothing is
missing.

**Q2 Coordinator decisions.**
- 1 (packages): confirm. The installed `_core.abi3.so` matches the wheel's RECORD (`sha256=20CPmLJI...y8`).
- 2 (A) and its outcome: confirm. The lockstep shows 0 differing columns on all three sets, with the transferred states
  equal. Subject to objection 3.
- 3 (`raw_state` removed): confirm. A shim would make K2 pass trivially.
- 4 (Stage 0 converter pinned): confirm. `stage0/convert.py` sha256 starts `9674e4de6e6c36e4`, as recorded.
- 5 (R1-R7): confirm R1-R6. No panel or pilot seed in `tests/test_rs_*.py`. The R2 reading is right: 21/22 and
  round-eval sells are never enumerated, and the Bell filter runs after the fallback (`balatro_wrappers.py:219-229`,
  `test_m5`). R7 is right as a rule, but it was not applied to G12-obs (objection 2).
- 6 (T acceptance): confirm. It matches plan section 5.
- 7 (test-only `install_game`): confirm. No production file writes `_game`, `_state` or `_free_moves`. Production uses
  only `game._g.consumable_target_info` and `_jw._MASK_TABLE`, both named in plan section 4.
- G12-obs passed through rather than copying 42404f6's stale-blind disable: confirm the encoding (objection 2 has the
  Lua lines). The admission waits for objection 2's reproducer.
- Deeper-policy third tape set: confirm. It found G30 and the first score-changing fix.

**Q3 Admission list.** (a) G12-obs: admit once the transferred-state reproducer of objection 2 runs; otherwise hold it as
a labelled candidate until the Stage 2 converter maps class B. (b) G182: admit now (objection 1: confirmed live upstream
on 12 seeds, plus the LuaJIT 2.0.5 probe). The others: I spot-checked G13 (below) and Sixth Sense. Vanilla
`state_events.lua:955-958` runs `destroying_card` over `scoring_hand`, and Sixth Sense's test (`card.lua:2604`) uses
`get_id()`, which has no debuff check (`card.lua:957-962`). So vanilla destroys a debuffed six, as Rust does. The rest
I accept on the reports' source lines and reproducers.

**Q4 G13 on 710074.** The classification stands, and I reproduced the outcome. Vanilla `Card:set_ability` builds a
fresh `ability` table (`card.lua:275`), so `played_this_ante` is gone, and it calls `G.GAME.blind:debuff_card(self)` on a
non-initial call (`card.lua:365`). The Pillar debuffs only `card.ability.played_this_ante` (`blind.lua:634`), so
`set_debuff(false)` follows (`blind.lua:651`). Rust: `pools.rs:344-351` `set_card_ability` -> `card.set_ability`
(`card.rs:822-831` keeps only `forced_selection` and `perma_bonus`) -> `debuff_card`. 42404f6: `game.py:2585-2588` calls
`set_ability` with no re-check. My replay (converted 42404f6 state at t=76, then the tape's three actions on Rust)
gives:

| Engine | Hand debuff after The Magician | Second hand | Chips after the last play | Result |
|---|---|---|---|---|
| Rust | H_K Lucky lifted | Three of a Kind 2,808 | 10,150 >= 10,000 | round_eval (boss beaten) |
| 42404f6 tape | still debuffed | 2,538 | 9,880 | game_over |

**Q5.** Stage 3 obligation (objection 5).

**Q6 Soundness.** Edits (a)-(e) match plan section 4 and 42404f6. `compat_env.py:263-325` against 42404f6
`gymnasium_wrapper.py:329-404` and upstream `:512-571`:
- The one structural change is `try/except ValueError` on `consumable_target_info` in place of 42404f6's
  `e_idx < len(source)`, which is equivalent for legal entities.
- `py_idle_entries` reproduces 42404f6 `action_space.py:246-285` exactly: hand swaps and sorts in `selecting_hand` with
  more than one card; joker swaps in `selecting_hand` and `shop` with more than one joker. Upstream G206 (`11580aa:
  gaps.md:129`) confirms that Rust widened these.
- The copied helpers are byte-for-byte 42404f6's `_subsample`, `_card_combos` and `_card_actions`. The globals are
  patched on the copy only.
- `step` is upstream's Python path plus `not_ported`.

The other parts:
- `StateCache`: `game_state()` is read once and invalidated on reset and on every step, scripted steps included
  (`test_r7`).
- The one-hand-read rule: the Aura-in-pack exception is justified. Edit (c) needs the dealt hand, and it reads through
  the same memo.
- Base-obs layer: the D, A, B, C and H rules use 42404f6's formulas, and the lockstep shows 0 differing columns. The [21]
  rule, which calls `to_dict()` once per round, is exact except for objection 3.
- `install_game`: test-only (objection 6).

Nothing else is approximate.

## What I verified

Ran on core 7, all at b2cb0c6 content:
- The full suite (`JRU_P1_STRICT=1`, P1 tapes): **87 passed in 154 s**.
- Strict T on deep (`1 passed`, 28.7 s) and tapes3 (`1 passed`, 25.4 s).
- A tapes3 + obs_compat rerun from a clean `git archive b2cb0c6` copy in `/tmp/opus_s1/b2` (**11 passed**, 34.2 s).
- The G13 710074 replay on Rust from the converted state, and the 42404f6 tape's chips at t=77-79.
- The deep 710035 t=19-23 tape rows (G12 event).
- R6 truncation at 5.
- The wheel RECORD hash of `_core.abi3.so`.
- The `convert.py` sha256.
- A grep of the tests for panel and pilot seeds.

Read:
- Plan sections 1, 4, 5 and row 1.
- `stage1.md`, `build/notes_7.md`, `repro_7.txt` and the decision log rows from 2026-11-08T19:39.
- `compat_env.py`, `balatro_wrappers.py` (with the full diff against `pre-rust-port`), `obs_compat.py`, and the
  `evaluate.py` and `train_ppo_baseline.py` diffs.
- `test_rs_tables.py`, `test_rs_run_wrapper.py`, `test_rs_cap_refusal.py`, the `test_rs_support.py` parts named above,
  and the `test_rs_p1_replay.py` entry point.
- The 42404f6 engine and env sources, the Lua 1.0.1o lines and the upstream v0.2.3 and 11580aa sources cited.

Not read line by line: `test_rs_aura.py`, `test_rs_obs_compat.py`, `test_rs_harness.py`, `test_rs_allowlist.py` and
`test_rs_sixth_sense.py` (run, not audited), and the obsdiff, testdata, classify and speed reports, beyond what the
stage report quotes.

## Disclosures

- **The working tree changed during my review.** From 05:58 (+08) on, someone else modified `scripts/obs_compat.py`
  (05:59:05), `tests/test_rs_obs_compat.py`, `tests/test_rs_support.py` and `tests/test_rs_harness.py`, and created
  `notes/decisions/rust_port/stage1/fix_r1/`. I did not make or read these changes. My full suite (finished 05:52:47)
  and deep run (finished about 05:58:52) predate them. The tapes3 run imported its modules at about 05:58:53, so I
  reran it from a clean b2cb0c6 archive to be sure.
- My first suite run used the default `JRU_OUT=/tmp/jru/stage1_build` and overwrote the coordinator's summary JSONs there
  (`tables_*.json`, `p1_replay.json`) with the same code's output. The later runs wrote to `/tmp/opus_s1/`.
- Scratch: `/tmp/opus_s1/` (logs, `scr/` probes, `b2/` archive). No repo file was written except this one.
