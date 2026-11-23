F3(a-b): PASS

# Round 31 Stage F: F3(a-b), source inspection, live predicates and the one-third count

Written 24 Nov 2026 by a read-only Stage F agent (Opus 5.5, high) from `round31/f3ab_brief.md`. Worktree head
c236e8c12. No code, test, list or pin was edited, nothing was committed, no game was played and no LD action ran.
Diagnostics ran with `nice -n 10 taskset -c 0-1`. Scratch files are in `/tmp/round31_f3ab/`.

## Result

- **Every named class is PASS.** For each one, the honest route keeps the scoring inputs the class reads, and the
  high edits (or, on a static board, the preview itself) bound the same hand's total.
- **The F3(a-b) exclusion union is empty: 0 of the 415 limit.** `ld_rule.EXCLUDED_JOKERS` stays empty. No amendment
  is needed.
- **The Hook is a planned exclusion: 12 terminal triggers**, none at the Ante 8 Boss (counted below).
- This note covers F3(a-b) only. F3(c), the shadow acceptance on real decision states, is still open. The argument
  below is a source argument. F6 still has to show it holds on real decision-time boards.

## Sources

- **Engine.** jackdaw tag `v0.2.3` (tag object ec7a49f86, commit cb8bb1be5), `crates/jackdaw-core/src/`, written `jd/`
  below. I extracted it with `git archive v0.2.3` from `~/personal_projects/jackdaw-wt/score-api-023` into
  `/tmp/round31_f3ab/jd023/`. The production wheel is the official 0.2.3 wheel (`api_available() == False`). I assume
  that wheel was built from this tag. `plan_facts_code.md` found that the score-API build differs from v0.2.3 only at
  the chance call sites.
- **Python.** `scripts/ld_rule.py`, `scripts/rust_score.py`, `scripts/lhf_rule.py`, `scripts/lookahead_hand_rule.py`,
  `scripts/rust_baselines.py`, `scripts/public_view.py`, all at c236e8c12.
- **Venv.** The brief names `.venvs/py-rust023` under the home. That folder does not exist on this Linux box. I used
  `~/.cache/jdvenvs/py-rust023`, the venv the build used (jackdaw 0.2.3, `rust_score.api_available()` False).

## How U is built: two boards

### Static route (U = LH's own preview)

`ld_rule.bound` returns `best_score` when `rust_score.is_static_deterministic(v)` holds (`ld_rule.py:150-151`).

1. **U is the total of c.** At a candidate, every option is valued 0. The play wins the tie:
   `max(acts, key=lambda kv: (kv[1], kv[0][0] == "play"))` (`lookahead_hand_rule.py:392`, `lhf_rule.py:714`). So
   `out = offered_play[best]` (`lookahead_hand_rule.py:393`; `lhf_rule.py:715`) and `c = table[out].card_target`
   is `best`. `best_score` is `s` from `honest_best_play` on that same `best` (`lookahead_hand_rule.py:385-386`;
   `lhf_rule.py:704`, stored at `:799`).
2. **The board.** For the 1,238 LH v2 rows it is `player_view_v2(d)` (`lookahead_hand_rule.py:253-265`). For the 7
   LHF-plain rows it is the canonical snapshot (`lhf_rule.py:657-686`, the same board as the high route below). Then
   `Scorer(..., view="honest")` makes its edits (`rust_score.py:540-570`). It builds `live.clone().replace_state(d)`
   (`:648-662`) and scores c with the real `PlayHand` step on a clone (`:704-720`).
3. **What differs from the live state.**
   - The scrub: `times_played = 0` and `suit_nominal_original` from the current suit (`lookahead_hand_rule.py:238-250`).
   - The deck order, sorted by public key.
   - A NOPEEK RNG (`rust_score.py:566-569`).
   - The Hook disabled (`:560-562`) and Cerulean Bell's flag cleared (`:563-565`).
   - The honest view adds no hands and does not pre-charge The Tooth: `View("honest", 0, False, True)` (`:328`).

### High route (U = c's total on LD's board with every chance roll won)

`ld_rule.bound` builds `Scorer(live.node(hand), hand, view="honest")`, then `_high_pair()` and `_play(...)`
(`ld_rule.py:152-154`). `_high_pair` is `_board("high", _apply_high)` (`rust_score.py:685-688`).

