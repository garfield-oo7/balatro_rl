# GitHub projects you can reuse (or learn from)

Snapshot: 2026-10-15. Stars, last-push dates and licences from the GitHub API on that date.
*(unverified)* = could not confirm from a primary source. Problem **levels** as in the primer
§12: L1 hand play · L2 ante(s) · L3 full run with shop.

## 0. The short version

| Need | Use | Why |
|---|---|---|
| Talk to the real game | **coder/balatrobot** | De-facto standard; JSON-RPC over HTTP; works on macOS; everyone else builds on it |
| Train fast in Python | **TylerFlar/jackdaw-balatro** | Bit-exact RNG, all 150 jokers, Gymnasium env, MaskablePPO script, ~250 live-validation scenarios; most reused sim |
| Train very fast in Rust (if it holds up) | **PrimalMentat15/Gambit** | All 150 jokers, 15 decks × 8 stakes, live cross-validation harness, 5k+ steps/s; Windows-first, no results yet |
| A strong non-learning baseline / teacher | **DrLatBC/JackPotts** | Rule engine + Monte-Carlo rollouts + scoring sim; claims 7% win rate, peak ante 12 |
| Teacher data for behaviour cloning | `makemake/5k-balatro-games` (HF), balatro-zero's CC0 LLM-win corpus | Ready-made demonstration trajectories |
| Cautionary tale + design ideas | **taggarttufte/balatro-rl** (+ balatro-1v1) | Most honest write-up of a PPO attempt and of simulator bugs |
| State-of-the-art learning direction | **Khetnen/balatro-zero** | Gumbel AlphaZero-style search on jackdaw + demo curriculum |
| LLM / tool-use comparison point | **Attol8/balatro-ai**, **coder/balatrollm** | What a frontier model with exact scoring tools achieves |

## 1. Comparison table

Categories: (a) full RL training setup · (b) env wrapper around the real game · (c) reimplementation / simulator · (d) scripted bot · (e) LLM harness or benchmark · (f) infrastructure / other.

