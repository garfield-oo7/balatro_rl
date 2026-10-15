# Reinforcement Learning Primer (through the lens of Balatro)

This is written for someone who has not done reinforcement learning (RL) before. Every
concept is introduced with a generic definition and then immediately mapped onto Balatro,
so that when you read the research survey and project notes in this folder, the vocabulary
is already familiar.

Read it top to bottom once. Then use it as a glossary.

---

## 0. The one-paragraph version

RL is about an **agent** that repeatedly observes a **state**, picks an **action**, receives a
**reward**, and lands in a new state. The agent's goal is to learn a **policy** (a rule for
choosing actions) that maximises the total reward it collects over time. Nobody tells the
agent the "right" action; it has to discover good behaviour by trying things and noticing
what leads to reward. That trial-and-error, delayed-feedback structure is exactly what
playing a Balatro run looks like: you make hundreds of small decisions, and only much
later do you find out whether the run was won or lost.

---

## 1. The core loop and its pieces

```
            ┌─────────────────────────────────────────┐
            │                                         │
   state s_t│                                         │ reward r_t , next state s_{t+1}
            ▼                                         │
        ┌───────┐        action a_t         ┌──────────────┐
        │ Agent │ ─────────────────────────▶│ Environment  │
        └───────┘                           └──────────────┘
```

| Term | Generic meaning | In Balatro |
|---|---|---|
| **Environment** | The world the agent acts in. Takes an action, returns a new state and a reward. | The game itself (or a simulator of it). |
| **Agent** | The decision-maker we are training. | The neural network (plus any search/heuristics) that decides what to play, discard, or buy. |
| **State** (`s`) | Everything about the world at this moment. | Cards in hand, cards left in deck, jokers and their order, consumables, money, current ante & blind, blind's chip target, chips scored so far, hands/discards remaining, hand-level upgrades, vouchers, deck type, stake, seed-dependent shop contents, etc. |
| **Observation** (`o`) | What the agent *actually sees*. May be less than the full state (partial observability). | Usually a numeric encoding of the above. The agent cannot see the deck order (it only knows the deck *composition*), so Balatro is partially observable. |
| **Action** (`a`) | One decision. | "Play these 1–5 cards", "Discard these 1–5 cards", "Buy joker in shop slot 2", "Sell joker 3", "Use Tarot on cards X,Y", "Reroll", "Skip blind", "Select Small Blind", "Reorder jokers"… |
| **Reward** (`r`) | A scalar signal after each action. The *only* thing the agent is told about how it is doing. | You get to choose this. Naive version: +1 for winning the run, 0 otherwise. Better versions discussed in §5. |
| **Episode** | One complete "game" from a starting state to a terminal state. | One full Balatro run (Ante 1 Small Blind → win at Ante 8 or lose). Or, in simplified setups, just one blind. |
| **Timestep** (`t`) | One turn of the loop. | One decision. A full run has hundreds of them. |
| **Trajectory / rollout** | The sequence `s_0, a_0, r_0, s_1, a_1, r_1, …` for an episode. | A recorded run. |
| **Return** (`G_t`) | Total (usually discounted) reward from time `t` onward. | "How well does the rest of this run go from here?" |
| **Transition dynamics** | The rules for how `s_{t+1}` follows from `(s_t, a_t)`; often random. | Drawing cards, shop contents, boss blind selection, tarot/planet card outcomes — all stochastic. |

### The Markov assumption
RL theory assumes the state contains everything needed to predict the future — the past
does not matter beyond what is in `s_t`. This is the **Markov property**. A Balatro
observation that includes deck composition, jokers, money, and blind info is *nearly*
Markov. If you only encoded the 8 cards in hand, it would not be: the agent could not
reason about what it might draw next.

---

## 2. Policies, values, and what "learning" means

### Policy  `π(a | s)`
A policy is a function from states to actions (or to a probability distribution over
actions). It *is* the agent's behaviour. A trained Balatro agent is a policy: given the
current game encoding, output a probability for each legal action.

- **Deterministic policy**: always the same action in a state.
- **Stochastic policy**: samples actions from a distribution. Useful during training for
  exploration; usually made greedy (pick the most probable action) at evaluation time.