1. **The board.** LD's public board is `canonical_snapshot(project(d, [], True, True, forced))`
   (`ld_rule.py:111-116`).
   - `project` deep-copies every non-playing section and area: `game` (money, `probabilities_normal`), `hands` (levels,
     play counts), `blind`, jokers and consumables (`lhf_rule.py:300-301`).
   - It keeps `current_round`, but replaces the four round targets with constants unless Idol or Ancient Joker is held
     (`:263-276`, `:304`). `hands_left`, `discards_left` and `most_played_poker_hand` are untouched.
   - The visible hand keeps the real card dicts, scrubbed only (`:294`).
   - The deck and the known discards become stand-ins rebuilt from public keys (`:238-252`, `:664-670`).
   - `leak_check` asserts that the scored hand is the visible hand in slot order (`ld_rule.py:132-134`). So c's
     indices mean the same cards as in the table.
2. **The high edits** (`rust_score.py:459-463`):
   - `probabilities_normal = 1e9` (`HIGH_N`, `:268`);
   - Misprint `min = max`.
3. **Independent context.** The bound is built inside `rng_context("independent", seed_base(909540, k))`
   (`ld_rule.py:292`). It is a dict route, never `bounds()`.

### Do the board edits matter to any named class?

No.
- **`times_played`.** The engine writes it at play (`jd/flow.rs:428`). A grep of `jd/` finds no scoring reader.
- **`suit_nominal_original`.** It enters only `get_nominal` (`jd/card.rs:247-257`), at 0.0001 times the suit weight.
  `get_nominal` is used by hand sorting and by High Card's `get_highest` (`jd/scoring.rs:139`,
  `jd/hand_eval.rs:357-371`). That term can break a tie only between cards of equal rank and equal current suit.
  Two equal-rank cards in one play make a Pair, so a High Card play never meets such a tie.
- **The deck and discard stand-ins.** No named class reads the deck or the discard pile.
- **Cerulean Bell's flag.** The engine clears it itself when cards are played (`jd/flow.rs:421`).
- **The RNG.** On a static board nothing rolls (leg 1). On the high board every roll succeeds whatever the stream:
  `random < 1e9 / odds`, and `random_range(m, m) = m` (`jd/rng.rs:140-142`).
- **The Hook.** It is excluded by key.

## The three legs every class rests on

**Leg 1. Completeness: every random draw between pressing play and the total.** I grepped `jd/` for `rng.random`,
`rng.seed`, `random_range`, `element_index`, `shuffle` and `Game::roll` (`jd/joker/api.rs:145-148`).

Draws that land before the total at `jd/scoring.rs:660`:
- The Hook's pick (`jd/blind.rs:366`). Excluded by key, and disabled on every preview board.
- `Game::roll` for Space (`jd/joker/batch_b.rs:375`), 8 Ball (`jd/joker/batch_c.rs:187`), Business Card (`:262`),
  Bloodstone (`:315`) and Reserved Parking (`:375`).
- Lucky mult (`jd/card.rs:1004`) and Lucky money (`:1057`).
- Misprint's `random_range` (`jd/joker/batch_b.rs:116`).

Every one of these except The Hook is a joker in `CHANCE_JOKERS` or a card in `CHANCE_CARDS`
(`rust_score.py:264-265`). Every chance check compares with `probabilities_normal`. Nothing else reads that value
except the Oops! All 6s toggles (`jd/cards.rs:122`, `:188`) and The Wheel (`jd/blind.rs:448`).

Draws that land after the total:
- the Glass shatter (`jd/scoring.rs:602-603`);
- `drawn_to_hand` (`jd/blind.rs:390`): Cerulean Bell (`:403`), Crimson Heart (`:427`), The Wheel (`:447`), and the
  challenge-only `flipped_cards` roll (`:463`);
- round end and round targets (Gros Michel and Cavendish `jd/joker/batch_a.rs:63`, To Do List `jd/joker/batch_d.rs:378`,
  `jd/round.rs:252`, `:278`, `:311`);
- the new-round shuffle (`jd/flow.rs:123`).

Draws outside play:
- packs (`jd/packs.rs`), shop (`jd/shop.rs`), pools (`jd/pools.rs`, including the To Do List roll at card creation
  `:331` and `jd/card.rs:839`);
- blind and boss choice (`jd/select.rs`) and run setup (`jd/run.rs`);
- consumable use (`jd/consumables/run.rs`, `jd/consumables/hand.rs`);
- Madness (`jd/joker/batch_d.rs:158`), Certificate (`:309`), Invisible Joker (`jd/joker/batch_e.rs:140`), Perkeo
  (`:236`), Hallucination (`:61`), Amber Acorn's joker shuffle (`jd/event.rs:272`);
