# What has been tried: a survey of AI/RL work on Balatro

Research date: 2026-10-15. Tags: **[F]** primary page or PDF fetched during this research ·
**[S]** seen only in search snippets · **[U]** unverified secondary reporting.
Problem **levels** (defined in the primer §12): **L1** hand play only · **L2** a full ante or
several blinds · **L3** full run including shop.

## 0. Headline findings (read this if nothing else)

1. **There is no peer-reviewed paper whose main contribution is an RL agent for Balatro.**
   What exists with academic standing: one arXiv paper that uses Balatro as an *evaluation
   environment* for LLM-agent research (DemoEvolve), one conference paper comparing
   LLM/RAG/heuristic agents whose PDF is not public (Maharaj & Hosein, IEEE ICTMOD 2026,
   details from the authors' README), and two bachelor theses (a PPO agent at Universidad de
   La Laguna; a combinatorial discard calculator at Leiden). No Stanford course project was
   found after direct checks.
2. **The strongest RL evidence comes from open-source write-ups, not papers.** The most-cited
   number, 2.35% full-run win rate with shaped-reward PPO (taggarttufte/balatro-rl), was
   later **partially retracted by its own author**: the simulator it was measured on was
   wrong in ways that change what optimal play is.
3. **Every learned agent (PPO, AlphaZero-style, decision-model) reports ~0–3% full-run win
   rate on Red Deck / White Stake.** Pure self-play search produced zero wins in 47k games
   (balatro-zero). Nobody has solved L3 with learning.
4. **Frontier LLMs with heavy harnesses do far better** (BalatroBench: gemini-3-pro-preview
   reached the final round in 9/15 runs; Andrzejewski's bench: every frontier cold run since
   July 2026 cleared ante 8). But that is a *harness* story: the same model generation fed a
   bare game-state prompt scored 0% wins and was statistically indistinguishable from a
   hand-coded heuristic (Maharaj). The lift comes from strategy guides, exact Python scoring
   tools, and cross-run journals.
5. **Simulator fidelity is the single most repeated failure mode.** Three independent authors
   (taggarttufte, stratosfearwashere, StevenLi-phoenix) had to discard or re-measure results
   because their simulator diverged from the real game.

## 1. Summary table

| # | Work | Type | Level | Method | Headline result | Ver. |
|---|---|---|---|---|---|---|
| 1 | DemoEvolve (Che et al., arXiv 2605.24539, 2026) | arXiv | L3 | LLM harness evolution guided by 9 human demos; GPT-5.4 executor | Mean capped final round 16.83 → 20.00 on held-out seeds | [F] |
| 2 | Maharaj & Hosein, "Can Generative AI be used to win at Balatro?" (IEEE ICTMOD 2026) | Conference (README only) | L3 | Zero-shot Claude Sonnet 4.6, RAG variants, heuristics; side MaskablePPO (310M steps) | 0% wins for all agents; best avg final ante 2.31; PPO converged to cash hoarding | [F README] |
| 3 | Zhu, "Inteligencia Artificial aplicada a Balatro" (ULL bachelor thesis, 2025) | Thesis | **L1** | SB3 PPO, MultiBinary(8), real game via CV or mod API | 28k timesteps; occasional first-blind clears; CV path 15 s/step | [F PDF] |
| 4 | Wisker, best start decks via optimal discards (Leiden bachelor thesis, 2026) | Thesis | L1 (discards only) | Exact combinatorics, no RL | Painted Deck best for every hand type; exact discard oracle | [F PDF] |
| 5 | taggarttufte/balatro-rl + balatro-1v1 (2025–2026) | GitHub write-up + self-audit | L3 | Custom PPO, hierarchical intent + per-card score head; later expectimax + MCTS + value net | 2.35% peak win (on a faulty sim); analytic EV player 96% ante-1 clear; 1.6–3.2% full-run | [F] |
| 6 | Khetnen/balatro-zero (2026) | GitHub | L3 | Gumbel AlphaZero-style expert iteration on jackdaw, 16–32 sims, LLM-demo curriculum | ~0% wins; 47k self-play games → 0 wins; mean furthest ante 2.92 vs 1.65 greedy | [F] |
| 7 | StevenLi-phoenix/laya-balatro | GitHub + HF | L3 | 421M ModernBERT scoring candidate actions; BC → self-play → PPO | Real game 7.9 mean rounds over 81 runs, 0 wins; 1 real win on sim-selected seed | [F] |
| 8 | stratosfearwashere/balatro_rl | GitHub | L3 (Gold Stake) | DAgger BC → PPO, 476 masked actions, pointer net | 100 seeds: 5.94 blinds / ante 2.56, 0 wins | [F] |
| 9 | ROrmand/Balatro-AI-Project | GitHub | L2 (ante 1→4) | BC + DAgger from heuristic shop expert on balatro-rs | Ante-3 clear 89% (expert ~88%) | [F] |
| 10 | Fruit-fly connectome agent (Reddit, Sep 2026) | Press | L3 | Connectome net imitating a seed-finder teacher | Claimed ~20% ante-8 clear; no code | [U] |
| 11 | BalatroBench (coder org) | LLM leaderboard | L3 | BalatroLLM tool-calling harness + strategy prompts | gemini-3-pro-preview 9/15 final round | [F partial] |
| 12 | Michael-Andrzejewski/balatro-bench | LLM bench | L3 (endless) | Agentic CLIs via JSON-RPC, journals | Human ante 15; best model 13; rule bot 4 | [F] |
| 13 | Attol8/balatro-ai | GitHub | L3 | GPT-6 Astra + exact Python scoring tools | 2 Black/Gold wins; 5 Red/White ante-8 clears; "not a measured win rate" | [F] |
| 14 | BalatRobot (KuranV/BalatRobot2) | Non-LLM bot | L3 | Search vs scoring oracle + linear/bandit shop policy | 35% White-stake certification; Gold 0 wins | [F] |
| 15 | Evalatro, balatro-horizons, jev-plays-balatro, Timo425/balatro-agent | LLM benches / tools | L3 | Various harnesses | No wins reported | [F] |

