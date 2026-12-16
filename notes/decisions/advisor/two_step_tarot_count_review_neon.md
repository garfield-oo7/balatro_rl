# Review: Two-Step Tarot Opportunity Count (`count_opportunity.py`)

Reviewed `/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c/notes/decisions/v3/two_step_tarot/count_opportunity.py` (commit `283b9db2`) and `count_output.txt` against `v3_0_short_30M_dev/{results.json,summary.json,ckpt/*.jsonl}`, the recorders, and jackdaw Rust source.

## Claim verdicts

1. **Targeting set (15 Tarots + 6 Spectrals) — CONFIRMED.**
   - `jackdaw-core/src/legal.rs:237-244` (`selection_size`): special-cases `Aura` (`Some(1)`), otherwise requires `config_num("max_highlighted")`.
   - `jackdaw-data/src/generated.rs` (`CENTERS`): exactly 15 Tarots (matching `TARGETING_TAROT`, incl. `c_heirophant`) and 5 Spectrals (`c_talisman`, `c_deja_vu`, `c_trance`, `c_medium`, `c_cryptid`) have `max_highlighted`; 0 other centers do. Adding `c_aura` matches `count_opportunity.py:21-24`. Random/whole-hand Spectrals (`Familiar`/`Grim`/`Incantation`/`Immolate`/`Sigil`/`Ouija`) have `selection_size == None` (`consumables.rs:288-294`).

2. **Shop `BuyAndUse` can never be a targeting use — CONFIRMED** *(minor note on `Aura`)*.
   - `legal.rs:86,163-170`: `BuyAndUse` is only emitted in `LuaState::Shop` via `consumable_use(id, false)`.
   - `consumables.rs:271-287`: all 20 `max_highlighted` cards require `SelectingHand | TarotPack | SpectralPack | PlanetPack`.
   - Note: `Aura` is checked *above* that state gate (`consumables.rs:241-250`, requiring `highlighted.len() == 1`), not by it, but still cannot be legal in `Shop` because `hand` is empty (`legal.rs:294-296`: `hand().len() < size` returns `None`), and Red Deck has no shop Spectrals.

3. **Pack segmentation (528 bought Arcana; 98 Charm tags, 95 identified) — WRONG (blocker).**
   - Bought Arcana count (`528`) is exact (`summary.json`: `0.176 * 3000 = 528`; 0 cross-pack mixing in bought packs).
   - **Bug (concatenated skip-tag packs, `count_opportunity.py:58-77`):** `events` records only `phase in ("shop", "pack_opening")` (`scripts/rust_scripted_shop.py:50,2330`). Neither `BlindSelect` nor `SkipBlind` emits an event, so skipping both Small and Big Blinds in one ante—or a `tag_double` duplicating a pack tag (`tags.rs:41-52`, `state.rs:443`)—merges back-to-back tag packs into one `open_pack`. Across `ckpt/*.jsonl`, 5 pack tags have `2,170` skips (`2,232` packs with `tag_double`), yet `count_opportunity.py` forms only `2,085` `from_skip_tag` segments (87 have >1 card set, 95 have >2 picks, 23 have >1 `SkipPack`).
   - **True Charm pack count is `102`, not `98`:** `98` `tag_charm` skips + `4` `tag_double` copies (`s2` seeds `1100850`, `1100086`, `1100364`, `1100704`, each with 3–4 Tarot picks/skips; 0 `j_diet_cola` interactions). Exact accounting: `95` `arcana/tag` segments + `4` merged second Double-Tag Arcana packs + `2` skipped packs classified `unknown` (`s3` `1100179`, `1100230`) + `1` skipped Charm pack (`s3` `1100611`, Ante 4 Big) merged into Small's Meteor pack and swallowed as `celestial` = `102`.
   - **Mixed-set priority (`close()`, `count_opportunity.py:114-126`):** `Tarot` beats all other sets, so 11 merged segments (8 Charm+Buffoon, 2 Charm+Meteor, 1 Double-Charm+Standard in `s2 1100086` with 6 picks) are counted as single `arcana/tag` packs, absorbing 20 non-Tarot picks and adjacent Buffoon skips (`s1/s3 1100373`). Conversely, `Planet` beats `Spectral`, so 2 Ethereal packs (`s1/s2 1100195`, picking `c_sigil`/`c_grim`) merged with Meteor packs were swallowed as `celestial` (and `s1 1100253` merged Double+Ethereal into 1 segment).

