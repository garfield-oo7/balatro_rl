# shop09 Stone audit: can a preview total reveal a Stone's hidden base?

Static, read-only audit for plan `notes/decisions/shop09_plan.md` section 2 (L5 Stone, "Preview fail-closed") and Sol
plan review r2 finding 3 / r3 finding 2. Written by an Opus 5.5 sub-agent of the shop09 build thread, 13 Nov 2026. No
Python, cargo or build was run. The installed game was read with `unzip -p` from
`~/.local/share/Steam/steamapps/common/Balatro/Balatro.exe`. Lua line numbers are local to each archive member.

Abbreviations: `core/` = `native/third_party/jackdaw/crates/jackdaw-core/src/`; `data/` =
`native/third_party/jackdaw/crates/jackdaw-data/src/`; `native/` = `native/crates/balatro_native/src/`.
"Hidden base" means a Stone's `base` (rank id, `value`, suit, `nominal`, `face_nominal`, `suit_nominal`,
`suit_nominal_original`), and `get_nominal`, which is built from them.

## 0. What a preview is, and the premise the audit rests on

**What is previewed.** A preview clones the board and steps one real `PlayHand`. It then reads `gs.sim.last_score`
and keeps only `total`, `chips`, `mult` and `hand_type` (`native/bounds.rs:189-199`). Every step settles the event
queue (`core/action.rs:202-208`). `last_score` is written at the end of `evaluate_play` (`core/scoring.rs:660-678`),
and `total` is fixed at `core/scoring.rs:660`, before the `After` jokers (`:662-666`). So only what happens between
`play_cards_from_highlighted` (`core/flow.rs:414-441`) and `core/scoring.rs:660` can change a preview number. The
`dollars` field of `last_score` (`core/scoring.rs:676`) is not read by the preview. The Hook is disabled on preview
boards: the API route calls `debug_set_blind_disabled` (`native/bounds.rs:109-110`), and the dict route sets
`disabled` (`native/bounds.rs:274`). Discard trials build a hand with `debug_set_hand` and then play; they never step a
`Discard` (`native/discard.rs:234-245`, `native/bounds.rs:104`). So discard-context jokers never fire inside a preview.

**The guarded accessors.** `get_id` returns None for a Stone unless `vampired` is set (`core/card.rs:918-923`).
`is_suit` returns false for a Stone, after the debuff check and before the Wild and Smeared checks
(`core/card.rs:944-950`). `flush_suits` returns 0 for a Stone (`core/card.rs:964-970`). `is_face` is
`get_id in 11..=13 || pareidolia` (`core/card.rs:979-984`). `get_chip_bonus` returns `bonus + perma_bonus` for a Stone
(`core/card.rs:987-993`). It reads `base.nominal` only for non-Stones (`:994`). `get_nominal` is **unguarded**: it
always reads the base and only flips the sign of the suit terms for a Stone (`core/card.rs:928-932`, `:247-257`). The
Lua agrees: `get_nominal` card.lua:950-955, `get_id` (a random negative id for a Stone) 957-962, `is_face` 964-970,
`get_chip_bonus` 976-982, `is_suit` 4064-4087. A Stone center carries only `bonus = 50`
(`data/generated.rs:8922-8951`; Lua game.lua:653). It has no mult, `h_mult`, `h_x_mult`, `x_mult` or `p_dollars`.

**Premise (mutation roots).** A guard can be bypassed in two ways. A card can stop being a Stone. Or the `vampired`
flag can be set on a Stone. The audit enumerated every write that does either (section 1, group B). During a
`PlayHand` step only two writes are reachable:
- Midas Mask's `set_card_ability(c, M_GOLD)` (`core/joker/batch_b.rs:536`);
- Vampire's `vampired = true` and `set_card_ability(c, C_BASE)` (`core/joker/batch_b.rs:554-555`).

