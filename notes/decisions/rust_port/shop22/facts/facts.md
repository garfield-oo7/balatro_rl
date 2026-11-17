# shop22 facts (gathered 18 Nov 2026, Linux, before the plan draft)

No games were played. Sources: shop21's committed records (`data/shop21_rao_952000/`), the pinned engine source, and a
scratch probe on three made-up deals (`boss_probe.py`, output `boss_probe.out`).

## F1. Where R-arm games still end (shop21 Stage B, 450 deals x 3 copies, LH2RAOa4)
Antes 5-6 losses: **Boss 505, Big 165, Small 19** (689 = 334 + 355, Sol's figure). Control LH2AOa4: Boss 512, Big
189, Small 29. Source: `blinds.csv.gz`, grouped by ante and slot (command in the campaign log row `facts`).

Boss losses in Antes 5-6, grouped by what a one-hand board score can see (F3), lost / entered:

| Group | Bosses | LH2RAOa4 | LH2AOa4 |
|---|---|---|---|
| One-hand visible | Flint, Psychic, Head, Goad, Club, Window, Plant, Manacle | 123 / 537 (23%) | 124 / 503 |
| Resources (target size, hands, discards) | Water, Needle, Wall | 123 / 189 (65%) | 122 / 181 |
| Face-down cards | House, Fish, Wheel, Mark | 141 / 323 (44%) | 140 / 311 |
| Other | Mouth, Eye, Ox, Arm, Hook, Tooth, Pillar, Serpent | 118 / 565 (21%) | 126 / 534 |

About a third of Ante 5-6 boss encounters (537 of 1,614) are one-hand-visible bosses. They cause about a quarter of
the boss losses.

## F2. The upcoming boss is known at every shop
`reset_blinds` runs at cash-out (`shop.rs:40` at the pinned engine cb107f4d): after a Boss is beaten, the next
ante's boss is rolled before the shop opens. Inside an ante the boss was rolled at the ante start. So at every R
exit, `round_resets.blind_choices.Boss` names the boss of the current ante (after a Boss exit: the new ante's boss).
Shop C already reads it there (`rust_shop_state.boss_target`). Director's Cut / Retcon rerolls happen at blind select,
after the exit. In the real game the boss shows in Run Info during the shop (to be confirmed by the owner, Round 23 Q2).
R's scope ends at the shop after the Ante 6 Boss (out), so the final-ante bosses never reach the scorer.

## F3. What a one-hand score sees (probe: 3 deals x 28 bosses, 218 card subsets each, no jokers)
`boss_probe.out` columns: `live` = the engine's real boss round; `neutral` = R's board (debuffs cleared, face up,
neutral Small Blind); `cleared_boss` = debuffs cleared but the boss blind record kept.
- **Changed by the blind record alone:** The Flint (all 218 subsets lower), The Psychic (162 of 218: fewer than 5
  cards score 0). `cleared_boss` = `live`.
- **Changed only through card debuffs:** Head (hearts), Goad (spades), Club (clubs), Plant (face cards), Window
  (diamonds; no diamond was dealt in the three hands, so no change seen), Verdant Leaf (all cards). `from_dict` does
  **not** re-apply a boss's debuffs to cards whose flag was cleared (`cleared_boss` = `neutral`), so a boss-aware
  scorer must set the debuff flags itself, by the boss's public rule, and a test must pin that rule to the engine's
  own `debuff_card`.
- **Changed through hand size:** The Manacle (hand 7: the board's `hand_size` carries it).
- **Not visible to any one-hand score:** Water (0 discards), Needle (1 hand), Wall (twice the target), House, Fish,
  Wheel, Mark (face-down cards), Mouth, Eye, Ox, Arm, Hook, Tooth, Pillar, Serpent. For these the probe's `live`
  equals `neutral` on every subset.
- The Bell (final) raised an IllegalActionError on the cleared boards (forced card); out of R's scope anyway.

Consequence: a boss-aware version of R's one-hand scorer can differ from R only when the upcoming boss is one of the
eight one-hand-visible bosses (Ante 4-7 pool), and then only where the boss changes which pair passes. The resource
bosses, the deadliest per encounter (65% lost), need a different objective (score against the target with the
round's hands and discards).

## F4. R's firings by exit position (shop21 Stage B, R arm, all copies)

| Exit | Firings | With a full board and an offer | Swaps |
|---|---|---|---|
| After a Boss (next blind: Small of a new ante) | 3,001 | 2,411 | 169 |
| After a Small (next: Big) | 2,976 | 2,368 | 143 |
| After a Big (next: Boss) | 2,787 | 2,308 | 143 |

Every swap had exactly one passing pair or more; 455 swaps in 1,350 games.

## F5. Machines and setups
- Linux: 8 workers (`scripts/machine.py`), `~/.cache/jdvenvs/py-rust023`, jackdaw 0.2.3 official manylinux wheel
  (sha256 07d093d1...). Mac: 12 workers, `.venvs/py-rust023`, jackdaw 0.2.3 official macOS arm64 wheel (cded1ff5...).
  Different wheels, same version; byte identity of games across them is not yet shown (the plan's identity check).
- `ssh mac` works from Linux (key, alias in `~/.ssh/config`). Mac home at 75823d94, `jobs/` empty.
- shop13c finals on Linux: `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/
  shop13c_s{1,2,3}/final.zip`, sha256 164f0d2c / e0a25f7e / 68de30e4 (match the pins). Two other `shop13c_s1`
  files in the backup (shop13 smoke folders) do **not** match and are never used.
- Linux disk is ext4 (no copy-on-write clones): a job copy of the tracked files is about 3.7 GB plus .git 643 MB.
- Shop21 compressed panels on the Mac: Stage B 27 MB, Stage A 7.3 MB.
- Deals of the disk thread's 10-deal LH2RAOa4 test panel are not recorded; shop22 avoids 976000-976099.

## F3 correction (after Sol plan r1, 18 Nov 2026)
The probe had no jokers, level-1 hands and no play history, so it missed bosses that act through them.
`preview_play` plays the hand for real on a copy. Reproduced on deal 961020 (Sol's fixtures): Hook with Raised Fist
changes 191 of 218 subset totals (it discards two held cards first); Ox with Bootstraps 95 (money set to $0 on the most
played hand); Tooth with Bootstraps 218 ($1 per card played); Pillar with every card `played_this_ante` 218; Arm with
level-2 hands 218 (Sol). Water with Raised Fist: 0. Corrected grouping, Antes 5-6 boss encounters in shop21's R arm:
13 bosses can change a one-hand score (Flint, Psychic, Head, Goad, Club, Window, Plant, Pillar, Manacle, Arm, Hook,
Ox, Tooth): **184 of 505 boss losses, 867 of 1,614 encounters**; Water, Needle, Wall 123 / 189; the rest 198 / 558.
"Ante 4-7 pool" in F3 should read "the bosses of Antes 4-6": R's scope runs from the shop after the Ante 3 Boss to
the shop after the Ante 6 Big Blind, so the bosses RB scores are those of Antes 4, 5 and 6.
