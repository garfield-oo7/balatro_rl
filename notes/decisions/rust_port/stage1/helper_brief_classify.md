# Helper brief: Stage 1 step 7 — classify every P1 divergence; deeper tapes (investigation)

Opus 5.5 helper, jackdaw Rust 0.2.3 port. Worktree `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`.
Write ONLY under `notes/decisions/rust_port/stage1/classify/` (scripts, outputs, report) and on the Mac under `~/jru/`.
Do not edit `scripts/` or `tests/` (another helper is building there; propose code changes in your report instead). No
commits, pushes, installs. Linux: at most 1 core (`taskset -c 6`); Mac: up to 8 processes (see
`notes/decisions/rust_port/mac_setup.md`, `mac_jobs/01/report.md`; rsync this worktree's `scripts/`,
`notes/decisions/rust_port/` to `~/jru/port/` first). Never game seeds 100000-100299 or 200000-200029. No sub-agents. If
the harness refuses your report write, put it in your final reply.

## Read

`stage1.md` (decisions; decision 6: classified first divergences pass, unclassified block), `stage1/build/notes_23.md`
(open issues 1-3), `stage1/testdata/report.md`, `stage0.md` (rule-fix table, converter classes, obligations),
`stage0/conv_classes/report.md`. The built code: `scripts/compat_env.py`, `scripts/balatro_wrappers.py`,
`scripts/obs_compat.py`, `tests/test_rs_p1_replay.py`. Lua 1.0.1o source for rule-fix lines: if not on this box, the
upstream repo's generated source ledger (`git -C ~/personal_projects/jackdaw-balatro show upstream/dev:...`) and
upstream commit messages cite them; say which source you used.

## Task

1. **Classify all 42 P1 first game-state divergences** (notes_23 "P1 game-state divergences"): per divergence the
   field(s), both values, the cause with Rust v0.2.3 and 42404f6 lines, and a class: converter/timing convention (with its
   Stage 0 class or a new named one), unread field (cite the absence of readers), named rule fix (Rust line, 42404f6 line,
   Lua line, transferred-state reproducer), or unexplained. Include pack-card `costs`, `suit_nominal_original`,
   `to_do_poker_hand`, `shop_free`, `boss_rerolled`, discard `debuff`.
2. **Secret-hand visibility** (710015 b218_a500 t=17): find why a Celestial pick makes Five of a Kind, Flush Five and
   Flush House visible together on 42404f6 and none on Rust; the Lua rule (`visible` flags, planet use / Black Hole);
   classify; reproducer on a transferred state.
3. **`reroll_cost` at SelectBlind** (710008): which engine follows Lua (where Lua resets `reroll_cost` /
   `temp_reroll_cost`, `calculate_reroll_cost`); does it converge at the next shop (build a longer fixture); is it a
   timing convention (then obs column [21] in hand play must be rebuilt by the layer: say exactly what) or a rule fix.
4. **Deeper tapes**: the P1 tapes all end by Ante 3. Generate 30 more seeds (710031-710060) x 4 configs on 42404f6
   (Mac) with a policy that goes deeper (the `native_py.py` policy plus: in the shop buy the cheapest affordable joker
   when a slot is free; otherwise as before), replay them on Rust through the built env (`tests/test_rs_p1_replay.py`'s
   machinery), and classify their first divergences the same way. Report the divergence depth distribution (step, ante)
   for both tape sets.

## Output

`classify/report.md`: per-divergence table, the three investigations, depth tables, counts by class, proposed code
changes (for the builder) and any case that is unexplained (that would be an owner question). Prototype label where
appropriate. Final reply: a 10-line summary.
