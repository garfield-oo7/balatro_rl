# Audit: scripted play in the v3 training and evaluation path (16 Dec 2026)

Owner, 16 Dec: "There should be no scripts at all anywhere ... that dictates game being played in any way."
Read-only audit: four searches from different angles, then a check of each finding against the code
(`scripted_play_audit.json` beside this note holds every item with its file:line evidence and the refuted claims).

## Scripts (code chooses or executes a move): one

| Item | Where | Status |
|---|---|---|
| AO1 joker reorder at shop exits. Code plans and plays SwapJokersLeft moves, then re-picks the network's NextRound index. | `joker_order_layer.py:152-211`; `native.rs:310-354`; eval arm `V3AO1` hard-coded (`v3_eval.py:57`, `rust_scripted_shop.py:167`) | Retired in AGENTS.md (17a89aaf); the code still runs it. Arm B removes it. |

No other code path chooses a move: no auto cash-out, auto skip or auto blind select. Every other action is one engine action the network picked. The legacy shop rules are off under V3AO1, and the training rule layers are refused under v3.

## Restrictions (legal game moves the agent cannot make)

| Item | Effect | Where |
|---|---|---|
| D6 idle mask | Hand swaps, hand sorts and joker swaps masked in every phase | `table.rs:69-72, 300-310`; `balatro_wrappers.py:78, 345-351` |
| Moves missing from the table | Hand swaps listed only in hand play, joker swaps only in hand play and shop; jackdaw also allows them in packs, blind select and round eval | `table.rs:161-191`; `compat_env.py:167-178, 307-314` |
| No selling at round eval | Sell joker and sell consumable dropped at round eval (allowed in the real game) | `table.rs:195-197`; `compat_env.py:318-319` |
| Combo subsample to 218 | With 9+ cards in hand, legal plays, discards and targets beyond 218 per type are dropped at random | `table.rs:32, 76-84, 111-118` |
| Whole-table cap 2,304 | On overflow, non-play entries dropped at random (rare) | `table.rs:236-245` |
| Shop visit cap 30 | After 30 actions in one visit, only the exit stays legal | `table.rs:339-351`; `obscompat.rs:95-124` |
| max_steps 1000 | Game truncated at 1000 engine steps | recipe |
| Shop rows without refs | Legal shop or pack entries with no `shop_refs` row get logit -1e8 (overflow only) | `v3_policy.py:216` |

Engine defaults that follow from these: the hand is always re-sorted by rank after a draw (sorting is masked), so the
agent can neither order played cards nor choose Death's direction; and joker order is the order of purchase once AO
is gone.

## Advice, not a move: one for the owner to rule on

| Item | Effect | Where |
|---|---|---|
| Scored menus | Code computes score bounds for each play and a value for each discard, and the policy adds them to the PlayHand and Discard logits through learned weights (start 0.5, 0.5, 0). It never forces a move, and the network can learn to scale it down, but it is a hand-built lookahead prior. | `menus.rs`; `v3_policy.py` slot head; recipe `honest_menu`, `--discard-menu` |

## Not play

The Cerulean Bell filter and `bell_guard` mask only moves the engine would refuse. Aura gets one entry per card. The
reward, VecNormalize and the recorders only shape learning or count.
