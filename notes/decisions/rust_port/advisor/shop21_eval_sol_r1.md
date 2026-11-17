AGREE

Fresh independent GPT-6.1-Sol Stage B result and loophole review, 17 Nov 2026 SGT. **HELPS stands; the observed gain passes the loophole review. R can join the reference shop rule as LH2RAOa4 for these three fixed shop13c copies.** The result is increased mean blinds on fresh confirmation deals, with wins descriptive; it does not establish a general training-recipe improvement or a win-probability effect (P:295-307,324-329; independently recomputed D results below).

References: **P** = [frozen plan](/Users/garfield007/jru/main/notes/decisions/rust_port/shop21_plan.md:1); **R** = [replacement rule](/Users/garfield007/jru/main/scripts/replacement_rule.py:1); **C** = [checker](/Users/garfield007/jru/main/scripts/shop21_check.py:1); **S** = `/Users/garfield007/jru/main/scripts/`; **E** = `/Users/garfield007/jru/native_obs/jackdaw-src/crates/jackdaw-core/src/`; **B** = `/Users/garfield007/jru/main/notes/decisions/rust_port/shop21/results/stageB/`; **A** = `/Users/garfield007/jru/main/notes/decisions/rust_port/shop21/results/stageA/`; **D** = [raw results.json](/Users/garfield007/jru/shop21_work/stageB_games_B_952000/results.json); **L** = [campaign log](/Users/garfield007/jru/main/notes/decisions/jackdaw_rust_upgrade_campaign.tsv:738). File:line references using these aliases name files under those roots. A selector such as `D: s2/LH2RAOa4/rao_log[seed=952175,visit=16]` selects a job in `results[]` by agent copy and arm, then a stream row. Below, **control** means LH2AOa4 and **R arm** means LH2RAOa4.

## Must-fix

None for the result, evidence gates, loophole clearance, or frozen HELPS route. Independent raw-data calculations give **P = +0.340000**, **95% CI [+0.2538298332,+0.4261701668]**; every copy exceeds its required 45 exposed games, and the validity, identity and prefix checks pass. The prescribed order therefore reaches HELPS and its reference-rule route (P:299-329; C:717-741; D: all six jobs, `rows`, `blinds`, `game_end`, `rao_log`, `rao_track`; Checked below).

## Should-fix

1. **No numerical correction to the coordinator's Stage B result row is needed. Preserve its qualifications in the owner write-up.** L:738 reproduces, including the corrected all-positive-control next-blind ratio population. Its pending-review label was appropriate when written. The route is now justified, but must remain a test-time rule on these three fixed copies, with deals as the units and mean blinds as the primary outcome. The descriptive wins are **44/1,350 versus 31/1,350**, or **3.26% versus 2.30%**; neither the blinds CI nor three fixed copies establishes a win-rate effect across newly trained agents. The next-blind **279/362** is a best-hand-score comparison, not a blind-win rate or calibrated board-ranking accuracy (L:738; P:228-235,281-283,295-307; D: `rows`, `hands`, first `rao_track` per game).

2. **Carry the existing pad-fixture gap honestly; do not repeat the panel for it.** The Stage A reviewer identified the promised inert-pad assertions as absent, and the coordinator explicitly recorded that they were not written. R still selects a non-Stone pad and overrides only its own board instance; the scorer resets its scoring fields. Keep that limitation in the close-out and add the narrow fixture when this code is next changed; it is not an observed Stage B failure or a reason for another broad verification pass ([Stage A review:21](/Users/garfield007/jru/main/notes/decisions/rust_port/advisor/shop21_stageA_sol_r1.md:21); L:733; P:138-142; R:222-225,290-293; S/rust_score.py:949-962).

3. **Finish the ordinary publication trail and respect the pause.** This review clears the result; the coordinator still owes the notebook/results-page/README/data close-out and published URLs. The result row itself says the write-up is next. No new experiment is authorized by this review while the owner's disk-space pause remains (AGENTS.md:87-108; notes/campaign_protocol.md:48-67; L:737-738).

## Loophole review

### Actual board improvement, including Bootstraps and Blueprint