- `jd/area.rs:1303` is inside `#[cfg(test)]` (`:1063`).

Consumables made while scoring (8 Ball, Superposition, Seance, Vagabond) are queued events (`jd/scoring.rs:407-409`;
`create_consumable_later`, `jd/joker/batch_b.rs:291-330`) that run after `EvaluatePlay` (FIFO queue,
`jd/game.rs:266-272`).

The list is complete. It comes from an untruncated recursive grep of `jd/` for
`rng.(seed|random|random_range)(`, `element_index(`, `shuffle(` and `.roll(`. I also checked every function that takes
`rng: &mut Rng`: `jd/card.rs:835`, `:999`, `:1047` and `jd/area.rs:1033`.

So the predicates route every board with a pre-total roll to the high board. A board they call static has no roll
before the total.

**Leg 2. Monotonicity.** In `evaluate_play` (`jd/scoring.rs:230-679`), chips and mult change only in these ways:
- by `lua::add` of an effect's value, which is non-negative for every named class (Misprint `min >= 0`);
- by `lua::mul` with an x-mult of at least 1 (Bloodstone 1.5, Glass 2, Lucky Cat 1 + gains, Acrobat);
- by The Flint, `floor(x * 0.5 + 0.5)`, which never decreases as its input grows (`jd/blind.rs:379-386`);
- by `mod_mult`, which is the identity (`jd/scoring.rs:110-112`);
- by `mod_chips`, which caps only under the `chips_dollar_cap` challenge (`:116-121`), never on Red Deck;
- the chips-mult `swap` exists, but no core effect sets it (only `jd/trace.rs:156`).

The total is `floor(chips * mult)` (`:660`). With non-negative chips and mult, every step is non-decreasing in its
inputs. Each chance success changes one of these:
- it replaces "nothing" with a non-negative add or a multiplier of at least 1;
- it adds money that Bull and Bootstraps can only turn into more (`jd/joker/batch_b.rs:167-171`, `:199-206`; Bull
  uses `money.max(0)`);
- it adds an x-mult gain (Lucky Cat);
- it levels up the hand (`level_up_hand` raises chips and mult, `jd/scoring.rs:145-151`);
- it gives a held card an effect, which can add a Mime or Red-seal repeat (`jd/scoring.rs:460-487`) and never remove
  one.

No named effect is gated on a roll failing.

**The whole board, not only the named jokers.** A won roll can change four things before the total. I grepped `jd/`
for every reader of each:
- **Money in the hand.**
  - Only Bull and Bootstraps read `dollar_buffer` (`jd/joker/batch_b.rs:74-75`, `:168`, `:203`).
  - `gs.dollars` itself does not move inside `evaluate_play`, because `EaseDollars` is queued. The one exception is The
    Ox's reset (`jd/blind.rs:330`).
  - The other `gs.dollars` readers in scoring are Vagabond (`jd/joker/batch_b.rs:327`), which only queues a Tarot, and
    `mod_chips` under a challenge rule (`jd/scoring.rs:118`).
- **`lucky_trigger`.** It is read only by Lucky Cat (`jd/joker/batch_c.rs:144`).
- **Consumable room.** It is read only by jokers that queue a consumable (Superposition, Seance and Vagabond,
  `jd/joker/batch_b.rs:292`, `:310`, `:324`; 8 Ball; `jd/joker/batch_d.rs:220`, `:399`; Hallucination). None of them
  scores.
- **Hand level.** It is read only to rebuild the hand's base chips and mult (`jd/scoring.rs:148-150`, `:299-300`) and
  by The Arm (`jd/blind.rs:317`), which runs before Space Joker.

No reader turns a rise in any of these into a lower total. So making every roll succeed cannot lower the total,
whatever else is on the board.

**Leg 3. Nothing after the total changes it.** After the main joker loop, the destroy loop (`jd/scoring.rs:586-626`)
and the `RemovePlayingCards` loop (`:627-632`) discard their results and do not write `hand_chips` or `mult`. The
total at `:660` uses the values fixed before them. Glass Joker and Canio gain there, after the total.

## Class table