Every other caller needs a consumable action or runs outside a play. `vampired` is cleared by a queued event
(`core/joker/batch_b.rs:556`, `:568-571`). That event has run before any observation, because each step settles
(`core/action.rs:205`, `core/game.rs:301-322`). A snapshot load also sets it false (`core/snapshot.rs:607`). **With no
Midas Mask and no Vampire on the board, every Stone stays a Stone with `vampired == false` from the start of the play
to `core/scoring.rs:660`.** Every "guard holds" row below is SAFE under that premise only. The remaining unguarded
readers are discharged one by one (group C).

## 1. Verdict table

Verdicts (SAFE-COND and N/A-PREVIEW are labels this audit adds to the four the brief asked for):
- **SAFE**: cannot change a total.
- **SAFE-BY-ORDER**: reads the hidden base but changes no total; the reason is given in the row.
- **SAFE-COND**: safe given a stated condition outside jackdaw-core.
- **JOINS-SET**: must be in the suppression set.
- **N/A-PREVIEW**: not reachable inside a preview step.

### A. Accessors (the guards themselves)

| # | Site | Mechanism | Guard | Verdict |
|---|---|---|---|---|
| A1 | `core/card.rs:918-923` `get_id` | rank id | None for a Stone unless `vampired` | SAFE under the premise. The `vampired` bypass belongs to Vampire (B2). |
| A2 | `core/card.rs:937-959` `is_suit` | suit test | `is_stone` → false at `:948-950`, before Smeared (`:955`) | SAFE. Lua 4066-4068 / 4078-4080 has the same order. |
| A3 | `core/card.rs:964-976` `flush_suits` | flush bits | `is_stone` → 0 at `:968-970`, before Wild/Smeared | SAFE |
| A4 | `core/card.rs:979-984` `is_face` | face test | `get_id` (A1) OR Pareidolia | SAFE. With Pareidolia every Stone is a face whatever its base, which is public. It feeds Midas (B1). |
| A5 | `core/card.rs:987-995` `get_chip_bonus` | card chips | Stone → `bonus + perma_bonus` (`:991-993`) | SAFE while the card is a Stone. Bypassed only after B1/B2. |
| A6 | `core/card.rs:928-932` `get_nominal` | sort key, High Card pick | **none** | See C1 and C2. |
| A7 | `core/card.rs:999-1075` `get_chip_mult`, `get_chip_x_mult`, `get_chip_h_mult`, `get_chip_h_x_mult`, `get_edition`, `get_p_dollars`, `get_seal` | card effects | read `ability`, `edition`, `seal`, `debuff` only | SAFE |

### B. Mutation roots: every write to a playing card's center, base or `vampired`