4. **Headline counts (475 / 279 / 44 / 78 / 7 / 228 / 18) — WRONG on `279`; others CONFIRMED** *(caveat on `228`)*.
   - **WRONG — `279` non-targeting Arcana picks:** True non-targeting Tarot pack picks = **`259`** (raw `events`: `734` Tarot `PickPackCard` = `475` targeting + `259` non-targeting; 0 `c_soul` in Arcana). The extra `+20` are non-Tarot cards leaked from the 11 merged tag segments: 14 Jokers + 4 Planets + 2 `c_base` (visible in `count_output.txt:118-121`; the 14 Jokers are hidden from `per_kind` by `k.startswith("c_")` at line 141 but still added to `pack_picks` at line 138).
   - **CONFIRMED:** `475` targeting Tarot picks (exact raw match), `44` targeting Spectral picks (exact raw match; none lost in the 2 swallowed Ethereal packs), `78` held targeting uses in hand play (`hand_events`), `7` inside a pack (`events` `pack_opening`), `18` targeting Tarots bought (`events` `BuyCard`: 14 Magician, 3 Empress, 1 World).
   - **Minor caveat on `228` sold:** Matches `events` (`214` shop + `14` pack_opening), but `mech.actions["SellConsumable"]` is `282` vs `278` in `events`—`4` sales across 2 games (`s2 1100259` [3], `s3 1100583` [1]) occurred in unrecorded phases (`HandEventWrapper` only logs `SellJoker` and `UseConsumable`, `scripts/rust_shop_panel.py:83,112`). True targeting Tarots sold is `228–232`.

5. **26 unexplained Tarot `UseConsumable` actions in 18 games — CONFIRMED; root cause is unrecorded `BlindSelect` / `RoundEval`.**
   - `MechanicsWrapper._count` (`scripts/v3_eval.py:107-108,162-163`) counts `UseConsumable` in every phase. `events` logs only `shop`/`pack_opening` (`rust_scripted_shop.py:50,2330`), and `HandEventWrapper` logs only `selecting_hand` (`rust_shop_panel.py:112`).
   - `legal.rs:45-85` also allows `usable_consumables` in **`BlindSelect` (line 57)** and **`RoundEval` (line 83)**—neither is logged.
   - Data proof: e.g., `s2 1100931` and `s2 1100997` pick `c_wheel_of_fortune` then `c_fool` in a Charm Tag pack (creating a held Wheel) and use it immediately back in `BlindSelect` (`mech=1, ev=0, hev=0`); `s1 1100391` holds `j_cartomancer` (`mech=5, ev=4, hev=0`). The identical gap occurs for Planets (`mech=1045` vs `events=1010`: 35 missing in 30 games).
   - **Zero impact on targeting counts:** Targeting uses are strictly illegal in `BlindSelect` and `RoundEval` (`consumables.rs:241-250,271-287`, `legal.rs:294-296`: wrong state and empty hand), so all 26 are non-targeting.

6. **Arcana offer-decline inference from booster weights — CONFIRMED (sound).**
   - `results.json` has `offer_log: False` for all 3 copies (`offers: []`).
   - `shop.rs:94-101,165-195`: each shop rolls 2 boosters via `get_pack`; only shop 1's first slot is forced to `p_buffoon_normal_1` (`3,000 - 39` zero-visit games = `2,961` slots). The remaining `2 * 39,423 - 2,961 = 75,885` slots draw i.i.d. from `POOL_BOOSTER` (total weight `22.42`).
   - `generated.rs`: Arcana, Celestial, and Standard share identical weight (`6.5` each = `28.99%`/slot, ~`22,000` expected offers each), identical size split (4 Normal / 2 Jumbo / 2 Mega), identical prices ($4/$6/$8), and identical legality (`legal.rs:179-183` checks only `spend_ok`). Opening `528` Arcana (~2.4%) vs `13,291` Celestial (~60.4%) with median Ante 5/8 cash $36/$32 soundly shows A2 declines ~98% of Arcana offers.

## Other findings & decision impact

- **Other minor bug (`count_opportunity.py:70-73,81-83,164-168`):** `per_kind` only tallies `used_in_pack`/`sold` for `key in TARGETING` while tallying `bought` for all Tarots, making non-targeting rows display `0` despite 23 pack uses and 45 sales in `events`. Also `('spectral', 'non-targeting')` is undercounted by 2 (`71` vs `73`) and `('spectral', 'skip')` inflated by 2 (merged Buffoon skips in `s2 1100385`, `s3 1100544`).
- **Decision impact:** The segmentation bug corrupts `279 -> 259`, `95 -> 102`, and `pack_outcome`/`pack_picks` ratios, so `count_opportunity.py` should be fixed (filter picks by `set == "Tarot"` / `Spectral` and use `mech.skips` + `tag_double` for tag-pack counts). However, every targeting-opportunity headline (`475` Tarot picks, `44` Spectral picks, `78` hand uses, `7` pack uses, `18` bought, `228–232` sold, ~98% Arcana decline rate) holds unchanged.
