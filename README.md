# Balatro RL

A reinforcement learning agent that learns to play the card game [Balatro](https://www.playbalatro.com/) from scratch: which cards to play, what to buy, when to skip, and how to order its jokers. **It wins 52.9% of games** (3,172 of 6,000) on held-out deals in a simulator, with no scripted moves. My best agent before the redesign won 3.5%, with heavy scripted help and on different deals.

Balatro is a hard target for RL. A run takes hundreds of decisions, the only thing that finally counts is a win at the end, a purchase may pay off many rounds later, and there are thousands of possible card and shop actions.

![Win rate during training for three recipes](docs/img/learning_curves.png)

*Checkpoints of 200M-step runs. Their 100M points differ from the separate 100M-step run in the table below.*

## What I did

I'm [Agamjyot Singh Chadha](https://github.com/garfield-oo7). This is my own project, and I directed all of it: the goal, the experiments, the rules for what counts as a result, and the decision to throw away a working but stuck approach and start again. AI coding agents (Claude, GPT and Gemini models) wrote much of the code and analysis under my direction.

- **The agent.** Moved from scripted helpers to one network trained from scratch that makes every decision, including a separate head for reordering jokers. See [scripts/v3_policy.py](scripts/v3_policy.py).
- **The environment.** A Rust and PyO3 training environment with action masking over 2,304 actions, and an observation limited to what a human player can see. See [native/](native/crates/balatro_native/src).
- **The training speed.** Rewrote the PPO update for Apple's Metal GPU API and the rollout in Rust and C++. Training three copies at once on one laptop went from about 2,250 to 46,800 steps per second, both at full precision.
- **The evaluation.** Fixed deals, three to six independently trained copies per recipe, confidence intervals, and rules written down before each run. I also record the results I had to withdraw, including [a first "win" that turned out to be a bug](docs/experiments.md#what-went-wrong-and-what-it-taught-me).
- **Upstream.** [12 merged pull requests](https://github.com/TylerFlar/jackdaw-balatro/pulls?q=is%3Apr+author%3Agarfield-oo7+is%3Amerged) to jackdaw, the simulator this project trains on. They cover speed, tests, and a leak that let agents read face-down cards.

## Results

Red Deck, White Stake (the lowest difficulty). Every row pools independently trained copies: three, or six in the last two rows.

| Agent | Scripted help while playing | Deals | Wins / games | Win rate (95% CI) |
|---|---|---|---|---|
| Learned shop, Nov 2026 | none | 300-deal panel | 7 / 900 | 0.8% (0.4 to 1.6) |
| Same agent plus lookahead and shop scripts | heavy | 1,000 fresh deals | 105 / 3,000 | 3.5% (2.9 to 4.2) |
| New design, 100M steps | none | development set | 663 / 3,000 | 22.1% (20.7 to 23.6) |
| Same, 200M steps | none | development set | 813 / 3,000 | 27.1% (25.5 to 28.7) |
| + SiLU and learned joker order, 200M | none | development set | 1,078 / 3,000 | 35.9% (34.2 to 37.7) |
| + faster entropy decay, 200M | none | development set | 1,197 / 3,000 | 39.9% (38.2 to 41.7) |
| + smaller network, Tarot targeting, hand-card moves, 200M | none | development set | 1,344 / 3,000 | 44.8% (43.0 to 46.6) |
| Same three copies | none | held-out deals | 1,336 / 3,000 | 44.5% (42.8 to 46.3) |
| **+ longer planning horizon (discount 0.995 instead of 0.99), 200M** | none | development set | **3,173 / 6,000** | **52.9% (51.6 to 54.1)** |
| **Same six copies** | none | **held-out deals** | **3,172 / 6,000** | **52.9% (51.6 to 54.1)** |

**How far to trust the headline number**

- The held-out deals were not used to choose this recipe. They replay the same six trained copies, so they test new deals, not new training runs.
- The intervals above treat every game as independent. Judged across the six trained copies, the range for this recipe is 51% to 55%.
- The last step is the best supported one: six new copies against six older ones, +8.9 points (95% range +5.7 to +12.1), and the worst new copy beat the best older one. The six new copies also train with a push towards selling jokers that fades out early. Without it, two of nine copies never learned to sell and won under 25%.
- The earlier step from 39.9% to 44.8% is not statistically settled between recipes (p = 0.09 across copies). I haven't corrected for the number of recipes I tried.
- All games are in the simulator. I have not tested the agent in the real game. It skips three or more blinds in 35% of games (4% to 72%, depending on the copy), and I have not checked the simulator's skip rule against the real game.
- The network is given computed score ranges for possible hands. It does not learn poker scoring from raw cards.

[docs/experiments.md](docs/experiments.md) has the full history, including the recipes that failed. The December rows are in [data/](data).

## How it works

```mermaid
flowchart LR
    J["jackdaw<br/>Balatro simulator (Rust)"] --> E["balatro_native<br/>observations, masks, reward (Rust)"]
    E -->|"what a player can see"| P["Policy and value networks<br/>shared heads score each card play,<br/>shop item and joker move"]
    P -->|"one legal action out of 2,304,<br/>or a joker move"| E
    E --> T["Masked PPO<br/>PyTorch, Metal on Mac"]
    T -->|"updated weights"| P
    P --> V["Evaluator<br/>fixed deals, 3 copies, CIs"]
```

- **Algorithm:** PPO with invalid-action masking, starting from sb3-contrib's MaskablePPO.
- **Network:** separate actor and critic, about 0.7 million parameters. Small shared heads score each playable hand, each shop item and each joker move.
- **Reward:** +1 for each new blind reached, +1 for each new ante, +25 for a win, -1 for a loss. No strategy hints.
- **Compute:** one Apple M5 Pro laptop. Three 200M-step copies train together in a little over two hours (about 76,000 steps per second, after later speed work).

| Path | What is there |
|---|---|
| [native/](native) | The Rust environment crate and its tests |
| [scripts/train_ppo_baseline.py](scripts/train_ppo_baseline.py) | Training entry point |
| [scripts/v3_metal_train.mm](scripts/v3_metal_train.mm) | The PPO update on Metal |
| [scripts/v3_eval.py](scripts/v3_eval.py) | The evaluator |
| [scripts/public_view.py](scripts/public_view.py) | Hides what a player could not know |
| [tests/](tests) | Python tests: parity, hidden information, rewards, masks |
| [data/](data) | Result rows and summaries |
| [docs/project_log.md](docs/project_log.md) | Every agent I tried, with its result, and the background research |
| [notes/](notes), [logs/](logs) | Working notes, plans and raw logs, kept as they were written |

## Run it

You need git, [uv](https://docs.astral.sh/uv/) and [rustup](https://rustup.rs/). The full guide, with a tiny training run and the evaluator, is [BUILD.md](BUILD.md).

```bash
git clone --depth 1 https://github.com/garfield-oo7/balatro_rl && cd balatro_rl
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python --index-url https://download.pytorch.org/whl/cpu "torch==2.14.1+cpu"  # Linux only
uv pip install --python .venv/bin/python -r requirements-rust.txt
native/fetch_jackdaw.sh https://github.com/garfield-oo7/jackdaw-balatro.git
uv pip install --python .venv/bin/python ./native
.venv/bin/python -m pytest -q @tests/current.txt
```

Linux works for building, testing and small runs. The fast training paths need Apple Silicon. Trained models are not published yet.

## Related work of mine

- [jackdaw-balatro](https://github.com/garfield-oo7/jackdaw-balatro): my fork of the simulator, with the merged pull requests and further speed work.
- [balatrollm](https://github.com/garfield-oo7/balatrollm): language models playing the real game. I tested which kinds of help make a small model play better; only removing advice did.
- [balatrobench](https://github.com/garfield-oo7/balatrobench): five newer language models added to the BalatroBench leaderboard ([live site](https://garfield-oo7.github.io/balatrobench/)).

## Credits and licence

The simulator is [jackdaw](https://github.com/TylerFlar/jackdaw-balatro) by Tyler Flar. Training builds on [Stable-Baselines3 and sb3-contrib](https://github.com/Stable-Baselines-Team/stable-baselines3-contrib), PyTorch and Gymnasium. The code is under the [MIT licence](LICENSE); see also [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

This is an unofficial research project, not affiliated with LocalThunk or Playstack. It contains no game files or art. Some notes quote short lines of the game's code to explain a rule.
