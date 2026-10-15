# How to connect an RL agent to Balatro (and which of your devices matter)

Research date: 2026-10-15. Tags: **[V]** verified from a primary source (repo README, source
file, docs page, store page) during this research · **[S]** from search snippets or secondary
coverage · **[I]** inference.

## 0. Two things that change the plan immediately

1. **You already own Balatro for macOS.** A Steam licence covers every platform on the store
   page, and Balatro's page lists Windows + macOS (macOS 11+, Intel and Apple Silicon)
   [V store page; per-account licensing is standard Steam behaviour, I]. Install it from the
   Steam client on the MacBook. There is nothing to buy, and the Windows laptop becomes a
   backup rig rather than the primary one.
2. **The iOS copy is not usable for this.** See §4. Treat it as a way to play, not an endpoint.

## 1. Decision table

| Option | Platforms | Speed | Fidelity | Effort | Recommended for |
|---|---|---|---|---|---|
| **A. Real game + `balatrobot` (JSON-RPC over HTTP)** | macOS [V], Windows, Linux (Proton or native LÖVE) [V] | `--fast --headless` ≈ 10× game speed; one RPC per simulated frame; in practice tens of decisions/s per instance [V/S] | Ground truth (it *is* the game) | Low on Mac (Lovely + Steamodded + `uvx balatrobot serve`) | Evaluation, validation oracle, data collection, final demo. **Not** the main training loop. |
| **B. `jackdaw-balatro` (pure-Python "bit-exact" sim + Gymnasium env)** | Any OS, Python 3.12+ [V] | Headless; reported ~270 decisions/s by one user, no official number; `pytest -m benchmark` exists [V/S] | Claims 1:1 engine, all 150 jokers, LuaJIT-exact PRNG, ~250 live validation scenarios against balatrobot [V]; single maintainer, ~17 stars | Low to start; medium to make rewards/obs your own | **Primary training environment for you** |
| **C. `balatro-rs` + `pylatro` (Rust engine, PyO3)** | Any; `maturin develop` [V] | Headless, presumably fast; no benchmarks | 74/150 jokers; no skip tags, alt decks, alt stakes; README says it "likely never will" implement everything [V] | Medium | Someone who wants a fast Rust core and accepts a reduced game |
| **D. Other Python sims** (taggarttufte/balatro-rl, stratosfearwashere/balatro_rl, python-balatro, Optilatro, cassiusfive/balatro-gym) | Python | ~1,000–1,535 steps/s (taggarttufte) [V] | Mixed; taggarttufte's own audit found ~30% of jokers wrong [V]; python-balatro warns of "very subtle differences" [S]; balatro-gym obs/action/reward "WIP" [V] | Variable | Reading for design ideas, not as a base |
| **E. Real game on a Linux box, many instances** | Linux [V] | Same per-instance speed as A; 8 instances degraded from RAM/GC in one report [V] | Ground truth | High (no Xvfb/Docker recipe published; no save-dir isolation) | Large validation sweeps; not needed for a solo Mac dev |
| **F. Windows laptop as game server, Mac as trainer** | `balatrobot serve --host 0.0.0.0` [V flag; I usage] | Same as A plus LAN latency | Ground truth | Low | Occasional live eval without cluttering the Mac |
| **G. iOS native app** | iOS | n/a | Unreadable | Impractical [I] | Nobody, for this purpose |
| **H. LLM-agent route** (balatrollm, BalatroBench, evalatro, balatro-bench, Attol8/balatro-ai) | Same as A (all sit on balatrobot) [V] | Seconds–minutes per decision | Ground truth | Low | Stepping stone: proves plumbing; generates teacher trajectories for imitation pretraining |

## 2. Balatro's tech stack

- **Engine.** LÖVE (Love2D) 11.5 + Lua/LuaJIT. `Balatro.exe` is a renamed zip containing all
  the Lua source (`main.lua`, `game.lua`, `globals.lua`, `card.lua`, `blind.lua`,
  `cardarea.lua`, `engine/`, `functions/`…). On macOS the archive is
  `Balatro.app/Contents/Resources/Balatro.love`. Unobfuscated [S, several consistent sources].