### Value function  `V(s)`
The expected return starting from state `s` and following policy `π`. Intuitively: *how
good is it to be here?* A Balatro value function would say "this Ante 4 board with
Blueprint + Baron + a Kings-heavy deck has a high chance of winning" vs. "this Ante 4 board
with three unsynergised +chip jokers is probably dead".

### Action-value (Q-function)  `Q(s, a)`
The expected return from being in `s`, taking `a`, then following `π`. "How good is it to
*discard these three cards* right now?" If you knew `Q` exactly you would not need a
policy: just pick `argmax_a Q(s, a)`.

### The Bellman equation (the one equation worth knowing)
```
V(s) = E[ r + γ · V(s') ]        (expectation over the action chosen and the random next state)
```
The value of now = immediate reward + discounted value of what comes next. Almost every RL
algorithm is some way of making a neural network satisfy this equation approximately.

### Discount factor  `γ` (gamma), 0 ≤ γ ≤ 1
Rewards `k` steps in the future are multiplied by `γ^k`. `γ = 0.99` means the agent cares
about things roughly 100 steps ahead. For Balatro, where the payoff for a good shop
purchase can be 50+ decisions later, you want `γ` close to 1 (0.99–0.999), which is one of
the reasons the problem is hard (see §6).

### What "learning" actually is
You have a neural network with parameters `θ`. It either outputs a policy `π_θ`, a value
`V_θ`, a Q-function `Q_θ`, or some combination. "Training" means collecting experience by
running the policy in the environment, then nudging `θ` with gradient descent so that the
network's outputs are more consistent with the rewards actually observed. Repeat for
millions of steps.

---

## 3. Exploration vs. exploitation

If the agent always does what currently looks best (**exploit**), it never discovers
better strategies. If it always tries random things (**explore**), it never gets good. All
RL algorithms balance the two.

- **ε-greedy**: with probability ε pick a random action, otherwise the best one.
- **Entropy bonus**: reward the policy for staying "unsure" (spread probability over
  several actions) so it keeps trying alternatives. Used in PPO.
- **Intrinsic motivation / curiosity**: give bonus reward for reaching novel states.

Balatro angle: an agent that has learned "play Pairs" will score ante 1–2 reliably and may
never explore enough to discover that buying a Flush joker and discarding aggressively
toward Flushes is far better. Exploration is the mechanism by which it could find that out.

---

## 4. The main families of algorithms

You do not need to implement any of these from scratch — libraries exist (see §9). But you
should know what they are so the papers and READMEs make sense.

### 4.1 Value-based: Q-learning and DQN
Learn `Q(s, a)` with a neural network ("Deep Q-Network"). Act by picking the highest-Q
action. Classic for Atari.

- Needs a **discrete, fixed-size** action space — you need to enumerate every action as an
  output neuron. Fine for "play/discard which of the 218 possible card subsets" (see §6.1),
  awkward once you add shop actions, targets for tarot cards, joker reordering, etc.
- **Off-policy**: can learn from experience generated by an older policy, stored in a
  **replay buffer**. Sample-efficient, but can be unstable.
- Variants: Double DQN, Dueling DQN, Rainbow.

