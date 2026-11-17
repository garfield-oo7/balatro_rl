# Council freeze check: jackdaw Rust porting plan v4 (reviewer "Opus", Claude Opus 5.5)

9 Nov 2026. Brief: `notes/decisions/advisor/council_brief_freeze.md`. Plan: `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md`
v4 (cited as "plan:<line>", 580 lines), read against v3 with `git diff e822d3e`. Read-only. I wrote only this file and
committed nothing. I ran no probes. I did read source: the project's `scripts/pure_score.py`, 42404f6's
`engine/{scoring,jokers,hand_levels,game}.py` in `py-42404f6`, and upstream `crates/jackdaw-core/src/{round,flow}.rs`
via `git show upstream/dev:`. I did **not** read `council_freeze_sol.md`, so this review does not lean on Sol's.
The built-in advisor tool (Fable) was consulted once and is credited below.

## Verdict

**AGREE (freeze v4), with one erratum to my own round-3 edit.** The coordinator should apply it at freeze as a text
correction. It is not an owner question. All eight round-3 edits are applied as asked. The erratum is a defect in the
wording I gave for Opus r3-4. The author applied that wording faithfully. My "explicit allowlist" for `BoardSequence`'s
carried set is narrower than what Python's `BoardSequence` actually carries. The header rule (plan:18-20, "same answer on
the same state") already settles the fix: carry exactly what Python carried. So this is not a design choice for the
owner. If the text is left unchanged, Stage 0 (x) and item 8's bit-equal gate still fail closed. The resulting mismatch
is then a plan-text error to correct, not an owner question.

## 1. Per-item table