- **Globals you will read about** (Steamodded wiki) [S]: `G` is the singleton game; `G.GAME`
  holds run state; `G.hand`, `G.jokers`, `G.consumeables`, `G.deck`, `G.shop_jokers` are
  `CardArea`s; `G.FUNCS` holds the UI callbacks that bots call directly (play/discard etc.);
  `G.SETTINGS.GAMESPEED` is the speed setting (0.5/1/2/4 in the vanilla UI); `G.SPEEDFACTOR`,
  `G.FPS_CAP`, `G.ANIMATION_FPS` also exist.
- **Mod loading.** **Lovely** (`ethangreen-dev/lovely-injector`) is a runtime Lua injector with
  `lovely.toml` patch types (`pattern`, `regex`, `copy`, `module`); it dumps the patched
  source to `Mods/lovely/dump`, which is the easiest way to read the live game code.
  Platforms: Windows, macOS (Apple Silicon + Intel, `liblovely.dylib` +
  `run_lovely_macos.sh`), Linux native, Proton [V]. **Steamodded** (`Steamodded/smods`) is
  the mod framework; balatrobot requires Lovely ≥ 0.8.0 and Steamodded ≥ 1.0.0-beta-1221a
  on all platforms [V].
- **macOS caveat** [V Lovely README]: games cannot be launched through Steam on Mac because of
  a Steam client bug, so you launch via `run_lovely_macos.sh`. balatrobot's macOS launcher
  does the equivalent itself: it runs
  `~/Library/Application Support/Steam/steamapps/common/Balatro/Balatro.app/Contents/MacOS/love`
  with `DYLD_INSERT_LIBRARIES=<…>/liblovely.dylib` [V `macos.py`]. Mods live in
  `~/Library/Application Support/Balatro/Mods` [V].
- **Headless / high speed — what actually works** [V balatrobot `src/lua/settings.lua`]:
  - `G.SETTINGS.GAMESPEED = <n>` (default 4); `--fast` forces 10, `G.FPS_CAP = nil`,
    `G.ANIMATION_FPS = 60`.
  - `reduced_motion = true`, all sound volumes 0, `love.window.setVSync(0)`.
  - **`love.update` is replaced** so the game is stepped with a fixed `dt` instead of
    wall-clock time: `1/60` normally, `4.99/60` in `--headless`. `--headless` also stubs
    `love.draw`/`love.graphics.present` and uses a 1×1 off-screen window. The loop is
    therefore CPU-bound, not real-time-bound, but still services one RPC per simulated frame.
  - `--no-shaders` stubs `love.graphics.setShader` (crash workaround).
  - It still needs a GL context, so a display-less Linux box needs Xvfb, which nobody has
    documented for balatrobot [V: absence in docs].
- Community speed mods confirm the same levers: HandyBalatro (up to ×512, instant scoring,
  tested on macOS) [V], MoreSpeed, Saturn, Ultimate Speedup [S]. Going far past ×10 risks
  event-queue crashes [S].
- **Game version.** Coverage says 1.0.1f is the last shipped patch and 1.1 is unreleased, with
  a promised "legacy 1.0" Steam branch for mod compatibility [S]; jackdaw targets **v1.0.1o**
  [V], so the live line is newer than that coverage. Check Help → version in-game, and when
  1.1 lands pin Steam to the legacy 1.0 branch until balatrobot/jackdaw catch up.

## 3. The bot API: `coder/balatrobot` [V]

- Fork of `besteon/balatrobot` (original was a Steamodded mod with `sock.lua`; superseded).
- **Architecture.** A Lua mod inside the game runs a single-client HTTP/1.1 server (default
  `127.0.0.1:12346`) speaking **JSON-RPC 2.0**. A Python package (`pip install balatrobot`,
  `uvx balatrobot`, Python 3.13+) launches the game per platform, injects Lovely, and waits
  for `health`.