### 4.2 Policy-gradient and actor-critic: REINFORCE, A2C, **PPO**
Directly train the policy network to raise the probability of actions that led to
higher-than-expected return. An **actor-critic** uses two heads: the **actor** (policy)
and the **critic** (value function `V(s)`), where the critic's job is to reduce the noise
in the learning signal (the **advantage** `A = G − V(s)`, i.e. "how much better than
expected was this?").

**PPO (Proximal Policy Optimization)** is the default workhorse of modern RL: stable, easy
to tune, works with huge action spaces, supports **action masking** natively, and is what
most Balatro projects use. Key knobs you will see in configs:
`learning_rate`, `n_steps` (rollout length), `batch_size`, `n_epochs`, `gamma`,
`gae_lambda` (how the advantage is estimated), `clip_range` (how far the policy may move
per update), `ent_coef` (entropy bonus).

- **On-policy**: must throw away experience after each update. Less sample-efficient than
  DQN, so you need a *fast* environment — this is the single biggest reason "can I run
  Balatro faster than real time?" dominates the engineering discussion (see the platforms doc).

### 4.3 Model-based and search: MCTS, AlphaZero, MuZero
Instead of (or in addition to) a learned policy, **plan** by simulating possible futures.
**Monte Carlo Tree Search** repeatedly simulates "if I play this, then that, then…" and
picks the action whose simulated futures look best. AlphaZero combines MCTS with a learned
policy/value net to guide the search; MuZero additionally *learns* the game's dynamics so
it does not need a simulator at planning time.

Balatro angle: search is extremely natural for the *play/discard within a blind* problem
(the deck composition is known, so you can simulate draws). It is much harder across the
shop, because the shop's contents depend on a hidden seed. Search needs a fast, copyable
simulator — another reason reimplementations matter.

### 4.4 Imitation learning / behaviour cloning (BC)
Not strictly RL: train the policy to *copy* a dataset of good decisions (human runs, or a
scripted bot). Supervised learning. Useful as a **warm start** before RL, because starting
from scratch in Balatro means the agent loses at Ante 1 for a very long time and gets
almost no learning signal.

### 4.5 LLM agents (the non-RL alternative)
Give a large language model a text description of the game state and ask it what to do.
No training; "policy" = prompt + model. Recent benchmarks evaluate LLMs on Balatro this
way. Weak at precise scoring arithmetic and long-horizon planning, strong at
"common-sense" strategy (knows what a Flush deck is). A hybrid (LLM for shop strategy, RL
or search for hand play) is a plausible design.

### Quick comparison

| | Action space | Needs fast env? | Sample efficiency | Stability | Typical Balatro use |
|---|---|---|---|---|---|
| DQN | Small, discrete, fixed | Medium | High (replay buffer) | Medium | Play/discard-only subproblem |
| PPO | Any; masking easy | **Yes** | Low | High | Default for full game |
| MCTS / AlphaZero | Any, needs simulator | Needs *copyable* simulator | — | High | Hand play within a blind |
| Behaviour cloning | Any | No | Very high | High | Warm start / baseline |
| LLM agent | Text | No | n/a (no training) | n/a | Benchmarking; shop strategy |

---

## 5. Reward design (the part you will spend the most time on)

The reward is the only thing the agent optimises, so a bad reward produces a bad agent
*even if the algorithm is perfect*.

### Sparse vs. dense
- **Sparse**: +1 for winning the run, 0 otherwise. Correct objective, but a random agent
  essentially never wins, so there is nothing to learn from. This is the central
  difficulty in Balatro.
- **Dense / shaped**: give partial credit along the way. Examples used in practice:
  - +1 per blind beaten, +bonus per ante.
  - Reward proportional to `log(chips scored / chips required)` for each hand.
  - Small penalty per hand used (encourages efficiency) and per discard wasted.
  - Reward for money at end of blind (proxy for economy).

### Reward hacking
Any shaped reward can be gamed. If you reward chips scored per hand, the agent may learn to
play the highest-scoring hand *now* even when it should be discarding to set up a flush.
If you reward money, it may hoard and never buy jokers. Every Balatro project that shaped
rewards reports some version of this. Mitigations: keep the shaped terms small relative to
the terminal reward, or use **potential-based shaping** (`F = γΦ(s') − Φ(s)`, which is
provably safe: it does not change the optimal policy).

### Credit assignment
When a run is lost at Ante 6, which of the 300 earlier decisions was to blame? Probably a
shop decision at Ante 3. Long horizons make this attribution very noisy; it is the reason
you need many episodes, high `γ`, and a good critic.

---

## 6. Why Balatro specifically is hard for RL

This section you can read now and recognise again in every paper.

### 6.1 Combinatorial action space
From an 8-card hand you may play or discard any subset of 1–5 cards:
`C(8,1)+C(8,2)+C(8,3)+C(8,4)+C(8,5) = 8+28+56+70+56 = 218` subsets, ×2 for play/discard
= **436 actions**, just for the in-blind phase. Then add: shop (buy any of ~2–4 items, buy
packs, reroll, open vouchers, sell any joker, use any consumable — some of which need
*targets*: "apply Death to cards 3 and 7"), blind select (play or skip), joker reordering
(permutations!). A flat enumeration is thousands of actions, most of which are illegal at
any moment.

Ways projects handle this:
- **Action masking**: compute which actions are legal and set the probability of the rest
  to zero before sampling. Essential; supported directly in `sb3-contrib`'s `MaskablePPO`
  and in CleanRL recipes.
- **Factored / multi-discrete actions**: output 8 independent "include this card? yes/no"
  bits plus one "play vs discard" bit, instead of one 436-way choice.
- **Hierarchical / multi-phase**: separate policy heads (or separate policies) for
  blind-select, hand-play, and shop phases.
- **Autoregressive action selection**: pick card 1, then card 2 given card 1, … like
  generating a sentence.

### 6.2 Long horizon + sparse reward
A full run is ~300–600 decisions; the only reliable signal is win/lose at the very end.
See §5. The common response is **curriculum learning**: train first on "beat one blind
with a fixed good joker setup", then "beat Ante 1", then full runs.

### 6.3 Stochasticity and partial observability
Draws, shop contents, boss blinds, and tarot results are random and partly hidden. The
same action in the same visible state can lead to wildly different outcomes, which makes
the value estimates noisy. High variance → more samples needed.

### 6.4 Non-stationary scoring rules
In chess the rules never change. In Balatro, the *scoring function itself* changes every
time you buy a joker. The network must learn to read jokers and understand their
interactions (150+ jokers, order-dependent, with modifiers like Blueprint/Brainstorm that
copy other jokers). Representing jokers richly (not just as an ID embedding) is a recurring
design question.

### 6.5 Environment speed
PPO needs on the order of 10⁶–10⁸ environment steps. The real game, even with animations
turned off, runs maybe 1–10 decisions per second; a Python reimplementation can do
thousands. Fidelity vs. speed is the central engineering trade-off, covered in the
platforms doc.

### 6.6 Evaluation
"Win rate at White Stake with Red Deck" is a fine metric, but runs are long and noisy, so
you need hundreds of evaluation episodes for a stable number. Intermediate metrics
projects report: average ante reached, % of blinds beaten, mean final chips.

---

## 7. The standard environment interface: Gymnasium

Almost every RL library expects the environment to follow the **Gymnasium** API (the
successor of OpenAI Gym). You will almost certainly write one of these for Balatro, so here
is the whole contract:

```python
import gymnasium as gym
import numpy as np

class BalatroEnv(gym.Env):
    def __init__(self):
        # What observations look like (shape + value ranges)
        self.observation_space = gym.spaces.Box(low=0, high=1, shape=(OBS_DIM,), dtype=np.float32)
        # What actions look like. Discrete(n) = integer 0..n-1
        self.action_space = gym.spaces.Discrete(N_ACTIONS)

    def reset(self, seed=None, options=None):
        # Start a new run. Return (observation, info_dict)
        ...
        return obs, {}

    def step(self, action):
        # Apply the action. Return (obs, reward, terminated, truncated, info)
        # terminated = run ended (won/lost); truncated = we cut it off (time limit)
        ...
        return obs, reward, terminated, truncated, info

    def action_masks(self):      # convention used by sb3-contrib MaskablePPO
        return legal_mask         # np.bool_ array of length N_ACTIONS
```

Two design decisions live entirely in this file:
1. **Observation encoding** — how to turn "hand, deck, jokers, money, blind…" into a fixed
   vector (or dict of vectors). Common: one-hot per card (52 × present/absent, for hand and
   for deck), per-joker embedding + its numeric state, scalar features (money, ante,
   hands left, discards left, chips needed, chips so far, normalised by log).
2. **Action encoding** — see §6.1.

Everything else (the algorithm) is a library call.

---

## 8. A typical training pipeline, concretely

1. **Environment**: either a mod/API that drives the real game, or a reimplementation.
2. **Baselines first**: a random agent and a simple heuristic agent (e.g. "play the
   highest-scoring hand available; discard non-contributing cards"). You need these to know
   whether learning is happening at all.
3. **Simplest subproblem**: fixed deck, no shop, single blind, fixed jokers. Goal: beat the
   blind. Train PPO with action masking. Should learn in minutes on a laptop CPU if the
   env is fast.
4. **Widen the curriculum**: multiple blinds → ante 1 with a scripted shop policy → learned
   shop policy → full run.
5. **Diagnostics**: plot episode return, episode length, entropy, value loss over training
   (TensorBoard / Weights & Biases). Entropy collapsing to zero early = agent got stuck.
6. **Evaluate** on fixed seeds vs. baselines, many episodes.
7. **Iterate on reward and observation**, which is where almost all the gains come from.

---

## 9. Libraries you will actually touch

| Library | What it is | Why it matters here |
|---|---|---|
| **Gymnasium** | The environment API | You implement it once. |
| **Stable-Baselines3 (SB3)** + **sb3-contrib** | Batteries-included PPO/DQN/etc. in PyTorch. `sb3-contrib` has `MaskablePPO`. | Fastest way to a working agent. |
| **CleanRL** | Single-file reference implementations of PPO etc. | Best for *understanding* what PPO does. ~300 readable lines. |
| **RLlib (Ray)** | Distributed RL | Only if you scale to many parallel game instances. |
| **PettingZoo** | Multi-agent Gym | Not needed (Balatro is single-player). |
| **PyTorch** | Neural nets | Everything above is built on it. |
| **TensorBoard / wandb** | Experiment tracking | Non-optional once you tune rewards. |

---

## 10. Glossary (quick lookup)

- **Action masking** — zeroing out illegal actions before sampling.
- **Advantage** — how much better an action was than the state's average: `Q(s,a) − V(s)`.
- **Behaviour cloning** — supervised learning of a policy from demonstrations.
- **Curriculum** — training on easier tasks first.
- **Entropy** — spread of the policy's action distribution; a measure of exploration.
- **Episode** — one run of the game.
- **GAE** — Generalised Advantage Estimation; a variance-reduction trick in PPO.
- **Model-free** — algorithm that does not learn/use a model of the game dynamics (DQN, PPO).
- **Model-based** — algorithm that plans with a model (MCTS, MuZero).
- **Off-policy / on-policy** — whether you can learn from old data (DQN) or only fresh data (PPO).
- **Replay buffer** — stored past transitions for off-policy learning.
- **Reward shaping** — adding intermediate rewards to make a sparse task learnable.
- **Rollout** — collecting a batch of experience by running the current policy.
- **Self-play** — training against copies of yourself; not applicable to single-player Balatro.
- **Vectorised env** — running N environment copies in parallel to collect experience faster.

---

## 11. Free resources, in the order I'd read them

1. **OpenAI Spinning Up** — https://spinningup.openai.com — "Key Concepts" + "Kinds of RL Algorithms" pages. Two hours. Best intro in existence.
2. **Sutton & Barto, *Reinforcement Learning: An Introduction*** (free PDF) — http://incompleteideas.net/book/the-book-2nd.html — Chapters 1, 3, 6, 13. The textbook.
3. **David Silver's UCL RL lectures** (YouTube) — lectures 1–4 and 7.
4. **CleanRL PPO walkthrough** — https://docs.cleanrl.dev/rl-algorithms/ppo/ — read `ppo.py` alongside the 37-implementation-details blog post it links.
5. **Gymnasium docs** — https://gymnasium.farama.org — "Basic usage" + "Make your own custom environment".
6. **Stable-Baselines3 docs** — https://stable-baselines3.readthedocs.io — "Getting started", then sb3-contrib `MaskablePPO`.
7. **Hugging Face Deep RL Course** — https://huggingface.co/learn/deep-rl-course — gentler, hands-on, free.

---

## 12. How these ideas show up in the Balatro work

| Concept (section) | Where you will see it in the Balatro projects |
|---|---|
| Gymnasium env, observation encoding (§7) | [jackdaw-balatro](https://github.com/TylerFlar/jackdaw-balatro) (235-d global + entity arrays); [taggarttufte V7](https://github.com/taggarttufte/balatro-rl) (434-d flat); [Balatron](https://github.com/jarmstrong158/Balatron) (842-d) |
| Action masking, flat Discrete (§6.1) | [jackdaw](https://github.com/TylerFlar/jackdaw-balatro) `Discrete(500)`; [stratosfearwashere](https://github.com/stratosfearwashere-create/balatro_rl) 476 actions; [Maharaj & Hosein](https://github.com/VinayakMaharaj/balatro_research) MaskablePPO |
| Hierarchical / factored actions (§6.1) | [taggarttufte V7](https://github.com/taggarttufte/balatro-rl): intent head + 8 per-card scores → softmax over 218 subsets |
| Autoregressive / pointer actions (§6.1) | [Gambit](https://github.com/PrimalMentat15/Gambit), [laya-balatro](https://github.com/StevenLi-phoenix/laya-balatro) (raw clicks), [Daz029](https://github.com/Daz029/balatro-strategy) |
| PPO (§4.2) | Nearly everyone: [jackdaw `train_ppo.py`](https://github.com/TylerFlar/jackdaw-balatro), [ULL thesis](http://riull.ull.es/xmlui/handle/915/42694) (SB3), [Gambit](https://github.com/PrimalMentat15/Gambit) (CleanRL), [Michael-OvO](https://github.com/Michael-OvO/balatro-rl) (JAX) |
| DQN (§4.1) | [joqer-engine](https://github.com/veer-mehta/joqer-engine) (Double DQN, 6 macro-actions), [csc470-balatrobot](https://github.com/BenjaminHinchliff/csc470-balatrobot) |
| MCTS / Gumbel search + value heads (§4.3) | [balatro-zero](https://github.com/Khetnen/balatro-zero) (16–32 sims, P(win) + furthest-ante heads); [balatro-1v1](https://github.com/taggarttufte/balatro-1v1) expectimax; [JackPotts](https://github.com/DrLatBC/JackPotts) Monte-Carlo rollouts |
| Determinization / partial observability (§6.3) | [balatro-1v1](https://github.com/taggarttufte/balatro-1v1) clairvoyance result (63% → 33% ante-1 clears once search cannot see draws) |
| Behaviour cloning, DAgger (§4.4) | [ROrmand](https://github.com/ROrmand/Balatro-AI-Project), [stratosfearwashere](https://github.com/stratosfearwashere-create/balatro_rl), [laya](https://github.com/StevenLi-phoenix/laya-balatro); dataset [makemake/5k-balatro-games](https://huggingface.co/datasets/makemake/5k-balatro-games) |
| Demonstration curriculum (§6.2) | [balatro-zero](https://github.com/Khetnen/balatro-zero) LLM-won corpus; [DemoEvolve](https://arxiv.org/abs/2605.24539) human traces |
| Reward shaping and its hazards (§5) | [taggarttufte V7](https://github.com/taggarttufte/balatro-rl) (non-potential shaping → joker lock-in); [stratosfearwashere](https://github.com/stratosfearwashere-create/balatro_rl) (progress reward, potential shaping off by default); Maharaj's PPO hoarding cash |
| Curriculum by ante / stake (§6.2) | [ROrmand](https://github.com/ROrmand/Balatro-AI-Project) ante ladder; [Gambit](https://github.com/PrimalMentat15/Gambit) ante ladder + snapshot starts |
| Environment speed (§6.5) | [ULL thesis](http://riull.ull.es/xmlui/handle/915/42694) 2–15 s/step on the real game; [taggarttufte](https://github.com/taggarttufte/balatro-rl) 14–39 steps/s live vs ~1,500 in sim |
| Evaluation hygiene (§6.6) | [jackhammer](https://github.com/idIing/jackhammer) paired seeds; [balatro-1v1](https://github.com/taggarttufte/balatro-1v1) 126-seed gate; [BalatroBench](https://balatrobench.com) fixed seeds |
| LLM agents (§4.5) | [Attol8/balatro-ai](https://github.com/Attol8/balatro-ai), [balatrollm](https://github.com/coder/balatrollm), [balatro-bench](https://github.com/Michael-Andrzejewski/balatro-bench) |
| Exact oracle as a baseline / teacher | [Wisker thesis](https://theses.liacs.nl/3581) discard calculator; [EFHIII/balatro-calculator](https://github.com/EFHIII/balatro-calculator) |

Full details in [02_research_survey.md](02_research_survey.md) and [03_github_projects.md](03_github_projects.md).
Every project there is tagged with which **problem level** it tackles:

- **Level 1 — hand play only**: fixed jokers/deck, no shop; choose play/discard subsets to beat one blind. (Action masking, PPO/DQN, or MCTS.)
- **Level 2 — a full ante / several blinds**: adds blind select & boss blinds, still scripted or no shop.
- **Level 3 — full run including shop**: the real game. Nobody has convincingly solved this with pure RL as of the survey date; LLM agents and heuristic bots are the current comparison points.

The roadmap in [05_recommended_roadmap.md](05_recommended_roadmap.md) walks up those levels.
