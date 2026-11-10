# shop05 build: review-diff round 1 (11 Nov 2026, two independent Opus 5.5 sub-agents, read-only)

Range e69df2c...HEAD at 1880b89 plus the blast-radius commit (before the fixes in 66d562b). Spec: shop05_plan.md sections 2, 3, 4 step 1, 4b.

## Standards (summary of the sub-agent's report)
1. HARD: the trainer manifest's `bell_guard` came from the Python constant for a native run. FIXED: the module exports
   `BELL_GUARD_VERSION` (py.rs, from `table::BELL_GUARD_VERSION`); the manifest reads it on `--native`.
2. The native guard switched off silently if the game was missing. FIXED: `expect` (a forced card implies a game).
3. Route edge cases: Rust skipped an entity past `cons_max`; Python skipped nothing for `entity_target None`. FIXED:
   both skip a None entity; both fail loudly on a table/game mismatch.
4. Comments named a nonexistent `table::bell_guard`. FIXED.
5. Offer log "bought" rows: `after` held the bare rule and `edition` was always blank. FIXED: one row builder
   (`shop_offer_row`), `after` = "<type>:<rule>" of the buy.
6-9. Judgement calls kept: action-type ids repeated across modules (existing pattern of the repo); `_decide` pre-checks
   eligibility to save the table read; the guard is on by default with no flag (plan: every arm, disclosed); the
   verdict tool's validation uses `assert` like the rest of that frozen tool.

## Spec (summary)
a1. `panel_compare` without `--agents` could miss a copy. FIXED: `--agents` required.
a2. Nothing enforced a fresh acceptance directory. FIXED: `rust_shop_panel.py --fresh` refuses an existing `--out`.
a3. The re-recorded `E_inject.json` is checked only where jackdaw has debug setters (py-rust023-scoreapi on Linux,
    passed; the Mac campaign-style venv to be run before acceptance). `test_forced_card.py` is the 42404f6 record and
    fails on 0.2.3 before and after this diff (its own docstring; test_rs_run_wrapper.py ports it, 21 passed).
a4. AR missing from the logging on/off test. FIXED.
a5. Chaos and D6 only on hand-built dicts. FIXED: engine-state tests on the injected Ante 5 shop
    (`free_rerolls=1`; D6 = `round_resets.temp_reroll_cost 0`), prices checked against jd cards.rs:403-420.
Scope notes accepted: `--am-rule` refuses the Spectral layer (Spectral arm dropped); AM also does not bind when
NextRound is not offered (nothing to mask).
No semantic error found in k, rich/price, visit start, AR counter or the guard's scope on either route.