| # | Site | Reached in a preview? | Verdict |
|---|---|---|---|
| B1 | Midas Mask, `core/joker/batch_b.rs:527-540`. Before each hand it makes every scoring `is_face` card Gold. | Yes (`Kind::Before`, `core/scoring.rs:279-298`). With Pareidolia a played Stone is a face (A4) and becomes Gold. Gold chips then read `base.nominal` (`core/card.rs:994`). `get_id` and `is_suit` read the hidden rank and suit for every later joker. `set_card_ability` also re-runs the boss debuff on the new Gold card (`core/pools.rs:345-352`), so a suit or face boss can debuff it by its hidden suit or rank. | **JOINS-SET**. Lua card.lua:3443-3448 has the same mutation. Without Pareidolia a Stone is never a face (A1/A4), so Midas alone cannot touch a Stone. The plan keeps Midas in the set unconditionally, for simplicity. |
| B2 | Vampire, `core/joker/batch_b.rs:545-565`. Before each hand every enhanced, non-debuffed scoring card loses its enhancement. | Yes. Every played Stone is in the scoring hand (`core/scoring.rs:250-255`). It becomes `C_BASE` with `vampired = true` (`:554-555`). Its chips then read `base.nominal` (`core/card.rs:994`), `get_id` returns the hidden rank, and the boss re-debuff runs (`core/pools.rs:351`). | **JOINS-SET**. Lua card.lua:3465-3478 is the same. |
| B3 | Copies of B1/B2 through Blueprint or Brainstorm (`core/joker/mod.rs:299-321`) | The copied call runs with `ctx.blueprint > 0`, and both functions return early (`core/joker/batch_b.rs:528`, `:546`). Lua guards both with `not context.blueprint` (card.lua:3443, 3465). | SAFE. A copy is inert and needs the original on the board, which the gate already catches. |
| B4 | Enhancing Tarots, `core/consumables/hand.rs:179-183` → `set_card_ability` | No: needs a consumable action | N/A-PREVIEW |
| B5 | Death, `core/consumables.rs:382-387` (`copy_card_onto`: center and front) | No | N/A-PREVIEW |
| B6 | Strength `core/consumables/hand.rs:155-162`, Sigil `:225-229`, Ouija `:232-236`, suit Tarots `:165-175` → `core/consumables.rs:337-341` | No. The rank and suit change while the card stays a Stone. | N/A-PREVIEW |
| B7 | Checkered Deck `core/run.rs:935-945`, `change_suit` `:950-956` | No. Red Deck recipe; run start only. | N/A-PREVIEW |
| B8 | `copy_card`, `core/pools.rs:388-400`. Callers: DNA `core/joker/batch_d.rs:340`; a playing-card copy into the hand by a consumable, `core/consumables/hand.rs:213`; joker and consumable copies `core/consumables/run.rs:133`, `core/joker/batch_e.rs:146`, `:238`. | DNA is reachable in a preview (`Kind::Before`, first hand, one card). A copied Stone keeps the Stone center (`core/pools.rs:392`) and the same hidden front (`:394-396`). It goes to the hand (`core/joker/batch_d.rs:342`), where a Stone has no held effect (A7, Stone config). | DNA: SAFE. The copy is still a Stone, and only its hidden base equals the source's. `consumables/hand.rs:213`: N/A-PREVIEW (needs a consumable action). The other callers copy jokers or consumables. |
| B9 | New Stone cards: Marble `core/joker/batch_d.rs:262-265` (at blind setting); Certificate `:306-323` (first hand drawn, `C_BASE`) | No: not in a `PlayHand` step | N/A-PREVIEW |
| B10 | `card.rs:775`, `card.rs:777` (`new_card`), `core/run.rs:863` (deck build) | Creation only | N/A-PREVIEW |

### C. Unguarded readers of the hidden base

