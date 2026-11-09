# jackdaw Spectral fixes (M1-M6): facts before any pull request

Written 8 Nov 2026 by the spectral-fixes thread. The owner's brief asked for one upstream PR per Spectral bug (M1, M2,
M3, M5, M6 from `notes/research/spectral_cards.md` section 1), each after a council review. This note records what
the facts-first step found. **Result: every bug the PRs were meant to fix (M1, M2, M3, M5, and M4's target rule) is already fixed upstream,
run and confirmed on the Rust engine. M6 was never a bug. One tests-only PR was filed, for the M4 slot bug the owner
chose to keep (option a): https://github.com/TylerFlar/jackdaw-balatro/pull/45 (section 5).** The bugs still exist in the jackdaw this project pins (42404f6).

## 1. Upstream state

| Item | Fact | Evidence |
|---|---|---|
| Upstream branches | `main` = `cb8bb1b` (Release 0.2.3); `dev` = `06b1ada` (main + PR #44) | `git fetch upstream`, 8 Nov 2026 |
| Engine language | Rust since 0.2.0. The Python engine was deleted: `jackdaw.engine` keeps only the action types and the data JSON | `CHANGELOG.md` "[0.2.0] - 2026-10-23": "The Python engine is gone"; merge `b539372` "Merge branch 'port/rust-core': jackdaw 0.2.0", 23 Oct |
| Our pin | `42404f6`, upstream's last Python-engine commit on the mainline | `requirements.txt:9`; `notes/decisions/jackdaw_upgrade_facts.md` section 1 |
| Where PRs go | `dev`, not `main`. A required check (`pr-target`) fails any PR into `main` that isn't a release or a `hotfix/*` | `CONTRIBUTING.md` "Branches"; `.github/pull_request_template.md`; the owner's own PRs #39-#41 went to `dev` |
| PR rules | A fix to the engine comes with a regression test that cites the Lua lines. A change to the masks bumps `ACTION_VERSION`. A change that users see gets a CHANGELOG "Unreleased" line | `CONTRIBUTING.md` "A pull request" |

The brief said to base each branch on upstream `main` and file against `main`. Both instructions came from before
the Rust port. CONTRIBUTING sends PRs to `dev`. This made no difference in the end, because no PR was filed.

Between `main` and `dev`, only `crates/jackdaw-core/src/run.rs` differs (PR #44, snapshot sort ids). That file has no
Spectral code. The line numbers below are for `dev` (`06b1ada`), and they are the same on `main`.

## 2. Each bug on upstream `dev`

Vanilla line numbers are for 1.0.1o (`/tmp/balatro_src_1.0.1o/`, from Steam build 17459173's `Balatro.exe`).

### M1. Ectoplasm's hand-size cost grows: fixed upstream

- Vanilla, `card.lua:1494-1498`:
  `G.GAME.ecto_minus = G.GAME.ecto_minus or 1; G.hand:change_size(-G.GAME.ecto_minus); G.GAME.ecto_minus = G.GAME.ecto_minus + 1`.
- Wiki (https://balatrowiki.org/w/Ectoplasm, raw wikitext): "at the cost of X hand size, where X = 1 + each time
  Ectoplasm has been used in the current run. E.g. using Ectoplasm 3 times in the same run decreases hand size by a
  total of 6 (1+2+3)." History: "0.9.3L: Now increases handsize downside by 1 per Ectoplasm used in the run".
  **The code and the wiki agree.**
- Upstream: `crates/jackdaw-core/src/consumables/run.rs:182-186` reads `g.gs.ecto_minus`, calls
  `change_size(AreaId::Hand, -minus)`, then stores `minus + 1.0`.
- Upstream test: `tests/parity/test_consumables_rust.py:602` `test_ectoplasm_twice` (two uses: hand size −3,
  `ecto_minus` 3).
- Our pin (42404f6): still −1 on every use (`consumables.py:1136`, `game.py:2728`; probe 1 in
  `logs/spectral/probe_mismatches.txt`).

### M2. Ankh is refused at full joker slots: fixed upstream

- Vanilla, `card.lua:1581-1588` (`Card:check_use`): `if #G.jokers.cards >= G.jokers.config.card_limit then
  alert_no_space(self, G.jokers) return true end`. `G.FUNCS.use_card` aborts on it (`button_callbacks.lua:2163`).
- Wiki (https://balatrowiki.org/w/Ankh): "Ankh cannot be used if the player's Joker slots are all filled, and will
  show a "No Space!" message." **The code and the wiki agree** (the owner confirmed this page on 8 Nov).
- Upstream: `Game::check_use`, `crates/jackdaw-core/src/consumables.rs:300`. The executor refuses on it for a tray
  use (`action.rs:552`) and for a pack pick (`action.rs:523`). The mask asks the same gate:
  `mask.rs:265` (the tray) and `mask.rs:420` (a pack) call `consumable_usable(..., true)`, which ends in
  `legal.rs:254` `... && !(check_use && self.check_use(id))`. The mask and the executor share one gate, the design
  the brief asked for.
  Buy-and-use asks only `can_use_consumeable`, as vanilla does (`button_callbacks.lua:77-89`). The card is bought,
  then refused (`shop.rs:314-316`).
- Upstream tests: `test_consumables_rust.py:685` `test_ankh_with_full_slots_is_refused`, `:788`
  `test_buy_and_use_ankh_with_full_slots`; `tests/bot/test_error_table.py:729` ("Cannot use consumable 'Ankh':
  insufficient space").
- Our pin: offered by the mask, then destroys every joker but one and makes no copy (probe 2).

### M3. Ankh's copy of a Negative joker loses Negative: fixed upstream

- Vanilla, `card.lua:1444-1451`: `copy_card(chosen_joker, nil, nil, nil, chosen_joker.edition and
  chosen_joker.edition.negative)`, then `set_edition(nil, true)` if the copy is Negative.
- Wiki (Ankh): "There is only 1 exception: Negative is removed from the copy." **They agree.**
- Upstream: `consumables/run.rs:128-138` (`ankh_copy`), where `strip` is true when the chosen joker is Negative and
  is passed to `copy_card`.
- Upstream test: `test_consumables_rust.py:654` `test_ankh_copy_of_a_negative_joker_drops_the_edition`.
- Our pin: the copy stays Negative and the slot cap grows by one (probe 3).

### M5. Familiar, Grim, Incantation and Cryptid grow Hologram: fixed upstream

- Vanilla: `playing_card_joker_effects(new_cards)` at `card.lua:1217` (Cryptid) and `card.lua:1338` (the other
  three). `misc_functions.lua:1580-1584` sends `playing_card_added` to every joker.
- Wiki (https://balatrowiki.org/w/Hologram): "Familiar, Grim, Incantation, and Cryptid add cards to the deck and
  buff Hologram at the same time." **They agree.**
- Upstream: `consumables/hand.rs:221` (Cryptid) and `hand.rs:287` (`create_spectral_cards`) call
  `playing_card_joker_effects`.
- Upstream tests: `tests/parity/test_audit_sweep.py:262` `test_cryptid_grows_hologram` (X1.5 after two copies) and
  `:270` `test_familiar_grim_and_incantation_grow_hologram` (X1.75, X2.25, X3.25).
- Our pin: Hologram stays X1 (probes 6 and 7).

### M6. Immolate's pick order: not a bug, dropped

- Vanilla, `card.lua:1341-1344` sorts `temp_hand` by `playing_card`. Then `pseudoshuffle(temp_hand,
  pseudoseed('immolate'))` **sorts the list again by `sort_id`** before it shuffles
  (`functions/misc_functions.lua:209-211`: `if list[1] and list[1].sort_id then table.sort(list, function (a, b)
  return (a.sort_id or 1) < (b.sort_id or 2) end) end`). Playing cards have a `sort_id`, so the first sort has no
  effect. Only the `sort_id` order reaches the shuffle.
- Our pin: `PseudoRandom.shuffle` sorts by `sort_id` first as well (`engine/rng.py:467-471`). The order of the hand
  passed to it (`consumables.py:1053-1054`) therefore makes no difference. The research note's M6 missed this.
- Probe (pinned 42404f6, seeds `M6PROBE0`-`M6PROBE29`, not panel or pilot seeds, one core, a few seconds): each
  seed's first Small Blind hand, Immolate used on four copies of the state with the hand held as dealt, reversed,
  randomly permuted and sorted by `sort_id` descending. **30 of 30 seeds burned the same five cards in all four
  orders.** Script in the appendix; output:

  ```
  seed M6PROBE0: burned (sort_id, rank, suit) = [(12, 'Queen', 'Clubs'), (22, 'Ace', 'Diamonds'), (33, '8', 'Hearts'), (36, 'Jack', 'Hearts'), (37, 'King', 'Hearts')]
  seed M6PROBE1: burned (sort_id, rank, suit) = [(61, '6', 'Clubs'), (70, '2', 'Diamonds'), (72, '4', 'Diamonds'), (85, '4', 'Hearts'), (89, '8', 'Hearts')]
  30 seeds identical across 4 hand orders, 0 differ
  ```
- Upstream does the same: `consumables/hand.rs:105-110` sorts by sort id, then shuffles with seed `immolate`.
  Whether a given `sort_id` matches vanilla's on the same seed is a separate question, and upstream's RNG oracles
  test that (`tests/fixtures/rng_luajit*.json`). This note did not.

### Hex: no change needed

- Wiki (https://balatrowiki.org/w/Hex): "adds Polychrome to one of the currently held Jokers at random, then
  destroys all other held Jokers"; "Hex cannot destroy Eternal Jokers"; "Hex will not apply to any Joker that
  already has an edition (including Negative). It also cannot be used if all Jokers already have an edition".
- Vanilla `card.lua:1467-1493` and upstream `consumables/run.rs:158-180` both do this: a random joker from the
  editionless list gets Polychrome, and every other non-Eternal joker is removed. The upstream test is
  `test_consumables_rust.py` `test_hex_spares_eternal_jokers`.
- Our pin's Hex differs from vanilla only in M4 (below).
- (The Hex wiki page's Strategy section speaks of a "1 in 4 chance". That describes The Wheel of Fortune and looks
  like an error on the wiki. Nothing here depends on it.)

### M4. Debuffed jokers: confirmed by the owner (8 Nov), already fixed upstream, slot bug mirrored upstream

The owner's update of 8 Nov (relayed by the parent thread) put M4 in scope, after reading the Ectoplasm wiki. It
also asked for a council view on three options for the slot bug: (a) mirror vanilla, (b) grant and remove the slot
consistently, (c) target rule only. The facts below make all three moot for upstream.

- Vanilla's candidate lists (`card.lua:4209-4224`, `eligible_strength_jokers` for The Wheel of Fortune and
  `eligible_editionless_jokers` for Ectoplasm and Hex) test only `v.ability.set == 'Joker' and (not v.edition)`,
  with no debuff test.
- Wiki (Ectoplasm, Strategy): "If Ectoplasm take effect upon a debuffed Joker (Perishable Joker after five rounds),
  the Joker slot will not increase, and selling it will result in permanent Joker slot loss, which is likely to be a
  bug." The Hex, Ankh and Wheel of Fortune pages say nothing about debuffed jokers.
- **Target rule upstream:** `editionless_jokers` (`consumables.rs:305-319`) keeps debuffed jokers ("debuffed or
  not") and serves The Wheel of Fortune, Ectoplasm and Hex. Run on the 0.2.2 wheel with one debuffed editionless
  joker: Hex, Ectoplasm and The Wheel of Fortune are all offered and `check` passes (`probe_m4_targets_rust022.py`).
  Upstream tests: `test_audit_debuffed_jokers.py:33` `test_hex_targets_a_debuffed_joker`,
  `test_consumables_rust.py:970` `test_ectoplasm_on_a_debuffed_joker_adds_no_slot`, `:981`
  `test_ankh_copies_a_debuffed_joker`.
- **The slot in vanilla 1.0.1o** (the parent's trace, checked line by line):
  - `Card:set_edition` adds the Negative slot only `if self.added_to_deck` (`card.lua:405-415`).
  - `set_debuff(true)` on a joker calls `remove_from_deck(true)` (`card.lua:526-538`), which clears
    `added_to_deck`. Ectoplasm on a debuffed joker therefore adds no slot.
  - Refinement: `remove_from_deck(true)` sets `queue_negative_removal` only if the joker is *already* Negative when
    it is debuffed (`card.lua:687-689`). Ectoplasm's joker becomes Negative after its debuff, so the flag starts unset.
  - When the debuff lifts (`Blind:debuff_card` → `set_debuff(false)`, `blind.lua:651`, for example when a blind
    ends, `blind.lua:400-411`), `add_to_deck(true)` sets `added_to_deck` but adds no slot, because it takes the
    `from_debuff` branch (`card.lua:630-633`). A later sale runs `remove_from_deck()` (not from a debuff), which
    subtracts 1 (`card.lua:687-695`). **Net: one slot lost for good.** This is the wiki's "permanent Joker slot loss".
  - A spent Perishable never loses its debuff. Sold while debuffed, `remove_from_deck` returns at once
    (`added_to_deck` is false), and `Card:remove` subtracts only if `queue_negative_removal` is set
    (`card.lua:4733-4738`), which it is not. **Net: 0** by the code. The wiki's Perishable example says it loses a
    slot. I found no code path for that in 1.0.1o (a save and reload was not checked), so treat the wiki's Perishable
    wording as unconfirmed.
- **Upstream already mirrors this exactly (option a).** `Game::set_debuff_at`, `add_to_deck`, `remove_from_deck_card`
  and `remove_card` (`crates/jackdaw-core/src/cards.rs:42-232`) port every guard above, including
  `queue_negative_removal`. Run on the 0.2.2 wheel (`probe_m4_slot_rust022.py`, seed `SPECFIX7`):

  ```
  == A: debuff lifts, then sold ==
  start slots 5 | j_joker edition=None debuff=True
  Ectoplasm offered: True
  after Ectoplasm: slots 5 | j_joker edition=negative debuff=True | queue_negative_removal None
  after the blind ends: phase round_eval slots 5 | j_joker edition=negative debuff=False
  after selling it: slots 4 jokers 0 (net -1)

  == B: spent Perishable, sold while debuffed ==
  start slots 5 | j_joker edition=None debuff=True
  Ectoplasm offered: True
  after Ectoplasm: slots 5 | j_joker edition=negative debuff=True | queue_negative_removal None
  after selling it: slots 5 jokers 0 (net +0)
  ```

  The debuff in both cases is written into the snapshot as `set_debuff(true)` leaves it (`debuff` true,
  `added_to_deck` false), the same way upstream's own tests do. In case A the engine lifts it when the blind ends.
- **The three options, for upstream:** (a) is what upstream ships today, with a test. (c), the target rule without
  touching the slot handling, is also already there. (b) would deliberately break from vanilla, against
  CONTRIBUTING's "Engine changes follow the game". At most it could become an issue that describes the vanilla bug.
  None of them needs a PR.
- Our pin (42404f6) skips debuffed jokers (`consumables.py:457, 1130, 1148`; probe 5). On White Stake a joker is
  debuffed only under the Ante 8 boss Crimson Heart, so this is rare for our agents.

## 3. Verification

- **Run on the Rust engine.** The cached release wheel `~/.cache/jdrust/wheel/jackdaw-0.2.2-...whl` (built 31 Oct
  for the Rust speed study) went into a scratch venv (`/tmp/spectral_fix_probe/venv022`). Nothing was compiled.
  The probes ran on one core with `nice`, in seconds. Seeds `SPECFIX1`-`SPECFIX8` are not panel or pilot seeds.
  `probe_rust022.py` reruns the original probes 1, 2, 3, 6 and 7:

  ```
  == M1. Ectoplasm three times (vanilla 8 -> 7 -> 5 -> 2) ==
  start {'hand_size': 8, 'joker_slots': 5, 'ecto_minus': 1}
  use 1 {'hand_size': 7, 'joker_slots': 6, 'ecto_minus': 2}
  use 2 {'hand_size': 5, 'joker_slots': 7, 'ecto_minus': 3}
  use 3 {'hand_size': 2, 'joker_slots': 8, 'ecto_minus': 4}

  == M2. Ankh with 5/5 jokers (vanilla refuses: card.lua:1581-1588) ==
  jokers 5 slots {'joker_slots': 5}
  Ankh in legal_actions: False
  check(UseConsumable 0): the consumable can't be used now
  control, 4/5 jokers: offered True check None

  == M3. Ankh, the only joker Negative (vanilla strips Negative from the copy) ==
  before {'joker_slots': 6} [('j_joker', 'negative')]
  after  {'joker_slots': 6} [('j_joker', 'negative'), ('j_joker', None)]

  == M5. Hologram with Familiar, then Cryptid (vanilla: +X0.25 per card added) ==
  Familiar: cards 52 -> 54 hologram x_mult 1.75
  Cryptid (targets (0,) ): cards -> 56 hologram x_mult 2.25
  ```

  Every result matches vanilla 1.0.1o and the wiki. On our pin the same cases give 8 → 7 → 6 → 5, Ankh offered at
  5/5 with four jokers lost and no copy, two Negative jokers with the cap at 7, and Hologram at X1.
- **From 0.2.2 to `dev`:** between `v0.2.2` and `upstream/dev`, the Spectral, legality, action, mask and card files
  changed only by accessor renames (`.jokers` → `.jokers()`, the owner's speed PRs) and a faster
  `consumable_usable`. That function asks the same `check_use` (`legal.rs:254, 269-285`). So the 0.2.2 results carry
  over to `dev` by reading. `dev` itself was not run: building it needs a Rust compile, and the box was at the
  6-worker cap (six `board_sell.py` workers of the shop03 thread).
- The `legal_actions()` check covers the engine's legality. The Gym mask (`mask.rs:265, 420`) goes through the same
  `consumable_usable` by reading. It was not run separately.
- The wiki text is quoted from the pages' raw wikitext (`?action=raw`), fetched 8 Nov 2026.
- I did not rerun the original probes against 42404f6. Their output (`logs/spectral/probe_mismatches.txt`) still
  stands for the pin.

## 4. What this means for the project

- **Upstream:** no fix to file for M1-M6. A PR would need a Python engine to patch, and upstream deleted it.
  The one PR filed (#45) only adds tests that pin the vanilla slot bug the owner chose to keep.
- **Our agents:** they train on 42404f6, which still has M1, M2, M3, M4 and M5. Today this has no effect: shop C
  never opens a Spectral pack, and the own-shop networks that open one pick blind. If an agent ever learns to use
  Spectrals on the pin, M1 and M3 are loophole risks (cheap joker slots), M2 is a trap and M4 matters only under
  Crimson Heart. Two routes exist: port to
  the Rust jackdaw, which fixes all of them (deferred on 1 Nov, `notes/decisions/advisor/rust_port_decision.md`), or
  carry a patched 42404f6 in the owner's fork. Either route changes the pinned simulator, so the owner decides.

## 5. Council and PRs

**M1, M2, M3, M5, M6: no council and no PR.** The council's rounds were meant to judge a diff, a test and a PR
text. No fix exists to review, because upstream's code already does what each planned PR would have done.

**M4 slot bug: one tests-only PR.**

The owner's decision (8 Nov, relayed by the parent thread) was option (a): copy the game's bug exactly, with vanilla's
bookkeeping, and say so in the PR. Upstream already does this (section 2, M4). So the PR changes no engine
behaviour. It adds regression tests for the whole lifecycle and a doc comment on `Card::set_edition` saying the bug
is kept on purpose.

- Branch `fix/ecto-debuffed-negative-slot`, from upstream `dev` 06b1ada, in the worktree
  `~/personal_projects/jackdaw-wt/ecto-debuff-slot`. It touches two files: `tests/parity/test_audit_debuffed_jokers.py`
  (three tests) and `crates/jackdaw-core/src/card.rs` (the comment).
- The tests:
  - `test_ectoplasm_on_a_debuffed_joker_costs_a_slot_once_sold`: Crimson Heart debuffs the joker, Ectoplasm adds no
    slot, the defeat lifts the debuff, and the sale leaves one slot fewer.
  - `test_ectoplasm_on_a_perished_joker_adds_no_slot`: perished first, then Ectoplasm. No slot is added and the
    sale takes none.
  - `test_ectoplasm_then_perishing_costs_a_slot_once_sold`: Ectoplasm during the debuff, the debuff lifts, the joker
    perishes a round later (queued removal), and the sale leaves one slot fewer.
- Strict test-first was not possible, because the engine already behaves this way. A mutation check stood in for
  it: each run broke one vanilla guard, rebuilt, and recorded which tests failed.

  | Mutation | Tests that fail |
  |---|---|
  | (a) `set_edition` ignores `added_to_deck` | all three new tests + upstream's adds-no-slot test |
  | (b) `add_to_deck(from_debuff)` grants the slot | the two lift-then-lose tests |
  | (c) the sale skips the subtraction | the lift-then-sell test |
  | (d) `Card:remove` ignores the queued removal | perish-later + upstream's perished-Juggler test |

  With the engine restored, all of them pass.
- Checks on the final tree:
  - upstream's full Python suite: 2,318 passed, 15 deselected (debug build, Python 3.14);
  - ruff check and format: clean;
  - `cargo fmt --check`: clean;
  - clippy and `cargo test`: clippy `-D warnings` clean; `cargo test` 140 passed, 1 ignored, 0 failed.
- Real-game evidence:
  - the Balatro Wiki, Ectoplasm, Strategy section;
  - the r/balatro post by u/timlil (screenshots from the owner; no URL found). Its 6/6 screenshot does not separate
    the two readings on its own, because 5 base slots + 1 Negative also reads 6/6, so the PR cites it as a report.

**Council round 1** (22:04-22:08 SGT). Both GPT-6.1-Sol (high) and Claude Opus 5.5 (high) said **OBJECT**. Brief:
`/tmp/spectral_fix_probe/council_brief_r1.md`; answers: `council_r1_sol.md` and `council_r1_opus.md` beside it.
Every objection was checked against the Lua and the code, then accepted:

1. The draft claimed each test fails under either mutation (both reviewers). Wrong: the perished-first test can't
   fail under (b). Replaced by the measured table above.
2. The Checks boxes were ticked before the checks ran (both). They are now ticked only from real results.
3. "Guard by guard" was too broad (both). The engine's `set_edition` tests `!had_edition`, where the Lua's
   `if not self.edition` is always true after `self.edition = nil` (`card.lua:388, 406`). Ectoplasm's editionless
   pool never reaches the difference. The wording is now scoped to this path. The difference itself (Negative added
   to a card that already has an edition) is a possible separate report, not filed.
4. The screenshot's "would read 6/7" was unsupported (both). Cut.
5. The Perishable claim was too broad (Opus). Ectoplasm during a boss's debuff, then the lift, then perishing (which
   queues the removal, `card.lua:687-689`), then a sale gives net −1. Added as the third test. It needs tally 2,
   because the perish tick runs in `end_round` before the defeat lifts the debuff.
6. A citation was off: `card.lua:686-697` should be `687-697` (Opus). Fixed.
7. "Engine-driven" over-claimed, because the setup uses debug add and set (Sol). Reworded.

**Council round 2** (22:40-22:50 SGT). Both said **AGREE**, with no open objection. Brief: `council_brief_r2.md`;
answers: `council_r2_sol.md` and `council_r2_opus.md`. Both made filing conditional on every final check passing.
Opus's two optional wording points went into the PR: the slot comes off when the joker leaves (sold or destroyed),
and "nothing covered the loss in step 4". One further fix of mine: a sale also dissolves the joker
(`card.lua:1609`).

PR: **https://github.com/TylerFlar/jackdaw-balatro/pull/45** (filed 8 Nov 2026, about 23:10 SGT, from
`garfield-oo7:fix/ecto-debuffed-negative-slot` into `dev`, commit `3717d24`; linked to this thread).

## 6. Review of this note

The advisor tool (Claude Fable) reviewed the finding before the report, 8 Nov 2026, about 21:50 SGT. It agreed:
nothing to file, no council needed. It suggested running the Rust engine from a prebuilt wheel if one existed
(done, section 3) and correcting an unverified CI claim (removed). The M4 slot facts were added after that review,
on the owner's update. I checked them against the Lua and the 0.2.2 run in section 2.

## 7. Review rules from 9 Nov 2026 (owner)

- **No Fable sub-agents** (owner, 9 Nov; `~/.claude/AGENTS.md`, "No Fable sub-agents"). Fable is used only through
  the built-in advisor tool. Independent reviews were moved to Opus 5.5.
- **The council is now one reviewer, GPT-6.1-Sol** (owner, 9 Nov, about 18:20 SGT, relayed by the Rust port
  coordinator): "message everything that is using the council method currently to just switch over to the sol 6,1
  for the code review and not use opus anymore". For any further review round on this Spectral work or PR #45:
  - Call T3 `delegate_task` with provider `codex`, model `gpt-6.1-sol`, `reasoningEffort` high and `serviceTier`
    priority. The reviewer is read-only.
  - Each round is a new task with a distinct `clientRequestId` and carries the earlier findings.
  - No Opus 5.5 reviewer. The Opus rounds already done (section 5) stay on the record.
  - Pass rule: Sol says AGREE with no open objection. After at most 3 rounds, the question goes to the owner.
  - Check every Sol claim against the code. The built-in advisor tool is still allowed.

## Appendix: probe scripts

The probe scripts live in `/tmp/spectral_fix_probe/` (`probe_m6_immolate.py` for the pin;
`probe_rust022.py`, `probe_m4_targets_rust022.py` and `probe_m4_slot_rust022.py` for the 0.2.2 wheel, outputs
`*.txt` beside them). The brief allowed committing only this note and the research note, so the scripts stay
outside the repository and `/tmp` may lose them. Sections 2 and 3 quote their outputs. The M6 script,
run from the repository root with `.balatro/bin/python -I /tmp/spectral_fix_probe/probe_m6_immolate.py`, follows:

```python
import copy
import random

from jackdaw.engine.actions import SelectBlind, UseConsumable
from jackdaw.engine.card_factory import create_consumable
from jackdaw.engine.game import step
from jackdaw.engine.run_init import initialize_run


def burned(gs):
    before = {id(c): (c.sort_id, c.base.rank.value, c.base.suit.value) for c in gs["hand"]}
    gs["consumables"] = [create_consumable("c_immolate")]
    step(gs, UseConsumable(card_index=0))
    left = {id(c) for c in gs["hand"]} | {id(c) for c in gs["deck"]}
    return sorted(v for k, v in before.items() if k not in left)


same = differ = 0
for s in range(30):
    gs = initialize_run("b_red", 1, f"M6PROBE{s}")
    step(gs, SelectBlind())
    orders = {"as held": None, "reversed": "rev", "random": "rnd", "by sort_id desc": "sid"}
    results = {}
    for name, how in orders.items():
        g = copy.deepcopy(gs)
        if how == "rev":
            g["hand"].reverse()
        elif how == "rnd":
            random.Random(s).shuffle(g["hand"])
        elif how == "sid":
            g["hand"].sort(key=lambda c: -c.sort_id)
        results[name] = burned(g)
    if len({tuple(map(tuple, r)) for r in results.values()}) == 1:
        same += 1
    else:
        differ += 1
        print("DIFFER", s, results)
    if s < 2:
        print(f"seed M6PROBE{s}: burned (sort_id, rank, suit) =", results["as held"])
print(f"{same} seeds identical across 4 hand orders, {differ} differ")
```