| Edit | Status | Where in v4 | Note |
|---|---|---|---|
| Sol r3-1: no encoder "wrong feature value" class | APPLIED | plan:329-338 (two outcomes only: exempt by an admitted rule fix or Aura; otherwise rebuilt to 42404f6's value even if the old value was wrong, or an owner amendment per field); overview plan:54-55, 69; section 14 rows plan:527, 533 | Sol's exact sentence is carried over. The field-by-field evidence and full observation gates are kept (plan:336-337). No "wrong-value" permission survives anywhere (grep). |
| Sol r3-2: bounds parity on every returned field | APPLIED | plan:208-222 ("Parity holds for every field `Scorer.bounds` returns ... whether or not a current caller reads it"; the `normal` 8 Lucky fixture; local compatibility routes in scope) | The consumer-conditioned clause is gone (grep "consumer": no hits outside section 15). Stage 0 (i) at plan:157 already gates "totals **and** `dollars`" at `normal` 8. |
| Opus r3-1: Bull/Bootstraps `dollar_buffer` named; gate on boards a fix changes; Lucky text | APPLIED | plan:117-125 (pre-named candidate, sources, Bull + Gold-seal reproducer, gate defined, "the same pattern applies to every admitted fix"); plan:234-235 (money reader); plan:213-222 (Lucky with Bull or Bootstraps at three Oops! All 6s is a predicted owner question, with its count) | I checked the citation v4 added: 42404f6 `jokers.py:1078-1081` is `_bull`, reading `ctx.game.money` (correct). |
| Opus r3-2: withdraw encoder class (ii) | APPLIED | as Sol r3-1; plan:533 records the withdrawal | |
| Opus r3-3: scripted players' copy mode; process-wide `NOPEEK` counter; Stage 2 call-for-call test | APPLIED | plan:185-200 | All three consumption points, `set_rng_mode(mode, base)`, `nopeek_check`'s base-less start at 0, and `seed_base + k` as the special case are present. |
| Opus r3-4: `BoardSequence` targets, carried allowlist, per-key RNG, item 6 | APPLIED (as I worded it), **but my wording was wrong in one place: see the erratum** | plan:286-293 (item 3), 300-303 (item 6), 309-315 (item 8) | Target resets, item 6's "every `end_of_round` handler", and the per-key RNG comparison with restored streams are all correct. |
| Opus r3-5: `_passives` Eternal, held, debuffed/added | APPLIED | plan:258-269 | Eternal stripped on the throwaway only; the held joker sold in place, never a second copy; debuffed and `added_to_deck` cases measured and treated as mismatches, not as an "engine refusal". |
| Opus r3-6: helpers copied, seams patch the copy, target-info gate | APPLIED | plan:357-366 | `_card_actions`, `_cached_card_actions` and the numpy `_subsample` are copied; both seams patch the copy's globals; the forced-card set matches; Stage 1 compares `consumable_target_info`. |

## 2. Anything else that changes the design or weakens a gate

Nothing in the diff weakens a gate or changes the design beyond the eight edits. The section 15 rows (plan:557-563)
match the text. The header, the rule paragraph and the owner decisions are unchanged. One real problem remains. It comes
from my own r3-4 wording:

### Erratum (Opus r3-4, plan:287-288): the carried allowlist must be Python's carried state

*Line.* plan:287-289: "**The carried set is an explicit allowlist: playing cards by `sort_id`, joker dicts, and
Python's `SEQ` streams.** Before every hand the re-edit sets every other field from the frozen view".

*Why it is wrong.* Python's `BoardSequence.__init__` (`scripts/pure_score.py:288-300`) pickles and keeps more than that.
It carries the cards, `hand_levels`, the blind, the jokers, the consumables and the `SEQ` rng. It also carries a
`state` dict (`hand_size`, `dollars`, `probabilities`, `round_resets`, `current_round`, `pool_flags`, `used_jokers`,
slots, rental, inflation, discount) and `hands_this_round`. `_game_state` (`:303-307`) feeds that dict and
`hands_this_round` (as `current_round_hands_played`) into every hand. Only the remaining fields come from the frozen
`self.gs`. Two of the omitted fields change scores across hands:
- **Hand levels.** 42404f6's `score_hand` mutates them: `hand_levels.record_play` (`engine/scoring.py:229, 522`)
  increments `played` and `played_this_round` (`hand_levels.py:90`), and Space Joker's `level_up` applies at `:671-673`.
  Supernova, Card Sharp (`jokers.py:653-656`) and Space Joker's later hands read them. Python's sequence never resets
  `played_this_round`; that reset lives at round start (`hand_levels.py:93-95`, `run_init.py:419`), and the sequence never
  calls it. Rust resets it in `new_round_body` (`crates/jackdaw-core/src/flow.rs:95-97`). If the Rust sequence passes
  through that path, it is one more Rust round-transition effect to undo.
- **`current_round_hands_played`** (DNA and other "first hand of round" readers) and `hand_size` / `probabilities`,
  which items 4, 5 and 7 and the round end change, are also carried state.

Resetting these "from the frozen view" before every hand, as v4 now says, would give a different answer from Python.
The ordering is also loose: the item-3 reset must not overwrite what items 4, 5 and 7 set.

*Text correction for the coordinator.* Replace the allowlist sentence with: "**The carried set is exactly what
Python's `BoardSequence` carries** (`pure_score.py:288-307`): playing cards by `sort_id`; `hand_levels` including
`played` and `played_this_round` (never reset within the sequence); the blind copy; joker dicts; consumables; Python's
`SEQ` streams; the `state` fields (`hand_size`, `dollars`, `probabilities`, `round_resets`, `current_round`,
`pool_flags`, `used_jokers`, slots, rental, inflation, discount); and the hands-played-this-round counter. Before every
hand the re-edit sets every other field from the frozen view, and it runs before items 4, 5 and 7's edits. Any Rust
round-transition reset of a carried field (for example `flow.rs:95-97`) is undone and listed with its source line, as
in item 8." The target resets, the `played_this_ante`, temporary hand size and card-flag resets in item 3, and items 6
and 8 stay as written.

This adds no design and no owner question: it is the header rule applied to item 3. If it is not applied, the existing
bit-equal gates (item 8, Stage 0 (x), Stage 3) block, and the coordinator corrects the text then.

### Non-blocking note (no gate weakened)

The stage table rows (plan:157-159) do not list the tests that section 3 now assigns to them:
- Stage 0 (i): the Bull + Gold-seal reproducer and the Lucky with Bull or Bootstraps case;
- Stage 0 (iii): the Eternal, held and `added_to_deck` cases;
- Stage 0 (x): the target resets;
- Stage 1: `consumable_target_info`;
- Stage 2: the `NOPEEK` call-for-call test.

Section 3 states each as a gate of that stage, so it is binding. A one-line cross-reference per row would stop a stage
runner from missing one. This is not an objection.

## 3. Verdict

**AGREE: freeze v4**, with the erratum above applied as a text correction under the header rule. I raise no objection
for the owner.

Advisor: the built-in advisor tool (Fable) agreed with the AGREE-with-erratum framing. It suggested checking the Rust
`played_this_round` reset and v4's Bull citation. I verified both myself (`flow.rs:95-97`; 42404f6 `jokers.py:1078-1081`).
