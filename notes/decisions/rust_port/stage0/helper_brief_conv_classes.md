# Helper brief: classify the converter walk's transfer-step differences (Stage 0, prototype)

You are an Opus 5.5 helper on the jackdaw Rust 0.2.3 port (balatro_rl). Worktree:
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`. Write ONLY under
`notes/decisions/rust_port/stage0/conv_classes/`. Read-only everywhere else: no edits to `convert.py`, `scripts/`,
`tests/`, `data/`, the plan or the TSV; no commits, pushes or installs. CPU: small single-process probes only (seconds
each); never more than 1 core. Never use game seeds 100000-100299 or 200000-200029 (walk seeds are 700101-700143).

## Context

The plan (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md`, frozen) requires a one-to-one port from the Python
engine jackdaw 42404f6 to Rust jackdaw 0.2.3. The only allowed behaviour differences are **named Rust game-rule fixes**
(each with an upstream source line and a minimal reproducer) and the Aura target. Upstream fixed many Python-engine bugs
while porting (audit fixes G01-G51 and later, e.g. G12 "reset the blind at defeat", G15 "fix the round-end order", G39
sort, G40 Orbital, G42 Coupon Tag; see `git -C ~/personal_projects/jackdaw-balatro log --oneline upstream/dev` between
`42404f6` and `80051ca`; the oracle commits carry the fix ids and Lua line references in their messages).

The converter prototype `notes/decisions/rust_port/stage0/convert.py` maps a 42404f6 state to `jackdaw.snapshot/1`.
The walk tools (`walk_py.py`, `walk_rs.py`, `walk_batch.sh`, docstrings explain them) take each Python state S_t, convert
it, load it into Rust, take the same action, and diff against conv(S_{t+1}) ("XFER"). The aggregate over 43 seeds is
`notes/decisions/rust_port/stage0/walks/agg_700101_700143.txt` (columns: phase before the action, action, field pattern,
steps, walks, example "seed py-side != rust-side"... note: the example is `rust_after != python_after`, left = Rust).
Walk data for reruns: `/tmp/jru/wb/w<seed>.jsonl` (lines {t, action, snap}); re-run one seed's Rust side with
`~/.cache/jdvenvs/py-rust023/bin/python -I notes/decisions/rust_port/stage0/walk_rs.py /tmp/jru/wb/w<seed>.jsonl`.
Sources: 42404f6 engine at `~/.cache/jdvenvs/py-42404f6/lib/python3.13/site-packages/jackdaw/engine/`; Rust at
`git -C ~/personal_projects/jackdaw-balatro show upstream/dev:crates/jackdaw-core/src/<file>`; schema
`upstream/dev:docs/snapshot-schema.md`.

## Task

Group the aggregate's rows into difference classes (e.g. "blind emptied at defeat", "round targets re-rolled at round
end vs at cash out", "chips reset at round end vs at select", "hands_left/discards_left reset timing",
"jokers_purchased", "used_jokers", "last_blind_was_boss", "hands_played_at_create on shop/pack cards", "costs of pack
playing cards", "pack_size", "packssjr / ssjr streams", "to_do_poker_hand", "Standard-pack card's deck position",
"SortHand order", "discard pile order after a play", "stale debuff flags on deck cards in the shop", "boss_rerolled
on SkipBlind", "blind.triggered", "most_played_poker_hand", "the one CashOut dollars/tags difference in 700113", and any
other). For each class give:

1. What differs, in one plain sentence, with its count (steps, walks).
2. The Rust source line(s) and the 42404f6 source line(s) that produce each side (file:line).
3. A verdict, one of:
   - **CONVENTION**: both engines represent the same game moment differently (timing of a reset, a field Rust stores
     that Python derives or never wrote, an unread field). Give the exact converter mapping that would make
     conv(S_{t+1}) equal Rust's state for that moment, the phases it applies to, and the evidence that no reader in
     Rust sees a different game because of it (grep the reader sites).
   - **RULE FIX CANDIDATE**: Rust plays a different game here because upstream fixed a Python-engine rule. Give the
     upstream commit (hash, fix id), its Lua citation, and a minimal reproducer (a tiny script under conv_classes/
     that shows the difference from one converted state, both venvs). Say what it changes for the project
     (draws, scores, shop contents, observations).
   - **CONVERTER GAP**: the converter writes a field wrongly or misses one. Give the fix.
   - **UNKNOWN**: say what you checked.
4. Whether it can reach a scoring answer (`preview_play` total, chips, mult, dollars) on a selecting_hand state, a shop
   board, or an action table.

Also check the three oracle changes in b347a14's message against 42404f6 states: sort_id per run (42404f6's counter is
process-global: does any Rust behaviour read absolute sort_id values, or only their order?), `chips` as a double, and
pseudohash over UTF-8 bytes (confirm `rng.hashed_seed` in converted states equals what Rust computes for the same seed
string on the walk seeds).

## Output

`notes/decisions/rust_port/stage0/conv_classes/report.md`: one table (class, count, verdict, Rust line, Python line,
converter mapping or reproducer, reaches scoring yes/no) and a short section per class. Plain short sentences; mark it a
prototype. Final reply: the table in compact form plus the three b347a14 checks.