The evidence supports stronger play in the simulator rather than an accounting or cap artefact: the controls agree before intervention, actual recorded hand scores usually rise immediately afterward, and the additional progress is backed by ordinary beaten-blind rows. There are **375** first-swap games; all next played blinds match on `blind_index`. Scores are higher in **279**, lower in **83**, tied in **13**, with no missing/null/non-finite/zero-control cases. Over all 375 score pairs, mean difference is **+2,529.60576**; mean realized relative gain is **+0.3252472011**, versus mean predicted r **+0.4418174507**. These are mechanism diagnostics, not a second effect test: each recorded maximum depends on the hand player and when the blind ends (D: first `rao_track`, joined to both arms' `blinds` and best finite `hands.chips * hands.mult`; P:228-235,281-283; C:452-494).

**Bootstraps is bought 31 times; Blueprint 28.** Bootstraps purchases leave cash **$25-$127, median $62**. Each replacement is scored at the engine's actual post-trade dollars, and Bootstraps reads that money for its Mult. Blueprint is scored in the order AO will produce; the engine copies the joker to its right. For example, all three copies on **deal 952014, first swap visit 15** put Blueprint immediately before Swashbuckler at the next blind. These are visible money and ordering synergies. Copiers, Bull and Bootstraps cannot be sold by R under the frozen classes; all executed sales/buys satisfy those classes (D: R-arm `rao_log[outcome=swap,buy_key=j_bootstraps|j_blueprint]`; `rao_track[seed=952014,first=1]` and corresponding next `blinds.entry_board`; R:112-115,138-140,295-305,329-340,346-365; E/joker/batch_b.rs:197-204; E/joker/mod.rs:299-321).

### Large r values are finite score ratios with visible synergies

All **455** logged r values reproduce as `mean_new / mean_old - 1`; all logged means/ratios are finite and every executed pair has r >= 0.15, positive lower bound and a >= $25. The largest **r = 8.8201599747** is **s2/deal 952175/visit 16**: Even Steven -> Swashbuckler, estimated mean **7,126.125 -> 69,979.6875**, cash **85 -> 84**. The next real board contains a **$45-sell-value Egg**, plus Stuntman, Blue Joker and Cavendish; Swashbuckler has **+52 Mult**, exactly the other jokers' sell values **45+3+2+2**. Its next recorded best hand is **64,872 versus 30,000** in control; this game gains **7 blinds**. The same deal's s1/s3 swaps have r **4.06934/5.73737**, visible +52/+55 Swashbuckler Mult, and each gains **1 blind**. Egg's accumulating sell value, Swashbuckler's Mult and Cavendish's xMult explain why a relative score gain can greatly exceed 1; r is not a probability (D: these copies' `rao_log[seed=952175]`, next `blinds.entry_board`, `hands`, `rows`; E/joker/batch_d.rs:714-725; E/cards.rs:334-341; E/joker/batch_b.rs:178-182).

Another large estimate, **s1/deal 952097/visit 13**, replaces Raised Fist with Stuntman: r **3.46038**, next real best hand **17,670 versus 4,402**, and **+10 blinds**. Stuntman's chips and hand-size trade-off are represented in the engine-derived post-trade board, rather than guessed from a joker label (D: identified `rao_log`, next `blinds`, `hands`, `rows`; R:346-365; E/joker/batch_b.rs:185-187). I did not replay these games or regenerate their 32 sampled engine scores; these checks use the saved estimates, actual subsequent play and source.

### Money and the five sales above purchase price

All **910** RAO sale/buy events reconcile, in pairs, with the **455** swaps: expected keys/actions, sale cash, purchase price and `a = dollars + sell_value - cost`. Every pair has its two action hashes. Across swaps the rule **spends $1,546 net**; net cash changes range from **-$11 to +$2**, and after-cash ranges from **$25 to $140**. There is no free repeated payout in those records (D: R-arm `events[rule=RAO]`, joined in game order to `rao_log[outcome=swap]`; R:522-568).

Exactly five trades increase cash; the table also gives that copy/game's final blinds difference, not the isolated effect of the individual trade (D: identified swap rows and paired `rows`):

| Copy / deal / visit | Trade | Sale / price | Cash before -> after | Paired blinds difference |
|---|---|---:|---:|---:|
| s1 / 952366 / 11 | Bloodstone -> Joker | $3 / $2 | 30 -> 31 | 0 |
| s2 / 952279 / 16 | Misprint -> Baseball Card | $10 / $8 | 87 -> 89 | +2 |
| s3 / 952044 / 16 | Fibonacci -> Sly Joker | $4 / $3 | 75 -> 76 | 0 |
| s3 / 952145 / 9 | Baron -> Sly Joker | $4 / $3 | 40 -> 41 | 0 |
| s3 / 952167 / 15 | Arrowhead -> Joker | $3 / $2 | 71 -> 72 | 0 |

