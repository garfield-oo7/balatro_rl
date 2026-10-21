# run10 discard menu: bit-identical speed-up plan (advisor, 21 Oct 2026)

Scope: `compute_discard_menu` (scripts/discard_menu.py) may get faster only if every state gives the
same `menu_discard` and `menu_discard_ratio` bytes, the same `rng.choice` calls in the same order, and a
bit-identical short training run. Anything else is an amendment. Measurements: single-process
micro-benchmarks on the loaded Linux box, random-play states with no jokers; the prototype's 142 ms came
from run07_s1's play, with jokers.

## 1. Profile

A firing state (discard left, no play clears): 8-card hand, 2 to 6 keep-sets (mean 3.7), 6 draws each,
about 22 drawn hands, about 5 structural combos each, about 110 `score_hand` calls.

Per drawn hand (`best_low`): one `Scorer` construction, which pickles cards, hand levels, blind, jokers,
the game rng and consumables (230 µs), `structural_combos` (130 µs), `rng.choice` (90 µs). Per combo:
`pickle.loads` of the whole blob (160 to 250 µs: the 8 cards 90 to 160, `HandLevels` 40 to 70, blind
10, rng 6) and `score_hand` (about 210 µs, half of it `evaluate_hand`).

Shares: thaw 40%, `score_hand` 40%, freeze 9%, combos 5%, draws 4%. Pickle rebuilds every Enum member
by value, about 36 per thaw (suit, rank, original rank per card, 12 `HandType` keys).

Repeats: across 13 firing states no drawn hand and no (played, held) pair occurred twice, so an exact
memo within a call hits nothing; a played-cards-only key repeats (40%) but is exact only when nothing
reads held cards. Across calls states never repeat: idle actions are masked, one call per observation.

## 2. Options, ranked

1. **Exact bundle (do this).** (a) Register by-name pickling for `Suit`, `Rank`, `HandType` with
   `copyreg` (`getattr(cls, name)`): unpickling returns the same singleton members, 31 to 18 µs per 24
   members measured, about 12% of a thaw. Process-wide, so it also speeds the honest hand summary.
   (b) Freeze with `None` in place of the game rng when scoring bounds: the stand-in replaces it, so
   the thawed rng is never read; 4% of a thaw and of the freeze. (c) Freeze the state part (levels,
   blind, jokers, consumables) once per call and only the cards per draw: half the freeze cost.
   (d) `best_low` reads only the low bound, but `bounds` runs a second, high pass whenever the low pass
   rolled (Lucky cards, Misprint, Bloodstone, Space Joker): add a low-only method, up to 2x on those
   states. It lowers `pure_score.roll_counts`, which only `nopeek_check.py` reads; scope it to
   `best_low`. Expected gain of the bundle: 10 to 15% of the feature. Value risk: none, given the
   fixture check. `_freeze` must still consume a NOPEEK seed in "independent" mode.
2. **Clone cards instead of unpickling them.** A hand-written clone (`copy.copy` plus fresh
   `ability`, `edition` dicts and `base`) for the cards, pickle kept for the rest, cuts a thaw from
   about 160 to about 60 µs: 25 to 30% of the feature. Risk: medium; exact only if the clone copies
   every field `score_hand` writes (pure_score's docstring: `set_ability`, `ability["perma_bonus"]`,
   `vampired`, `lucky_trigger`; add `base.times_played`) and shares no mutable object. Proof: the
   fixture, the guard (`BALATRO_SCORE_GUARD=1` catches a shared sub-object), and a field-by-field
   comparison of the clone against a pickle-thawed copy on every fixture card.
3. **Reuse thawed cards across combos when the joker list is empty and no card is enhanced, edited,
   sealed, debuffed or face down.** Up to 50% on such states, but a whitelist argument, and the gain
   fades as the agent buys jokers, where the feature matters. Only if 1 and 2 fall short, and then
   with a fixture-wide check that the thawed cards are unchanged after every `score_hand`.
4. **Helpers off the lockstep path.** One firing worker holds the other seven. A per-worker helper
   pool scoring keep-sets in parallel is exact if the parent pre-draws every `idx` (the rng stream
   stays) and ships the blob: 3 to 4x on the tail, but 8 x k more processes on a box with 3 GB free.
   Not for run10 on this box.
5. **Rejected.** Exact memo and cross-call cache (no repeats; the key would need the full view),
   vectorising the loops (12% of the time, and the `rng.choice` sequence must stay call for call),
   fewer draws or closed-form scoring (amendments). Ceiling: `score_hand` alone is 110 x 210 µs, so
   exact changes cannot halve the feature, about 1.5x on lockstep throughput.

## 3. Verification protocol (all must pass before a seed uses the change)

1. **Fixture, recorded on the current code before any edit** (commit c5065e7, what seeds 1 and 2
   run): about 300 states, the test's `_walk_hand_states` on seeds 11 to 40 plus run07_s1 greedy on
   panel seeds 100000 to 100004 for joker states. Per state: pickle of the raw state and phase, the
   action table as (type, card_target) for 640 slots, `menu_discard`, `menu_discard_ratio`,
   `hand_summary`, `menu`, `menu_high` as bytes, each keep-set's `idx` array, the git hash. Commit it.
2. **Replay equality**: for every state, `new.tobytes() == old.tobytes()` for all five arrays
   (bitwise, so a -0.0 shows), identical `idx` arrays, under `BALATRO_SCORE_GUARD=1`, in both rng modes.
3. **Training equivalence**: old and new code at the same seed, `train_ppo_baseline.py --timesteps
   16384 --n-envs 2 --seed 7 --discard-menu --discard-draws 6 --actions 640 --seed-in-prefix --subproc
   --torch-threads 1` (the MacBook, or 2 envs here); every policy tensor `torch.equal`, monitor rows
   equal. 32,768 steps if time allows. Precedent: entry 29.
4. `pytest -q` (test_run10_recipe, test_pure_score's golden walk, test_honest_view).
5. The before and after time on the fixture, same process, is the measured gain.

## 4. Build order and seeds

Record the fixture first. Then 1a, measure; 1b, 1c, 1d, measure; protocol; deploy. Option 2 only
afterwards, with its own protocol pass. Build in a git worktree and merge into
the working tree only after the protocol passes: the lane guards start seeds 3, 4 and 5 from whatever
is on disk at that moment. Seeds 1 and 2 are safe from disk edits (every project module they use was
imported at the first reset) and must not be restarted. Each seed's launch row in `run09_campaign.tsv`
records its commit; a dated row classes the change as bit-identical, with the fixture count and the
equivalence run. Operational, not code: the three `board_matched` workers at 100% CPU lengthen every
firing tail now.
