# Recommended roadmap, timeline, and what "done" looks like

This is the plan I would follow given everything in the other four documents, your
constraints (Mac-first, Steam on Windows as backup, iOS unusable, new to RL), and your goals
(learn Balatro more deeply, learn RL, and ideally contribute something to the community).

## 1. The end goal, stated honestly

**What is realistic.** Nobody has an RL agent that wins Balatro runs reliably. Every
externally checkable learned agent sits at 0–3% win rate on the easiest deck and stake; the
best scripted bot claims 7%; frontier LLMs with heavy tool harnesses clear ante 8 on fixed
seeds but have no measured win rate. So "train an agent that wins Balatro" is not a
6-month hobby-project goal. It is an open problem.

**What is achievable and worthwhile.** Three goals that fit your stated aims, in the order
you reach them:

1. **Learn RL by building a working Balatro pipeline end-to-end.** A Gymnasium environment,
   baselines, a PPO agent that measurably beats random and a heuristic on the hand-play
   sub-problem, evaluated correctly. This alone puts you ahead of most of the repos in the
   survey, which never got a clean measurement.
2. **Learn Balatro through analysis tools, not just through the agent.** An exact discard
   oracle (Wisker's maths), an expectimax hand player (balatro-1v1 shows it clears ante 1
   at 96%), and joker-value estimates (oracle with vs without the joker, as BalatRobot does)
   will teach you more about optimal Balatro play than hundreds of your own runs. These are
   also the pieces that make a learned agent work later.
3. **Contribute to the community.** The field is small, young, and has clear gaps that a
   careful newcomer can fill (§5). The highest-value contributions are not "a better agent";
   they are better *measurement* and better *building blocks*.

A good one-sentence end goal: **"A validated, reproducible Balatro RL testbed on the Mac with
baselines, an analysis toolkit, and one clean learning result at the hand-play / early-ante
level, with the reusable pieces contributed upstream."** If you then want to chase the
full-run problem, you will be starting from the same place as the current frontier.

## 2. Timeline

Assumptions: you work on this ~8–10 hours a week, you are comfortable with Python, and RL
is new. Calendar time, not effort. Each phase has an exit criterion so you can tell whether
to move on.