| # | Site | Mechanism | Verdict |
|---|---|---|---|
| C1 | High Card pick: `core/scoring.rs:131-141` (`EvalCard.nominal = get_nominal(false)`) → `core/hand_eval.rs:357-371` `get_highest` → `core/hand_eval.rs:389`, `:434-435` | The High Card group is the card with the largest `get_nominal`, which reads the hidden base for a Stone. | **SAFE-BY-ORDER**. (i) A Stone's `get_nominal(false)` is at most 11 + 0.4 − 10 − 0.0001 + 1e-6 ≈ 1.40 (Ace of Diamonds; suit term ×(−1000), `core/card.rs:247-257`). Any non-Stone's is at least 2 + 0.01 ≈ 2.01. So in a mixed hand a non-Stone is always picked, and the Stones never decide it. (ii) In an all-Stone hand the pick depends on hidden bases. But every played Stone is then added to the scoring hand (`core/scoring.rs:250-255`, or all cards with Splash, `:248-249`), and the scoring hand is sorted by play position (`:257`). So the scoring set and order are the same whichever Stone was picked. (iii) `poker_hands` is only ever tested for membership: `Ctx::has_hand` (`core/joker/mod.rs:131-132`), `blind_debuff_hand` (`core/blind.rs:277-278`); hand type uses `info.hand` (`core/hand_eval.rs:468`). `royal` reads `id` only (`:470-474`). Lua `get_highest` is the same (misc_functions.lua:613-621), and so is the Stone addition (state_events.lua:580-600). |
| C2 | `sort_hand`, `core/flow.rs:356-390` (`get_nominal`) | Orders Stones among themselves by hidden base. Stones always sort below non-Stones (C1 bound, and ×1000 suit sort). | **SAFE-COND**. No sort runs between `core/flow.rs:414` and `core/scoring.rs:660`. Sort sites: hand draws `core/flow.rs:173-178` and `:236-247`, hand-size growth `core/cards.rs:375-382`, debug draws `core/debug.rs:235-240`, the SortHand action `core/action.rs:368-371`, and Certificate `core/joker/batch_d.rs:322`. None of these is queued by the play before `EvaluatePlay` (`core/flow.rs:423-440`, `core/event.rs:220-225`). Hand-size changes come from adding or removing jokers, from vouchers, Ouija and Turtle Bean at round end (`core/cards.rs:97-195`, `core/vouchers.rs:90`, `core/consumables/hand.rs:82`, `core/joker/batch_d.rs:768`). `debug_set_hand` does not sort (`core/debug.rs:311-363`). So a preview uses the board's starting order. Condition: that order is public. For the live hand it is the game's own displayed order, a disclosed residual (`blast/README.md`, "Hand order is public"). For discard trials it is the caller's order (G1 below). |
| C3 | Raised Fist, `core/joker/batch_c.rs:387-410` (`base.id()`, `base.nominal()` raw) | Lowest held rank | SAFE. The `!c.is_stone()` test (`:393`) excludes Stones before any value is kept. It iterates the hand only, while B1/B2 mutate played cards. Lua card.lua:3324 is the same. |
| C4 | Boss rule `value` / `nominal`, `core/blind.rs:236-241` | Debuff by raw base | SAFE in this recipe. No base-game blind has these keys (section 5). |
| C5 | `times_played` write, `core/flow.rs:426-429` | Counter, never read by scoring (grep: only `core/snapshot.rs:468`, `:526`) | SAFE (L6 zeroes it in rows) |
| C6 | Idol / Mail / Castle picks, `core/round.rs:240-272`, `:281-320` (`non_stone_pick` skips Stones at `:242`) | Target picks (`reset_*`; call sites not opened) | SAFE. `non_stone_pick` never picks a Stone (`:242`), so whenever they run, no Stone base is read. |
| C7 | `core/consumables/hand.rs:157,227,234`, `core/consumables.rs:331,338,385` | Consumable effects | N/A-PREVIEW (B5/B6) |
| C8 | `core/run.rs:937,951` | Checkered Deck / `change_suit` | N/A-PREVIEW (B7) |
| C9 | `core/pools.rs:394-396` | `copy_card` front | SAFE (B8) |
| C10 | `core/snapshot.rs:458-474`, `:512-544` | Serialises and loads the base | SAFE for totals: a full-information board is the scorer's input. The dict route copies whole card dicts (`native/bounds.rs`, `edit_dict`). What leaves the scorer is only the four `Score` fields. |
| C11 | Lua `G.GAME.cards_played` (state_events.lua:648-653; skips Stones) | Statistics | SAFE. No scoring reader in card.lua, blind.lua or the functions/ files grepped. Not ported to jackdaw. |
| C12 | Cloud 9 `nine_tally`, `core/round.rs:395-399`; `core/cards.rs:302` (`get_id == 9`) | Per-frame tally | SAFE. `get_id` is guarded. Cloud 9 pays at round end, not into a total. |

### D. Hand evaluation and the scoring pipeline