The $10 Misprint is explicable: the immediately preceding board holds Gift Card, and Misprint has `extra_value=8`, `sell_cost=10`; the sale event shows **87 -> 97** before buying the $8 Baseball Card. Gift Card normally increases other cards' sell value. The five trades create only **$6 combined**, through exchanging distinct cards; four corresponding game differences are zero. As a post hoc influence check only, dropping all three copies of those five deals leaves **+0.337079 mean blinds over 445 deals**. The frozen verdict uses all 450 deals (D: s2/R arm, deal 952279, preceding `blinds.end_board`, RAO `events`; E/joker/batch_d.rs:728-742; P:344-346; D: all paired `rows` with those five game seeds excluded for this descriptive check).

### R reselling its own buys and agent undoing

There are **10** R resales of its own earlier purchases. Joining `rao_track.bought_sid` to the later swap's `sell_sid` verifies the same physical joker in each case. They occur after **1-6 completed blinds**, replace it with a different key, and **every later trade spends $2-$5 net**. None is an immediate sale/buy cash cycle. This behavior is explicitly allowed and correctly kept separate from the agent undoing R (P:110-111; R:632-651; D: `rao_track[removed_by=R]` joined on copy/deal/removed_visit to `rao_log`):

- s1: **952193 Crafty -> Blue Joker (3 blinds, -$2); 952224 Blue Joker -> Stuntman (3, -$5)**.
- s2: **952019 Misprint -> Bootstraps (2, -$5); 952112 Shoot the Moon -> Wily (1, -$2); 952152 Swashbuckler -> Supernova (6, -$3); 952378 Scary Face -> Crazy (1, -$4); 952392 Abstract -> Blue Joker (1, -$3)**.
- s3: **952116 Scholar -> Shoot the Moon (2, -$3); 952136 Smiley -> Clever (3, -$2); 952157 Gluttonous Joker -> Scary Face (1, -$2)**.

Other retention outcomes are **261 held to game end, 182 agent-shop sales, 2 agent-blind sales, zero destruction/disappearance**. One-blind follow-up is complete for **455/455**, with **57/455 = 12.53%** sold by the agent within one completed blind. At three blinds, **399 eligible, 56 censored**, with **128/399 = 32.08%** sold within three. These are useful next-design diagnostics, but Stage A's resource stop rules are not newly applied as Stage B effect criteria (D: `rao_track`, removal versus game-end recorder counters; P:221-235,248-284,299-307; C:497-524).

### Step counts, caps and termination

Every game reconciles `engine_steps = steps = agent_steps + AO swaps + R steps`; R takes exactly **910 steps = 2 x 455 swaps**, and no-op firings contribute zero R steps. Every game's R firing count equals its scoped AO exits. R's executor checks legality and live-versus-pre-flight board/cash, raises on a refused buy, compensates the cap by one per engine step, and leaves whole-game cap restoration to `play_seed`. The complete successful records and logs show no execution failure; this review did not replay mask/pre-flight states (D: `rows`, `ao_log`, `rao_log`, `rao_track`; R:533-568,571-592; S/rust_scripted_shop.py:1224-1236,1379-1412).

The largest positive step change, **s2/deal 952388**, is **78 -> 175 (+97)**: **+87 agent steps +4 AO steps +6 R steps**. It survives **9 additional blinds**, from losing to Ante 4 Wall to losing to Ante 7 Eye; recorded hands rise **24 -> 52**, discards **7 -> 25**, shop events **24 -> 53**. At equal blinds, the largest absolute changes are **-14** (s2/952196: agent -17, AO +1, R +2; fewer hands/discards against the same Ante 5 Water) and **+13** (s2/952219: agent +7, AO +4, R +2; same Ante 6 Needle). These changes reconcile to ordinary actions. No game reaches the cap: maximum engine steps are **231**, maximum agent steps **214**, below the stated **600** allowance; there are no truncations (D: selected and all `rows`, `blinds`, `events`, `game_end`; S/rust_scripted_shop.py:1227-1229). I found no step-count anomaly explaining the gain.

### Mr. Bones and where the extra blinds occur