"High" or "preview" is the route the live predicate gives. Fixtures: FR is
`test_f3_ab_high_bound_covers_forced_roll_outcomes` (200 NOPEEK boards scored on LD's own board). M is
`test_f3_ab_money_effects_reach_the_actual_play_and_stay_under_u` (a real `env.step` play). P is my probe (below).

| Class | Route | (a) inputs kept | (b) bound, engine source | Fixtures | Verdict |
|---|---|---|---|---|---|
| Misprint | high | joker `extra.min/max` (jokers deep-copied, `lhf_rule.py:301`) | `misprint` draws `random_range(min,max)` at JokerMain, `jd/joker/batch_b.rs:111-117`; `_apply_high` sets min = max, and `random_range(m,m) = m`; the add is non-negative | FR misprint, blueprint/brainstorm_misprint; P matador_flint_bull_misprint | PASS |
| Bloodstone | high | joker `odds`, `Xmult`; played suits (real hand dicts) | `bloodstone` rolls per scored Heart, then x1.5, `jd/joker/batch_c.rs:312-318`; `roll` is `random < p/odds` (`jd/joker/api.rs:145-148`), always true at 1e9 | FR bloodstone; P brainstorm_bloodstone, glass_played_bloodstone_glassjoker | PASS |
| Space Joker, same-hand level-up | high | joker odds; `hands` levels (copied) | `space` rolls in `Before` (`jd/joker/batch_b.rs:370-379`). The Before loop levels up (`jd/scoring.rs:279-297`) before chips and mult are read (`:299-300`). The Arm's level-down runs earlier, in `blind_debuff_hand` (`:277`, `jd/blind.rs:315-322`) | FR space_joker; P arm_space_level2, blueprint_space | PASS |
| Lucky card mult and money | high | the card's `m_lucky`, `ability.mult`, `p_dollars` (real hand dict) | `get_chip_mult` 1 in 5 (`jd/card.rs:999-1011`); `get_p_dollars` 1 in 15 (`:1047-1065`), buffered at once (`jd/scoring.rs:191-197`); every scoring and repeat re-rolls (`:340-349`), all won at 1e9 | FR lucky_mult_money, bull/bootstraps_lucky_money | PASS |
| Lucky Cat | high with a Lucky card in hand, else preview | Lucky Cat's `ability.x_mult` (copied) | It gains on `lucky_trigger` (`jd/joker/batch_c.rs:142-151`; set at `jd/card.rs:1005`, `:1058`). Its x-mult scores through `joker_main_shared` (`jd/joker/mod.rs:347`, `a.x_mult > 1.0` at `:363`). The high board fires every trigger. Without a Lucky card its x-mult is a stored constant | FR lucky_cat; P blueprint_lucky_cat, acrobat_dusk_lucky_cat | PASS |
| Business Card | high | joker odds; scored face cards | `business_card` pays $2 on a won roll, buffered (`jd/joker/batch_c.rs:259-266`, `:96-103`; `jd/joker/api.rs:157-160`). It moves the total only through Bull or Bootstraps | FR business_card, bull/bootstraps_business; P tooth_bootstraps_business, ox_bootstraps_business_pair, matador_club_debuffed_bull_business, oops_business_bull_sock | PASS |
| Reserved Parking | high | joker odds; held face cards (the rest of the visible hand) | `reserved_parking` rolls per held face card (`jd/joker/batch_c.rs:372-385`) in the held loop (`jd/scoring.rs:435-515`), before JokerMain (`:517`) | FR reserved_parking, bull/bootstraps_parking, mime_parking; P mime_parking_bootstraps_redseal_held | PASS |
| Bull and Bootstraps, each money roll | the route of the money source | `game.dollars` (copied) | Both read `dollars + dollar_buffer` (`jd/joker/batch_b.rs:74-76`) and never decrease as money rises (`:167-171`, `:199-206`). Random money (Lucky, Business, Parking) always pays at 1e9. Fixed money: Gold seal (`jd/card.rs:1052-1054`) and Matador `pay_now` (`jd/joker/batch_d.rs:89-92`) are run by the engine step | FR bull_*, bootstraps_*; M all 6; P 9 cases | PASS |
| Oops! All 6s | preview alone; high with a chance joker or card | `game.probabilities_normal` (copied) | It only doubles `probabilities_normal` (`jd/cards.rs:122`, `:188`). Alone, nothing rolls (leg 1). On the high board the value is overwritten with 1e9 | FR oops_all_6s; P oops_business_bull_sock | PASS |
| 8 Ball | high (it cannot move the total) | n/a | `eight_ball` makes a queued Tarot (`jd/joker/batch_c.rs:181-195`; `jd/scoring.rs:407-409`) with no chips or mult. The high total equals the preview's | FR 8_ball | PASS |
| Glass in hand | high (it cannot move the total) | the card's `ability.x_mult` (real hand dict) | The x2 is fixed (`jd/card.rs:1014-1019`). The shatter roll runs after the main step and changes nothing in the total (leg 3, `jd/scoring.rs:598-632`). A held Glass card is not scored | FR glass_in_hand; P glass_played_bloodstone_glassjoker | PASS |
| Acrobat | preview (high with a chance card or joker) | `current_round.hands_left` (kept) | x-mult when `hands_left == 0` at JokerMain (`jd/joker/batch_b.rs:173-177`). Play queues `EaseHandsPlayed(-1)` (`jd/flow.rs:424`), applied (`jd/event.rs:204`) before `EvaluatePlay` (`:220-225`). The honest view adds 0 (`rust_score.py:328`). At a trigger `hands_left == 1`, so it fires on both | FR acrobat; P acrobat_dusk_lucky_cat | PASS |
| Dusk | as Acrobat | as Acrobat | Retriggers when `hands_left == 0` (`jd/joker/batch_c.rs:430-433`); same ordering | FR dusk; P acrobat_dusk_lucky_cat | PASS |
| The Tooth | preview, or high with a chance source | blind key; `game.dollars` | Press queues `Tooth` (`jd/blind.rs:351-354`, `jd/flow.rs:439`). `Tooth` queues `EaseDollars(-1)` per played card (`jd/event.rs:264-268`). `PlayHandQueued` is queued after `Tooth` (`jd/flow.rs:440`) and queues `EvaluatePlay` behind the charges (`jd/event.rs:220-224`). The preview runs the same step and the honest view does not pre-charge (`rust_score.py:698-702`). The Tooth's own `triggered` is reset by `blind_debuff_hand` (`jd/blind.rs:276`), so it never pays Matador, on either board | FR the_tooth (no Bull: weak); M tooth_bull, tooth_bootstraps; P tooth_bull_lucky, tooth_bootstraps_business | PASS |
| The Ox | as The Tooth | blind key; `current_round.most_played_poker_hand` (kept; snapshot round-trip `jd/snapshot.rs:929`, `:1111`); money | Sets money to 0 inside `blind_debuff_hand` when the played type is the most played (`jd/blind.rs:324-333`), before Before and JokerMain | FR the_ox (no Bull: weak); M ox_bull, ox_bootstraps; P ox_bull_lucky_pair, ox_bootstraps_business_pair | PASS |
| Matador outside The Hook | preview, or high with a chance source | `blind` (key, `eye_hands`, `mouth_hand`; `jd/snapshot.rs:649-661`, `:1131-1151`); hand levels; hand-card `debuff` flags (real dicts) | Pays when `blind.triggered` at DebuffedHand or JokerMain (`jd/joker/batch_d.rs:408-420`). `triggered` is cleared at play (`jd/flow.rs:418-420`) and at `blind_debuff_hand` (`jd/blind.rs:276`). It is set by that function's fixed tests (`:277-333`), by The Flint (`:379-386`) and by a debuffed scoring card (`jd/scoring.rs:311-314`). No roll sets it outside The Hook | FR matador_outside_hook (never triggers: weak); M matador_flint_bull/bootstraps; P matador_flint_bull_misprint, matador_club_debuffed_bull_business (The Club's debuff triggers it, on a high board) | PASS |
| Retriggers: Red seal, Hack, Sock and Buskin, Mime | the route of what they repeat | seals (real hand dicts); joker extras | Counts are fixed: Red seal (`jd/round.rs:153-156`), Hack (`jd/joker/batch_a.rs:45-54`), Sock and Buskin (`jd/joker/batch_c.rs:417-420`), Mime (`:456-468`). They are summed at `jd/scoring.rs:320-339` (played) and `:460-487` (held). Each repeat re-runs the card and its Individual jokers (`:340-360`), so each repeated roll is also won at 1e9. A won Parking roll can add a Mime or Red-seal held repeat (`:461-466`), never remove one | FR red_seal_lucky, hack_lucky, sock_and_buskin_lucky, mime_parking; P mime_parking_bootstraps_redseal_held, hack_redseal_lucky_bootstraps, oops_business_bull_sock | PASS |
| Blueprint or Brainstorm copying a chance joker | high (the copied joker is on the board) | joker order (deep-copied) | The copier calls `calculate_joker(other, ctx)` with the copied joker's id (`jd/joker/mod.rs:294-322`). So it reads the edited Misprint `min = max` and rolls through `Game::roll` at 1e9. Space has no Blueprint guard (`jd/joker/batch_b.rs:368-369`). A Lucky Cat copy does not gain (`jd/joker/batch_c.rs:144`) but scores the gained x-mult | FR blueprint/brainstorm_misprint; P blueprint_space, brainstorm_bloodstone, blueprint_lucky_cat | PASS |