| # | Site | Verdict |
|---|---|---|
| D1 | Grouping by id `core/hand_eval.rs:266-270`, straights `:313-318`, flush bits `:296-297` | SAFE. A Stone's `id` is None and its `flush_suits` is 0, so it never joins a group. Four Fingers and Shortcut (`core/scoring.rs:124-129`) are public flags. |
| D2 | Other `eval_cards` callers: `parse_highlighted` `core/flow.rs:43-50` (blind check mode), Burnt Joker `core/joker/batch_d.rs:546-557` (PreDiscard) | SAFE (D1). Burnt Joker is N/A-PREVIEW (no Discard step). |
| D3 | Card chips, mult and x_mult, `core/scoring.rs:171-200`; editions `:160-168`, `:415-430`; Red seal `core/round.rs:153-156`; Gold seal `core/card.rs:1052-1054` | SAFE (A5, A7). Edition, seal and bonus are public. |
| D4 | Debuffed scoring card skip, `core/scoring.rs:310-319` | SAFE. A Stone's debuff can come only from a suit boss (A2 false), the Plant (`is_face`, so Pareidolia only, public), the Pillar (`played_this_ante`, public flag) or Verdant Leaf (all cards). See E1. |
| D5 | Held-card loop, `core/scoring.rs:435-515` | SAFE. A held Stone has no own effect (A7, Stone config). Every held-card joker is guarded (F rows: Shoot the Moon, Baron, Reserved Parking, Raised Fist). Mime retriggers only when an effect exists (`core/joker/batch_c.rs:456-467`). So a held Stone adds nothing whatever its position. |
| D6 | Played-card order (`core/flow.rs:54-60` sorts the selection by hand position; `core/scoring.rs:257`) | SAFE-COND. Two played Stones with different public edition, seal or bonus give an order-dependent total (+mult before or after ×mult). The order is the board order (C2), which is public under C2's condition. |
| D7 | `blind_modify_hand` The Flint `core/blind.rs:379-387`; `blind_debuff_hand` `:259-335` (hand membership, card count, The Eye, Mouth, Arm, Ox, by hand type) | SAFE. These read the hand type and card count, which come from guarded ids. |
| D8 | `blind_press_play` `core/blind.rs:338-357`: The Hook `:340-343` / `:360-376`, The Tooth `:351-354` | SAFE. The Hook is disabled on preview boards (section 0) and picks by sort id anyway (`:365`). The Tooth counts cards. |
| D9 | Plasma `back_final_scoring_step` `core/scoring.rs:580-584` (body not opened) | SAFE. Plasma Deck only, not the Red Deck recipe. |
| D10 | `joker_main_shared` `core/joker/mod.rs:347-385` | SAFE. Lines 353-384 read joker state and `has_hand` only. The Loyalty Card branch (`:350-351`) was not opened; Loyalty counts hands played. |
| D11 | Destroy loop `core/scoring.rs:586-635` (Glass break, Sixth Sense) | SAFE for totals: it runs after `hand_chips`/`mult` are final. Sixth Sense `core/joker/batch_d.rs:389-404` uses guarded `get_id`. Its read of a drained Stone's rank exists only under Vampire (B2). |

### E. Boss blinds during scoring

| # | Site | Verdict |
|---|---|---|
| E1 | `debuff_card_at`, `core/blind.rs:223-255`: suit `:227-229` (`is_suit(.., bypass=true, ..)`), face `:230-232` (`is_face(true, pareidolia)`), Pillar `:233-235`, value `:236-238`, nominal `:239-241`, Verdant Leaf `:250-253` | SAFE. Suit → false for a Stone (A2). Face → Pareidolia only (public). Pillar → public flag. Value and nominal are never set in this recipe (section 5). Lua blind.lua:624-652 has the same order. After B1/B2 the re-debuff reads the hidden suit or rank; that case is already in the set. |
| E2 | The Mark flip `core/blind.rs:454` (`is_face`) | N/A-PREVIEW (draw time, gate F). The read itself is guarded. |
| E3 | Matador `core/joker/batch_d.rs:408-419` (`blind_triggered`) | SAFE. The trigger comes from D4, D7 and D8 only. |

