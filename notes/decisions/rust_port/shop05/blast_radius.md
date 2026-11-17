# shop05 build: blast radius (11 Nov 2026, build thread mcp:cafed2a4)

Change: (1) the Cerulean Bell crash guard in `RunWrapper.action_masks` (`scripts/balatro_wrappers.py`) and its native
twin in `table::wrapper_mask` (`native/crates/balatro_native/src/table.rs`, called from `native.rs` `action_masks`);
(2) the AM rule (`scripts/shop_search_rule.py`: arm `AM` in `rust_scripted_shop`, `SearchLayer` + `--am-rule` in
training), the AR arm, the light offer log, identities, `panel_compare.py`, the verdict tool's input validation.

## What it does beyond the diff
- The guard runs only when the engine reports a forced card. It clears mask bits; it never sets one and never touches
  the table, so action indices, the table RNG draws and every observation are unchanged.
- The native module changes, so its sha256 changes; the campaign module c25bdbf6 stays installed where it is; shop05
  builds a new module in a new venv.
- `VisitStats` gains `rule_actions` (0 for every arm but AM/AR): `visits.csv` gets one more column in every arm.
- Every arm's panel identity gains `bell_guard: 1`: cached checkpoint lines from before the build are refused
  ("cached games from another model, engine or flags; use a new --out"). Intended (Sol plan r1.6).

## The facts it is safe because of (proven by running real code)
1. **The guard clears exactly the UseConsumable entries the engine refuses, and nothing else.** Level 4:
   `tests/test_shop05_bell_guard.py`, on the shop04 crash state with consumable 0 swapped to each of the 21 stock
   card-targeted Tarots and Spectrals, Aura and Mars: for every UseConsumable table entry, mask bit == `step` acceptance
   on a fresh copy, on both routes (61 tests). Without a forced card the mask equals the pre-guard function and the
   table is unchanged; with one, only UseConsumable bits differ and only 1 -> 0.
2. **No recorded shop04 row can change.** Level 3 (facts D5): panels are greedy; a cleared bit the model did not choose
   cannot move a masked argmax, and a chosen refused action would have raised (no capture in any shop04 panel); no
   hand-phase UseConsumable at Ante 8 in any shop04 hand_events.csv. Level 5 pending: the step-2 acceptance replay.
3. **AM and AR do nothing outside their arms and the `--am-rule` flag.** Level 4: arm A leaves at once in the injected
   Ante 5 shop (`test_shop05_panel_arms.py`); `restrict` returns before any AM work unless `search == "AM"`; offer
   logging on/off gives identical traces, events and rows for arms A and AM.

## Risks kept
- Native fixtures recorded from the old Python wrapper: `E_inject.json` changed in one case (`bell_10cards_overflow`,
  44 UseConsumable bits 1 -> 0, re-recorded from the guarded Python route). `E_fixtures` (natural records, Mac only,
  `~/jru/native_obs/data/fx1`) must run on the Mac; a Bell record with a refused consumable entry would differ there
  and be re-recorded the same way, never hand-edited.
- `consumable_target_info` returns `mod_num` (else `max_highlighted`) uncapped; the engine uses `min(max_highlighted, 5)`.
  Both routes cap at 5; fact 1 covers every stock card. A modded consumable is outside this engine.
- Training: the guard changes the sampling distribution in Bell states (Ante 8 boss) only; disclosed in the
  pre-registration (control not bit-for-bit shop04c).
- SearchLayer cost: a snapshot parse per env per shop decision (and the table and mask when eligible). To be measured in
  the Mac throughput smoke.

## Cleared
- Readers of `action_masks()` (grep of `scripts/`): predict and diagnostics only; no observation feature reads the mask.
- Idle fallback: the guard runs after it; it cannot empty a hand-play mask because PlayHand entries with the forced
  card stay legal.
- `IDLE_ACTION_TYPES`, seeds, rewards, `info` keys: unchanged (the layer adds `am/*` only at episode ends when on).
- `logs/shop01c_primary.py`: same output on both shop04 contrasts after the validation was added; a duplicated deal
  now fails.
