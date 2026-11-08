# Helper brief: Stage 0 (iv) deck_value round 2 — the supported domain of the C3 joker-parameter route (prototype)

You are an Opus 5.5 helper on the jackdaw Rust 0.2.3 port (balatro_rl). Worktree:
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`. Write ONLY under
`notes/decisions/rust_port/stage0/deckvalue/` (new files; round-1 outputs must stay reproducible). Read-only elsewhere;
no commits, pushes, installs. One process at a time, at most 1 core (`taskset -c 4`, `OMP_NUM_THREADS=1`). Never use game
seeds 100000-100299 or 200000-200029. Do not start sub-agents. If the harness refuses to write your report, put its full
text in your final reply.

## Why

Council round 1 (Sol, `notes/decisions/advisor/rust_port/stage0_sol.md`, objection 2, BLOCKING): `deckvalue/report.md`
assumes a hand of at most 14 cards, but frozen `scripted_shop.py:171` sets `max_size = min(len(cards), hand_size + 6)`
and `deck_value.py:112` clamps to it, so larger hands are possible with hand-size jokers/vouchers. The report shows
1-ulp float misses of the joker-parameter route at Steel counts 19, 37, 38 and Stone 18 (diagonal rc = pc + 1) but no
board-level test there, and its 0-in-1,024 count is from runs where neither reader was held.

## Read first

`deckvalue/report.md` and its code (`dv_py.py`, `dv_rs.py`, `float_check.py`, `c3_visits.py`); `stage0.md` (iv)
`deck_value`; frozen `~/.t3/worktrees/balatro_rl/pre-rust-port/scripts/deck_value.py`, `scripted_shop.py:147-236`;
how 42404f6 bounds `hand_size` (jokers, vouchers, Turtle Bean, Juggler, Troubadour, Merry Andy, Stuntman, Paintbrush etc.;
cite lines) and the deck size bounds of a C3 visit.

## Task

1. **Domain.** Derive, with cited lines, the reachable range of (hand size `size`, Python frozen count pc, Rust count rc)
   for the failing case (Steel Joker + Chariot; Stone Joker + Tower; Stone Joker + Death copying a Stone card), including
   Driver's License: can a sampled hand reach 16 enhanced cards (then the License threshold claim needs a test)?
2. **Board-level test across the domain.** Build Rust boards (the joker-parameter route) for every feasible (pc, rc) pair in
   that domain — at least all pairs with pc up to the largest reachable count, using large hand sizes — and compare every
   combo total against Python, as round 1 did for counts 0-3. Include the float-miss counts (Steel 19, 37, 38; Stone 18) if
   reachable. Also try the neighbouring-float fix where it exists.
3. Result: either the route is exact throughout the reachable domain (state the domain and its justification), or give the
   **first reachable board with unequal totals** after the route: its counts, sizes, reproducer command, both totals.
   That case becomes an owner question with options (extend local compatibility, admit Rust's valuation, exclude the case);
   do not argue rarity. Keep Death copying Stone in the case list.

## Output

`deckvalue/report_r2.md`: commands, domain derivation with lines, boards per (pc, rc, size), combos compared / equal, the
first failing board if any. Short plain sentences; label it a prototype. Final reply: a 10-line summary.