| Phase | Weeks | What you do | Exit criterion |
|---|---|---|---|
| **0. Foundations and setup** | 1–2 | Read the primer and Spinning Up "Key Concepts". Install Balatro on the Mac from Steam; Lovely + Steamodded + balatrobot; `uvx balatrobot serve --fast --headless` and call `health` and `gamestate` from Python. `uv add` jackdaw; run its random agent and `pytest -m benchmark`. Run CleanRL's `ppo.py` on CartPole so you have seen PPO work once. | A Python script plays one full random run in jackdaw and one in the real game via balatrobot. You know your sim's steps/s. |
| **1. Level 1: hand play** | 3–6 | Build (or adapt from jackdaw) an env for "fixed deck, fixed jokers, no shop, beat this blind". Write a random agent and a heuristic ("play best hand, discard non-contributors"). Train MaskablePPO. Add the exact discard oracle as a third baseline. Track return, entropy, win % in TensorBoard. | PPO beats random and the heuristic on 500 held-out seeds with confidence intervals. You can explain every curve in TensorBoard. |
| **2. Level 2: early antes, scripted shop** | 7–12 | Extend to ante 1–2 with a scripted shop policy (JackPotts-style rules or jackhammer's "cheapest joker"). Add blind select / skip and boss blinds. Introduce a curriculum (one blind → ante 1 → ante 2). Run `jackdaw validate` against the live game and fix or report mismatches. Write the expectimax hand player and compare. | Agent clears ante 2 at a rate you can state with error bars; sim/live lockstep replay matches on your seed panel; expectimax player exists as a baseline. |
| **3. Level 3: toward full runs** | months 4–6 | Choose one direction: (a) behaviour-clone from JackPotts / `makemake/5k-balatro-games` then PPO fine-tune; or (b) search + learned prior (study balatro-zero, start from its code). Learn the shop. Evaluate on the jackhammer paired-seed panel and on N real-game seeds. | A measured mean-furthest-ante number on a public seed panel, with the code to reproduce it. Win rate > 0 on random seeds would already match the public frontier. |
| **4. Contribute** | ongoing from week 6 | See §5. | Merged PRs / a released dataset / a cited baseline. |

**Rough totals.** ~3 months to a credible, correctly measured Level-1/2 result and a real
understanding of RL. ~6 months to be at the public frontier on the full game. Beyond that is
research, with no guaranteed payoff, and that is fine as long as you know it going in.

**Where the time actually goes** (from every project in the survey): not the algorithm.
Environment plumbing, simulator fidelity, reward design, observation encoding, and evaluation
hygiene. Budget two thirds of your hours there.

## 3. Concrete first two weeks

```bash
# 1. Balatro on the Mac (already owned; install via the Steam client)
# 2. Lovely + Steamodded + balatrobot (see 04_game_interface_and_platforms.md §8)
uvx balatrobot serve --fast --headless
```

```bash
# 3. Project skeleton
cd ~/personal_projects/balatro_rl
uv init --python 3.13
uv add "git+https://github.com/TylerFlar/jackdaw-balatro.git" balatrobot gymnasium stable-baselines3 sb3-contrib torch tensorboard numpy
```

Then, in order:
1. `python -c "import jackdaw"` and run its random agent; note steps/s.
2. A 30-line client that calls `health`, `start{deck:"Red", stake:1, seed:"AAAAA"}`,
   `gamestate`, `play{cards:[0,1]}` against the real game.
3. CleanRL `ppo.py` on `CartPole-v1` until it solves it. Read the code line by line with
   the primer §4.2 open.
4. Read jackdaw's `BalatroGymnasiumEnv` and `scripts/train_ppo.py`. Run it for 20 minutes.
   Look at `balatro/mean_ante_reached` in TensorBoard. It will be ~1. That is your baseline.

## 4. Design decisions to make early (and my defaults)

| Decision | Default | Why |
|---|---|---|
| Simulator | jackdaw | Bit-exact RNG, 150 jokers, live-validation bridge, Python, Mac-friendly. Revisit Gambit if you need 10× speed and have a Windows/CUDA box. |
| Benchmark setting | Red Deck, White Stake | What everyone reports; comparable numbers. |
| Action space (L1) | Factored: 8 include-bits + play/discard, with masking | Simplest thing that scales to larger hands. Flat Discrete(436) is fine too. |
| Action space (L2+) | jackdaw's 21-type factored interface | Already built; per-type masks. |
| Observation | jackdaw's entity encoding | Already built; replace later if needed. |
| Reward (L1) | +1 clear blind, −1 fail, small per-hand penalty | Sparse enough to avoid hacking at this scale. |
| Reward (L2+) | +1 per new furthest blind, +10 for ante 8 (stratosfearwashere's) | Simple, progress-based, hard to hack; add potential-based shaping only if needed. |
| Algorithm | sb3-contrib MaskablePPO | Masking built in; least code. Switch to CleanRL when you want to modify PPO. |
| Evaluation | Fixed public seed panels, ≥ 500 episodes, mean furthest ante ± CI, random + heuristic + oracle baselines | The failure mode of every project was bad measurement. |
| Sim validation | `jackdaw validate` on every engine change and game update | Non-negotiable. |

## 5. Ways to contribute (ranked by value ÷ effort)

1. **macOS setup guide / fixes for balatrobot and jackdaw.** You will be one of the few
   people running this stack on a Mac. Documented friction and PRs are immediately useful.
2. **Validation scenarios for jackdaw.** The project explicitly invites them. Every scenario
   you add that exposes a sim/live mismatch is worth more than an agent.
3. **A clean Level-1 benchmark environment** with registered Gymnasium ID, fixed seed panel,
   random / heuristic / exact-oracle baselines, and a results table. Nobody has published
   one; everyone re-derives it.
4. **A reward-shaping and action-space ablation** on that L1 env, reproducible. The survey
   shows every project chose differently and none compared.
5. **A Gymnasium-compatible expectimax / exact-oracle hand player** (port of balatro-1v1's
   analytic player idea). Useful as teacher, baseline, and as a Balatro learning tool.
6. **Baseline numbers on jackhammer's paired-seed panel** for JackPotts, the heuristic, and
   your agent, so the community has a common scoreboard.
7. **A teacher dataset** generated by JackPotts or an MCP-driven LLM on the Mac, released
   with a permissive licence (balatro-zero's CC0 corpus is the precedent).
8. Later, if it works: the agent itself.

## 6. Things that will waste your time (from the survey)

- Training against the live game. 2–15 s/step; crashes; RAM leaks. Evaluate only.
- Trusting any simulator before running lockstep validation.
- Fixed training seeds (memorisation) and small evaluation samples (noise).
- Heavy hand-tuned reward shaping without a potential function (taggarttufte's trap).
- Screen capture / OCR / the iOS app.
- Scaling the network before the environment and reward are right (5.5× bigger net → worse).
- Expecting imitation of a heuristic teacher to exceed the teacher.

## 7. Next step

Decide whether to start Phase 0 now. If yes, the first task is installing Balatro on the Mac
and getting `balatrobot serve` to answer `health`; the second is jackdaw's random agent. Both
are afternoon-sized.