**Archive support for the static route.** `facts/exposure.out` compares each executed last-hand total with LH's
logged `best_score`. On the 900 trigger terminals with no Hook and no Misprint, Bloodstone or Space on the
entry/end board, all 900 are equal. That includes all 159 Bull/Bootstraps boards without a roll joker or The Hook.
These 900 are not all static boards. Some may hold Business Card, Reserved Parking, 8 Ball, or Lucky or Glass cards,
whose rolls happened not to change the total. So the 900 support the static route, but they are not a proof of it.
On the 334 roll-joker boards the totals differ (131 higher, 158 lower), which is why those boards take the high
route.

## The exact live predicates (verbatim)

All in `scripts/ld_rule.py` at c236e8c12 unless named.

Constants (`:56-58`):
```python
HOOK = "bl_hook"
MR_BONES = "j_mr_bones"
EXCLUDED_JOKERS: frozenset[str] = frozenset()   # F3(a-b) board classes excluded by amendment (none at the build)
```

Candidate (`:253-260`, in `LDHand.candidate`):
```python
        if out is None or self.last_reason or int(table[out].action_type) != PLAY or not self.last_options:
            return False
        f = self.last_f
        if f is not None and f.get("aside"):
            return False
        cr = d["current_round"]
        return int(cr.get("hands_left", 0)) == 1 and int(cr.get("discards_left", 0)) > 0 and \
            max(v for _, v in self.last_options) == 0
```

