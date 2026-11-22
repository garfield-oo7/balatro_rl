# Audit of taggarttufte/balatro-rl and balatro-1v1: what happened, and what we could adopt

22 Nov 2026, about 20:50-21:40 SGT. Coordinator: Opus 5.5 (high) in the `taggarttufte-audit` thread on lostcase.
Council: tstack `council` skill, one round, three seats (section 7). **Every recommendation here is a proposal. This
thread starts none of them.** It changed no code, ran no experiment, and did not touch Round 29 Stage B or the Mac.

## 0. In short

- **Their 2.35% plateau was measured on a broken game.** The July 2026 self-audit found that the simulator paid no
  money for beating a blind, reset the deck to 52 plain cards every blind, ignored joker order in scoring, used tarots
  on no card, never opened booster packs, and gave the Red Deck 3 discards instead of 4. The "search, not scale"
  conclusion rests on that game.
- **The 5.5x scale-up does not test capacity.** It ran one training seed for 184 of 1,000 iterations, started from
  scratch (Runs 1, 3, 5 and 6 started from V6 weights; Run 4's start is not recorded), and reached 0.16%: about 15
  times lower than the run it was said to match.
- **The successor rebuilt the engine from the game's own random numbers.** The RNG matches LuaJIT bit for bit,
  including the shipped 2.0.5. The engine matches 126 seeds of shops, packs, vouchers, bosses and tags through Ante 8.
  Two findings matter for search. Their MCTS saw the true future until it was determinized. An analytic hand player
  then beat that MCTS 57 of 58, but the MCTS had been *trained* while it could see the future.
- **jackdaw already has most of what they built**, and checks it against the running game rather than against seed
  analyzers. We have also had three of their failures ourselves: two are fixed, and the third (joker order in training) is being
  addressed by shop26 (section 4).
- **Our remaining risk is in our own wrapper and scripted layers**, which no engine check covers. The council's
  top proposal is a one-off reachability readout over existing panel outputs (section 5, P1).
- **Correction to the brief.** The current baseline LH2RR78AOa4 won 7, 8 and 13 of its 300 panel games, 28 of 900
  (about 3.1%), not "about 1%" (`data/jackdaw_0.2.3/shop_baseline/shop13c_s{1,2,3}+ov2+shopLH2RR78AOa4/runs.csv`,
  column `won`). The 1% figure is the older own-shop result (shop03, 8 of 900).

## 1. Setup, sources and blockers

**Clones** (scratch area outside balatro_rl; nothing vendored, no submodule):

| Repo | Path | Commit |
|---|---|---|
| taggarttufte/balatro-rl (archived) | `/home/lostcase/refs/taggarttufte/balatro-rl` | main `636ae6eeb062a80c044088a384a788b847908dad` |
| same, branch `origin/mp/campaign` | same clone | `e59e640d4d45d64ce8b8ce22465b4f5a01062325` (holds `results/SIM_AUDIT_2026-07-29.md`, `results/V9_BRAINSTORM_2026-07.md`) |
| same, branch `origin/fix/sim-fidelity-2026-07` | same clone | `4411dbfcf514e6a40df58ec1f23a3ddf0cb8c20c` (the audit fixes) |
| taggarttufte/balatro-1v1 | `/home/lostcase/refs/taggarttufte/balatro-1v1` | main `1a6b147ae71957d438a2364748d4306864ac388d` |
| t3dotgg/tstack | `/home/lostcase/refs/tstack-src` | `11e37a74d0a6868c121cd0910ab2b3bd9873b92a` (no fork or checkout existed locally or under garfield-oo7) |

The sim audit is not on balatro-rl's `main`. Read it with
`git -C /home/lostcase/refs/taggarttufte/balatro-rl show origin/mp/campaign:results/SIM_AUDIT_2026-07-29.md`, or as
`docs/SIM_AUDIT_2026-07-29.md` in balatro-1v1 (a copy with a short header).

**Our side, as read:** the jackdaw 0.2.3 Rust source at `/home/lostcase/personal_projects/jackdaw-wt/score-api-023`
(`cb107f4`); the Linux setup reports the official wheel `jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl`, sha256
`07d093d1...` (`scripts/balatro_wrappers.py:459`). That this source built that wheel is assumed, not proven (Sol).

**Blockers and limits:**
- None of the three named council models was missing (section 7).
- **Neither external repo has a licence** (GitHub `licenseInfo: null`). We may read and learn. We must not copy their
  code, their 126-seed corpus or their fixtures into balatro_rl.
- Their 126-seed corpus covers generation only. Per-blind deck order is marked unverified
  (`balatro-1v1/oracle/schema.md`, `deck_order_unverified`; `oracle/SOURCES.md:101-102`).
- Nobody ran their code. All their numbers below are as reported in their files.

## 2. What happened in balatro-rl (March to August 2026)

One author, about 366 hours of compute on a Ryzen 9 7950X with an RTX 3080 Ti
(`results/PROJECT_RETROSPECTIVE.md`, "Compute Cost Accounting"). First commit 19 Mar 2026, archive notice 25 Aug 2026.

### 2.1 The version arc

| Version | What changed | Result as written | What it measured |
|---|---|---|---|
| V1-V3 | Live game through a Lua mod: file IPC, then Ray, then sockets | < 0.01% | 0.08 to 14-39 steps/s; the game's memory growth killed runs |
| V4 | Own Python sim (~1,000 steps/s), pre-ranked hand combos | "35k+ wins" | Fixed training seeds (memorised) and a Burglar joker that multiplied chips |
| V5 | Two PPO agents, play and shop, joined by a 32-d message | 0% in 12 runs | The shop agent saw about 0.1% of steps; the sim paid no blind money (audit C1) |
| V6 | One agent, random seeds, first joker audit (~30% wrong), 20 pre-ranked combos | 1.9% | The agent took combo 0 almost always; 80% of games ended at Ante 1 |
| V7 | Intent head (play, discard, consumable) plus 8 per-card scores giving a softmax over 218 subsets; 2.48M-param residual MLP; heavy shaped reward | 2.35% peak (Run 4) | Training-time win rate over the last 50 iterations, one training seed per run, on the broken sim |
| V8 | Same-deal self-play with lives | 0% | Warm start from V7 lost competence; self-play from scratch gave two weak players |
| V7 Run 7 | 13.6M params (5.5x), 64k batch, half the learning rate, from scratch | 0.16% at iteration 184 of 1,000, stopped | One seed, 18% of the budget; Run 4, the comparator, does not record its start |

Sources: balatro-rl `README.md` version table; `results/V1_RESULTS.md` to `results/V8_RUN_LOG.md`; Run 7 at
`results/V7_RUN_LOG.md:451-512`; warm starts for Runs 1, 3, 5 and 6 at `V7_RUN_LOG.md:24`, `:71`, `:327`, `:410`,
and "Fresh from scratch, no migration" for Run 7 at `:461`.

### 2.2 Why it plateaued, and what the evidence supports

The retrospective names three ceilings: fidelity (V4), action space (V6) and strategy discovery (V7, V8, Run 7). It
concludes "the ceiling is search, not capacity" (`results/PROJECT_RETROSPECTIVE.md:31-64`).

- **Fidelity.** Supported, and far larger than they knew in April. The July audit (section 2.3) reopened it.
- **Action space.** Plausible for V6: the agent took the top-ranked combo and rarely discarded. V6 and V7 also changed
  the reward and training, so the gain cannot be credited to the hierarchical head alone (Sol).
- **Strategy discovery.** The Green Joker + Space Joker lock-in survived six reward retunes. Their own V9 brainstorm
  (`origin/mp/campaign:results/V9_BRAINSTORM_2026-07.md:15-24`, `:70-125`) argues it was the reward's best answer:
  both jokers carry only "universal" tags, so their synergy is exactly 0.5 and they never trip the `synergy < 0.5`
  penalty, while archetype jokers risk it on a deck that resets every blind. That is a strong argument from the code,
  not a measured cause (Sol).
- **The scale-up.** Run 7 changed at least three things at once (size, batch, learning rate), and possibly the start
  as well (it began from scratch; Run 4's start is not recorded). It ran one seed for 18% of
  the budget, and was compared with Run 4's final number. It supports stopping that one run. It does not show that
  capacity cannot help.

### 2.3 What the July 2026 self-audit found

The audit (`origin/mp/campaign:results/SIM_AUDIT_2026-07-29.md`) checked core mechanics against the Balatro wiki. Its
own header records where reading-only auditing went wrong, and the fixes found more than the reading did.

- **A1, found by a probe, not by reading.** Tarots were dispatched with no target card, so every card-changing tarot
  did nothing and was still consumed. Consumable slot 1 could never be used. 28% of episodes used a tarot, and 0% had a
  changed card. The fix surfaced three more sites in the trainer, one of which would have corrupted the PPO ratio for
  every consumable step without failing any test.
- **C1:** no base money for beating a blind ($3, $4, $5, $8), so unused hands were 100% of income. The audit names it
  the likely root cause of V5's shop starvation.
- **C2-C3:** jokers read the played cards where they should read the held cards or the full deck; no held-in-hand
  scoring phase (Steel inverted; Baron, Mime and Driver's License broken).
- **C4:** additive and multiplicative mult were pooled, so joker order never mattered and every logged score was too
  high.
- **C5-C7:** Gold, Purple and Blue seals fired on the wrong events; the deck reset to vanilla every blind, so deck
  building was impossible.
- **H1-H6:** Lucky odds 1/4 instead of 1/5; Glass never broke; 45 calls to Python's global `random` (the audit had said
  2), so shops were not seed-determined; no showdown boss at Ante 8 and many boss effects missing or wrong; skipping a
  blind paid $5 instead of a tag.
- **Found later in balatro-1v1:** Red Deck had 3 discards, not 4 (`engine/DECKS_NOTES.md:28`); the engine never
  entered `State.BOOSTER_OPEN`, so packs took money and gave nothing (`engine/FORK_NOTES.md:180-190`); the V7 reward's
  dry-run scorer let Space Joker level the live planets (`engine/REPRO_NOTES.md:35`).

The audit's own verdict: "No comparison against any pre-fix number, including the 2.35% win rate, is valid."

## 3. What changed in balatro-1v1 (August 2026)

balatro-1v1 targets Balatro Multiplayer (the MLB ruleset: lives, PvP blinds, endless antes). Its numbers do not
compare with ours.

- **A bit-exact RNG oracle.** Balatro's `pseudohash`, `pseudoseed` and `pseudorandom` end in LuaJIT's `math.random`,
  so they ported LuaJIT's Tausworthe generator as well. The port matched real Lua run in process with no tolerance:
  68,640 chain values over 52 seeds by 55 keys, shuffles, element draws and about 1,000 hashes, zero mismatches
  (`README.md:32-42`, `rng/NOTES_CORE.md`). The game ships LuaJIT 2.0.5 (`lua51.dll`); they loaded it through ctypes
  and it matched too. The only observable difference from 2.1 is the order `pairs(G.GAME.hands)` visits the hands
  (`rng/NOTES_GEN.md:77-84`).
- **A 126-seed ground-truth corpus.** Red Deck, White Stake, fully unlocked. Two public seed analyzers (Blueprint
  and TheSoul's `immolate.wasm`) agree on every field for all 126 seeds (`oracle/SOURCES.md`). Both omit one real rule:
  `Card:set_ability` marks *every* created card in `used_jokers` until `Card:remove`, so a shop never repeats a card
  across its slots or puts a shelf card into a pack opened there. 953 fields differ corpus-wide. They confirmed the
  rule in the live game on seed `7I4M53DL`. Against the corrected corpus: 126/126 exact through Ante 8.
- **An engine that delegates generation to the oracle.** Re-keyed to the game's keys (7 of 150 jokers had matched
  before) and every effect roll drawn from its real stream. Engine parity went from 0/126 through Ante 1 to 126/126
  through Ante 8; the engine suite went from 847 to 1,441 tests; a reachability probe over every joker, consumable and
  voucher went from 46 failures to 0 (`engine/DELEGATE_NOTES.md`, `tests/test_engine_reachability.py`).
- **The clairvoyance finding.** On the keyed engine, a cloned state carries the RNG and the pile order, so every MCTS
  simulation saw the true future. `real1` (106 generations) was trained and evaluated that way
  (`agent/DETERMINIZE_NOTES.md:3-7`). Determinized, Ante 1 clears fell from 63.3% to 33.3% over 30 seeds, and agreement
  with its own clairvoyant choices was 0.7% on discards (`results/clairvoyance_2026-08-23.md`).
- **The analytic EV player.** Structural candidates, exact draw odds, engine dry-run scoring, and an objective of
  P(clear) plus a small value per unused hand. It clears Ante 1 on 95-96% of the 126 seeds (scripted greedy 31.7%)
  and beat determinized `real1` 57 of 58 decided matches, at 4.6 ms per hand decision against 268 ms
  (`README.md:92-100`). Its "full" budget does roll out its top 5 candidates on 3 shared sampled worlds
  (`ev/EV_NOTES.md:118-137`), so "no search" is loose. It wins 1.6% to 3.2% of full MLB runs, and lost its first live
  match against its author 3-0: its score grew about 1.35x per ante against about 8x for the human
  (`CAMPAIGN_LOG.md:2068-2086`).
- **A learned value function, not yet a policy.** V(state) = P(win), 5M params, 51,024 labels. Held-out AUC 0.784, yet
  choosing actions by V won 2 of 60 against the rules, because action gaps sat below label noise. A ranking loss on
  action pairs rolled out on shared sampled worlds raised it to 12 of 60, with a same-data control still at 2 of 60;
  later rounds reached 34.7% pooled (`README.md:124-125`, `:199`). Variance reduction from the pairing was 2.54x on
  hand states and 1.42x on shop states (`ev/PAIRS_NOTES.md`).
- **Practices.** A claims ledger mapping each headline number to its evidence file and the command that regenerates it
  (`README.md:163-199`); a "found, not fixed" section in every package's notes; gates re-run by the lead; a draw-order
  invariance check. That check missed one leak: a process-wide cache made a run depend on what the worker had played
  before it, on 8% of seeds. They fixed it and pinned it with a regression test on a seed pair that diverged
  (`ev/EV_NOTES.md:213-230`).

## 4. Where our stack stands against each of their failures

| Their failure | What jackdaw already checks | Our layer | Status |
|---|---|---|---|
| Wrong economy, deck reset, missing held-card phase, wrong seals, 3 Red Deck discards | Lockstep against the live game compares money, deck and hand every step: 200 games, 11,446 steps, Red and Blue decks, White and Gold stakes, 0 unclassified divergences; 269 of 269 live scenarios (`docs/live.md:516-526`, `docs/validation.md`) | Not touched by the wrapper | Covered for the states lockstep reached. How deep those games went (antes reached) is not in the docs |
| RNG not bit-exact | Exact bit-pattern fixtures under LuaJIT 2.1, about 10^6 draws over 215 seed strings, including `00000000` and `0123456789` (`crates/jackdaw-core/tests/rng_luajit*.rs`, `tests/fixtures/rng_luajit_bulk.json`). 2.0.5's number formatting (ties to even, where 2.1 rounds ties away from zero) and its hand order are modelled (`src/lua.rs:15-18`, `scripts/luajit205_probe.py`); To Do List matched the game on 12 seeds | n/a | Mostly covered. Their note finds `pairs` order the only RNG-visible difference; `lua.rs` documents a formatting-tie difference too, and the fixtures were made under 2.1. Whether the tie cases are covered for 2.0.5 is open (section 8) |
| `used_jokers` rule omitted | Modelled, including the clear on removal (`src/pools.rs:301-338`, `src/cards.rs:232-241`) | n/a | Covered |
| Joker order ignored (C4) | Lockstep; AO's +0.31 blinds could not exist if order were free | **Our version happened:** joker moves were masked in training, so a bought Blueprint sat at the right end and copied nothing (`notes/decisions/rust_port/shop26_plan.md:17-19`) | Being addressed by shop26 |
| Dry-run scorer writes into the live game | n/a | **Happened:** run05's hand summary wrote into the live game (`README.md:110`, notebook entry 19). LH now scores on its own copy of the decision with fresh preview seeds, never the live streams (`scripts/lookahead_hand_rule.py:13-30`), and an isolation check compares the game's state hash, which covers the RNG streams, around each call (`notes/decisions/rust_port/round29/facts/code_facts.md:316-317`) | Fixed |
| Search sees the true future | Snapshots carry the RNG streams | **Happened:** LH v1 read the exact draw pile and Amber Acorn's real joker order (`scripts/build_results_page.py:506`, entry 49). Fixed by obs v2, LH v2's scrubbed copy, the pile-permutation test (`tests/test_shop09_lh.py`) and LHF's H1-H5 | Fixed for LH and LHF. Any new scripted step or search must use the same pattern |
| Tarots with no target (A1) | 22 live tarot scenarios | Card-targeted UseConsumable entries exist (`scripts/balatro_wrappers.py:83-118`); Aura was one untargeted entry and edit (c) expands it (`scripts/compat_env.py:12-13`). No measurement that the agent's tarots change cards | **Open** (P1) |
| Actions that can never be taken | RerollBoss and BuyAndUse are vetoed in live lockstep as sim-only (`docs/live.md:261`) | `compat_env.py:11,57` skips types 21 (RerollBoss: Director's Cut, Retcon) and 22 (BuyAndUse) to match 42404f6. The scripted voucher rule excludes both vouchers (`scripts/voucher_rule.py:36-38`); whether the network ever redeems them is not measured | **Open** (P1) |
| Silent caps | n/a | The shop head scores rows 0-31 only (`scripts/shop_head.py:155-156`): 3 pack tables over the cap in 300 games (`notes/decisions/rust_port/native_obs/pieces/S.md`). The slot head is off when hand size is above 8 (`scripts/slot_head.py:67`). The card-combo and whole-table subsamplers (`scripts/compat_env.py:45-48`, `:326-327`): how often they fire at the finals' table size is not measured | **Open** (P1) |
| Stale observation | n/a | `PER_FRAME_FIELDS` shows Swashbuckler, Joker Stencil and Throwback at their starting values, for 42404f6 compatibility (`scripts/rust_shop_view.py:90-108`). The engine scores them correctly; only what the network sees is stale | Known; candidate for the next observation version |
| Preview differs from the real hand | Lockstep checks the engine's real plays, not our preview route | LH's preview of a clearing play fell short in 2.3-3.6% of decisions; cause not traced (`notes/decisions/rust_port/shop20/facts/facts.md:270-277`) | **Open** (P1) |
| Worker history leaks into results | n/a | Mac and Linux records of the same deals match (for example Round 28 Stage 1a, 388 of 388) | Covered in practice; repeat the cold-versus-reused-worker check for any new cache |

The panel's seed strings (`"100000"`) are not an RNG problem: jackdaw hashes the string as given
(`jackdaw/env/balatro_env.py:156`; `crates/jackdaw-bot/src/endpoints/start.rs:81-88`). The game's seed box turns `0`
into `O`, so a deal typed by hand is a different deal. Whether BalatroBot's real `start` normalises the seed is not
verified; the first step of P3 checks it.

## 5. Ranked proposals (proposals only)

Benefit is to the win rate or to the honesty of our numbers. Effort: S (hours), M (a day or two), L (more).

| # | Proposal | Workstream | Benefit | Effort | Seats | First concrete step |
|---|---|---|---|---|---|---|
| P1 | **One-off reachability readout through our own path.** Over existing finalized panel outputs of current arms, count: tarot and spectral uses that changed a card and whether the change lasts into the next blind; packs opened against picks; copy jokers with a copy target; Director's Cut or Retcon redemptions; how often each subsampler fires and what it drops; shop-head tables over 32 rows; steps with hand size above 8; LH preview shortfalls against lost blinds. One note listing every deliberate removal | jackdaw env and baseline LH2RR78AOa4; shop26 Stage C | High (honesty), possibly win rate | S-M | all three | Check whether finalized `ckpt/*.jsonl.gz` rows carry the hand and deck after `UseConsumable`; if not, a 10-deal non-panel smoke |
| P2 | **Read shop26 Stage C per opportunity.** Affordable copier offers, buys, a live copy target after AO, later sales, and the bank's coverage of keep and decline examples, sized before C1 is seen | shop26 Stage C (planning thread; owner questions Q1 and Q2 open) | High diagnostic value; plausible win rate | S | Sol (Opus and Gemini raise the rare-offer problem behind it) | Tabulate those counts from Stage B's saved offer scans |
| P3 | **Replay recorded panel games in the live game** through jackdaw's lockstep: every recorded win plus about 20 baseline losses. Does each step match, and does a win stay a win? Count reconciles per game | general; baseline | High (honesty): the first real-game check of our wins and of Ante 5-8 states | M; needs Agam at the game (`wizard`) | Opus, Sol | One live `start` with seed `100000`; compare the requested and the read-back seed |
| P4 | **Paired buy-versus-skip rollouts at Blueprint-offer states** on shared futures, under the fixed policy plus AO, to measure what a copier is worth and to check teacher labels | shop26 Stage C follow-up | Medium-high | M | Opus, Gemini | Measure our own variance reduction on about 50 saved offer states first; their shop states gave only 1.42x |
| P5 | **A faster LH using analytic draw odds**, with engine scoring for the top candidates only, plus a small value per unused hand (LH v2 values only P(clear), `scripts/lookahead_hand_rule.py:289-316`) | after the Round 29 verdict | Medium: LH2AO costs 73-77 worker-seconds per game against AO's 4.3, and 4 draws against 8 showed no measured difference (`notes/decisions/handoff.md:434`, `:455`) | M-L | all three | Profile one LH2AO game: sampling, scoring, cloning |
| P6 | **Check LHF's sampling model on small exact cases.** LHF picks uniformly at each hidden slot, which is not uniform over complete assignments: slot choices {a,b} then {b,c} give 1/4, 1/4, 1/2 (`scripts/lhf_rule.py:159-190`). This matches the frozen plan, so it is not a bug. Also check the continuation's full visibility of cards that would still be face down | after the Round 29 verdict | Medium (decision quality) | S | Sol | Enumerate a few small public states exactly and compare action values |
| P7 | **A claims ledger and one `found_not_fixed.md`**: each headline number with its file and command; known limits such as the skipped action types and the 32-row cap | general (goal 3) | Medium (reproducibility) | S | all three | Rows for AO +0.31, the baseline's 28 of 900, and LH2AOa4 |
| P8 | **Log-space shop features**: log chips, log +Mult, summed log xMult, and each offer's change in score in AO order. Features only, never reward | a later trained lineage (shop26 Stage D or after) | Possibly high; untested | M | Gemini only | Offline: how well these separate won and lost Ante 4-7 boards in Stage B's saved games |
| P9 | **Late-ante generation parity on vanilla-alphabet seeds**, original fixtures generated by us from the public analyzers (their licences permitting), only if lockstep's Ante 5-8 coverage turns out thin. Record the LuaJIT runtime at any Windows live check | jackdaw env | Low-medium | M | Sol, Opus; Gemini against | Read one lockstep `summary.json` for the antes reached |
| P10 | **Defer MCTS and a learned value function** until a decision gap is measured on one action class; if pursued, fit paired differences on shared sampled futures and determinize every clone | general | Uncertain | L | all three | none now |

**By workstream:**
- **Round 29 LHF** (Stage B running; plan frozen): nothing changes now. After the verdict: P5 and P6. LHF's honesty
  tests H1-H5 already go further than balatro-1v1's draw-order check.
- **shop26 Stage C** (planning only; Q1 and Q2 with Agam): P2 now in planning, P4 as a follow-up, P1's copier counts.
  Their story backs the AO-in-training arm: a training game that differs from the evaluation game teaches wrong values.
  Their C4 made order free; our masking made order fixed.
- **jackdaw Rust env and baseline LH2RR78AOa4:** P1 first, then P3; P9 only on evidence.

## 6. What not to adopt

- Their code, corpus, fixtures or engine: no licence.
- Any shaped strategy reward (synergy, coherence, slot penalties). It built their Green + Space basin and would break
  AGENTS.md goal 2.
- Self-play and the MLB machinery: a different game.
- Search on clones that carry the live RNG or pile order.
- Choosing actions by an absolute value estimate, or V at the expectimax leaf: both were nulls for them.
- Active label selection by an error proxy: it chased noise.
- Their large standing test suites: against `notes/minimum_tests.md`. Take the reachability *measurement* as a one-off.
- Their 2.35%, 1.6% or 3.2% as benchmarks against our numbers.
- Their variance-reduction factors (3-10x over horizons) as planning numbers: measured on MLB with 999 lives and a greedy
  policy. Measure our own.

## 7. The council

**Who ran.** All three named members were available in `orchestrator_capabilities` and were requested with no
substitution. The task records confirm the executed model for Sol (`gpt-6.2-sol`) and Opus (`claude-opus-5-5`). The
Antigravity provider returns no executed-model field, so Gemini's is the requested model and could not be confirmed
independently.

| Seat | Provider and model | Settings | Output (outside git) | sha256 |
|---|---|---|---|---|
| Sol | codex `gpt-6.2-sol` | reasoningEffort xhigh, serviceTier priority | `/home/lostcase/refs/taggarttufte/council/sol_r1.md` | `9f3f16d8...` |
| Opus | claudeAgent `claude-opus-5-5` | effort high | `/home/lostcase/refs/taggarttufte/council/opus_r1.md` | `b2e33b0f...` |
| Gemini | antigravity `gemini-4-neon` | thought_level high | `/home/lostcase/refs/taggarttufte/council/gemini_r1.md` | `251c357c...` |

All three worked read-only from one brief (`/home/lostcase/refs/taggarttufte/council/brief.md`, sha256
`f632242e...`) that gave facts and open questions, not conclusions. One round, about 21:00-21:15 SGT: no disagreement
changed the ranking, so no second round ran. No scores were asked for, since this is not a code review.

**Where they agreed.** Their top items differ in detail but point the same way. "Search, not scale" is not supported. The plateau is a measurement of a broken game. jackdaw's
live lockstep covers most of what their oracle adds. Our risk is in the wrapper and scripted layers. Copy methods,
never code.

**Where they differed, and how it was settled:**
- *A generation corpus.* Gemini: do not adopt. Sol: a small one around duplicate suppression, rerolls and ante
  boundaries. Opus: only if late-ante coverage is thin. Settled as P9, conditional on reading lockstep depth.
- *How strong the 57-of-58 result is.* Opus alone noted `real1` was trained clairvoyant, so it was judged off its
  training distribution. Verified (`agent/DETERMINIZE_NOTES.md:3-7`) and adopted.
- *Log-space features.* Gemini alone. Kept as P8, marked untested.

**Claims checked before use.** The coordinator opened every path cited above before relying on it, including the
ones first reported by a seat. Two council claims were dropped or corrected. Gemini's "LH v2 takes 45-74 s per game" was not found in the cited README lines; the figure used is
73-77 worker-seconds for LH2AO (`handoff.md:455`). The brief's "about 1%" for the baseline was wrong; the panel CSVs
give 28 of 900.

## 8. Found, not fixed (open checks for whoever picks this up)

1. Whether the network ever redeems Director's Cut or Retcon, whose ability it cannot use (P1).
2. Whether the agent's tarots change cards in panel games, and whether the change lasts (P1).
3. How often the subsamplers fire at the shop13c finals' table size; that size was not found in this read (P1).
4. How many antes jackdaw's 200 live lockstep games reached (P9).
5. Whether BalatroBot's real `start` keeps `"100000"` as given (P3).
6. Why LH's preview of a clearing play overstated the real score in 2.3-3.6% of decisions (P1).
7. Whether jackdaw's LuaJIT fixtures, generated under 2.1, cover the number-formatting tie cases where the shipped
   2.0.5 rounds differently (`src/lua.rs:15-18`); Gemini's check (P9).

## 9. Sources read

balatro-rl: `README.md`, `results/PROJECT_RETROSPECTIVE.md`, `results/V1_RESULTS.md` to `results/V8_RUN_LOG.md`,
`origin/mp/campaign:results/SIM_AUDIT_2026-07-29.md`, `origin/mp/campaign:results/V9_BRAINSTORM_2026-07.md`.
balatro-1v1: `README.md`, `docs/SIM_AUDIT_2026-07-29.md`, `rng/NOTES_GEN.md`, `oracle/SOURCES.md`, `oracle/schema.md`,
`engine/DECKS_NOTES.md`, `engine/REPRO_NOTES.md`, `engine/FORK_NOTES.md`, `agent/DETERMINIZE_NOTES.md`,
`ev/EV_NOTES.md`, `CAMPAIGN_LOG.md:2066-2090`, `tests/test_engine_reachability.py`; the council seats read more (their
files cite it). Ours: `AGENTS.md`, `README.md`, `notes/decisions/handoff.md`, `notes/minimum_tests.md`,
`notes/decisions/rust_port/round29_plan.md`, `round29/facts/code_facts.md`, `shop26_plan.md`,
`shop26/stageC_prereg.md`, `shop26/owner_questions.md`, `02_research_survey.md` section 2.5, the scripts cited above,
and jackdaw's `docs/validation.md`, `docs/live.md`, `crates/jackdaw-core/tests/rng_luajit*.rs`.
