# Helper brief: Stage 0 item (vi), CompatGymEnv action tables vs 42404f6, entry for entry (prototype)

You are an Opus 5.5 helper on the jackdaw Rust 0.2.3 port (balatro_rl). Worktree:
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`. Write ONLY under
`notes/decisions/rust_port/stage0/vi/`. Read-only elsewhere (no edits to `scripts/`, `tests/`, `data/`, the plan, the TSV,
other stage0 files); no commits, pushes or installs; never modify the venvs. CPU: one process at a time, at most 1 core.
Never use game seeds 100000-100299 or 200000-200029 (use the walk seeds 700101-700143 or strings like `S0VI_*`).

## Read first

- The frozen plan `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md`: section 1 (compatibility measures), section 4
  (the env layer: `CompatGymEnv._enumerate_actions` as a full copy of upstream's method with edits (a)-(d), the copied
  helpers `_card_actions`, `_cached_card_actions`, 42404f6's numpy `_subsample`, `install_full_card_table` and
  `set_combo_budget` patching the copy's globals, `set_action_space` rebinding `MAX_ACTIONS` and `_MASK_TABLE`,
  `consumable_target_info`), and the Stage 1 table gates.
- The project wrapper on 42404f6: `~/.t3/worktrees/balatro_rl/pre-rust-port/scripts/balatro_wrappers.py`
  (`make_base_env`, `install_full_card_table`, `set_combo_budget`, `set_action_space`, lines ~60-160).
- 42404f6's env: `~/.cache/jdvenvs/py-42404f6/lib/python3.13/site-packages/jackdaw/env/gymnasium_wrapper.py`
  (`_subsample` :72-78, reset seeding :238, :254, `_enumerate_actions` ~:329-385) and `action_space.py`.
- Upstream 0.2.3's env: `~/.cache/jdvenvs/py-rust023/lib/python3.13/site-packages/jackdaw/env/gymnasium_wrapper.py`
  (`_enumerate_actions` :512-571, `_card_actions`, `_subsample`, constructor args `adapter_factory`, `max_free_moves`,
  `on_refusal`, `_MASK_TABLE`, `MAX_ACTIONS`) and `jackdaw/env/game_interface.py` (`DirectAdapter`, `game_state`).
- The converter prototype `notes/decisions/rust_port/stage0/convert.py` (`py_state_to_snapshot`) and walk data
  `/tmp/jru/wb/w<seed>.jsonl` (lines {t, action, snap}; replay a tape on 42404f6 as `iii/passives_py.py` does).

## Task

1. Write a prototype `CompatGymEnv` (in `vi/compat_env.py`, Rust venv) exactly as section 4 describes, with a
   composition `PyAdapter` around `DirectAdapter`, `max_free_moves=None`, `on_refusal="raise"`, the project's settings
   (full card table with the Bell filter off, combo budget 218 and 200, action space 500 and 640) applied to the copy's
   globals. Aura expansion (edit (c)) may be stubbed with a clear TODO if it costs more than an hour; say so.
2. On 42404f6 (frozen checkout's `make_base_env` in `py-42404f6`) and on the prototype, build the action table for the
   same game states: (a) native lockstep from the same seed until the games' states differ (`reset(seed=s)` on both;
   check how each env maps an integer seed to the game seed string and to the numpy table generator), and (b)
   transferred states: load `conv(S_t)` into the prototype's game (`Game.from_dict`) for each walk state S_t, with the
   numpy table generator state set to 42404f6's at that step. Compare entry for entry (action type, entity/card target,
   order), and the mask. Cover: hand play with 8 cards and with more than 8 (Juggler, Troubadour), tables past
   `MAX_ACTIONS`, both budgets, forced selection (Cerulean Bell: set the boss on a state), shop, packs, consumables
   (compare `consumable_target_info` with 42404f6's `get_consumable_target_info` for every targeted consumable), blind
   select, round eval.
3. Classify every difference: (i) the plan's compatibility measures not yet right in the prototype (fix and rerun), (ii)
   a game-state difference from a known engine difference (cite the converter walk classes in
   `stage0/conv_classes/report.md` if it exists), (iii) an admitted rule fix's mask change (cite the Rust source line),
   (iv) unknown.

## Output

`notes/decisions/rust_port/stage0/vi/report.md`: commands, counts of states and entries compared per phase and budget,
equal or not, each difference class with an example and its cause, what the prototype stubs. Plain short sentences;
label it a prototype. Final reply: a 10-line summary (exact yes/no per case, counts, open items).
