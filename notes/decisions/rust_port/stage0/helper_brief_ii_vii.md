# Helper brief: Stage 0 items (ii) and (vii) (prototypes)

You are an Opus 5.5 helper for the jackdaw Rust 0.2.3 port of the balatro_rl project. Work only in
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade` (branch `jackdaw-rust-upgrade`). Write files ONLY under
`notes/decisions/rust_port/stage0/ii/` and `notes/decisions/rust_port/stage0/vii/`. Do not edit `scripts/`, `tests/`,
`data/`, the plan, the campaign TSV or any other file; do not commit, push, install packages or touch other worktrees
(read-only use of `~/.t3/worktrees/balatro_rl/pre-rust-port` is fine). At most 1 CPU core (run probes one at a time;
no multiprocessing). Never use game seeds 100000-100299 or 200000-200029; use named string seeds (e.g. `S0II_1`) or
integers from 700000 up.

Read first: the frozen plan `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md`, section 2 Stage 0 row, items (ii) and
(vii), and section 3 "RNG contract" and "Bounds". Source of the Python behaviour: `scripts/pure_score.py` (RNG modes,
`NOPEEK` seeding, `_freeze`, `roll_counts`, `SCORE_ROLL_KEYS` if present), `scripts/nopeek_check.py`,
`scripts/baselines.py` (greedy, greedy-discard), `scripts/discard_menu.py:60-75`. Rust source (read-only):
`git -C ~/personal_projects/jackdaw-balatro show upstream/dev:<path>` (crates/jackdaw-core/src/...; Python bindings in
`jackdaw/`). Interpreters: Python engine `~/.cache/jdvenvs/py-42404f6/bin/python` (jackdaw 42404f6, run project scripts
with `sys.path` pointing at the frozen checkout's `scripts/`); Rust `~/.cache/jdvenvs/py-rust023/bin/python` (jackdaw
0.2.3, `from jackdaw.core import Game, GameBuilder`; `Game.to_dict()`, `Game.from_dict(d)`, `clone()`, `preview_play`).
Earlier probes for API examples: `notes/decisions/rust_upgrade_023/verify_r1.py`, `board_check.py`, `deal_rs.py`.

## Item (ii): NOPEEK boards against Python's PseudoRandom

Python's independent mode seeds a fresh `PseudoRandom("NOPEEK<n>")` per frozen state. The Rust route: a board snapshot
with `run.seed = rng.seed = "NOPEEK<n>"`, `rng.hashed_seed = pseudohash("NOPEEK<n>")` (42404f6 `jackdaw/engine/rng.py`),
`rng.streams = {}`. Prove, on hand-play and shop-origin boards:
1. For each scoring-path stream key (at least `lucky_mult`, `lucky_money`, `bloodstone`, `space`, `misprint`, and every
   other key you find), several successive rolls on one stream on the Rust board equal Python's `PseudoRandom` sequence
   for the same seed and key (compare the actual values the engines produce: e.g. which Lucky cards fire, Misprint's
   mult, Bloodstone triggers, across several plays on one board and across several stream keys on one board). Report
   values side by side.
2. `hashed_seed` you compute equals what Rust itself computes for a game started with that seed string.
3. Provenance: build the seeded board from a live game, then mutate every live `rng.streams` value and the run seed
   before the build; the board's predictions must not change; and the board's `rng` section contains no value copied
   from the live snapshot.
4. Source audit: list every `pseudorandom` / stream key reachable on the scoring path (`preview_play`) in
   `jackdaw-core` (file:line), and the Python side's keys (pure_score's list and 42404f6 `engine/scoring.py`,
   `jokers.py`, `card.py`). Table: key, Rust site, Python site, same key string yes/no.

## Item (vii): divergence depth, greedy and greedy-discard, 30 non-panel seeds

Run 42404f6's greedy and greedy-discard players (`scripts/baselines.py`, as the project runs them; find the env factory
they use) on 30 non-panel integer seeds (700001-700030) and record per step: phase, ante, blind, hand fronts, chosen
action, score (chips), dollars. On Rust 0.2.3, write a prototype of the same players: same seed, the same decision rule
(read `baselines.py` exactly: combo enumeration order, tie-break, copy-mode scoring = `preview_play` on a `clone()` of
the live game, discard rule), same shop behaviour as the Python player (likely skip/none; check). Record the same per-step
fields. Report per seed: the first step where any recorded field differs (step index, ante, blind, field, both values),
and a distribution. For the first 5 divergences, look at why (state at that step on both sides) and classify tentatively:
a game-rule difference (name the Rust source line), a player-prototype mismatch (fix it and rerun), or unknown. Rust's
`GameBuilder(seed=...)` / env reset with the same seed string opens identically (verified 8 of 8 cards); confirm how the
Python env turns an integer seed into the game seed string and use the same string on Rust.

## Output

`notes/decisions/rust_port/stage0/ii/report.md` and `.../vii/report.md`: commands, scripts (kept next to the report),
tables, what is exact and what is not, open questions. Mark everything as a prototype. Keep sentences short and plain.
When done, reply with a 10-line summary per item: exact yes/no per case, counts, and anything that needs the coordinator.