### F. Jokers that read ranks, suits or faces (all 150 `j_` keys in `data/generated.rs` are dispatched by `core/joker/mod.rs:169-172` + `PASSIVE` `:183-224`; none is unported)

Every reader goes through a guarded accessor. Lua lines are the paired `calculate_joker` hits (card.lua 2303-4060,
grep of `:get_id()`, `:is_suit(`, `:is_face(`). Every Lua hit has a Rust row.

| Joker | Rust | Reads | Lua | Verdict |
|---|---|---|---|---|
| Greedy, Lusty, Wrathful, Gluttonous | `core/joker/batch_a.rs:31-42` | `is_suit` | 3218 | SAFE |
| Hack | `batch_a.rs:45-54` | `get_id` 2-5 | 3375-3378 | SAFE |
| Wee Joker | `batch_c.rs:155-169` | `get_id` 2 | 3084 | SAFE |
| Photograph | `batch_c.rs:172-176` | `is_face` | 3096 | SAFE |
| 8 Ball | `batch_c.rs:181-203` | `get_id` 8 | 3107 | SAFE |
| The Idol | `batch_c.rs:207-212` | `get_id` + `is_suit` | 3128-3129 | SAFE |
| Scary Face, Smiley Face | `batch_c.rs:215-224` | `is_face` | 3137, 3144 | SAFE |
| Golden Ticket | `batch_c.rs:227-234` | `name() == "Gold Card"` | (3150-3158) | SAFE. A Stone becomes Gold only via B1. |
| Scholar, Walkie Talkie | `batch_c.rs:237-246` | `get_id` | 3160, 3168 | SAFE |
| Business Card | `batch_c.rs:259-266` | `is_face` | 3176 | SAFE |
| Fibonacci, Even Steven, Odd Todd | `batch_c.rs:269-287` | `get_id` | 3186-3210 | SAFE (Lua: a negative id fails `>= 0`) |
| Rough Gem, Onyx Agate, Arrowhead, Bloodstone, Ancient Joker | `batch_c.rs:290-328` | `is_suit` | 3225-3256 | SAFE |
| Triboulet | `batch_c.rs:331-334` | `get_id` | 3263 | SAFE |
| Shoot the Moon, Baron (held) | `batch_c.rs:341-368` | `get_id` | 3273, 3288 | SAFE |
| Reserved Parking (held) | `batch_c.rs:372-383` | `is_face` | 3303 | SAFE |
| Raised Fist (held) | `batch_c.rs:387-410` | raw `base` | 3324 | SAFE (C3) |
| Sock and Buskin | `batch_c.rs:417-420` | `is_face` | 3345 | SAFE |
| Hanging Chad, Dusk, Seltzer, Mime | `batch_c.rs:423-467` | position, hands left, held effect | — | SAFE (D5/D6) |
| Hiker | `batch_c.rs:132-138` | writes `perma_bonus` | — | SAFE. Public bonus; it reaches a Stone's chips through A5. |
| Lucky Cat, Baseball Card | `batch_c.rs:142-150`, `:475-482` | lucky trigger, joker rarity | — | SAFE |
| Blackboard | `batch_b.rs:209-219` | `is_suit(.., flush_calc)` over the held cards | 3955 | SAFE. A held Stone always fails the test, which is public. |
| Flower Pot, Seeing Double | `batch_b.rs:224-283` | `is_suit` | 3816-3827, 3849-3860 | SAFE |
| Superposition | `batch_b.rs:291-305` | `get_id` 14 | 3765 | SAFE |
| Ride the Bus | `batch_b.rs:340-358` | `is_face` | 3528 | SAFE |
| Space, Square, Runner, Spare Trousers, Green, Obelisk | `batch_b.rs:370-475` | hand type, card count | — | SAFE |
| Midas Mask | `batch_b.rs:527-540` | `is_face`, then sets Gold | 3443-3448 | **JOINS-SET** (B1) |
| Vampire | `batch_b.rs:545-565` | sets `C_BASE` + `vampired` | 3465-3478 | **JOINS-SET** (B2) |
| Stone Joker, Steel Joker, Driver's License tallies | `core/joker/api.rs:205-213`, `core/cards.rs:300-303` | count by center | — | SAFE (they move only after B1/B2) |
| DNA | `batch_d.rs:333-353` | copies the played card | 3501-3508 | SAFE (B8) |
| To Do List | `batch_d.rs:358-371` | hand type | — | SAFE |
| Sixth Sense | `batch_d.rs:389-404` | `get_id` 6 | 2604 | SAFE (D11) |
| Caino | `batch_d.rs:487-524` | `is_face` of removed cards | 2626, 2676 | SAFE. The `xmult` grows after scoring; the face test is guarded. |
| Glass Joker | `batch_d.rs:436-482` | Glass center count | — | SAFE |
| Burnt, Faceless, Mail-In Rebate, Trading Card, Castle (discard branch), Hit the Road (discard branch) | `batch_d.rs:546-670` | guarded accessors | 2816, 2827, 2837, 2861 | N/A-PREVIEW (no Discard step). Their stored values are public. |
| Pareidolia, Smeared, Four Fingers, Shortcut, Splash (passive) | `core/card.rs:983`, `:955`, `:974`; `core/scoring.rs:124-129`, `:248-249` | flags | — | SAFE alone. Pareidolia is the precondition of B1. |
| Blueprint, Brainstorm | `core/joker/mod.rs:299-321` | copy dispatch | — | SAFE. A copy inherits the copied joker's row, and B1/B2 copies are inert (B3). |
| Every key not named above, in any batch or `PASSIVE` (for example Bull, Bootstraps, Erosion, Stencil, the `batch_e.rs` jokers, the hand-type and economy jokers) | — | no accessor, `.base` or `nominal(` hit in grep | — | SAFE |

