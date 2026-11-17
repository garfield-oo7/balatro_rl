# Helper brief: Stage 0 (iv) frozen-field reader audit (prototype)

You are an Opus 5.5 helper on the jackdaw Rust 0.2.3 port (balatro_rl). Worktree:
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`. Write ONLY under `notes/decisions/rust_port/stage0/readers/`
(new folder). Read-only elsewhere; no commits, pushes, installs. One process at a time, at most 1 core (`taskset -c 3`,
`OMP_NUM_THREADS=1`). Never use game seeds 100000-100299 or 200000-200029 (walk seeds 700101-700143 only). Do not start
sub-agents. Two other helpers are working at the same time: one on `BoardSequence` readers in `stage0/x/` (round 2,
brief `helper_brief_x2.md`) and one on the C3 domain in `stage0/deckvalue/` (brief `helper_brief_deckvalue2.md`). Do not
touch their folders or duplicate their tests; for `BoardSequence` rows write "covered by x round 2" and the reader name.
If the harness refuses to write your report, put its full text in your final reply.

## Why

Council round 1, Opus (`notes/decisions/advisor/rust_port/stage0_opus.md`, objection 2, BLOCKING; read it and its
"Reproduction" section): the plan's Stage 0 row (iv) (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:157`) names
"every other reader the audit finds", and no audit of readers of the scoring view's frozen fields exists. Opus objection 3
(REFINEMENT): C3 values 15 Tarot kinds, round 1 tested 7; Opus ran the other 8 in `/tmp` (not durable).

## Task

1. **Audit.** Grep 42404f6 `engine/jokers.py` (in `~/.cache/jdvenvs/py-42404f6`'s site-packages) for every read of the
   game/context state that the project's scoring view freezes (`ctx.game.`, tallies, money, hands/discards left, deck
   count, playing_cards_count, joker count/slots, sell values, skips, consumable usage, hand levels, anything else), and
   Rust 0.2.3's per-frame derived fields (`git -C ~/personal_projects/jackdaw-balatro show
   v0.2.3:crates/jackdaw-core/src/cards.rs`, `update_cards` 253-332, plus other derived fields you find). Build one row per
   reader: joker, field, 42404f6 line, Rust line, which callers it matters to (shop C stage 1 / `hand_pool`, lookahead
   nodes, discard menu, `BoardSequence`, `deck_value`), and per caller the route plus evidence (a test file and count,
   or a checkable argument such as "the board's jokers and slots are the live ones").
2. **Tests where a caller has no evidence.** Regenerate Opus's reader boards durably here (copy `iii/shopboard_py.py`
   and `shopboard_rs.py` into `readers/`, add the `rd_*` boards from Opus's review and `raw["skips"] = 3`), run them on
   seeds 700103-700105, and add boards for any other reader the audit finds untested (shop C stage 1). For the lookahead
   (swap) and discard-menu (swap + low) callers, use `iv/` code the same way where an argument is not enough.
3. **Stencil debuff difference** (Opus): 42404f6 `jokers.py:1119-1125` skips debuffed Stencils; Rust `update_cards`
   counts all. Build a fixture (a boss that debuffs jokers, or a debuffed Stencil set directly) and show whether the
   totals differ; if they do, classify (rule fix with Lua line, or project-side difference with a route).
4. **8 more Tarots.** Regenerate Opus's 8-Tarot run durably: copy `deckvalue/dv_py.py`/`dv_rs.py` into `readers/`, set
   `TAROTS = ["c_magician","c_lovers","c_justice","c_heirophant","c_devil","c_moon","c_sun","c_world"]`, run seed 700103
   `main 16` (Opus got 38,605/38,605 combos, 8,960 boards); add seeds 700104, 700105.

## Output

`readers/report.md`: the audit table (one row per reader), commands, per test boards / combos / equal, the Stencil
result, the 8-Tarot result. Short plain sentences; label it a prototype. Final reply: a 10-line summary.