There are **three Mr. Bones saves per arm**, all in identical no-swap games: **s1/952364**, **s2/952364** (Ante 6 Wheel, chips **38,880/32,913** against **40,000**) and **s2/952394** (Ante 6 Water, **23,343/40,000**). In each case Mr. Bones is on the entry board and absent at the end; its save condition allows at least one quarter of the target and dissolves it. Thus these legitimate saves make **zero contribution to the arm difference** (D: selected `blinds[blind_no=18]`, `entry_board`, `end_board`, paired `rows.rao_swaps`; E/joker/batch_d.rs:773-790).

The net **459 additional beaten blind rows** break down as follows, pooled over three copies; divide by **1,350 games** to recover P=+0.340. These are net counts of actual beaten rows, not inferred progress from ante reached (D: both arms' `blinds[outcome=beaten]`, grouped by `ante,slot`, joined back to `rows.blinds`):

| Ante | Small | Big | Boss | Net extra blinds |
|---|---:|---:|---:|---:|
| 1-3 | 0 | 0 | 0 | 0 |
| 4 | 0 | 0 | +11 | +11 |
| 5 | +17 | +28 | +40 | +85 |
| 6 | +44 | +57 | +52 | +153 |
| 7 | +53 | +47 | +34 | +134 |
| 8 | +34 | +29 | +13 | +76 |

Boss gains are spread across encounters: Ante 4 **Wall +3**; Ante 5 **Hook +5, Mouth +5, Psychic +4**; Ante 6 **Tooth +7, Head +5, Mouth +5, Eye/Plant/Window +4 each**; Ante 7 **Tooth +5, Ox +4, Needle/Water +3 each**. Local negative boss counts include **Ante 5 Wall -1** and **Ante 6 Ox -1**. The **13 net additional Ante 8 boss clears** are **Crimson Heart +6, Cerulean Bell +3, Amber Acorn +2, Verdant Leaf +2**, with Violet Vessel unchanged. This spread does not look like a single boss/accounting loophole. Later-ante counts also reflect more games reaching those bosses, so they do not isolate a conditional boss-specific treatment effect (D: `blinds[outcome=beaten,boss=true]`, grouped by `ante,blind_key` in each arm).

## Checked (recomputed numbers)

### Primary, exposure and coverage

For each deal d I computed `x_d = mean_k(R_blinds[k,d] - control_blinds[k,d])` over the three fixed copies, then `mean(x_d)` and `1.96 * sample_sd(x_d) / sqrt(450)`. I used standard-library arithmetic over raw records, not the project checker's calculation (P:296-298; D: `rows`):

| Copy | R mean blinds | Control mean blinds | Difference | 95% CI | Better / worse / same deals | Games with swap / swaps |
|---|---:|---:|---:|---|---:|---:|
| s1 | 15.362222 | 15.082222 | +0.280000 | [+0.152670,+0.407330] | 55 / 16 / 379 | 132 / 154 |
| s2 | 15.093333 | 14.713333 | +0.380000 | [+0.235644,+0.524356] | 59 / 9 / 382 | 120 / 153 |
| s3 | 15.311111 | 14.951111 | +0.360000 | [+0.229794,+0.490206] | 59 / 9 / 382 | 123 / 148 |

**450 deal units; sd 0.9326251422869406; P +0.340000; half-width 0.08617016682237882; interval [+0.2538298331776212,+0.42617016682237885].** Deal-mean differences are positive/negative/zero on **132/28/290** deals. Exposure is **29.33%/26.67%/27.33%**, above the required **ceil(0.10 x 450)=45** games in every copy. Exactly six expected cells exist, each containing deals **952000-952449 once**, hence **2,700 games**, 1,350 per arm (D: `results[].agent,arm,rows`; P:295-307; B/stageB_readout.txt:1-10).

### Prefix identity and validity

Independently compared every field of keyed blind rows through the recorder count before the first swap: **375 swapped games, 4,553 preceding complete blind rows, zero mismatches**. Recorded hands through that boundary and shop events before the first RAO event also agree. For **975 no-swap games** (**318/330/327** per copy), the complete run row after dropping only `rao_*`, every blind row, every hand row, all shop events and terminal row agree end to end, including step counts (D: paired `rows`, `blinds`, `hands`, `events`, `game_end`, first `rao_track`; P:331-338; C:300-328).

Across all 2,700 games: **zero masked actions, dead ends or truncated games; one terminal row per game; no repeated played blind_index within a game; blinds in 0-24; beaten blind-row count equals `rows.blinds`; `won` iff 24 blinds**. All AO and R step/swap/firing counts reconcile to their logs. Failure attempts total **4,510 current boards +22,699 pre-flights =27,209**, with **zero current/pre-flight/replacement-score failures**. These reproduce the reported validity gates and the result row's failure denominator (D: `rows`, `game_end`, `blinds`, `ao_log`, `rao_log`, `rao_track`; B/validity_B.json: `gates`, `prefix`, `cells`; C:215-278).

### Freeze, pins, code and sizing

Independently hashed the actual bytes and checked the readout/validity bindings (P; A/sizing_record.json; B/E21_B.json, validity_B.json, stageB_readout.json; D):

- Plan: **da8d17bda05193b5aca41b7565f40b9ca945ef104c29e3e61cc8e3bde5dfb35d**.
- Raw results: **9ef85cbe9015b93dfb853ca75e1c18b06cd5e49752dc47265ca02e9602e8f5b9**, matching B/results_B.sha256 and both JSON input bindings.
- Sizing record: **fa4eb6b77e127724e4d2ce4fecd878f5336948ac75f56f1abacbf6865d671fa8**; expected identities: **ed82bc4b51e64d13a16fb3979f485cd58b10d010e6dbd0d8ce71064928ea7fe9**; validity: **e14b670000fd7b27ca9b51d9acf8ec8599feed18e1cd05db42af438c61165b35**.

Every raw job identity equals its E21_B cell. Removing only `rao` recovers the historical shop20 LH2AOa4 identity for that copy. The R identity's digest recomputes to **1a1ade4acaf6ef17604855030d0043207be9b5b5c9aac947570cdd401a4951b1**; its constants and class lists match the current source, and all four requested scripts are byte-identical between main and `/Users/garfield007/jru/shop21_work/run_b`. I hashed the three actual run_b model files: **164f0d2c... / e0a25f7e... / 68de30e4...**, matching their full recorded hashes, and the pinned wheel at `/Users/garfield007/jru/wheel023/jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl`: **cded1ff536fd55edd5ef2499b4710f5123916c282f1970b669793437c17c4cd1**, matching every job (D: `identity`; B/E21_B.json: `cells,models,rao_digest`; `notes/decisions/rust_port/shop20/results/out/E20.json: cells`; R:87-99,102-140,178-199).

The frozen sizing arithmetic gives `max(0.8257868595 * sqrt(149/134.311),1.109)=1.109`; raw N **430**, rounded N **450**, range **[952000,952450)**. Its sizing/launch rows precede Stage B; no extra confirmation games or outcome-driven extension appear in the supplied result block (A/sizing_record.json; P:308-317; L:732-735; B/status.txt:1-7; D: `seed_offset,n,rows.seed`).

Public-input protection remains as reviewed: scrubbed/public-key-ordered pool, local deterministic samples, fresh NOPEEK board RNG, engine-derived post-trade states, hidden/Stone exclusions, base invariants and asserted live/global isolation. The scorer retains each board's own dollars. Source inspection supports this; I did not rerun perturbation fixtures or claim raw records alone prove all no-peeking properties (R:207-309,329-365,439-486,571-592; S/rust_score.py:1001-1030; P:124-178,449-466).

I read AGENTS.md, campaign protocol step 6, the frozen plan including sections 12/12b, the three earlier plan reviews, the Stage A review, the supplied Stage B artifacts and cited implementation/engine source. Only this report was written. Diagnostics used isolated `~/jru/venvs/py-rust023/bin/python -I`, standard-library parsing/arithmetic/hashing and thread limits of one, with no project imports, builds, tests, games, training, delegated agents, installation, commits or git mutations. The project-named benchmark-checklist/principles/technical-writing/unslop skills were absent from the local locations searched; I do not claim to have applied them.

## Next-pass view

**After the disk-space pause is lifted and the owner approves a new frozen plan, test a boss-aware replacement scorer against unchanged LH2RAOa4 on fresh deals: R helps, but its current neutral-Small-Blind estimate ignores the encounter, while 334+355 R-arm losses still occur in Antes 5-6.** This is a hypothesis for the next experiment, not a conclusion that boss awareness will help or permission to launch; the immediate work is close-out and the disk review (S/rust_score.py:1017-1023; D: R-arm `blinds[outcome=lost]` grouped by ante; L:737; notes/campaign_protocol.md:58-67).