### G. Cases that depend on code outside jackdaw-core

| # | Case | Verdict |
|---|---|---|
| G1 | The discard-trial board order. Kept cards come first, then drawn cards in deck-index order (`native/discard.rs:338-354`). That order flows unchanged through `debug_set_hand` (no sort, C2) into D6. | SAFE-COND. In v2 the draw pile is sorted by the shared public key (plan L1). Tied Stones (same edition, seal and bonus) are interchangeable for every total once the premise holds. If v2 used pile order, a private order would reach D6. This is plan L1's job, not core's; the plan's H1 fixtures (`shop09_plan.md` section 4) should cover it. |

## 2. Recommended suppression set

**{Vampire, Midas Mask}**, unchanged.
- **Vampire**: strips the Stone enhancement from every non-debuffed played Stone before card scoring. Chips, `get_id`, the suit tests and the boss re-debuff then read the hidden base (`core/joker/batch_b.rs:552-556`, `core/card.rs:994`, `core/pools.rs:351`; Lua card.lua:3465-3478).
- **Midas Mask**: with Pareidolia, turns every played Stone into Gold before card scoring, with the same consequences (`core/joker/batch_b.rs:532-537`, `core/card.rs:983`, `:994`; Lua card.lua:3443-3448, 964-970). It is kept unconditionally, as the plan says, although Midas without Pareidolia cannot change a Stone.

Implementation notes for the gate:
- Match a set member by center key, whether or not it is debuffed. A debuffed Vampire is inert
  (`core/joker/mod.rs:252-256`), so matching only active members would make the gate depend on the joker debuff
  state as well as the board. Matching by center keeps the gate a plain public board fact.
- Blueprint and Brainstorm need no entry (B3).
- A face-down set member (Amber Acorn) is covered by gate J. The plan defines J as "any joker is back-facing", and
  under it "every score-derived channel is off", including the discard channels (`notes/decisions/shop09_plan.md:55-57`).
  The build must keep that ordering: J closes the channels whatever the Stone gate sees.

## 3. UNRESOLVED