Path, blind, board, offer (`:266-270`):
```python
        path = "lh2" if f is None else str(f.get("path"))
        blind_key = str((d.get("blind") or {}).get("key", ""))
        jokers = [str(j.get("center")) for j in d["areas"].get("jokers") or []]
        forced = rw.forced_card_index()
        disc = offered_discards(table, mask, forced)
```
`offered_discards` is `lhf_rule.offered(table, mask, forced)[1]` (`:80-82`; `lhf_rule.py:563-568`: DISCARD entries
with `mask[j]` and the forced card in the target).

Guards (`:274-283`):
```python
        if path == "hidden":
            reasons.append("hidden")
        if MR_BONES in jokers:
            reasons.append("mr_bones")
        if blind_key == HOOK:
            reasons.append("the_hook")
        if set(jokers) & EXCLUDED_JOKERS:
            reasons.append("excluded_class")
        if not disc:
            reasons.append("no_offered_discard")
```

No bound claim, so the control's action is kept (`:289-291`):
```python
        if path == "hidden" or blind_key == HOOK or "excluded_class" in reasons:   # no bound claim (plan F3(c))
            ld.update(row="declined", reasons=reasons)
            return ld
```

The route and U (`:296-302`, `bound` at `:150-154`):
```python
            ld["static"] = bool(rs.is_static_deterministic(v))
            u, route = bound(live, hand, v, c, float(self.last_best[1]))
            ld["u"], ld["u_route"] = (u if math.isfinite(u) else None), route
            if ld["u"] is None:
                reasons.append("u_missing")
            elif u >= need:
                reasons.append("u_at_or_above_need")
```
```python
    if rs.is_static_deterministic(v):
        return float(best_score), "preview"
    sc = rs.Scorer(live.node(hand), hand, view="honest")
    board, bd = sc._high_pair()  # noqa: SLF001 (rust_score stays unedited; plan 2.2)
    return float(sc._play(board, bd, tuple(c), False).total), "high"  # noqa: SLF001
```

