"""Wrappers around jackdaw's BalatroGymnasiumEnv used by our scripts.

RunWrapper fixes three things found in run01 (see site/lab_notebook.html, entry 7):

1. Idle actions. SortHandRank/Suit and SwapHand/Jokers change nothing in the game but are
   always legal; the agent learned to spam them forever. We mask them out.
2. Reward. jackdaw's shaped table makes stalling (-0.001/step) cheaper than losing (-0.2).
   Ours: +1 per blind beaten, +1 per new ante, +10 win, -1 loss, -0.02 per step, so that an
   infinite stall (discounted sum = -2 at gamma 0.99) is strictly worse than losing.
3. Metrics. jackdaw's `balatro/rounds_beaten` counts rounds *reached* and is only tracked
   with reward_shaping=True. We count blinds actually beaten from the game state and report
   `run/blinds_beaten`, `run/ante`, `run/won` at episode end.
4. Dead ends (found in run03 at 3.19M steps). jackdaw can enumerate zero legal actions in a
   mid-episode state. sb3-contrib masks with -1e8 rather than -inf, so an all-false mask is a
   uniform draw over 500 indices and jackdaw's step() raises IndexError. We end the episode as
   truncated instead, with the honest metrics so far, no terminal reward, and a
   `run/dead_end` record (phase, ante, hand, jokers, consumables, shop) for diagnosis.
5. Full combo table (notebook entries 14-16). jackdaw keeps only CARD_COMBO_BUDGET = 200 of the
   218 play (and 218 discard) combos of an 8-card hand, dropping 18 at random on every step,
   which shifts the meaning of every later action index and nothing in the observation says
   how. With the budget at 218 an 8-card hand's 452 actions fit the 500 slots and index k is
   always the k-th combo in lexicographic order. The engine already keeps the hand sorted by
   rank after every draw, so straights are contiguous slots without any action of ours.
   `full_combos=False` reproduces the encoding runs 01-03 were trained with.
7. Wins (found when run05_s3 beat the Ante 8 boss on a panel seed and was scored as a loss).
   jackdaw sets won=True at the Ante 8 boss, keeps playing (endless) and sets won=False at the
   eventual game over. The wrapper ends the episode at the win, with +10 and run/won=True.
6. Cerulean Bell (found when run05 crashed three times in Ante 8). The boss forces one hand
   card into every play and discard; the engine raises on a combo without it, but jackdaw's
   action table and mask do not know about it (upstream bug, notes/upstream). action_masks()
   masks every play/discard combo that leaves the forced card out.
   jackdaw 42404f6 fixed the bug upstream (issue #31) by dropping those combos from the action table itself,
   which moves every later index: our networks read index k as the k-th combo of the hand and the slot head
   assumes full blocks. install_full_card_table keeps the full table on any jackdaw (the mask decides legality,
   as before); the engine's part of that fix, clearing stale forced flags, is kept.
8. Episode endings and scripted steps (training-process audit, 19 Oct 2026, items 2, 3 and 10).
   A game over gets r_loss (or r_win); a step-cap truncation gets r_truncation (0 by default:
   SB3 bootstraps the value of the last observation, so "you lost" and "this continues" must not
   both be said); a dead end keeps note 4's treatment. Steps a scripted controller takes while
   `scripted` is set (run08's shop C, scripts/shop_in_loop.py) carry no step cost and do not count
   towards `max_agent_steps`, the cap on the agent's own decisions; the base env's step cap is
   then only a safety net. Every agent step is counted by action type (run/action_counts), so the
   training log can show per-phase action shares.
9. jackdaw Rust 0.2.3 (Stage 1 of the port, `notes/decisions/rust_port/stage1.md`). The base env is
   `compat_env.CompatGymEnv` on upstream's Python-table path, with 42404f6's action table (edits (a)-(e)),
   `max_free_moves=None` and `on_refusal="raise"`. `RunWrapper.raw_state` is gone (decision 3): the wrapper reads one
   per-step `StateCache` (phase, ante, dollars, `won`/`done` from `game_state()`, the hand view at most once and only in
   hand play, the forced card from the engine's mask), rebuilt after every reset and every step, scripted ones included.
   `won` is `game_state().won`, never the raw `Game.won`: 0.2.3 sets the raw flag at an Ante 8 boss *loss* too (G260).
   Run folders are versioned: `run_dir(name)` gives `runs/jackdaw_<version>/<name>/` and refuses an existing one;
   `engine_label()` names the engine in script output without reading a git commit the wheel does not carry.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, NamedTuple

import gymnasium as gym
import numpy as np

import compat_env
import jackdaw.env.gymnasium_wrapper as _jw
from compat_env import (  # noqa: F401 (re-exported: the project's settings, pointed at the copy)
    DEFAULT_ACTIONS,
    FULL_COMBO_BUDGET,
    LEGACY_COMBO_BUDGET,
    CompatGymEnv,
    PyAdapter,
    install_full_card_table,
    set_action_space,
    set_combo_budget,
)
from jackdaw.env import ActionType
from jackdaw.env.game_interface import game_state

# Action types (jackdaw spec order) that never change the game outcome.
IDLE_ACTION_TYPES = frozenset({15, 16, 17, 18, 19, 20})
CARD_SELECT_TYPES = frozenset({0, 1})  # PlayHand, Discard
PLAYING_PHASE = "selecting_hand"
GAME_OVER_PHASE = "game_over"

USE_CONSUMABLE_TYPE = 11
# shop05 crash guard (shop05 plan section 3; native twin: the guard loop in `table::wrapper_mask`, version
# `balatro_native.BELL_GUARD_VERSION`). Version 1: under a forced card, a
# card-targeted UseConsumable entry whose targets leave the forced card out is refused when len(targets) + 1 > max.
BELL_GUARD = True
BELL_GUARD_VERSION = 1
AURA_KEY = "c_aura"


def consumable_max(game, e: int) -> int:
    """How many highlighted cards consumable `e` accepts: `consumable_target_info`'s max (min(mod_num, 5) as the
    engine's `can_use_consumeable` reads it), Aura 1 (its metadata says 0; the engine needs exactly one card,
    jd consumables.rs:241-249). A pure query of the card (jd jackdaw-py lib.rs:321-330): no RNG draw."""
    cards = game.consumables
    if e < len(cards) and cards[e].key == AURA_KEY:
        return 1
    return min(int(game._g.consumable_target_info("consumables", e)[1]), 5)  # noqa: SLF001


def bell_guard(mask: np.ndarray, table, forced: int, game) -> None:
    """Clear (in place) every card-targeted UseConsumable entry the engine refuses under a forced card: the engine
    prepends the forced card, skips repeats and accepts min <= count <= max (jd action.rs:255-278,
    consumables.rs:276-287), so a set without the forced card is refused when len(targets) + 1 > max. Untargeted
    entries (card_target None: The Hermit, Planets, ...) are never touched; the table is unchanged."""
    maxes: dict[int, int] = {}
    for i, fa in enumerate(table):
        if i >= len(mask) or not mask[i] or int(fa.action_type) != USE_CONSUMABLE_TYPE or not fa.card_target \
                or fa.entity_target is None:
            continue
        targets = tuple(fa.card_target)
        if forced in targets:
            continue
        e = int(fa.entity_target)
        if e not in maxes:
            maxes[e] = consumable_max(game, e)
        if len(set(targets)) + 1 > maxes[e]:
            mask[i] = False


_orig_card_combos = _jw._card_combos  # noqa: SLF001
_orig_factored_action = _jw.FactoredAction


def install_fast_enumeration() -> None:
    """A no-op on jackdaw 42404f6 and later (and on 0.2.3): jackdaw caches the card actions itself
    (`_cached_card_actions`, upstream PR #27), and CompatGymEnv's copy carries its own cache. The ca0c061 patch is
    gone with ca0c061; tests/test_fast_enumeration.py checks that nothing is installed."""
    return None


def make_base_env(max_steps: int = 600, seed_prefix: str = "TRAIN", reward_shaping: bool = False,
                  full_combos: bool = True, actions: int = DEFAULT_ACTIONS, *, obs_version: str = "v1",
                  hand_cap: int = 8) -> CompatGymEnv:
    set_combo_budget(full_combos)
    set_action_space(actions)
    install_full_card_table()
    return CompatGymEnv(
        back_keys=["b_red"],
        stakes=[1],
        max_steps=max_steps,
        seed_prefix=seed_prefix,
        reward_shaping=reward_shaping,
        obs_version=obs_version,          # shop09 (scripts/public_view.py): S9 in CompatGymEnv.reset
        hand_cap=hand_cap,                # v3.1: 32 hand rows (obs v3 only)
    )


def _phase_value(ph) -> str:
    return ph.value if hasattr(ph, "value") else str(ph)


class StateCache:
    """What RunWrapper (and the wrappers above it) read about the run, once per step (wrapper note 9).

    `invalidate()` after every reset and every step. `game_state()` is read lazily once; the hand view only in hand
    play, through the env's per-step memo (`CompatGymEnv.hand_view`, shared with the Aura expansion)."""

    def __init__(self, env: CompatGymEnv) -> None:
        self._env = env
        self.invalidate()

    def invalidate(self) -> None:
        self._state = None

    @property
    def game(self):
        return self._env.live_game        # re-read: every reset builds a new adapter and Game (facts F6)

    @property
    def state(self):
        if self._state is None:
            self._state = game_state(self.game)
        return self._state

    @property
    def phase(self) -> str:
        return _phase_value(self.state.phase)

    @property
    def ante(self) -> int:
        return int(self.state.ante)

    @property
    def dollars(self) -> int:
        return int(self.state.dollars)

    @property
    def won(self) -> bool:
        return bool(self.state.won)

    @property
    def done(self) -> bool:
        return bool(self.state.done)

    @property
    def hand(self) -> tuple:
        """The hand cards (CardView) in hand play; () in every other phase."""
        return self._env.hand_view() if self.phase == PLAYING_PHASE else ()

    @property
    def forced_card(self) -> int | None:
        """Cerulean Bell's forced card, from the engine's last action mask."""
        m = self._env.last_mask
        return None if m is None else m.forced_card


class RewardTable(NamedTuple):
    """One reward mode's terms (v3 build plan 2.5; native twin `obscompat::RewardTable`). `ladder` off: a beaten blind
    pays `blind`; on: it pays `blind` per blind-ladder slot gained (`RunWrapper._credited_slot`)."""
    step: float
    blind: float
    ante: float
    win: float
    loss: float
    truncation: float
    ladder: bool


REWARD_TABLES = {
    "legacy": RewardTable(step=-0.02, blind=1.0, ante=1.0, win=10.0, loss=-1.0, truncation=0.0, ladder=False),
    "v3": RewardTable(step=0.0, blind=1.0, ante=1.0, win=25.0, loss=-1.0, truncation=0.0, ladder=True),
}
REWARD_MODES = tuple(REWARD_TABLES)   # native twin `native::RewardMode`
LADDER_SLOTS = {"Small": 1, "Big": 2, "Boss": 3}
#: v3 build plan 2.4: the phases of one shop visit, and the one action type a capped visit allows in each
VISIT_EXITS = {"shop": int(ActionType.NextRound), "pack_opening": int(ActionType.SkipPack)}


def ladder_slot(ante: int, blind_on_deck) -> int:
    """The blind-ladder slot `3 * (ante - 1) + slot` (Small 1, Big 2, Boss 3) of the blind being played, read before the
    step; native `obscompat::ladder_slot`. A missing blind on deck raises, never pays a free 0."""
    if blind_on_deck not in LADDER_SLOTS:
        raise RuntimeError(f"v3 reward: a blind was beaten with blind on deck {blind_on_deck!r}")
    return 3 * (ante - 1) + LADDER_SLOTS[blind_on_deck]


def check_reward_mode(mode: str) -> str:
    if mode not in REWARD_MODES:
        raise ValueError(f"reward_mode must be one of {REWARD_MODES}, got {mode!r}")
    return mode


def check_shop_visit_cap(cap: int | None) -> int | None:
    if cap is not None and (isinstance(cap, bool) or not isinstance(cap, int) or cap < 1):
        raise ValueError("shop_visit_cap must be None or at least 1")
    return cap


class RunWrapper(gym.Wrapper):
    """Idle-action masking + our reward + honest episode metrics."""

    def __init__(
        self,
        env: CompatGymEnv,
        mask_idle: bool = True,
        max_agent_steps: int | None = None,
        shop_swaps: bool = False,
        reward_mode: str = "legacy",
        shop_visit_cap: int | None = None,
    ) -> None:
        super().__init__(env)
        # v3 build plan 2.4/2.5: the reward terms of the mode (note 8: truncation 0, the step cap is not a loss) and the
        # per-visit action cap
        self.reward_mode = check_reward_mode(reward_mode)
        self.rewards = REWARD_TABLES[self.reward_mode]
        self.shop_visit_cap = check_shop_visit_cap(shop_visit_cap)
        self.mask_idle = mask_idle
        self.max_agent_steps = max_agent_steps        # note 8: cap on the agent's own decisions (None: the base env's cap)
        self.scripted = False                         # note 8: set by a controller around the steps it takes for the agent
        self.cache = StateCache(env)                  # note 9
        self._blinds = 0
        self._max_ante = 1
        self._prev_phase = ""
        self._won = False
        self._last_obs = None
        self._agent_steps = 0
        self._action_counts: Counter[str] = Counter()
        self._credited_slot = 0       # v3: the highest blind-ladder slot already paid (ladder reward only)
        self._visit_actions = 0       # v3: agent actions in the current shop visit, packs included (with a cap only)
        self._forced_exits = 0        # v3: NextRounds the agent took with the visit capped (with a cap only)
        # shop08 (scripts/shop_swap_rule.py): agent SwapJokersLeft in the shop, capped per visit; None with the flag off
        self.shop_swaps = shop_swaps
        self.swaps = None
        self.last_swap_undo = False
        if shop_swaps:
            import shop_swap_rule as ssr
            if not mask_idle:
                raise ValueError("shop_swaps needs mask_idle (the rule replaces the idle masking)")
            self.swaps = ssr.SwapCounter()

    # --- state helpers -------------------------------------------------
    # the mode's reward terms, read-only (the table is the one source; v3 build plan 2.5)
    r_step = property(lambda self: self.rewards.step)
    r_blind = property(lambda self: self.rewards.blind)
    r_ante = property(lambda self: self.rewards.ante)
    r_win = property(lambda self: self.rewards.win)
    r_loss = property(lambda self: self.rewards.loss)
    r_truncation = property(lambda self: self.rewards.truncation)

    def _capped(self) -> bool:
        """The visit has used its cap: the agent mask keeps only the exit (native `Rules::capped`)."""
        return self.shop_visit_cap is not None and self._visit_actions >= self.shop_visit_cap

    def _count_visit(self, action: int) -> None:
        """Before an agent step, with a cap: count an action in `shop`/`pack_opening`; a NextRound taken while capped is
        a forced exit (native `RunWrapperState::before_step`)."""
        if self.shop_visit_cap is None or (phase := self._phase()) not in VISIT_EXITS:
            return
        if phase == "shop" and int(self.env._action_table[int(action)].action_type) == VISIT_EXITS["shop"] and self._capped():  # noqa: SLF001
            self._forced_exits += 1
        self._visit_actions += 1

    def _cap_mask(self, mask: np.ndarray, table: list) -> np.ndarray:
        """A capped visit keeps only its exit (NextRound in `shop`, SkipPack in `pack_opening`; native
        `table::visit_cap_mask`). When the exit is not legal (an Arcana or Spectral pack with no hand cannot be
        skipped) the cap cannot be honoured and the mask stays as it was."""
        exit_type = VISIT_EXITS.get(self._phase())
        if exit_type is None:
            return mask
        keep = np.array([i < len(table) and int(table[i].action_type) == exit_type for i in range(len(mask))], dtype=bool)
        return mask & keep if (mask & keep).any() else mask

    def _ante(self) -> int:
        return self.cache.ante

    @property
    def action_table(self) -> list:
        return self.env._action_table  # noqa: SLF001 (jackdaw's live table; HandSummaryWrapper forwards the same)

    def _phase(self) -> str:
        return self.cache.phase

    # --- gym API -------------------------------------------------------
    def forced_card_index(self) -> int | None:
        """Cerulean Bell forces one hand card into every play/discard; the engine refuses a combo without it.
        The full card table (install_full_card_table) keeps those combos, so the mask must drop them."""
        return self.cache.forced_card

    def action_masks(self) -> np.ndarray:
        mask = np.array(self.env.action_masks(), dtype=bool)
        if len(mask) != int(self.action_space.n):      # another env of a different size changed jackdaw's MAX_ACTIONS
            raise RuntimeError(f"action mask of size {len(mask)} for a Discrete({self.action_space.n}) env: set_action_space was changed under it")
        table = self.env._action_table  # noqa: SLF001
        if self.mask_idle:
            for i, fa in enumerate(table):
                if fa.action_type in IDLE_ACTION_TYPES:
                    mask[i] = False
            if not mask.any():  # never leave the agent with no legal move
                mask = np.array(self.env.action_masks(), dtype=bool)
        forced = self.forced_card_index()
        if forced is not None:  # wrapper note 6: only combos that include the forced card are legal
            for i, fa in enumerate(table):
                if fa.action_type in CARD_SELECT_TYPES and forced not in tuple(fa.card_target or ()):
                    mask[i] = False
            if BELL_GUARD:
                bell_guard(mask, table, forced, self.cache.game)
        if self.swaps is not None:                    # shop08: the flag-on rule; fails closed (raises)
            import shop_swap_rule as ssr
            inner = self.env._inner  # noqa: SLF001 (the diagnostics _dead_end_record reads too)
            ctx = (f"deal {getattr(self.cache.game, 'seed', None)} (prefix {getattr(inner, '_seed_prefix', None)}), "
                   f"episode {getattr(inner, '_episode_count', None)}, engine step {getattr(inner, '_step_count', None)}, "
                   f"agent step {self._agent_steps}")
            raw = np.asarray(self.env.action_masks(), dtype=bool)   # the rule's base mask is the table prefix: asserted
            if not np.array_equal(raw, ssr.base_mask(len(table), len(raw))):
                raise ssr.SwapMaskError(f"shop08: the engine's base mask is not the table prefix ({ctx})")
            mask = ssr.agent_mask(mask, [int(fa.action_type) for fa in table], self._phase(), self.swaps.k, ctx)
        if self._capped():                            # v3 visit cap; the base mask (env.action_masks) is untouched
            mask = self._cap_mask(mask, table)
        return mask

    def _observe_swaps(self) -> None:
        """shop08: the visit counter sees every state (after reset and after every step, scripted ones too, so visits
        are tracked); `swap_over_cap` counts only states reached by an agent step or a reset (not the intermediate states
        of AO's scripted swaps), as on the training route, where no scripted step exists."""
        if self.swaps is not None:
            phase = self._phase()
            types = [int(fa.action_type) for fa in self.env._action_table] if phase == "shop" and not self.scripted else None  # noqa: SLF001
            self.swaps.observe(phase, types, int(self.action_space.n))

    def _took_swap(self, action: int) -> None:
        """shop08: count the agent's action (scripted steps never reach here); a Left reads the exchanged sort_ids."""
        if self.swaps is None:
            return
        import shop_swap_rule as ssr
        fa = self.env._action_table[int(action)]  # noqa: SLF001
        t = int(fa.action_type)
        if ssr.IDLE_LO <= t <= ssr.IDLE_HI:            # the training layer's guard on the evaluation route too
            types = [int(x.action_type) for x in self.env._action_table]  # noqa: SLF001
            if not ssr.eligible(types, int(self.action_space.n), self._phase(), self.swaps.k)[int(action)]:
                raise ssr.SwapMaskError(f"shop08: an ineligible idle action {t} at index {int(action)} was executed "
                                        f"(phase {self._phase()}, counter {self.swaps.k})")
        pair = None
        if t == ssr.SWAP_LEFT:
            import rust_shop_state as rs3
            sids = [int(c["sort_id"]) for c in rs3.snapshot_of(self.cache).d["areas"]["jokers"]]
            pair = ssr.left_pair(sids, int(fa.entity_target))
        self.last_swap_undo = self.swaps.took(int(fa.action_type), pair)

    def reset(self, **kwargs):
        obs, info = self.env.reset(**kwargs)
        self.cache.invalidate()
        self._blinds = 0
        self._max_ante = self._ante()
        self._prev_phase = self._phase()
        self._last_obs = obs
        self._won = False
        self._agent_steps = 0
        self._action_counts = Counter()
        self._credited_slot = self._visit_actions = self._forced_exits = 0
        if self.swaps is not None:
            self.swaps.reset()
            self._observe_swaps()
        return obs, info

    def _episode_end_info(self, info: dict[str, Any], won: bool) -> dict[str, Any]:
        info["run/blinds_beaten"] = self._blinds
        info["run/ante"] = self._max_ante
        info["run/won"] = won
        info["run/agent_steps"] = self._agent_steps
        info["run/action_counts"] = dict(self._action_counts)   # agent steps by jackdaw action type name
        if getattr(self, "shop_visit_cap", None) is not None:
            info["run/forced_exits"] = self._forced_exits
        if getattr(self, "swaps", None) is not None:  # shop08: the episode's agent-swap counts (flag on only)
            info.update(self.swaps.readout("swap"))
        return info

    def _dead_end_record(self, action: int) -> dict[str, Any]:
        """Diagnostics only (wrapper note 4). On 0.2.3: `blind` is the blind key (42404f6 wrote its name), `hand` is
        read through the env's hand memo in any phase, `shop` counts the shop's jokers (42404f6 read a raw_state key
        "shop" that its state does not have, so it wrote 0)."""
        st, game, inner = self.cache.state, self.cache.game, self.env._inner  # noqa: SLF001
        blind = game.blind
        return {
            "action": int(action), "table_len": len(self.env._action_table),  # noqa: SLF001
            "phase": self._phase(), "ante": self._ante(), "blind_on_deck": str(st.blind_on_deck),
            "blind": str(blind.key if blind is not None else None), "dollars": int(st.dollars),
            "hand": len(self.env.hand_view()), "hand_size": int(st.hand_size),
            "jokers": [c.key for c in game.jokers], "consumables": [c.key for c in game.consumables],
            "shop": len(game.shop_jokers),
            "seed_prefix": getattr(inner, "_seed_prefix", None), "episode_count": getattr(inner, "_episode_count", None),
            "step_count": getattr(inner, "_step_count", None),
        }

    def step(self, action: int):
        if int(action) >= len(self.env._action_table):  # noqa: SLF001
            # No legal action exists (or the policy picked an index past the table): the
            # simulator cannot continue, so end the episode here rather than crash. Under the v3 reward it is a loss
            # (owner, 13 Dec: the agent's own move soft-locked the game; native `RunWrapperState::dead_end`).
            info = self._episode_end_info({"run/dead_end": self._dead_end_record(int(action))}, False)
            if self.reward_mode == "v3":
                return self._last_obs, float(self.rewards.step + self.rewards.loss), True, False, info
            return self._last_obs, float(self.rewards.step), False, True, info
        t = self.rewards
        if not self.scripted:                          # note 8: the agent's own decision
            self._took_swap(action)
            self._count_visit(action)
            self._agent_steps += 1
            self._action_counts[ActionType(int(self.env._action_table[int(action)].action_type)).name] += 1  # noqa: SLF001
        # the ladder pays the blind being played, so its ante and slot are read before the step (after a boss win the
        # ante has already moved on)
        pre = (self._ante(), self.cache.state.blind_on_deck) if t.ladder and self._prev_phase == PLAYING_PHASE else None
        obs, _, terminated, truncated, info = self.env.step(action)
        self.cache.invalidate()
        self._observe_swaps()
        self._last_obs = obs
        phase, ante = self._phase(), self._ante()
        reward = 0.0 if self.scripted else t.step
        if self.max_agent_steps is not None and self._agent_steps >= self.max_agent_steps and not terminated:
            truncated = True
        if self._prev_phase == PLAYING_PHASE and phase not in (PLAYING_PHASE, GAME_OVER_PHASE):
            self._blinds += 1
            if t.ladder:
                s = ladder_slot(*pre)
                reward += t.blind * max(0, s - self._credited_slot)
                self._credited_slot = max(self._credited_slot, s)
            else:
                reward += t.blind
        if ante > self._max_ante:
            reward += t.ante * (ante - self._max_ante)
            self._max_ante = ante
        # Wrapper note 7: the run is won at the Ante 8 boss: end the episode there, +10. Note 9: game_state().won,
        # which (unlike the raw flag) is False after a loss at that boss.
        won_now = self.cache.won
        if won_now and not terminated:
            terminated = True
            self._won = True
        won = self._won or won_now
        if terminated:
            reward += t.win if won else t.loss
            self._episode_end_info(info, won)
        elif truncated:                                # note 8: cut by a step cap, not lost
            reward += t.truncation
            self._episode_end_info(info, won)
        self._prev_phase = phase
        if phase not in VISIT_EXITS:                   # a visit ends when the game leaves shop and pack
            self._visit_actions = 0
        return obs, float(reward), terminated, truncated, info


def run_wrapper_of(env: gym.Env) -> "RunWrapper":
    """The RunWrapper inside a wrapper stack (gymnasium 1.x wrappers do not forward attributes)."""
    e = env
    while not isinstance(e, RunWrapper):
        e = e.env
    return e


def make_env(seed_prefix: str = "TRAIN", max_steps: int = 600, full_combos: bool = True, hand_features: bool = False,
             actions: int = DEFAULT_ACTIONS, **wrapper_kwargs) -> gym.Env:
    env = RunWrapper(make_base_env(max_steps=max_steps, seed_prefix=seed_prefix, full_combos=full_combos, actions=actions), **wrapper_kwargs)
    if hand_features:
        from hand_features import HandSummaryWrapper  # scripts/hand_features.py (notebook entry 17; Stage 2 on 0.2.3)
        env = HandSummaryWrapper(env)
    return env


# ---------------------------------------------------------------- engine version label and versioned run folders
RUNS_ROOT = "runs"


def jackdaw_version() -> str:
    """The installed jackdaw's package version ("0.2.3" for the official wheel). Read from the package metadata, so it
    works on a wheel install; `reevaluate.jackdaw_commit()` reads `direct_url.json`'s `vcs_info`, which the wheel
    lacks (KeyError, facts section 4). The full manifest (wheel hash, project commit) is a Stage 4 item."""
    from importlib.metadata import version
    return version("jackdaw")


# The official jackdaw 0.2.3 release wheels (downloaded independently on both machines; the release publishes no
# digests: notes/decisions/rust_port/mac_setup.md). First-campaign plan step 3 (b): a training manifest names the wheel.
OFFICIAL_WHEELS = {
    "jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl": "07d093d1ec1669cf76fe2cc6966fb33e35671fc591f442737412ffd16f1025a8",
    "jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl": "cded1ff536fd55edd5ef2499b4710f5123916c282f1970b669793437c17c4cd1",
    "jackdaw-1.3.0-cp312-abi3-macosx_11_0_arm64.whl": "8c0598e549dbee37f31d2147766fd49477d9bb070279ed052d84d6e5458f4b3e",
}


def _direct_url() -> dict:
    """The installed jackdaw's `direct_url.json` (PEP 610), or {} for an index install."""
    import json
    from importlib.metadata import distribution
    try:
        return json.loads(distribution("jackdaw").read_text("direct_url.json") or "{}")
    except FileNotFoundError:
        return {}


def _wheel_path() -> Path | None:
    """The local file the installed jackdaw came from (a file:// URL), or None."""
    from urllib.parse import unquote, urlparse
    u = urlparse(_direct_url().get("url", ""))
    return Path(unquote(u.path)) if u.scheme == "file" and u.path.endswith(".whl") else None


def engine_provenance() -> dict:
    """What a run or a panel was played on: version, label, the wheel's file name and sha256, and whether that is an
    official release wheel (`OFFICIAL_WHEELS`). The hash comes from the install record (`archive_info.hashes` or the
    legacy `hash`, written for a URL install with a #sha256 fragment, as requirements-rust.txt does) and, for a local
    file still on disk, from the file; the two must agree (Sol code review r1 finding 3). A local build (the score API
    wheel) reads official False."""
    import hashlib
    from urllib.parse import unquote, urlparse
    info = _direct_url()
    u = urlparse(info.get("url", ""))
    name = Path(unquote(u.path)).name if u.path.endswith(".whl") else None
    archive = info.get("archive_info", {}) or {}
    recorded = (archive.get("hashes") or {}).get("sha256")
    if recorded is None and str(archive.get("hash", "")).startswith("sha256="):
        recorded = archive["hash"].split("=", 1)[1]
    path = _wheel_path()
    on_disk = hashlib.sha256(path.read_bytes()).hexdigest() if path is not None and path.exists() else None
    sha = recorded or on_disk
    consistent = recorded is None or on_disk is None or recorded == on_disk
    return {"version": jackdaw_version(), "label": engine_label(), "wheel": name, "wheel_sha256": sha,
            "hash_source": "install record" if recorded else ("file" if on_disk else None),
            "official": bool(consistent and name in OFFICIAL_WHEELS and OFFICIAL_WHEELS[name] == sha)}


def engine_label() -> str:
    """One line naming the engine for script output: `jackdaw 0.2.3 (ACTION_VERSION 2)`."""
    try:
        from jackdaw.env.action_space import ACTION_VERSION
    except ImportError:                       # 42404f6 has no ACTION_VERSION (facts F11)
        ACTION_VERSION = "none"  # noqa: N806
    return f"jackdaw {jackdaw_version()} (ACTION_VERSION {ACTION_VERSION})"


def run_dir(name: str, root: str | Path = RUNS_ROOT, *, resume: bool = False) -> Path:
    """Create and return `<root>/jackdaw_<version>/<name>/` (plan section 8: runs on 0.2.3 never share a folder with
    42404f6 runs). A new run refuses an existing folder (FileExistsError, from an exclusive mkdir); `resume=True`
    (`--resume` continues into the same run folder) requires the folder to exist (FileNotFoundError otherwise) and
    returns it. Refuses a name that is not one path segment."""
    if not name or name in (".", "..") or "/" in name or "\\" in name:
        raise ValueError(f"run name must be one path segment: {name!r}")
    out = Path(root) / f"jackdaw_{jackdaw_version()}" / name
    if resume:
        if not out.is_dir():
            raise FileNotFoundError(f"--resume into {out}: no such run folder")
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.mkdir(exist_ok=False)
    return out