- **Methods.** `health`, `gamestate`, `rpc.discover`, `start{deck,stake,seed?}`, `menu`,
  `save{path}`, `load{path}`, `select`, `skip`, `buy{card|voucher|pack}`,
  `pack{card,targets?|skip}`, `sell{joker|consumable}`, `reroll`, `cash_out`, `next_round`,
  `play{cards[1..5]}`, `discard{cards}`, `rearrange{hand|jokers|consumables}`,
  `use{consumable,cards?}`, debug `add`/`set{money,chips,ante,…}`, `screenshot`. 0-based.
- **State object.** `state` ∈ {MENU, BLIND_SELECT, SELECTING_HAND, ROUND_EVAL, SHOP,
  SMODS_BOOSTER_OPENED, GAME_OVER}, plus `round_num`, `ante_num`, `money`, `deck`, `stake`,
  `seed`, `won`, `hands`, `round`, `blinds`, `jokers`, `consumables`, `hand`, `shop`,
  `vouchers`, `packs`, `pack`; cards carry `id,key,set,label,value,modifier,state,cost`.
- **CLI.** `serve --host --port --fast --headless --render-on-api --audio --debug --no-shaders
  --fps-cap --gamespeed --animation-fps --no-reduced-motion --balatro-path --lovely-path
  --love-path --platform{darwin,linux,windows,native}`; `BALATROBOT_*` env equivalents.
- **Multiple instances.** Ports are per instance and the test suite runs `pytest -n 6`, but
  there is **no save/profile-dir isolation** in `config.py`/`manager.py`: all instances on one
  Mac share `~/Library/Application Support/Balatro` [V]. Jackdaw's author also warns that
  zero-latency input "can cause race conditions and crash the game" [V].
- Docs: https://coder.github.io/balatrobot/latest/ (one-file version:
  `…/llms-full.txt`).
- Related forks: `FFFishes7/blinddeck` (adds `sort`, hidden-card masking, `reroll_boss`) [V];
  `Michael-Andrzejewski/balatro-bench` (fixed seed, notes the API leaks face-down cards) [V];
  `remotro/mod` (TCP + Rust client) [V]; laya-balatro's named-pipe variant (Windows) [V].

## 4. The iOS version

Same engine/codebase in all likelihood (mobile launched 2024-09-26; a HN commenter dropped
the desktop `.love` into an Android APK and it worked; `balatro-mobile-maker` repackages the
Steam copy into an IPA) [S/V]. **But automation is impractical [I]:** the App Store build is
sandboxed and code-signed, so no Lovely injection, no access to its Lua, no local socket.
Jailbreak + Frida would mean rebuilding Lovely for iOS and violating ToS; screen mirroring +
OCR + touch injection would be orders of magnitude slower and more fragile than the headless
Mac path that already exists. Skip it.

## 5. Simulators and reimplementations

- **jackdaw-balatro** (TylerFlar, MIT, Python 3.12+) [V] — "Bit-exact headless Balatro
  v1.0.1o simulator for RL research." 30-module engine (`game.py`, `scoring.py` 14-phase
  pipeline, `jokers.py` all 150 jokers, `rng.py` matching LuaJIT 2.1, `shop.py`). RL side:
  `BalatroEnvironment` (factored actions: 21 types × card target × entity target, per-type
  masks; obs = 235-dim global + entity arrays) and `BalatroGymnasiumEnv` (flat
  `Discrete(500)` with `action_masks()`, card combos enumerated up to 200 per type then
  subsampled). No built-in reward beyond sparse ±1; shaping table in docs.
  `scripts/train_ppo.py` uses sb3-contrib MaskablePPO. `jackdaw validate` replays ~250
  scenarios against live balatrobot and diffs state. Caveats: tiny project, no published
  steps/s, challenge/deck/stake coverage not stated.
- **balatro-rs / pylatro** (evanofslack, Rust) [V] — scoring, play/discard, blinds, shop,
  consumables, modifiers, boss blinds, vouchers, move generation + action mask; byte-accurate
  RNG crate. 74/150 jokers, no skip tags/alt decks/stakes.
- **taggarttufte/balatro-rl** (archived Aug 2026) [V] — the best write-up of what goes wrong.
  V1–V3 drove the live game (0.08 → 14–39 steps/s across 8 instances, RAM degradation);
  V4+ pure-Python sim at ~1,000–1,535 steps/s; peak **2.35% win rate** (random < 0.01%,
  skilled human ~70%); a July 2026 self-audit found ~30% of joker implementations wrong and
  the sim wrong "in ways that change what optimal play is."
