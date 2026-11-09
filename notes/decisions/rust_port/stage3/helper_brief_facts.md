# Helper brief: Stage 3 (shop C, teachers, shop view, heads, C3, readouts) facts and build plan draft

You are an Opus 5.5 helper on the jackdaw Rust 0.2.3 port (balatro_rl). Worktree:
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade` (branch `jackdaw-rust-upgrade`). Write ONLY under
`notes/decisions/rust_port/stage3/`. Read-only elsewhere. No commits, pushes or installs. Do not start sub-agents.
If the harness refuses to write your files, put their full text in your final reply.

**Cores and machines.** The Linux box is busy (shop03 and another project). On Linux, at most 1 core for small
diagnostics: `taskset -c 4`, `OMP_NUM_THREADS=1`. Anything bigger runs on the MacBook over `ssh mac` (venvs in
`~/jru/venvs`, worktree mirror `~/jru/wt`, notes in `notes/decisions/rust_port/mac_setup.md`); at most 4 processes there.
Never use game seeds 100000-100299 (panel) or 200000-200029 (pilot). No training, no panels, no `reevaluate.py`, no
`scripted_shop.py --record`, nothing under `data/`. Do not touch the main checkout or shop03.

## Context

Stages 0, 1 and 2 passed (`notes/decisions/rust_port/stage0.md`, `stage1.md`, `stage2.md`: headers, rule-fix tables,
obligations, council sections). Stage 2 built `scripts/rust_score.py` (`Board`, `Scorer`, `bounds`, RNG modes,
`score_guard`), both `hand_features` passes, `honest_view.py`, `discard_menu.py`, `obs_compat.py`, and the converter and
exporter in `tests/parity/`. Gate commands: `notes/decisions/rust_port/mac_gate.sh`; `tests/conftest.py` (`JRU_GATE=1`).

Stage 3 is row 3 of the frozen plan's stage table (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:160`).
- **Builds:** shop C (all arms), teachers, shop view, heads, C3, readouts: the rest of the plan section 1 inventory.
- **Gate:** A on regenerated shop visits and teacher decisions: per-candidate `best` arrays, valuation vectors,
  `_passives` outputs and sampled-hand sizes, decisions, events, labels, BC inputs, `shop_actions` rows,
  `BoardSequence` per-hand winners, RNG state, mutations, payouts and next-round inputs, lookahead multi-node
  intermediate scores and options, all bit-equal; T for greedy + C and lookahead + C on 30 non-panel seeds; every
  readout script compared on the same non-panel input.

Owner rules: one-to-one port; only named rule fixes (source line + reproducer + switched-off control) and Aura's
choosable target may differ; an unexplained mismatch blocks. A two-reviewer council passes each stage.

Environments: Rust work in `~/.cache/jdvenvs/py-rust023`; the 42404f6 reference is the frozen checkout
`~/.t3/worktrees/balatro_rl/pre-rust-port` with `~/.cache/jdvenvs/py-42404f6`. Upstream sources read-only:
`git -C ~/personal_projects/jackdaw-balatro show v0.2.3:<path>`; Lua 1.0.1o in `/tmp/balatro_src_1.0.1o/`.

**Pending speed work.** A separate thread (branch `jackdaw-score-api`) is building a score-with-edits Rust API and a
local wheel, because the Stage 2 stack runs at 0.19-0.25x 42404f6 (`stage2.md` decision 16; `stage2/build/notes_11_13.md`
Follow-up 1). Do not duplicate it. Note where Stage 3 callers would use it, and what Stage 3 must not assume about it.

## Read

1. **The plan:** section 1 (the inventory: which rows are Stage 3), section 2 (row 3), section 3 (frozen context per
   caller: shop C stage 1, `hand_pool`, lookahead multi-node, `BoardSequence`, `deck_value`; Board edits; NOPEEK),
   section 5 (A, T, C definitions, converter), sections 8 and 10.
2. **Every obligation carried into Stage 3.** Collect them, with source line, into one table:
   - `stage0.md` (lines about 230-270: `deck_value` routes and Steel analogue, C3 `UseConsumable` after-Tarot dicts,
     `hand_pool` outputs, Cavendish/DNA/Negative/Blueprint-Loyalty fixtures, valuation cache key, owner decision 3
     stand-in incl. `sell_cost`, BS round-end money readers, Sixth Sense Glass six);
   - `stage1.md` (open items 5-6, Opus R2 G15 Chaos under Crimson Heart, Opus R3 `in_stretch_new` 21/22/23, the
     `needs_model` and curve-exporter tests, `shop_view` row content);
   - `stage2.md` ("Open items and limits" item 2, decision 12 `known_timing` cleanup, decision 14 G40 `next_action`,
     "Stage 3 obligations from the round-2 refinements": R6-R9, the G36 second half and its `PlanetPack` question, the
     firing saved Sixth Sense regression; R4 on attribution evidence).
3. **The 42404f6 code Stage 3 replaces or wraps** in this worktree: `scripts/scripted_shop.py` and its arms, the
   teachers, `pure_score.py`'s `BoardSequence`, the shop view and heads, C3, and every readout script. Grep for each,
   and for every jackdaw API call they make. Find the tests under `tests/` that cover them, and what test data they use.
4. **The Stage 0 prototypes** under `notes/decisions/rust_port/stage0/` for (iii) shop-origin boards, (iv) tally
   routes, (v) `debug_add`, (ix) shop-visit counts and costs, (x) `BoardSequence`. Say what is proven and what Stage 3
   must rebuild as production code with its own tests.

## Write

### 1. `stage3/facts.md`

What Stage 3 must deliver, with evidence (file:line) for each point:
- Every gate item in the plan row, mapped to the code it touches and the test that will check it.
- Every 42404f6 jackdaw API call in the Stage 3 modules, with its Rust 0.2.3 equivalent, the Stage 2 module that
  already provides it, or "missing".
- The obligations table from Read item 2, each with where it lands.
- How to regenerate shop visits and teacher decisions on non-panel seeds, and the 30 non-panel T seeds (state the seed
  ranges used so far in Stages 0-2, so the new ones do not collide).
- The readout scripts, each with its non-panel input.
- Cost: how many scoring calls a shop visit and a lookahead decision make (measure on a few non-panel visits, 1 core),
  so the build can size batches for the Mac.
- Which items are out of scope (Stages 4-8).

### 2. `stage3/plan_draft.md`

An ordered build plan: modules, tests first, test data from non-panel seeds, which batches run on the Mac. Give each step
its acceptance check. List the open questions you could not settle from the documents, each marked for the council or
for the owner.

## Final reply

A 10-line summary.
