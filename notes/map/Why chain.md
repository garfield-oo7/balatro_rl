---
tags: [hub, narrative]
---
# The "Why" Chain: How Each Experiment Led to the Next

Back to [[notes/map/Home|Home]] · See [[notes/map/Experiments|Experiments]] and [[notes/map/Timeline|Timeline]].

Research looks messy in a folder of 1,000 notes, so this page traces the single causal thread behind every move in `balatro_rl`.

## 1. Why reset to v3 at all?
By late November 2026 ([[notes/map/Before v3 - learned shops|Pre-v3 History]]), the learned network (`shop13c`, a small 2×64 MLP) had plateaued for weeks around **0.8%-0.9% panel wins** (1.9%-2.2% fresh in `shop26c`). The 3.50% fresh-deal benchmark (`LHF2RR78AOa4`) came almost entirely from stacking four slow test-time scripts that made **48.2% of active decisions** and took ~73-115 worker-seconds per game ([[notes/decisions/v3/system_audit|system_audit.md]]).
- **Diagnosis:** The network could not see upcoming bosses or skip tags, truncated Arcana/Spectral packs past row 32, lacked `BuyAndUse` and `RerollBoss`, had a shop-blind critic, and paid `-0.02` per step (taxing multi-step shopping).
- **Decision (12 Dec):** Stop adding decision scripts; accept Gemini Neon's [[notes/decisions/v3/ADVICE|ADVICE.md]] reset so fresh networks learn every move themselves, keeping only [[notes/map/Joker reorder AO1|Joker Reorder (AO)]] ([[notes/map/Owner decisions|Owner Decisions]]).

## 2. Why build `v3.0` before the entity network?
Rather than coding for weeks before seeing data, [[notes/decisions/v3/ADVICE|ADVICE.md]] split the reset into two stages:
- **[[notes/map/v3-0|v3.0]]** shipped first on a fast `[128, 128]` MLP with [[notes/map/Observation v3|obs v3]], [[notes/map/Reference shop rows|Reference Shop Rows]] (chosen via `D-caps` when [[notes/decisions/v3/p0/report|P0]] proved 192/640 overflowed), a pooled shop-aware critic, [[notes/map/v3 reward|v3 Reward]], and long-horizon PPO (`gamma=0.998, lambda=0.98`).
- **Result (13 Dec):** **8.3% V3_DEV wins** (249/3,000) with no decision scripts beyond `AO1` (`data/v3/v3_dev_eval.csv`). The scripted benchmark's 3.50% was measured on other games, so the two numbers are not comparable game for game ([[notes/map/Evaluation blocks|Evaluation blocks]]).
- **Side discovery:** Copy `s3` hit one training dead end (`TRAIN3x1_40292`), which revealed the real-game [[notes/map/Dead ends and softlock-as-loss|Immolate Softlock (Dead End)]] and produced two fixes: a visit-cap crash fix and counting v3 softlocks as a loss (`-1`).

## 3. Why run `Ablation A` (`v3.0-myopic`) right after `v3.0`?
[[notes/map/v3-0|v3.0]] changed many ingredients at once. Did its 8.3% win rate come from better sight, actions, and critic, or from the longer horizon (`0.998 / 0.98`) and new skip-neutral reward?
- **[[notes/map/Ablation A|Ablation A]]** reverted *only* `gamma` (`0.99`), `gae_lambda` (`0.95`), and the reward (back to legacy).
- **Surprise result (14 Dec):** It won **11.6%** (347/3,000), beating [[notes/map/v3-0|v3.0]] on all 3 copies (+3.3 pts) and learning much faster early ([[notes/decisions/v3/ablation_a/readout_draft|Ablation A readout]]).
- **Catch:** Changing five things at once left the cause ambiguous, and the legacy reward triggered the [[notes/map/Replay loophole|Hieroglyph Replay Loophole]] (~30% of games bought Hieroglyph for double-paid blinds) while punishing skipping to zero. (Also, three mysterious kills during A led to running all long jobs under [[notes/map/Guard and supervisor|launchd]].)

## 4. Why run `Ablation A2` (`v3.0-short`) before `v3.1`?
We could not adopt the legacy reward (it breaks softlock-as-loss and has the Hieroglyph loophole). So the council recommended isolating the horizon alone under the clean [[notes/map/v3 reward|v3 Reward]] ([[notes/decisions/v3/ablation_a2/hypothesis|A2 hypothesis]]).
- **[[notes/map/Ablation A2|Ablation A2]]** kept everything in [[notes/map/v3-0|v3.0]] (plus the softlock/visit-cap fixes) and changed *only* `gamma=0.99, gae_lambda=0.95`.
- **Result (15 Dec):** **13.6% V3_DEV wins** (408/3,000, +5.3 pts over v3.0, all 3 copies higher, **0** Hieroglyph buys). The shorter horizon alone carried and exceeded A's gain while keeping the loophole-free reward ([[notes/decisions/v3/ablation_a2/readout|A2 readout]]).
- **New question raised:** A2 skipped **4.84 blinds/game** (mostly Polychrome/Holographic/Foil tags). Because expert play warns late skips are rarely worth a lost shop ([[notes/map/Expert strategy report|Balatro Strategy Insights (REPORT)]]), the owner opened a dedicated skip-tag watch ([[notes/map/Blind skipping and skip tags|Blind Skipping and Skip Tags]]).

## 5. Why `v3.1` now, and what comes right after?
With the horizon settled (`0.99 / 0.95` + [[notes/map/v3 reward|v3 Reward]]), **[[notes/map/v3-1|v3.1]]** isolates the second half of the reset (Ablation B): replacing the flat MLP (which dumped 11,520 menu floats into the actor trunk and shut off above 8 hand cards) with the [[notes/map/Entity network|Entity Network]] and `hand_cap=32` via [[notes/map/Slot head and hand_refs|hand_refs]].
- **While `v3.1` trains (live 15 Dec):**
  - An early worry (4-6× smaller `approx_kl` than A2) was investigated and explained as benign architecture mechanics in [[notes/map/KL and PPO update size|KL and PPO Update Size]]; by 1M-2M steps `v3.1` passed A2 on training blinds.
  - **[[notes/map/Two-step Tarot targeting|Two-Step Tarot Targeting]]** is being built alongside `v3.1` (owner decision 15 Dec) to test next against `v3.1` and remove the 92:1 flat-combo skew in Arcana packs.
- **After `v3.1` and targeting:** **[[notes/map/v3-2 late-ante curriculum|v3.2 Late-Ante Curriculum]]** (40% mixed Ante 4-7 starts to attack the Ante 5-8 cliff) and finally the 6-copy **[[notes/map/January confirmatory run|January Confirmatory Run]]** on untouched `V3_CONF_2` and the 300-seed panel.
