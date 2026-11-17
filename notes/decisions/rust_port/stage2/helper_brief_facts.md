# Helper brief: Stage 2 (scoring stack) facts and build plan draft

You are an Opus 5.5 helper on the jackdaw Rust 0.2.3 port (balatro_rl). Worktree:
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade` (branch `jackdaw-rust-upgrade`). Write ONLY under
`notes/decisions/rust_port/stage2/`. Read-only elsewhere. No commits, pushes or installs. Use at most 1 core for any
small diagnostic (`taskset -c 5`, `OMP_NUM_THREADS=1`). Never use game seeds 100000-100299 or 200000-200029. Do not
start sub-agents. If the harness refuses to write your files, put their full text in your final reply.

## Context

Stage 0 passed (`notes/decisions/rust_port/stage0.md`: header, case x route table, rule-fix table, "Owner decisions"
1-4, "Stage 2/3 obligations"). Stage 1 passed (`notes/decisions/rust_port/stage1.md`: what was built, open items,
both council rounds; `CompatGymEnv`, `StateCache`, `obs_compat.py` now exist in `scripts/`).

Stage 2 is row 2 of the frozen plan's stage table (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:159`).
- **Builds:** `rust_score.py`, both `hand_features` passes, `honest_view.py`, `discard_menu.py`, the converter and
  exporter (plan section 5).
- **Gate:**
  - A on the regenerated golden walks (2,357 + 2,353 states, non-panel seeds). Per-combo totals, bounds and dollars,
    `mismatch_reasons`, menus, hand summary, `menu_hidden`, hidden rows and counts must be bit-equal.
  - Discard-menu fixtures with Blue, Steel/Stone, Driver's License, Acrobat/Dusk and enhanced draws, comparing
    intermediate scores.
  - A converter round-trip and field audit.
  - Hand-built fixtures for rare cases.
  - C in play on 300 non-panel games.
  - An honest-menu speed table.

Owner rules:
- One-to-one port. Only named rule fixes and Aura's choosable target may differ.
- A council of two reviewers passes each stage.

Environments:
- `.balatro/` stays at 42404f6 until Stage 6. Rust work runs in `~/.cache/jdvenvs/py-rust023`.
- The 42404f6 reference is the frozen checkout `~/.t3/worktrees/balatro_rl/pre-rust-port`, run with
  `~/.cache/jdvenvs/py-42404f6`.

## Read

1. **The plan:**
   - section 1, scope;
   - section 2, row 2 and the council process;
   - section 3, the hypothetical-state route: Board edits per caller, exact routes, frozen-count class, NOPEEK;
   - section 5, the parity contract: the A, T and C definitions, converter and exporter;
   - sections 8 and 10;
   - the council responses (sections 13-15) only where a section refers to them.
2. **The Stage 0 prototypes and their reports** under `notes/decisions/rust_port/stage0/`. Work out what is already
   proven, and what Stage 2 must rebuild as production code with its own tests:
   - the bounds and NOPEEK work;
   - the pad/swap routes and deck_value;
   - `convert.py` (pinned sha256 9674e4de6e6c36e4…);
   - `field_audit.md`;
   - the readers audit.
3. **Current project code in this worktree.** Find the 42404f6 scoring stack these modules replace or wrap: whatever
   `scripts/` uses for per-combo scoring, `hand_features`, the honest menu, the discard menu and `menu_hidden`. Grep for
   `Scorer`, `bounds`, `mismatch_reasons`, `hand_features`, `honest`, `discard_menu`. Also find the tests under `tests/`
   that cover them, and the golden walks those tests use.
4. **The upstream 0.2.3 sources:** `git -C ~/personal_projects/jackdaw-balatro show v0.2.3:<path>` (Python bindings,
   `Game.from_dict`/`to_dict`, preview/score APIs). Read only; never switch or modify that checkout.

## Write

### 1. `stage2/facts.md`

What Stage 2 must deliver, with evidence (file:line) for each point:
- Every gate test the plan row names, mapped to the code it touches.
- Every 42404f6 jackdaw API call in the scoring stack, with its Rust 0.2.3 equivalent or "missing".
- The 22 later-stage `raw_state` readers (`stage1.md` open item 5; `stage1/facts.md` F3) that belong to Stage 2.
- Where the golden walks (2,357 + 2,353) come from, and how to regenerate them on non-panel seeds.
- The Stage 0 obligations that land in Stage 2, from the `stage0.md` list:
  - `lucky_money` stream sizing and zero-roll check;
  - the two-Oops fixture (`normal` 4) and the retrigger cases;
  - the Stencil/Swashbuckler Crimson Heart fixture.
- The Stage 1 obligations that land in Stage 2:
  - class B and class C converter mappings, and `shop_free` from tape memory;
  - the rerun of the Stage 1 table gate with the final converter;
  - the `test_run10_recipe.py` menu part.
- Which Stage 3 items are out of scope here.
- Speed-table requirements.

### 2. `stage2/plan_draft.md`

An ordered build plan: modules, tests first, test data generated from non-panel walks, and which batches can run on the
MacBook via `ssh mac` (see `notes/decisions/rust_port/mac_setup.md`). Give each step its acceptance check. List the
open questions you could not settle from the documents, and mark each one as for the council or for the owner.

## Final reply

A 10-line summary.