`scripts/rust_score.py:264-265`, `:268`, `:459-470`:
```python
CHANCE_JOKERS = frozenset({"j_misprint", "j_bloodstone", "j_space", "j_business", "j_reserved_parking", "j_8_ball"})
CHANCE_CARDS = frozenset({"m_lucky", "m_glass"})   # scoring-path rolls (stage0/ii/report.md, source audit)
HIGH_N = 1e9

def _apply_high(d: dict[str, Any]) -> None:
    d["game"]["probabilities_normal"] = HIGH_N
    for j in d["areas"]["jokers"]:
        if j["center"] == "j_misprint":
            j["ability"]["extra"]["min"] = j["ability"]["extra"]["max"]

def is_static_deterministic(d: dict[str, Any]) -> bool:
    return (not any(j["center"] in CHANCE_JOKERS for j in d["areas"]["jokers"])
            and not any(c["center"] in CHANCE_CARDS for c in d["areas"]["hand"]))
```

The checker's copies of these predicates (`scripts/round31_check.py`):
- `static_of` (`:308-315`) uses the same two sets, on the logged board and the hand's public keys (field 2 is the
  center, `public_view.py:73-74`).
- `ld_class` (`:316-327`) and `want_reasons` (`:330-347`) use `ld_rule.HOOK`, `MR_BONES` and `EXCLUDED_JOKERS`.

The roll-joker sets are list and count proxies only. They route nothing:
- `scripts/round31_lists.py:36`: `ROLL_JOKERS = frozenset({"j_misprint", "j_bloodstone", "j_space"})`, used for the
  334 count. The shadow list (i) uses `rs.CHANCE_JOKERS` (`:152-153`).
- `facts/exposure.py:14`: `ROLL = {"j_misprint", "j_bloodstone", "j_space"}`.

### The predicates against the classes

- **Every class that rolls before the total goes to the high board:** Misprint, Bloodstone, Space, Business Card,
  Reserved Parking (joker keys in `CHANCE_JOKERS`); Lucky cards (`CHANCE_CARDS`); a Blueprint or Brainstorm copy
  (the copied chance joker is on the board). No named class that rolls stays on the preview.
- **Named classes that stay on the preview when nothing else rolls:** Lucky Cat without a Lucky card in hand, Oops!
  All 6s alone, Acrobat, Dusk, The Tooth, The Ox, Matador, Bull or Bootstraps with fixed money, and the retrigger
  jokers alone. This is correct. None of them rolls (leg 1), and the preview runs the engine step that applies them.
- **8 Ball and Glass in hand go to the high board although they cannot change the total.** That is conservative:
  their high total equals the preview total.
- **A board the predicates call static cannot roll before the total.** The only other pre-total draw is The Hook's
  pick, which is excluded by key.
- **Predicate scope.** `is_static_deterministic` looks at the jokers (debuffed or not) and the hand. A Lucky card
  can score only from the hand, because the play area is empty at `selecting_hand`.

## The one-third count

- **F3(a-b) exclusions: none.** The union of terminal triggers excluded by F3(a-b) is empty: **0**, against the limit
  of 415. No STOP.
- **The Hook (planned exclusion, recorded separately): 12** of the 1,245 terminal triggers. Counted from
  `facts/candidate_rows.json` (terminal, not hidden, `blind_key == "bl_hook"`):
  - by cell: Ante 4 Boss 1, Ante 6 Boss 7, Ante 7 Boss 4; Ante 8 Boss 0;
  - deals (copy, deal): (1, 980384), (1, 980483), (1, 980927), (2, 980213), (2, 980238), (2, 980267), (2, 980384),
    (2, 980440), (2, 980565), (2, 980595), (3, 980384), (3, 980735);
  - one of them, (2, 980267), also has a roll joker. It is the Hook candidate F3(c) names.
  - This matches `exposure.out` and `round31_lists.COUNTS["hook"]`.

## Fixture runs and probes

- **Build fixtures at this head.**
  `nice -n 10 taskset -c 0-1 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q -p no:cacheprovider tests/test_round31.py -k f3_ab`
  gave 33 passed (27 forced-roll classes and 6 money cases) in 43 s (`/tmp/round31_f3ab/pytest_f3ab.log`).
