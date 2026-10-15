# Phase 0 log

## 2026-10-15 · environment
- Machine: MacBook, Apple Silicon (arm64), macOS 27.0.1. Homebrew uv 0.11.28.
- `.balatro/` venv created with uv, CPython 3.13.14.
- Installed (see `requirements.txt`): jackdaw @ e66de78 (git HEAD), balatrobot 1.5.2,
  gymnasium 1.4.0, stable-baselines3 2.9.0, sb3-contrib 2.9.0, torch 2.14.1,
  tensorboard 2.21.0, numpy 2.5.4, pytest.
- Gotcha: the jackdaw repo's package name is `jackdaw`, not `jackdaw-balatro`;
  `jackdaw-balatro @ git+...` fails with a metadata-name mismatch.
- `jackdaw.env.BalatroGymnasiumEnv` requires `adapter_factory=DirectAdapter`
  (in-process engine); `BridgeAdapter` wraps a SimBackend or the LiveBackend (real game).
- Observation: `Dict` with keys consumable, entity_counts, global, hand_card, joker,
  pack_card, shop_item. Action: `Discrete(500)` with `action_masks()`.
- Info keys per step: `action_mask`, `balatro/ante_reached`, `balatro/rounds_beaten`, `balatro/won`.

## 2026-10-15 · simulator speed (random agent, `scripts/sim_smoke.py`)
- 7,799 episodes / 71,549 steps in 20 s → **~3,580 steps/s**, ~9 steps per episode
  (random loses the first blind almost immediately; longer episodes will be slower per step
  because the state grows).
- 0 wins, as expected.

## Still to do in Phase 0
- [ ] Install Balatro on the Mac from the Steam client (licence covers macOS).
- [ ] Lovely + Steamodded + balatrobot mod; `uvx balatrobot serve --fast --headless`;
      `health` + `gamestate` from Python (`scripts/live_smoke.py`).
- [ ] CleanRL PPO on CartPole-v1 once.
- [ ] Record the in-game Balatro version and Lovely/Steamodded versions here.
