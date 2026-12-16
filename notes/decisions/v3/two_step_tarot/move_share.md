# Move entries for arms M and J against the legal set (16 Dec 2026, measured)

## Flat move entries for arms M and J compared with today's legal set (measured, 16 Dec)

**Probe:** `/private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-a2-two-step-tarot-cfa6d62d2c14528c/0c89ef5d-264e-42e9-9df3-90622554ac6f/scratchpad/move_share_probe.py`. Raw output is in `probe_out.txt` in the same folder.

```
cd ~/personal_projects/balatro_rl/jobs/v3a2/run/scripts && PYTHONDONTWRITEBYTECODE=1 RAYON_NUM_THREADS=1 OMP_NUM_THREADS=1 ~/personal_projects/balatro_rl/.venvs/py-v3a2/bin/python <probe> 20000
```

- **Setup:** I used A2's manifest flags (`manifest.json` args): honest+discard menu, 2,304 actions, max_steps 1000, shop_actions, obs v3, reward v3, visit cap 30.
- **Engine:** I used the A2 job copy's native module (`py-v3a2`). Its `bn.JACKDAW_SHA` is cb107f4d, the same as the manifest's `jackdaw_source_commit` (manifest:72).
- **Run:** 20,000 decisions per policy, one core, 43.6 s. Deals were game seeds 4242001 onward: 2,266 for the random policy and 1,271 for the greedy one. None is in 1100000-1100999. Nothing new appeared under `jobs/v3a2/run`.
- **Policies:**
  - Uniform random over legal entries dies in Ante 1 and almost never holds jokers.
  - A scripted greedy policy (best honest-menu PlayHand, buys and picks preferred) reached Antes 2-6 in 257 of 1,271 games and held up to 5 jokers. Its joker mix is a heuristic's, not A2's. The J share at a given joker count k does not depend on the policy.
- **Formulas:** M = n(n-1) with n capped at 8, counted only in selecting_hand and Arcana/Spectral packs. J = k(k-1).

### Per phase (greedy policy)

| phase | n | legal med / p90 | hand med (max) | jokers med (max) | M/(L+M) med / p90 | J/(L+J) med / p90 |
|---|---|---|---|---|---|---|
| selecting_hand | 9443 | 436 / 441 | 8 (14) | 0 (6) | 0.11 / 0.11 | 0.00 / 0.02 |
| blind_select | 4080 | 2 / 6 | 0 | 0 (6) | none | 0.00 / 0.67 |
| shop | 3760 | **6 / 9** | 0 | 1 (6) | none | 0.00 / 0.67 |
| round_eval | 1308 | 1 / 1 | 0 | 1 (5) | none | 0.00 / 0.92 |
| pack Arcana | 450 | **103 / 197** (max 430) | 8 | 1 (5) | 0.35 / 0.64 | 0.00 / 0.13 |
| pack Spectral | 55 | **14 / 46** (max 117) | 8 | 3 (5) | **0.80 / 0.92** | 0.31 / 0.57 |
| pack Buffoon | 340 | 3 / 7 | 0 | 0 (5) | none | 0.00 / 0.46 |
| pack Celestial | 300 | 7 / 11 | 0 | 2 (5) | none | 0.22 / 0.65 |
| pack Standard | 264 | 7 / 11 | 0 | 2 (5) | none | 0.25 / 0.67 |

The random policy gave the same legal counts in hand play: 436 with discards left and 218 without (p10 218). That 218 mode is where M's p90 of 0.20 comes from. Its Arcana packs had legal med 86, p90 180 and max 349, with M share 0.39 / 0.68.

### J share by joker count (median legal at that k; greedy)

| k (J adds) | hand play | blind_select | shop | round_eval | Arcana | Celestial/Standard | Spectral |
|---|---|---|---|---|---|---|---|
| 2 (2) | 0.00 | 0.33 | 0.29 | 0.67 | 0.02 | 0.22 | 0.14 |
| 3 (6) | 0.01 | 0.55 | 0.46 | 0.86 | 0.05 | 0.43 | 0.32 |
| 4 (12) | 0.03 | 0.67 | 0.60 | 0.92 | 0.09 | 0.55 | 0.46 |
| 5 (20) | 0.04 | 0.74 | 0.69 | **0.95** | 0.15 | 0.65-0.67 | 0.47 |

### What this means
- **Odds against today's moves:** with 5 jokers, J's moves outnumber the real entries 20:1 at round_eval (1 legal entry), 20:7 at blind_select and 20:9 in the shop. M outnumbers them 56:14 (4:1) in a median Spectral pack and 56:103 in a median Arcana pack. The 92:1 Tarot-combo skew went the other way: combos crowded out the real picks. Here moves crowd out progress actions, worst at round_eval and in Spectral packs.
- **Cost at the start of training (my arithmetic from the measured shares, ignoring the undo mask):** a policy that is nearly uniform over legal entries would take about p+p²+p³+p⁴ moves before it acts.
  - Shop at k=5 (p=0.69): 1.73 moves per decision.
  - round_eval at k=5 (p=0.95): 3.5 of the 4 allowed moves.
- **Hand play:** M adds 11% and J at most 4%. Both are small next to the 436 combos.
- **Arcana's 0.35 is measured against today's flat Tarot combos.** If arm T replaces those combos with stepped targets, M's share in Arcana would be far higher.
- **Swaps today:** the table already holds 16 swap/sort entries in hand play (table med 452), all masked. `wrapper_mask` masks every idle type (`native/crates/balatro_native/src/table.rs:270-276`, `is_idle` at :69-71). The entries are listed only in selecting_hand, and for jokers in the shop (`table.rs:161-162, 172-187`). Jackdaw itself allows hand swaps in Arcana/Spectral packs (`legal.rs:125-135`) and joker swaps in every state (`legal.rs:211-224`).

### Open question for the design
The snapshot hand reached 9-14 cards in 531 of 9,443 hand-play decisions, from hand-size skip tags and more often under the random policy's blind skips. The v3 obs and table address only 8 cards: the 218-combo budget is subsampled (`table.rs:32, 117`) and `entity_counts` caps at 8. Without the cap, M on those hands would be median 110 and at most 182 pairs, not 56. The plan says "56 pairs at 8 cards" (`build_plan.md`) and needs to choose between the two.