- **New probe** (`/tmp/round31_f3ab/probe_live.py`, output `probe_live.log` and `probe_live.json`). It covers what the
  build's fixtures do not: high-route boards that also hold The Tooth, The Ox or Matador; Matador triggered by The
  Club's debuff (the played C_K is marked debuffed in the snapshot); copies of jokers other than Misprint; Space at
  The Arm. Each case:
  1. builds a fixture state on the shop09 route with a Pair or High Card play c = (0, 1);
  2. computes U with `LD.public_board` and `LD.bound` in LD's own context;
  3. plays c on the real engine (`env.step`) 40 times, each with the snapshot's RNG replaced by
     `fresh_rng("F3AB<case><i>")`, so the real chance rolls vary.

  Result: **0 violations in 600 real plays** (15 cases x 40). Every case took the high route.

  | Case | U | Distinct real totals | Largest real total |
  |---|---|---|---|
  | tooth_bull_lucky | 5376 | 6 | 2816 |
  | tooth_bootstraps_business | 180 | 2 | 180 |
  | ox_bull_lucky_pair | 4536 | 6 | 1496 |
  | ox_bootstraps_business_pair | 60 | 1 | 60 |
  | matador_flint_bull_misprint | 1416 | 20 | 1357 |
  | matador_club_debuffed_bull_business (Matador paid: $10 to $18 or $20) | 120 | 2 | 120 |
  | arm_space_level2 | 129 | 2 | 129 |
  | blueprint_space | 232 | 3 | 232 |
  | brainstorm_bloodstone | 33 | 3 | 33 |
  | blueprint_lucky_cat | 2646 | 4 | 2646 |
  | glass_played_bloodstone_glassjoker | 45 | 2 | 45 |
  | acrobat_dusk_lucky_cat | 22632 | 6 | 14973 |
  | mime_parking_bootstraps_redseal_held | 168 | 2 | 112 |
  | oops_business_bull_sock (Oops makes Business certain) | 172 | 1 | 172 |
  | hack_redseal_lucky_bootstraps | 4260 | 10 | 2100 |

  In 9 cases the largest real total reaches U, so the bound is tight there. Where it does not, the 40 live RNGs did
  not win every roll at once. That is expected: on boards with many rolls, U needs every roll to succeed.

## Weak points in the build's fixtures (open point 14, and more)

- The 200 forced-roll outcomes are scored on LD's own canonical board, not on the live game. They test the high
  edits, not that the board keeps the live inputs. The probe above computes U on LD's board and plays on the live
  fixture engine, so on the high route it also tests that the board keeps the inputs, on fixture states. F6 has to
  test this on real decision states.
- All six real-engine money fixtures are on the preview route. The probe above adds high-route cases.
- `the_tooth` and `the_ox` in FR have no Bull or Bootstraps, so their money effect is not exercised there. M covers it
  on static boards. The probe covers it with Lucky money and Business Card.
- `matador_outside_hook` in FR never triggers. Cards added after the blind is set are not debuffed. M triggers it
  through The Flint. The probe triggers it through The Club's debuff.
- On the preview route, U equal to the 200 outcomes is close to a tautology (open point 14). Static classes rest on
  the source argument (leg 1) and on F6's equality check.
- FR copies only Misprint. The probe adds Space, Bloodstone and Lucky Cat.

## Doubts

1. **Wheel provenance.** I read the v0.2.3 tag, not the wheel. I assume the official wheel (Mac sha256 `cded1ff5...`,
   and the pinned Linux wheel) was built from that tag. F7 pins the wheels. F6 tests the behaviour.
2. **Input preservation on real decision states is argued, not tested here.** The real test is F3(c) and F6. Their
   coverage has a gap: the shadow list (i) picks boards by `CHANCE_JOKERS` on the blind-entry or blind-end board, and
   the archive logs no hand cards. So boards that take the high route only because of a Lucky or Glass card in hand
   reach F6 only through list (ii). This is an F3(c) coverage question, not an F3(a-b) verdict question.
3. **`EXCLUDED_JOKERS` can name joker keys only.** An exclusion of a card class (Lucky, Glass, Red seal) or a blind
   (The Tooth, The Ox) could not be expressed without new code. Because the archive has no hand cards, such an
   exclusion would also have to count every non-Hook trigger (1,233) as possibly excluded, which is over 415. No such
   exclusion is needed, so this does not block.
4. **Unnamed jokers.** Leg 2's reader grep covers unnamed jokers on a high board: none of them reads the four things a
   won roll changes in a way that lowers the total. On a static board, unnamed jokers rely on leg 1 (nothing rolls) and
   on the preview being the same engine step. F6's equality check is the test on real states.
5. **Classes I was least sure about:** none ended in doubt. The two whose argument relies most on event ordering rather
   than a single function are The Tooth (its charge has to land before `EvaluatePlay`) and Matador outside The Hook (the
   `triggered` flag and its resets). Both are confirmed by the source order cited above, by M on static boards and by
   the probe on high boards.