## 2. The works in detail

### 2.1 DemoEvolve (arXiv 2605.24539) [F]
- https://arxiv.org/abs/2605.24539 — Che, Yang, Lin, Cao, Wang, Wang, Su. v1 May 2026, v2 Sep 2026.
- **Framing.** Balatro as a long-horizon stochastic testbed; full runs on BalatroBench's fixed
  seeds (A–C development, D–E held out). Not an RL formulation: a frozen LLM (GPT-5.4-low)
  acts through the BalatroLLM tool-calling harness, and a *coding* model (Claude Opus 4.7)
  edits the harness.
- **Idea.** Compare 9 human trajectories against the agent's own rollouts, extract strategies
  and the conditions under which they apply, compile them into harness components (e.g. a
  hint that fires only when `hands_played=0, discards_left≥2`, early ante: "discard first,
  then clear in fewer hands").
- **Results.** Mean capped final round (24 = win): base 16.83 held-out → DemoEvolve 20.00;
  completions 5/15 → 12/15. Economy curve moves close to human play. ~$2/rollout.
- **Stated limits.** Single game; fixed-seed low-sample protocol; demos only for dev seeds.
- **Why it matters to you.** Evidence that *economy/shop strategy* is the thing agents lack and
  that a few human demonstrations transfer it. The same lesson shows up in balatro-zero.

### 2.2 Maharaj & Hosein, IEEE ICTMOD 2026 [F README only]
- https://github.com/VinayakMaharaj/balatro_research (paper PDF not public).
- **Framing.** Full runs, Red/White, coder/balatrobot, 50–100 seeds, one run per seed.
- **Agents.** FlushBot (always best flush, never buys); MetaBot (tiered joker priority +
  economy rules); LLMBot (zero-shot Claude Sonnet 4.6, mechanical state prompt only);
  two RAG variants.
- **Results.** 0% wins for all. Avg final ante: RAG-strategy 2.31, LLMBot 2.08, MetaBot 2.06,
  RAG-rules 1.88, FlushBot 1.14. LLM vs hand-coded heuristic: not significant.
- **RL side experiment (not in the paper).** MaskablePPO, 310M timesteps, curriculum, against
  a mock environment. The shop policy "converged on hoarding cash rather than buying Jokers";
  a hybrid with MetaBot's shop heuristic was only marginally above FlushBot. Blamed on
  mock-environment fidelity around the shop economy. Dropped.
- **Lesson.** The cleanest demonstration that (a) a bare LLM is no better than a heuristic
  and (b) PPO with a plausible shaped reward finds the reward's optimum (hoard money), not the
  game's.

### 2.3 Zhu, ULL bachelor thesis (July 2025) [F PDF]
- http://riull.ull.es/xmlui/handle/915/42694
- **Framing.** **Level 1 only**: which 1–5 cards to *play*. No discards, shop, jokers,
  consumables or blind skip. Real game only.
- **Observation.** Two perception pipelines: (1) computer vision (screenshot → YOLOv8n +
  template matching + Tesseract) → 142 floats; (2) Steamodded + balatrobot API → 22 floats
  (8 cards × [suit, rank] + 6 scalars).
- **Action.** `MultiBinary(8)` card mask; invalid counts penalised or replaced randomly.
- **Reward.** Per-step chip delta; bonus on clearing the blind; terminal 0.
- **Training.** SB3 PPO, lr 3e-4, n_steps 128. CV path: 11k timesteps at ~15 s/step
  (≈47 h); API path: 28k timesteps at ~2 s/step (≈17 h).
- **Results.** API path shows "incipient basic strategies", occasionally clears the first
  blinds, no consistency. No win rate.
- **Lesson.** The real game is far too slow to train on. 28k steps in 17 hours is ~1,000×
  short of what PPO needs. This is why everyone moves to a simulator.

### 2.4 Wisker, Leiden bachelor thesis (Jan 2026) [F PDF]
- https://theses.liacs.nl/3581 · mod: https://github.com/justinw202/BalatroDiscardMod
- Not an agent. Exact inclusion–exclusion counting over the 218 discard subsets to maximise
  P(desired hand type), 10,000 simulated blinds per deck × hand type. Painted Deck best for
  every hand type; Abandoned second.
- **Relevance.** An exact oracle for the L1 discard sub-problem, usable as a teacher or
  action-pruning prior.

### 2.5 taggarttufte/balatro-rl and balatro-1v1 [F]
- https://github.com/taggarttufte/balatro-rl (archived Aug 2026) ·
  https://github.com/taggarttufte/balatro-1v1
- **The most detailed write-up of a from-scratch PPO attempt, and of what went wrong.**
- **Observation (V7, 434 dims).** 14 scalars; 8 hand slots × 30; 5 joker slots × 10; 7 shop
  items × 6; 12 planet levels; 2 consumables × 8; 60 shop-context features.
- **Action.** V6: Discrete(46) = 20 pre-ranked card combos + 8 discard options + shop/blind
  actions (plateaued because the agent only ever took the top-ranked combo). V7: hierarchical
  intent head {PLAY, DISCARD, USE_CONSUMABLE} + card-scoring head emitting 8 sigmoid scores
  that define a softmax over the 218 subsets. Shop phase: Discrete(17).
- **Algorithm.** Custom PPO (clip 0.2, γ 0.99, GAE 0.95, lr 3e-4), ~2.5M-param residual
  net; one run scaled to 13.6M.
- **Training.** V1–V3 against the live game via file then socket IPC: 0.08 → 14–39 steps/s
  across 8 instances, "RAM degradation killed live-game training". V4+ on a pure-Python sim at
  ~1,000–1,535 steps/s (Ryzen 9 7950X + RTX 3080 Ti); V7 Run 4 ≈ 32.8M steps.
- **Reward (V7).** Heavily shaped: blind cleared +1.0×(9−ante); ante complete +2.5; score
  progress; card quality; synergy buy; anti-synergy penalty; empty-slot penalty; coherence
  bonuses; smart sells; planet use.
- **Results.** V1–V3 <0.01%; V4 inflated (fixed seeds + broken Burglar joker); V6 1.9%;
  **V7 2.35% peak**; 5.5× bigger net 0.16%; self-play 0%. Random <0.01%, skilled human ~70%.
  Plateau attributed to a "Green+Space lock-in" local optimum that survived six reward
  retunes.
- **Self-audit (balatro-1v1, July 2026).** The old simulator was wrong: blind clears paid no
  money; deck reset every blind (so no deck-building was possible); joker order ignored; Red
  Deck had 3 not 4 discards; card-modifying tarots were no-ops; packs never opened. The
  "exploration failure" was in fact the reward function's global optimum on a broken game.
  The new engine is a bit-exact RNG port matching 126 real seeds through ante 8.
- **balatro-1v1 findings.** An *analytic expectimax* player (real draw distribution, engine
  dry-run scoring, no network) clears ante 1 at 95–96% (scripted greedy 31.7%) and beat the
  MCTS+value-net agent 57/58. **Clairvoyance trap:** search on the seeded engine could see
  future draws; after determinization, ante-1 clears fell from 63% to 33%. Full-run wins
  1.6–3.2%. A value net reached P(win) AUC 0.78 but was only useful as a policy after a
  pairwise ranking loss.
- **Lessons stated by the author.** "Sim fidelity first: any RL result before audit is
  untrusted." Fixed seeds cause memorisation. Pre-ranking actions trades speed for ceiling.
  Splitting into dual agents starved the shop head. Observations must include the thing the
  reward depends on.

### 2.6 Khetnen/balatro-zero [F]
- https://github.com/Khetnen/balatro-zero (MIT), on jackdaw-balatro.
- **Method.** Gumbel sequential-halving search (Danihelka et al. 2022) with 16–32 simulations
  per move, depth 1, determinized rollouts (undrawn deck reshuffled so search cannot see the
  future), two value heads: P(win) and normalised furthest-ante with a "frontier" target,
  because P(win) ≈ 0 everywhere at the start.
- **Results.** ~47k self-play games over 15 generations → **zero wins**. Then an LLM
  demonstration curriculum: 349 LLM-played games → 189 replay-verified wins (CC0 dataset),
  mixed in at 20% with a win-pool seed curriculum. Fixed-seed panel mean furthest ante:
  chip-greedy 1.65; pure self-play 2.4–2.65; demo-trained + router-guided economy 2.92.
  Full-run win rate still ~0. Author: "the economy play required to win does not appear in
  self-play data."
- **Lesson.** Search + learned prior is the state-of-the-art direction, and it still cannot
  discover shop strategy on its own.

### 2.7 StevenLi-phoenix/laya-balatro [F]
- https://github.com/StevenLi-phoenix/laya-balatro · weights on Hugging Face.
- **Method.** A 421M-parameter ModernBERT "decision model" that reads a text rendering of the
  state and *scores* a list of candidate actions (it does not generate text). Trained by BC
  from a heuristic teacher (160k decisions), then outcome-weighted self-play in jackdaw (each
  seed played 4×, decisions judged against same-seed siblings), then PPO after plain
  advantage weighting "wrecked the click policy".
- **Results.** Stage 1 champion: 9.0 rounds in sim, **7.9 real rounds over 81 runs, 0 wins**;
  sim replay matched the real round count in 73/81. v1.3: one real win on a seed the simulator
  selected (3 wins in 2,592 fresh seeds = 0.12%). More teacher imitation raised agreement with
  the teacher but lowered performance.
- **Lessons.** Six classes of sim/real mismatch had to be patched before results were
  meaningful. Imitation can hurt. Seed variance is extreme.

### 2.8 stratosfearwashere/balatro_rl [F]
- https://github.com/stratosfearwashere-create/balatro_rl
- Own Python sim (150 jokers, 22 tarots, 18 spectrals, 32 vouchers, 15 decks, 8 stakes, 23
  bosses), Gold Stake by default, bridge to real game via balatrobot. Known gap: Python RNG ≠
  Balatro's seeded RNG.
- **Action space.** 476 masked actions: 218 plays + 218 discards + blind/shop/pack/voucher/sell/
  consumable/targeting/joker-swap actions.
- **Observation.** 196 global features; 16 hand slots × 40; joker/consumable embeddings; plus
  one feature row per action (simulated expected score, hand type, clears-blind flag).
- **Method.** DAgger BC from a rule-based teacher → PPO (pointer actor-critic, ~0.4M params;
  entropy cut to 0.002 after PPO degraded past ~125 iterations). Separate "unified agent"
  with Gumbel AlphaZero-style search.
- **Reward.** +1 per new furthest blind; +10 for ante 8; optional potential-based shaping off
  by default. "Held-out win rate is the only measure of success."
- **Results (100 seeds, Red/Gold).** Random 0.02 blinds; heuristic 5.52; BC 5.47; BC+PPO
  5.94 / ante 2.56; 0 wins everywhere.

### 2.9 ROrmand/Balatro-AI-Project [F]
- https://github.com/ROrmand/Balatro-AI-Project on balatro-rs (`pylatro`).
- Level 2: clear ante 1, then 2, 3, 4 with a flush-first strategy. BC → DAgger from a
  heuristic shop expert; PPO opt-in. Ante-3 clear 89% (expert ~88%); ante-1 78%.
- **Lesson.** DAgger reliably matches its teacher and no more. Good for a baseline, capped.

### 2.10 LLM benchmarks and harnesses [F unless noted]
- **BalatroBench** (https://balatrobench.com, coder/balatrobench, coder/balatrollm). Red Deck,
  lowest stake, fixed public seeds ×3 runs. gemini-3-pro-preview top as of Feb 2026, final
  round in 9/15 plays. Only the easiest deck/stake; seeds memorisable; strategy guide given.
- **Michael-Andrzejewski/balatro-bench.** One fixed seed, endless mode, real game via a
  sandboxed balatrobot. Human (with seed knowledge) ante 15; GPT-6-Astra 13; Fable 5.1 12;
  Opus 5 cold 11; rule bot 4. Seed knowledge helped GPT runs but *hurt* Claude runs.
  Journals across attempts helped (6 → 10).
- **Attol8/balatro-ai.** GPT-6 Astra + exact Python scoring tools. Two fresh-seed Black
  Deck/Gold Stake wins; five Red/White ante-8 clears; "not a measured win rate". Trajectory
  review lists typical LLM errors: buying with joker slots full, acting in the wrong phase,
  over-rerolling ($424 of $874 discretionary spend), fixating on a fragile Glass card.
- **BalatRobot** (balatrobot.com, non-LLM). Card play = deterministic search against a
  scoring oracle; shop = linear model / bandit. 35% White-stake certification; Gold 0 wins;
  "hand levels, not joker count, are the bottleneck" at Gold.
- **Fruit-fly connectome agent** [U]. Press claims ~20% ante-8 clear from a connectome net
  imitating a seed-finder teacher. No code; widely doubted.
- **Evalatro, balatro-horizons, jev-plays-balatro, Timo425/balatro-agent.** Benches and
  workbenches, no wins. Timo425's insight: "most of the gap between weak and decent play lies
  in the play-or-dig decision."

## 3. Closely related prior work you will build on

- **Slay the Spire.** SpireBench (arXiv 2610.12596) and others evaluate LLMs; Jialeiv/sts-rl-agent
  [S] uses REINFORCE for map/shop decisions + MCTS for combat (avg floor 42.5 / 14% wins vs
  31.2 / 6% heuristic), with six negative results on distilling MCTS into nets. Lesson:
  decompose tactical (hand) from strategic (shop) decisions; expect learned nets to lag search
  on the tactical part.
- **Hearthstone.** Xiao et al. (arXiv 2303.05197) end-to-end policy + fictitious play; Kachalsky
  et al. (ICMLA 2017) split the action space into a small decision part and a large
  parameterised part.
- **Dominion.** Gerigk & Engels (AIIDE 2023) multiset state representation + Soft Actor-Critic
  for variable-size action sets. The closest "economy + deck-building with sparse end reward"
  analogue.
- **Magic: The Gathering.** Causal RL MTG benchmark (arXiv 2605.06066): 3,077-dim partial obs,
  478 masked discrete actions (the same scale as stratosfearwashere's 476). Card-text
  embeddings (Bertram et al., CoG 2024) transfer directly to joker encoding.
- **Poker.** DeepStack (Science 2017), Pluribus (Science 2019), ReBeL (NeurIPS 2020). Balatro
  is single-player so equilibrium machinery is unnecessary, but "value net + depth-limited
  search + determinization" is exactly what balatro-1v1 and balatro-zero converge on.
- **Techniques.** Action masking (Huang & Ontañón, arXiv 2006.14171; sb3-contrib MaskablePPO);
  Gumbel search (Danihelka et al., ICLR 2022); MuZero (arXiv 1911.08265); potential-based
  shaping (Ng, Harada & Russell, ICML 1999); curriculum survey (Narvekar et al., JMLR 2020).

## 4. Recurring challenges (synthesised across everything above)

1. **Simulator fidelity dominates conclusions.** taggarttufte: ~30% of jokers wrong, no money
   from blinds, deck reset per blind → the "search ceiling" claim retracted. laya: six classes
   of sim/real mismatch. Maharaj: PPO failure blamed on mock-env shop economy. The answer is a
   bit-exact RNG port validated against the real game (jackdaw, balatro-1v1).
2. **Sparse terminal reward + ~250–600-decision horizon → zero wins from scratch.**
   balatro-zero 47k games 0 wins; laya 0 wins in 81 real runs; Maharaj's 310M-step PPO
   hoarded cash. Everyone adds a dense progress signal or demonstrations.
3. **The shop/economy is the hardest sub-problem.** Buys pay off antes later. PPO hoards cash;
   search can't discover economy play; BalatRobot finds hand levels (planets) bottleneck
   Gold. Several projects split hand play and shop into separate policies.
4. **Combinatorial card-subset actions.** Solutions in use: masked flat Discrete over
   pre-enumerated subsets (476; or 500 with subsampling), hierarchical intent + per-card
   scores, autoregressive pointer selection, pre-ranked top-K combos, or an exact oracle.
5. **Imitation is capped by its teacher and can hurt.** DAgger ≈ expert; more teacher data
   lowered laya's performance. Demonstrations work best as *curriculum seeds*, not as the
   final objective.
6. **Clairvoyance in seeded search.** MCTS on a seeded engine can see future draws; must be
   determinized, and the drop is large (63% → 33% ante-1 clears).
7. **Fixed-seed memorisation vs reproducibility.** Inflated results on fixed seeds; extreme
   per-seed variance (13/15 vs 0/15 on different seeds).
8. **Live-game throughput.** 2–15 s/step on the real game; everyone trains on a 1k+ steps/s
   sim and keeps the real game for evaluation.
9. **Exploration plateaus / PPO instability.** Joker-pair lock-ins survive reward retunes;
   PPO degrades with too much entropy bonus; plain advantage weighting collapses without
   clipping.
10. **LLM-specific failure modes.** Illegal tool calls, scoring arithmetic errors,
    over-rerolling, weak long-horizon planning. Exact numerical tools are the standard fix,
    and without them a frontier model ≈ a hand-coded heuristic.

## 5. Recurring design choices

- **Red Deck / White Stake** as the default benchmark; Gold Stake only in a few.
- **coder/balatrobot** JSON-RPC as the interface to the real game; a Python/Rust sim for
  training; real game for evaluation.
- **Masked flat Discrete action spaces** over pre-enumerated 1–5-card subsets plus
  shop/blind actions, or **factored/hierarchical heads**.
- **Hand-crafted observation vectors** (hundreds of dims) for RL; **text with full effect
  descriptions** for LLM/decision-model agents.
- **Dense progress signal instead of win-only reward**: per-blind/ante bonuses, dual value
  heads (P(win) + furthest ante), same-seed sibling advantages.
- **Bootstrap from a heuristic/expert, then RL**: BC/DAgger → PPO; expert-iteration search
  labels; expectimax/analytic players as teachers and baselines.
- **Demonstration injection** to escape the zero-win regime (human traces, LLM-played wins).
- **Decision-time search with tiny budgets** (16–32 sims, Gumbel sequential halving), with
  explicit determinization.

## 6. What this means for your project

- Nobody has an L3 agent that wins reliably. Any contribution at L1/L2 that is *measured
  correctly* (validated sim, random seeds, many episodes, random + heuristic baselines) is
  already at the level of the best public work.
- The cheapest contributions with real value to the community: validation scenarios for
  jackdaw; a clean, documented L1 environment + baseline; a reproducible reward-shaping
  ablation; a teacher dataset; an analytic expectimax hand player as a Gymnasium-compatible
  baseline.
- The open research question everyone has converged on: **how to learn shop/economy
  strategy** when it only pays off hundreds of decisions later.

## 7. Could not verify
Maharaj & Hosein paper text (README only); live BalatroBench rows beyond those quoted; the
fruit-fly post and any code; two YouTube videos ("I Trained an AI to Play Balatro Using
Reinforcement Learning", "We Trained an AI to Always Win at Balatro") with no transcripts;
whether arXiv 2607.12227 mentions Balatro at all; any Stanford course project (none found).