| Project | Cat | Lvl | Lang | Interface | Algorithm | Best reported result | Platforms | Last push | ★ | Licence | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| [coder/balatrobot](https://github.com/coder/balatrobot) | b | — | Py+Lua | Steamodded/Lovely mod; JSON-RPC 2.0 over HTTP :12346 | — | — | Win/Mac/Linux | 2026-09-19 | 78 | MIT | Active, v1.5.2; ~38 open bugs |
| [besteon/balatrobot](https://github.com/besteon/balatrobot) | b | — | Lua | UDP socket, text commands | — | — | PC | 2024-04-28 | 62 | none | Abandoned ancestor |
| [TylerFlar/jackdaw-balatro](https://github.com/TylerFlar/jackdaw-balatro) | c+env | L3 | Py | Reimpl; optional live validation via balatrobot | MaskablePPO script | none published | any | 2026-09-19 | 17 | MIT | Active; most-reused sim |
| [PrimalMentat15/Gambit](https://github.com/PrimalMentat15/Gambit) | a+c | L3 | Rust+Py | Own headless Rust sim; `balatro-crossval` vs live game | CleanRL PPO, 1.1M entity transformer, curricula | throughput only (5,250 steps/s) | Win | 2026-10-12 | 1 | MIT | Active; no results |
| [jahankazimi078/balatroagent](https://github.com/jahankazimi078/balatroagent) | a+c | L3 | Rust+Py | same design as Gambit | PPO | claims ante 5 on ~45% held-out seeds *(unverified)* | ? | 2026-07-22 | 1 | MIT | Likely same effort |
| [evanofslack/balatro-rs](https://github.com/evanofslack/balatro-rs) | c | L3-lite | Rust (+`pylatro`) | Reimpl, byte-accurate RNG | random-agent example | none | any | 2026-10-10 | 14 | none found | 74/150 jokers |
| [cassiusfive/balatro-gym](https://github.com/cassiusfive/balatro-gym) | c+env | ? | Py | Reimpl | none | none | any | 2025-07-26 | 43 | MIT | Stale; obs/action/reward "WIP" |
| [taggarttufte/balatro-rl](https://github.com/taggarttufte/balatro-rl) | a | L3 | Py | V1–3 live game; V4+ own sim | PPO, hierarchical intent + subset head | **2.35% win** (sim later found wrong) | Win | 2026-08-26 | 1 | none | **Archived** |
| [taggarttufte/balatro-1v1](https://github.com/taggarttufte/balatro-1v1) | c+a | L3 | Py | Own sim, RNG checked vs `lua51.dll` | Expectimax EV player; learned V | 96% ante-1 clear; 1.6–3.2% full-run | Win | 2026-08-27 | 0 | none | Active research |
| [stratosfearwashere-create/balatro_rl](https://github.com/stratosfearwashere-create/balatro_rl) | a+c | L3 (Gold) | Py | Own sim + bridge to balatrobot | DAgger BC → PPO pointer net; Gumbel-AZ | mean ante 2.56, 0 wins | Win/other | 2026-10-10 | 0 | none | New, honest |
| [jarmstrong158/Balatron](https://github.com/jarmstrong158/Balatron) | a | L3 | Py | **Live game** via balatrobot | PPO (842-d obs, 3 heads) + planner + BC | ~0.5% win; one ante-10 run | Win | 2026-08-13 | 5 | MIT | Needs 3 crash patches |
| [Khetnen/balatro-zero](https://github.com/Khetnen/balatro-zero) | a | L3 | Py | jackdaw | Gumbel expert iteration + LLM demo wins | mean ante 2.92; ~0% wins | any | 2026-08-29 | 1 | MIT | Active research |
| [Michael-OvO/balatro-rl](https://github.com/Michael-OvO/balatro-rl) | a+c | L3 | Py+JAX | Own engine + JAX engine | MaskablePPO (JAX), search distillation | claims 69% → ~100% *(own sim, unverified)* | any | 2026-08-26 | 1 | Apache-2.0 | Treat with caution |
| [StevenLi-phoenix/laya-balatro](https://github.com/StevenLi-phoenix/laya-balatro) | a | L3 | Py | jackdaw + patched mod (named pipe) | 421M ModernBERT decision model; BC → PPO | 0 wins random seeds; 1 seed-selected real win | Win (game) / Linux (train) | 2026-10-09 | 0 | MIT | Active; model on HF |
| [ROrmand/Balatro-AI-Project](https://github.com/ROrmand/Balatro-AI-Project) | a | L2 | Py | balatro-rs (`pylatro`) | BC + DAgger from shop expert | ante-3 clear 89% | any | 2026 | — | — | Works, teacher-capped |
| [y0usaf/balatroai](https://github.com/y0usaf/balatroai) | a/d | L3 | Py | jackdaw or live, one RPC surface | heuristic/random; optional sb3 | none | Linux (Nix) | 2026-09-19 | 0 | none | Scaffold |
| [contrafy/balatro](https://github.com/contrafy/balatro) | a/e | L3 | Py+Lua | Own Lovely mod, HTTP :7777, no Steamodded | LLM swarm → BC → PPO (planned) | Black/Gold 4/482 LLM runs | Win, Apple-Silicon Mac | 2026-10-14 | 0 | none | Data-collection stage |
| [parthUltra/clanker-plays-balatro](https://github.com/parthUltra/clanker-plays-balatro) | b | L3 | Py | balatrobot; Gymnasium `BalatroBotEnv` | MaskablePPO | none (~3 steps/s) | Unix | 2026-08-12 | 0 | none | Paused |
| [charlesmerritt/balatrobot-mdp](https://github.com/charlesmerritt/balatrobot-mdp) | b | L3 | Py | TCP API + Gymnasium env | none | none | PC | 2026-03-31 | 1 | MIT | Framework only |
| [veer-mehta/joqer-engine](https://github.com/veer-mehta/joqer-engine) | a | L1 | Lua+Py | Steamodded mod, file IPC | Double DQN, 70-d obs, 6 macro-actions | avg score 412 in own sim | Win | 2026-08-18 | 0 | none | In-round only |
| [tanmaykalla/balatro-rl-hybrid](https://github.com/tanmaykalla/balatro-rl-hybrid) | a+e | L3 | Py | balatrobot | 36k-param set encoder (BC→AWR) + Gemma for shop | mean ante 2.80, best 5 | ? | 2026-07-19 | 0 | ? | Experimental |
| [marco-costa-ml/balatro-policy-transformer](https://github.com/marco-costa-ml/balatro-policy-transformer) | a (BC) | L3 | Py | Offline, video-derived data | Policy transformer, BC | 74% action match offline; can't pass blind 1 live | — | 2026-07-24 | 0 | ? | Abandoned, postmortem |
| [BenjaminHinchliff/csc470-balatrobot](https://github.com/BenjaminHinchliff/csc470-balatrobot) | a/d | L1 | Lua+Py | besteon fork | DQN + flush bot | no numbers | PC | 2025-06-20 | 3 | none | Course project |
| [hahuang2/balatrobot](https://github.com/hahuang2/balatrobot) | d | L3 | Py | balatrobot | rule-based | avg ante 3.66, best 6 (86 runs) | PC | 2026-03-20 | 0 | none | Course project |
| [DrLatBC/JackPotts](https://github.com/DrLatBC/JackPotts) | d | L3 | Py | balatrobot | priority rules + MC rollouts + scoring sim | **7% win**, peak ante 12, 99.89% scoring accuracy | Win | 2026-04-23 | 1 | MIT | v1.1.0, 454 tests |
| [Attol8/balatro-ai](https://github.com/Attol8/balatro-ai) | e | L3 | Py | balatrobot (headless) | GPT-6 Astra + exact Python scoring tools | 2 Black/Gold wins; 5 RD/WS ante-8 clears | macOS/Linux | 2026-09-26 | 12 | AGPL-3.0 | Active |
| [coder/balatrollm](https://github.com/coder/balatrollm) + [balatrobench](https://github.com/coder/balatrobench) | e | L3 | Py | balatrobot | LLM + Jinja strategy prompts | leaderboard at balatrobench.com | Win/Mac/Linux | 2026-08-09 | 114 / 22 | MIT | Active |
| [alesha-pro/evalatro](https://github.com/alesha-pro/evalatro) | e | L3 | TS | balatrobot; any OpenAI-compatible endpoint | score 0–100 to ante 12 | leaderboard at evalatro.dev | Win/Mac | 2026-07-09 | 28 | ISC | Active (HeimEndyd fork newer) |
| [Michael-Andrzejewski/balatro-bench](https://github.com/Michael-Andrzejewski/balatro-bench) | e | L3 | Py/PS | sandboxed balatrobot fork; fixed seed | cold / journal / seed-informed | human 15, best model 13, rule bot 4 | Win | 2026-10-06 | 0 | none | Active |
| [Timo425/balatro-agent](https://github.com/Timo425/balatro-agent) | e | L3 | Py | balatrobot | Laya vs LLMs, yes/no questions | Laya clears ante 1 in 4/15 | Linux | 2026-10-10 | 0 | MIT | New |
| [Arcadi4/balatro-agent](https://github.com/Arcadi4/balatro-agent) | e (MCP) | L3 | TS+Lua | own mod + `balatro-mcp` | any MCP client | demo | Win/Mac/Linux | 2026-10-13 | 21 | MIT | Active |
| [idIing/jackhammer](https://github.com/idIing/jackhammer) | bench | L3 | Py | jackdaw, pinned commit, paired seeds | scripted baselines | cheapest-joker shop: mean ante 3.20 (240 seeds) | any | 2026-09-06 | 0 | MIT | v1.1.0 |
| [4RH1T3CT0R7/balatro-port-tui](https://github.com/4RH1T3CT0R7/balatro-port-tui) | f | — | Rust | Re-implements **LÖVE** itself to run the unmodified game Lua in a terminal | — | — | Win/Linux/Mac | 2026-03-12 | 61 | Apache-2.0 | Potential true-headless base |
| [EFHIII/balatro-calculator](https://github.com/EFHIII/balatro-calculator) | calc | — | JS | web | exhaustive best play | — | browser | 2026-07-09 | 281 | MIT | Mature |
| [ethangreen-dev/lovely-injector](https://github.com/ethangreen-dev/lovely-injector) | f | — | Rust | native dylib/dll/so, TOML Lua patches | — | — | Win/Mac/Linux | 2026-09-23 | 610 | MIT | Active |
| [Steamodded/smods](https://github.com/Steamodded/smods) | f | — | Lua | mod loader on Lovely | — | — | same | 2026-10-14 | 990 | GPL-3.0 | Active |

Plain forks not listed separately: `s1m0n38/balatrobot` (redirects to coder), `giewev/balatrobot` (besteon fork with RL notebooks), `GG4BINO/jackdaw-balatro`, `hoductrong/balatro-ai`, `FFFishes7/blinddeck` (balatrobot + `sort`, `reroll_boss`, hidden-card masking).

## 2. The game bridge: coder/balatrobot

- **What it is.** A Python package (`uvx balatrobot serve`) that launches the game with Lovely +
  Steamodded and the `balatrobot` Lua mod; the mod runs an HTTP server inside the LÖVE process.
  Clients POST JSON-RPC 2.0 to `http://127.0.0.1:12346`. PyPI `balatrobot` 1.5.2 (June 2026,
  Python ≥ 3.13). MIT. 78★.
- **History.** besteon (2024, UDP, Lua-only) → S1M0N38 rework (TCP) → moved to the `coder` org
  Oct 2025 → v1.0.0 Dec 2025 switched to HTTP → v1.5.0 May 2026 added Linux/Proton.
- **22 methods**: `health, gamestate, rpc.discover, menu, save, load, start, select, skip,
  cash_out, next_round, buy, sell, reroll, pack, play, discard, rearrange, use, add, set,
  screenshot`. State enum `MENU, BLIND_SELECT, SELECTING_HAND, ROUND_EVAL, SHOP,
  SMODS_BOOSTER_OPENED, GAME_OVER`.
- **Flags**: `--fast` (10×), `--headless`, `--render-on-api`, `--gamespeed`, `--fps-cap`,
  `--animation-fps`, `--no-shaders`, `--platform darwin|linux|windows|native`.
- **Known open issues (Oct 2026)**: long sessions degrade (latency triples, then a nil
  `G.buttons` crash on discard); `--fast` can corrupt deck order after Tarot/Spectral packs;
  skip-opened tag packs hang; `cash_out` can fire before round-eval rows commit. Balatron's
  author maintains three local crash patches and reports desyncs above 8× speed. This is the
  practical reason to train on a sim and only *evaluate* on the real game.
- Full API details and macOS launch mechanics: see
  [04_game_interface_and_platforms.md](04_game_interface_and_platforms.md).

## 3. Simulators, ranked by how much you should trust them

1. **jackdaw-balatro** (Python). Bit-exact 3-layer PRNG vs LuaJIT 2.1, 14-phase scoring
   pipeline, all 150 jokers, ~250 validation scenarios, lockstep differential replay against
   the live game. Entity-based observation (235-d global + variable entities); 21 factored
   action types; a Gymnasium wrapper flattens to `Discrete(500)` with masking; sb3-contrib
   MaskablePPO script. Used by balatro-zero, laya, balatroai, jackhammer. Author publishes no
   agent results. One README link (`townofdon/balatrobot`) 404s. **Default choice.**
2. **Gambit** (Rust + PyO3). Claims all 150 jokers, consumables, vouchers, tags, bosses,
   15 decks × 8 stakes, bit-exact RNG, ~330 tests with oracle vectors from pinned LuaJIT, and a
   `balatro-crossval` harness that diffs sim vs live game after every action. CleanRL PPO with
   a 1.1M entity transformer and ante-ladder curriculum; 5,250 steps/s on a laptop RTX 4050.
   No results published. Windows + CUDA + conda; Lua oracle harnesses kept private. A
   near-identical repo (`jahankazimi078/balatroagent`) claims ante-5 on 45% of seeds,
   unverified. **Worth a second look once you outgrow jackdaw's speed; expect friction on Mac.**
3. **balatro-1v1 engine** (Python). RNG checked against `lua51.dll`; 126/126 seeds exact
   through ante 8. Built for the author's 1v1 variant; less packaged for reuse.
4. **balatro-rs / pylatro** (Rust). Byte-accurate RNG, `.jkr` save parser, action-mask
   generator. 74/150 jokers, no tags/decks/stakes. No licence file. Basis of ROrmand's project.
5. **stratosfearwashere's sim, Michael-OvO's engine, cassiusfive/balatro-gym, taggarttufte's
   old sim.** Content-complete to varying degrees but RNG not seed-matched (or audited and
   found wrong). Good for reading design choices, not for producing numbers.
6. **Curiosities.** `balatro-port-tui` re-implements LÖVE in Rust and runs the *unmodified*
   game Lua with software rendering: the most promising base for a true headless real-engine
   if someone adds a step API. `azazo1/balatro` repacks the game with a built-in HTTP agent
   API. `xwkya/RLatro` (C#) and `egeres/Balatro_engine` are early.
- **Calculators**, not simulators: `EFHIII/balatro-calculator` (281★, finds best play),
  `kleinfreund/balatrolator`, in-game `DivvyCr/Balatro-Simulation`. Useful for an exact-scoring
  tool inside a bot (as Attol8 and JackPotts do).
- **Datasets**: `makemake/5k-balatro-games` (HF, MIT; heuristic teacher in pylatro, Blue
  Deck/White Stake, 74.6% wins), balatro-zero's CC0 corpus of 189 replay-verified LLM wins,
  `marco-costa-ml/balatro-imitation-learning` (494 h of public video → detection/OCR/state).

## 4. RL training projects: what each one teaches

- **taggarttufte/balatro-rl.** Hierarchical action head (intent + 8 per-card sigmoid scores →
  softmax over 218 subsets) is a clean solution to the subset problem. Heavy reward shaping
  produced a joker-pair local optimum; the sim audit then showed the shaping optimum was on a
  broken game. Lesson: audit the sim before trusting any number.
- **Balatron.** The only project with a working *live-game* PPO loop (842-d obs, three
  policy heads, BC kickstart, planner). ~5k steps/hour and constant crash patching. ~0.5%
  wins. Lesson: live-game training is possible but not worth it.
- **balatro-zero.** Gumbel search with 16–32 sims and dual value heads is the most principled
  design here; 47k self-play games still produced zero wins until LLM-won demonstrations were
  mixed in. Lesson: search alone does not discover economy play.
- **stratosfearwashere.** 476-action masked flat space + per-action feature rows (simulated
  expected score, clears-blind flag) is a nice trick: the network sees the consequence of
  each play. DAgger → PPO beat the heuristic by a hair. Lesson: imitation ≈ teacher.
- **laya-balatro.** A text-reading decision model with raw click actions; same-seed sibling
  advantages; search labels. Lesson: six classes of sim/real mismatch had to be fixed, and
  more teacher imitation *reduced* performance.
- **Gambit.** Entity-token transformer + autoregressive pointer heads + ante-ladder
  curriculum + snapshot start-state mixing (backward curriculum) is the most modern training
  recipe. No results yet.
- **ROrmand.** BC → DAgger reaches the expert's ante-3 clear rate (89%) and no more. Lesson:
  good for an L2 baseline in a day; capped.
- **joqer-engine / csc470.** DQN over 6 macro-actions or a flush bot: L1 only. Fine as toy
  first projects.
- **marco-costa-ml.** BC from video-derived data: 74% offline match, cannot pass blind 1 live.
  Lesson: offline action-matching accuracy says nothing about play strength.

## 5. Scripted and LLM bots (baselines and teachers)

- **JackPotts** (MIT, Windows paths). Priority-ordered rule engine + hand enumeration +
  Monte-Carlo rollouts over future draws + a scoring sim at 99.89% accuracy. Claims 7% win
  rate and peak ante 12. **The best public non-learning bot; a natural teacher.**
- **BalatRobot** (balatrobot.com; repo 404). Scoring-oracle search for hands, linear/bandit
  shop policy. 35% White-stake certification; Gold 0 wins.
- **Attol8/balatro-ai** (AGPL). GPT-6 Astra decides; Python supplies exact legal moves and
  scoring; balatrobot executes. Two Black/Gold wins, five Red/White ante-8 clears, "not a
  measured win rate". Trajectory review documents typical LLM errors.
- **coder/balatrollm + BalatroBench**, **evalatro**, **Andrzejewski/balatro-bench**,
  **Timo425/balatro-agent**: benchmarks. See the survey §2.10.
- **MCP servers** (Arcadi4, HytroZero, KaishenChiang): let any MCP client (Claude Code, Codex)
  play the real game. Convenient for generating LLM demonstration data.

## 6. Modding internals relevant to bots

- **Lovely** detours LÖVE's Lua loader in-process and applies TOML text patches before
  compilation; patched sources dumped to `Mods/lovely/dump`. Windows DLL name has changed
  (`version.dll` → `winmm.dll`); check your version.
- **Steamodded** sits on top as mod loader + API. Mods have full access to `G`:
  `G.GAME` (run state), `G.STATE`/`G.STATES` (state machine), CardAreas `G.hand`, `G.jokers`,
  `G.consumeables`, `G.deck`, `G.shop_jokers`, `G.shop_booster`, `G.shop_vouchers`, `G.FUNCS`
  (UI callbacks), `G.SETTINGS.GAMESPEED`, `G.E_MANAGER` (event queue).
- Every bridge serialises those tables for observations and calls the same `G.FUNCS`
  callbacks the UI buttons call. Timing is the hard part: actions must be issued only when
  the state transition is complete and the event queue is idle, which is the root of most
  balatrobot race/corruption bugs *(inference)*.
- **Platforms:** every mod-based bridge is Steam PC (Win/Mac/Linux). iOS/Android/console
  builds cannot be modded or botted.

## 7. Dead ends and unverifiables
- BalatRobot's repo link (KuranV/BalatroRobot2) 404s.
- Fruit-fly connectome agent: no code.
- ~40 near-empty "balatro-bot"/"balatro-agent"/"balatro-engine" repos with 404 READMEs.
- No GitLab projects; no Hugging Face Balatro *environment*, only models/datasets.
- No arXiv paper about a Balatro agent (only DemoEvolve uses it as an eval).
- Two YouTube videos ("I Trained an AI to Play Balatro Using RL", "We Trained an AI to Always
  Win at Balatro"): no transcripts; the second title's claim is unsubstantiated by any repo.

## 8. Implications for this project
1. Train on **jackdaw** (or Gambit later); validate against the live game via balatrobot
   with lockstep replays. taggarttufte's retraction is the reason.
2. Evaluate on **fixed public seed panels with paired comparisons** (jackhammer,
   balatro-1v1's 126-seed gate); report mean furthest ante with confidence intervals, not
   only win rate.
3. Every externally checkable PPO-only effort plateaus at ≤ 3% wins; the field is converging
   on **search + learned prior** and **exact scoring tools in the loop**. Demonstration data
   already exists for behaviour cloning.