- **laya-balatro** (StevenLi-phoenix, MIT, v1.3 2026-10-09) [V] — 421M-parameter ModernBERT
  decision model trained by imitation + PPO in jackdaw; real-game test set via patched mod on
  Windows. Best: 7.9 mean rounds over 81 real runs, one real win; 3/2,592 fresh sim seeds won.
- **y0usaf/balatroai** [V] — vendored jackdaw + live backend behind one interface; Nix/Linux.
  Claims ~1,500 games/s, which does not reconcile with other reports; benchmark yourself.
- **stratosfearwashere/balatro_rl** [S] — PPO + behaviour-cloning pretraining, "all content",
  Gold Stake default. Fidelity unverified.
- **Optilatro**, **python-balatro** (explicitly approximate), **cassiusfive/balatro-gym**
  (obs/action/reward all "WIP") [S/V].
- **Score calculators, not sims:** `EFHIII/balatro-calculator` (TS), `kleinfreund/balatrolator`,
  `DivvyCr/Balatro-Simulation` (in-game Lua scoring library). **Seed tools, not sims:**
  Immolate (C + OpenCL, needs fp64 so Apple GPUs can't run it), Ouija, Blueprint, TheSoul,
  Motely, Balatro4J. Useful as RNG references only.
- Not found under those names: `balatro-sim`, `pybalatro`, `balatro-seed-finder`, `TheFool`.
- **Fidelity takeaway [I].** 150 jokers × editions × seals × enhancements × boss effects ×
  consumables is where every reimplementation has broken. Only jackdaw (250-scenario bridge)
  and balatro-rs's RNG crate have a *mechanical* check against the real game. Whatever you
  train on, keep a live-validation loop; taggarttufte's months of invalidated results are
  the cautionary tale.

## 6. Running the real game fast on the Mac

- You do not need a separate LÖVE runtime: `Balatro.app/Contents/MacOS/love` is LÖVE 11.5,
  and balatrobot launches it directly with `DYLD_INSERT_LIBRARIES` [V].
- `--fast --headless` gives ~10× with a fixed `dt = 4.99/60` per `love.update`; throughput =
  frames/s your CPU manages × ~5 game-frames [V code; I consequence]. Pushing
  `GAMESPEED`/`SPEEDFACTOR` higher via a Lovely patch is possible (HandyBalatro reaches ×512)
  but expect event-queue crashes. Stable ceiling: tens of decisions/s per instance [I].
- Many instances: per-port works, but saves/settings dirs are shared and an 8-instance setup
  degraded from RAM/GC [V]. `--render-on-api` is a middle ground.
- Linux rig: Proton path (needs `DISPLAY`) or native LÖVE path
  (`LD_PRELOAD=liblovely.so love <dir>`) [V]; no Docker/Xvfb recipe exists, you would write it.
- Windows laptop works out of the box; most benchmark projects are Windows-first [V].

## 7. Alternatives

- **Windows laptop as game server:** `uvx balatrobot serve --fast --headless --host 0.0.0.0`
  on the laptop, Mac client points at `http://<laptop-ip>:12346`. Fine for eval; adds LAN
  latency to an already frame-bound loop, so not a training accelerator.
- **Cloud GPU:** irrelevant for the game side (bottleneck is single-threaded Lua). Only for the
  policy network if you outgrow the Mac. Serious sims train on CPU workers + one GPU [V].
- **LLM agents as a stepping stone:** `coder/balatrollm` + BalatroBench (balatrobench.com),
  `HeimEndyd/evalatro`, `Michael-Andrzejewski/balatro-bench`, `Attol8/balatro-ai` (LLM +
  exact scoring tools, reported Gold Stake wins, runs on macOS/Linux) [V/S]. lmgame-Bench does
  **not** include Balatro [V]. Value: proves your plumbing in an afternoon, and an LLM or
  tool-using scripted player makes a decent *teacher* for behaviour cloning before PPO.

## 8. Recommended setup for you

1. **Install Balatro on the Mac from Steam.** Install Lovely (dylib + script), Steamodded, and
   balatrobot into `~/Library/Application Support/Balatro/Mods/`. Run
   `uvx balatrobot serve --fast --headless`; confirm `health` on `:12346`. Read the patched
   Lua from `Mods/lovely/dump`.
2. **Train in jackdaw-balatro, not the live game.**
   `uv add git+https://github.com/TylerFlar/jackdaw-balatro.git`; start from
   `BalatroGymnasiumEnv` + MaskablePPO (`scripts/train_ppo.py`); then replace the
   `Discrete(500)` subsampled action space and default reward with your own (the factored
   `BalatroEnvironment` is the better long-term base). Run `pytest -m benchmark` first.
3. **Keep the live game as the oracle.** Run `jackdaw validate` against local balatrobot
   whenever you touch the engine or the game updates; evaluate trained policies on N real
   seeds through balatrobot (`start{seed}` → same actions). Use `save/load` to snapshot hard
   states.
4. **Windows laptop:** optional second eval box, or for Windows-only tools. Not needed.
5. **Pin versions.** Record the in-game version string; pin the legacy branch when 1.1 ships.
6. **Before PPO from scratch, collect teacher trajectories** (scripted heuristic + scoring
   tools, or an LLM via balatrollm) for behaviour cloning. Honest status: the one
   well-documented from-scratch PPO run (taggarttufte) plateaued at ~2.35% wins and concluded
   the limit was search, not capacity; teacher-pretrained attempts (laya 0.12%) have not
   demonstrably beaten that. Teacher data + search (MCTS with a learned prior) is the sensible
   next move, not a proven one.
7. **Skip:** iOS entirely; Immolate as an environment; balatro-rs unless you want Rust and can
   live with 74 jokers.

## 9. Sources

- balatrobot: https://github.com/coder/balatrobot · https://coder.github.io/balatrobot/latest/ · https://pypi.org/project/balatrobot/ · original https://github.com/besteon/balatrobot
- Lovely: https://github.com/ethangreen-dev/lovely-injector · Steamodded: https://github.com/Steamodded/smods · https://docs.smods.dev/ · `G` wiki https://github.com/Steamodded/smods/wiki/G
- Steam store: https://store.steampowered.com/app/2379780/Balatro/
- jackdaw: https://github.com/TylerFlar/jackdaw-balatro · https://tylerflar.com/jackdaw-balatro/
- balatro-rs: https://github.com/evanofslack/balatro-rs
- taggarttufte: https://github.com/taggarttufte/balatro-rl · stratosfearwashere: https://github.com/stratosfearwashere-create/balatro_rl · laya: https://github.com/StevenLi-phoenix/laya-balatro · balatroai: https://github.com/y0usaf/balatroai · Optilatro: https://github.com/dylanbailes/Optilatro · python-balatro: https://github.com/pjpuzzler/python-balatro · balatro-gym: https://github.com/cassiusfive/balatro-gym
- LLM route: https://github.com/coder/balatrollm · https://github.com/coder/balatrobench · https://balatrobench.com/ · https://github.com/HeimEndyd/evalatro · https://github.com/Michael-Andrzejewski/balatro-bench · https://github.com/Attol8/balatro-ai
- Forks/APIs: https://github.com/FFFishes7/blinddeck · https://github.com/remotro/mod
- Speed mods: https://github.com/SleepyG11/HandyBalatro · https://github.com/OceanRamen/Saturn · https://github.com/sse2/balatro-ultimate-speedup-mod
- Seed/score tools: https://github.com/SpectralPack/Immolate · https://github.com/EFHIII/balatro-calculator · https://github.com/kleinfreund/balatrolator · https://github.com/DivvyCr/Balatro-Simulation · https://github.com/jie65535/awesome-balatro
- Mobile: https://github.com/blake502/balatro-mobile-maker · https://apps.apple.com/us/app/balatro/id6502453075
- Native LÖVE on Linux: https://steamcommunity.com/sharedfiles/filedetails/?id=3220403989
- Source extraction: https://gamefromscratch.com/balatro-made-with-love-love2d-that-is/
