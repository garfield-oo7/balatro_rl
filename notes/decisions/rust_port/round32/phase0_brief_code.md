# Round 32 Phase 0 facts brief: code and capture (child C)

Read /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/worker.md before anything else.

## Goal

Round 32 is a spent-deal **shop-records facts pass** on the baseline LHF2RR78AOa4 (AO v1). It replays the baseline on
1,655 spent games and records every shop and pack decision with its shelves, cash, board, deck and hand levels, plus a
decision-state artifact sufficient to rebuild each comparison offline. Nothing new acts in the games. The agreed text is
`notes/decisions/rust_port/round32/lever_decision.md` (read it first, all 12 items). Your job is the **code and capture
facts** the pre-registration and the build need. You write facts with evidence (file:line, command output), not a plan.

Repository root (branch `round32`): `/home/lostcase/.t3/worktrees/balatro_rl/round32`. Git-ignored archives on Linux:
`/home/lostcase/personal_projects/balatro_rl/archive/` (Round 29 outs in `archive/round29/out/`). Python:
`/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`. Archive format and loaders:
`notes/decisions/rust_port/round31/facts/plan_facts_ops.md` (section O1) and `plan_facts_code.md`.

## Questions (answer each with evidence)

**Answer these four first; they gate the plan.** A "no" on any is an item for the plan council before the freeze, not a
build surprise: (G1) is there a post-step engine state hash that can cover RR78 and AO helper steps as well as network
steps; (G2) is there a clone or snapshot API usable for a same-state continuation; (G3) why are there zero voucher
redemptions in 3,000 archived games (masked, absent from the action table, or never chosen); (G4) the paths and sha256
of the three shop13c finals on Linux and on the Mac (the Mac's from the Round 31 notes, e.g. `round31/retention.md`,
`round31/build_report.md`, `round31/facts/stageF.md`; no Mac access).

C1. **What the route records today.** For the Round 29 / Round 31 LHF2RR78AOa4 route (`scripts/rust_scripted_shop.py`
`play_seed`, `scripts/rust_shop_panel.py`, the Round 31 dispatcher `scripts/round31_dispatch.py`), list each stream
(`events`, `rr_log`, `rr_track`, `ao_log`, `lh_log`, `af_*`, `offer_log` under `--offer-log`, `hand_events`, `blinds`).
Then, for every field in lever_decision.md item 4, say: recorded now (where), recordable with a small hook (the exact
hook point, file:line), or needs a new engine read. Cover RR78's `rr_step` (about `rust_scripted_shop.py:2045`) and
`fire_rr`, the R trade check, the network's shop step, pack open and pick, voucher redemption, consumable use, selling,
and the AO step. Which of these steps run outside the network's `env.step` loop (helper steps)?

C2. **Engine reads.** What jackdaw's Rust engine (the pinned wheel used by `.cache/jdvenvs/py-rust023`) exposes for:
shop shelves (jokers, consumables, packs, vouchers) with prices and editions; pack contents after an open; cash,
interest cap and the interest actually paid at cash-out, reroll price and free rerolls; the ordered board with
editions, stickers and live counters; deck composition (card-level: rank, suit, enhancement, edition, seal); hand
levels; consumables held; vouchers owned. Is there a post-step engine state hash and how is it computed? Is there a
clone or snapshot API usable for a same-state continuation later (Phase 2)? Which reads consume or expose RNG (they must
not be called, or must be proven RNG-neutral)? Show a tiny read-only probe on one spent deal (980000 range) if it helps;
at most 2 cores, `nice -n 10`.

C3. **The mask check.** How the wrapper builds the shop-phase action mask (file:line). Which engine-legal shop actions
are wrapper-masked or excluded by a scripted rule (vouchers, consumable use, selling, specific pack picks)? Archive
recounts found zero voucher redemptions in 3,000 games: is the voucher buy masked, absent from the action table, or
just never chosen? How can a capture tell engine-illegal / wrapper-masked / rule-excluded apart **from reads only**
(no extra engine steps)?

C4. **Admission and deal guards.** How Rounds 29 and 31 admitted LHF for their copy-deal lists (pinned admission
sha256, where checked), and the deal guards in `rust_scripted_shop.py` (which ranges are refused on which routes). What
a Round 32 admission for a frozen list of spent 980000-980999 copy-deals needs, at minimum.

C5. **Identity tooling to reuse.** The Round 31 archive comparator (`scripts/round31_check.py` about line 140) for both
Round 29 source types (played LHF treatment games, and control fills); the shop05 on/off fixture (action and post-step
state-hash traces; README row shop05, its tests). What exists for a 30-pair on/off check with per-step engine hashes
including RR78 and AO helper steps, and what is missing.

C6. **The Round 24 estimator** (`scripts/round24_clear.py`, results in `notes/decisions/rust_port/round24/`): its
snapshot and sanitizer (public pool vs RNG separation), what it plays (one blind), how AUC was measured (0.975 boss,
0.96 Small/Big), its `isolation_state` assert, per-state timing. What extending it to reach-and-clear across
intervening shops would need (a named fixed public shop policy). Facts only; Phase 2 design comes later.

C7a. **Decision-state size.** Serialize one real shop decision state from a probe on a spent deal (card-level deck,
ordered board with counters, shelf, hand levels, consumables, vouchers, cash fields) as JSON and report raw and gzip
bytes, and what dedup (by content hash) could save. This feeds the 1 GB disk cap.

C7. **Cost inputs.** Per-game worker-seconds on the Mac and Linux for this route (Round 29 Stage B records, Round 31
`facts/stageP.md` and `facts/plan_facts_ops.md`), wall factors, bytes per game in the Round 29 and Round 31 records.
Print `scripts/machine.py` on Linux. Where the recorder's overhead will come from (reads per decision, shelf copies)
and how the identity batch can measure it.

C8. **Build outline.** The files to add or change (capture module, admission, identity tooling, list tooling), the
smallest test set (`notes/minimum_tests.md` for the standing list), and the risks you see (for example a read that
mutates state, helper steps that bypass a hook). Facts and options, with your recommendation marked as such.

## Limits

Read-only for the repository: do not edit or commit any tracked file. Write only your output note and, if useful,
scratch scripts under `/tmp/round32_phase0_code/`. No games beyond a probe of a few steps on one spent deal of 980000-980999
(never touch 981000-982499, 983000-985999 or 953000-955999); no Mac access; at most 2 cores (`nice -n 10 taskset -c 2-3`). Do not open any Round 32 output (none exist yet).

## Output

`/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/phase0_code.md`. Plain
language, short declarative sentences; file:line for every code claim; mark anything inferred as inferred. Start with
a one-paragraph summary, then G1-G4, then C1-C8 in order, and end with a
"Files read" list (for the pre-registration's disclosure section). Your final message: the path and a 10-line summary.