No path inside jackdaw-core is unresolved, and none needs a further set member. Two items are SAFE only under
conditions held outside core. A set member cannot fix them, so the build must keep them true or suppress the
affected channel:
1. **C2/D6, live-hand order.** The preview board's hand order must be the order the observation shows (no private
   re-sort of the board before the play). The residual itself (the game orders Stones by hidden base) is the
   disclosed one in `blast/README.md`.
2. **G1, discard-trial order.** In v2 the drawn cards must come from the shared public-key order (plan L1). If not,
   drawn Stones with different public edition, seal or bonus reach the scorer in a private order.

## 4. What this audit cannot establish

- **Scope.** It covers single-`PlayHand` previews read through `last_score.total/chips/mult/hand_type`
  (`native/bounds.rs:189-199`). Anything that steps a `Discard` or settles a draw (LH search nodes, any future
  multi-step preview) re-enters `sort_hand` (C2), the discard-context jokers (F, N/A-PREVIEW rows) and The Mark or
  Fish flips. Those are not covered.
- **Outside core.** Candidate generation, keep sets (`native/discard.rs:150-228`), column 13 and the card rows are out
  of scope (plan L5 handles them).
- **Python route.** It does not show that the vendored source matches the jackdaw wheel the Python route loads. The
  r3 review notes the relevant functions are unchanged since v0.2.3; this audit did not re-diff them.
- **`vampired`.** That `vampired == false` at every observation relies on `settle` draining the queue
  (`core/action.rs:205`, `core/game.rs:301-322`) and on snapshot loads resetting it (`core/snapshot.rs:607`). A
  board built some other way is not covered.
- **Lua.** The Lua was read for the accessors, the B1/B2 mutations, the debuff rule, `get_highest`, the Stone
  scoring addition and every `calculate_joker` accessor hit. The Lua `set_ability` re-debuff (cited by the Rust
  comment at `core/pools.rs:342-344` as card.lua:223-366) was not re-read.
- **Not a run.** Nothing was executed. The single-joker sweeps and H1/H2 fixtures on the Mac remain the runtime
  evidence (plan section 2). This audit is the static argument they test.

## 5. Boss rules `value` / `nominal`

No. In this recipe no blind sets `debuff.value` or `debuff.nominal`:
- jackdaw-data has 30 blind `debuff` tables. The only non-empty ones are `suit` (Club, Goad, Window, Head;
  `data/generated.rs:10866`, `:10905`, `:10931`, `:11035`), `h_size_ge` (Psychic, `:10892`) and `is_face` (Plant,
  `:10983`).
- The installed game's blind table agrees (game.lua:264-294).
- So `core/blind.rs:236-241` is unreachable here. No public debuff flag can be set from a Stone's hidden base: the
  suit rule returns false for a Stone (A2), and the face rule fires for a Stone only under Pareidolia, whatever its
  base (A4). The rule fields are read only from the current blind's static `debuff` table (`core/blind.rs:74-80`, `:201-216`), and no table carries them.

## Process

- Greps used for the enumeration: the accessor names with and without call parentheses; `.base`;
  `nominal(` (to catch reads through a local binding: the only scoring-path hit outside the accessors is Raised Fist,
  `core/joker/batch_c.rs:394`, row C3); `set_card_ability`, `set_ability`, `set_card_base`, `copy_card`,
  `change_suit`, `vampired`, `M_STONE`, `is_stone`; `eval_cards`, `get_poker_hand_info`, `evaluate_poker_hand`;
  `Event::SortHand` and `sort: true`.
- The built-in advisor (Fable) reviewed the approach before the write-up and the draft after it. Its corrections were
  checked against the code and applied: B8 caller, G1 naming, gate J citation, section 5 wording, C6/D9/D10 scope.
- Two scratch lists of joker keys were written to `/tmp` for the 150-key coverage check and then deleted. The
  `technical-writing` and `unslop` skills were not run on this note.
