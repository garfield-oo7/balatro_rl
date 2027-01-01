"""v3 evaluation (notes/decisions/v3/build_plan.md 2.9): each trained copy plays a v3 deal block greedily, and the
readout. The arm follows the training manifest's `joker_layer` (`ARM_BY_JOKER_LAYER`): `ao1` -> V3AO1 (the network
makes every decision but the joker order; AO1 reorders the jokers at the shop exits of Antes 1-8; every run before
16 Dec 2026), absent -> V3 (the network makes every decision, joker order included; owner, 16 Dec 2026).

Route (unit 6.3, notes/decisions/upstream/jackdaw_130/adapter_design.md): copies are scored on the native route only,
the Rust crate they trained on (`native_eval.make_env`); the Python route (`evaluate.make_env`, `RunWrapper`) is cut
off from v3_eval. So only no-reorder (V3) obs v3 copies are scored: an `ao1` copy is refused (AO is a script the native
route does not run); its old results keep their route and still read (`--summary-only`). Every manifest entry must
record the native route, this checkout's v2 digest and the module's jackdaw commit; `DIR/v3_eval.json` also pins the
route, the engine block (module version and sha256, jackdaw commit), the scoring code (`native_eval.code_pins`) and the
mechanics row's version, so a restart after an edit to the recorder is refused before any worker starts.

    .venvs/py-rust023/bin/python scripts/v3_eval.py --models runs/<run>_s1/final.zip runs/<run>_s2/final.zip ...
        --block V3_DEV [--n 200] --out DIR [--workers W] [--worker-threads 1] [--chunks K]
    .venvs/py-rust023/bin/python scripts/v3_eval.py --summary-only DIR

- Copies. One model zip per copy; the copy's name is its run folder (`<run>_sK`, with `+ov2` for an obs v2 run, as
  obs_version.name_matches_provenance asks). Its env flags come from the training manifest beside it
  (`manifest.json`: obs_version, reward, shop_visit_cap, max_steps, actions, hand_cap when not 8, and the menu and
  shop flags; the flags are part of each game's identity), and its arm from the manifest's joker layer. Each manifest
  arg is in one of four tables: `ENV_ARGS` (forwarded), `FIXED_ARGS` (play-changing options this route does not
  reproduce, accepted at one value only), `ARM_ARG` (the arm) and `TRAIN_ARGS` (training-only, knowingly ignored).
  Refused: a missing or unreadable manifest, a manifest arg in none of the tables or a fixed arg at another value, a
  joker layer with no arm, a non-native run, launch and recovery entries that disagree on a flag, a fixed arg, the
  joker layer or the obs version (v3_play.manifest_obs_version), a v2 digest that is not this checkout's
  (`public_view.digest`), an obs v3 run without its reward or visit cap, copies with different arms or flags, two
  copies with one name, a flag `native_env.NativeEnv` does not take, and a model zip that is unreadable or saved with a
  sell rule (A7: the worker refuses a loaded policy with one too, `v3_play.refuse_scripted_policy`).
- Deals. V3_DEV 1100000-1100999, V3_CONF_1 1200000-1200999, V3_CONF_2 1300000-1300999; `--n N` plays the first N.
  V3_SMOKE 1400000-1400999 is for the smoke of a real job (`notes/minimum_tests.md` item 2, about 10 deals with
  `--n 10`), never a result: no panel, test, training stream or data file names a deal in it (checked 17 Dec 2026
  against the code, notes, `data/` and `runs/`; the tests' own deals are 1097000-1099031 and training deals are named
  `TRAIN<K>x<worker>_<episode>`).
- Games. v3_play.run_job with the copy as its `source` (the play loop, checkpoint, resume and identity; no script
  acts in the game): `DIR/ckpt/<copy>_<arm>[_partKofM].jsonl`, then `DIR/results.json` (thresholds, seed_offset, n, results), so
  ao_check.py and finalize_panel.py read it as any panel output. `DIR/v3_eval.json` pins the block, n and the copies'
  model sha256s and the training module sha256 of every manifest entry (launch, then each recovery); a restart with
  anything else is refused.
- Readout (printed, and written to DIR/summary.json): per copy and pooled, games, wins and win rate from `run/won`
  with a Wilson 95% interval, mean blinds (`run/blinds_beaten`, which counts a blind replayed after Hieroglyph or
  Petroglyph twice), mean distinct blinds (the (ante, slot) pairs of Antes 1-8 beaten in the `blinds` stream), the
  share of games that beat each ante's Boss (the `blinds` stream; a skipped blind is never beaten, so blinds/3 would
  undercount), forced exits (`run/forced_exits`, "absent" until the env reports it), truncations (the `game_end`
  stream), dead ends, masked actions taken, mechanics per game (MechanicsWrapper: agent actions only, AO1's swaps
  excluded; SkipBlind by the tag taken and RedeemVoucher by voucher key, both absent from outputs written before the
  game row recorded `skips` and `vouchers`), the win rate by the game's SkipBlind count (0, 1, 2, 3+; games without a
  mechanics row left out; descriptive only, since a game that lasts longer has more blinds to skip), median dollars
  at entry over the shop visits of Ante 5 and of Ante 8; v3.1 hand sizes (obs v3 copies; "absent" otherwise): the
  longest hand seen, the agent's hand-play decisions with more than 8 and more than 32 cards in hand, the env's
  `hand/ref_overflow` total ("absent" until the env reports it), and the win rate of the games with and without a hand
  above 8 cards (descriptive). Pooled adds the copy-level mean and sample sd of mean blinds
  and win rate (a recipe is judged across its copies) and the deal-paired counts (each deal played by every copy).
  Unit 6.4: Ceremonial Dagger kills (`dagger_destroyed`, key to count, from the mechanics rows; "absent" before the
  field), and the joker-order check (`joker_order_check.readout`, "absent" when the output has no `joker_order` stream
  or ran with `--no-joker-order`): the headline, blinds lost after a hand where a best joker order would have beaten
  the blind and the agent's did not, then every such hand, the share of searched hands on a best order, mean and total
  points lost, and the skipped, premise_fail and self-check mismatch counts. A copy with any self-check mismatch is
  refused, not summarised (adapter_design.md section 3). With the check pinned on in a copy's identity, its streams
  must be complete (`joker_order_check.check_complete`: a missing `joker_order` stream, a hand without its row or
  blind, a repeated row, a deal without one game_end and one mechanics row, or a hands count unequal to the PlayHand
  count refuses the summary); hands whose search failed are counted as incomplete, outside the headline. An output
  whose identity has no `joker_order` block (written before unit 6.4) reads without the readout.
- Joker-order check (unit 6.4, adapter_design.md section 3): on by default; `--no-joker-order` turns it off (for
  timing). The setting is in every game's identity and in the pin.
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import math
import statistics
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import gymnasium as gym

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v3_play  # noqa: E402
from arm_records import ARM_BY_JOKER_LAYER  # noqa: E402
from v3_shapes import V3_HAND  # noqa: E402

BLOCKS = {"V3_DEV": 1_100_000, "V3_CONF_1": 1_200_000, "V3_CONF_2": 1_300_000,
          "V3_SMOKE": 1_400_000}                       # smoke runs only (module docstring), never a result
BLOCK_SIZE = 1000
SKIP_BLIND, OPEN_BOOSTER, USE_CONSUMABLE, BUY_AND_USE, REDEEM_VOUCHER, SELECT_BLIND = 3, 13, 11, 22, 12, 2
DAGGER = "j_ceremonial"
MECH_VERSION = 2                                        # 2: the Ceremonial Dagger field (unit 6.4)
MECHANICS = ("RedeemVoucher", "OpenBooster", "BuyAndUse", "RerollBoss", "SkipBlind", "UseConsumable", "PickPackCard")
PACK_KINDS = ("arcana", "celestial", "spectral", "standard", "buffoon")
CONSUMABLE_SETS = ("Tarot", "Planet", "Spectral")
SKIP_BUCKETS = ("0", "1", "2", "3+")
G_PHASE_HAND = 1                                        # obs["global"]: hand play
Z95 = 1.959963984540054


# ----------------------------------------------------------------------------------------------------- per game
class MechanicsWrapper(gym.Wrapper):
    """Counts the agent's actions per game by jackdaw action name, OpenBooster by pack kind, UseConsumable and
    BuyAndUse by the item's set, RedeemVoucher by voucher key, records each SkipBlind's ante, blind (the one of Small
    and Big in state Select) and tag, all read before the step, and keeps the end flags (`run/forced_exits`,
    truncated). Scripted steps (AO1's swaps, `RunWrapper.scripted`) are not counted. Under obs v3 it also keeps the
    v3.1 hand sizes (`hand`): the longest hand at an agent hand-play decision (`v3[V3_HAND]` * 16, read from the
    snapshot at 16 or more, where that clips) and the decisions with more than 8 and more than 32 cards; the game's
    `hand/ref_overflow` is read from its last step's info, as the trainer's gate reads it. Ceremonial Dagger (unit
    6.4): before an agent's SelectBlind it notes each Dagger's right neighbour (by sort id); a neighbour gone after the
    step adds its key to `dagger_destroyed` (a Madness kill of that same joker counts as the Dagger's). Every call
    passes through unchanged."""

    def __init__(self, env: gym.Env) -> None:
        super().__init__(env)
        self._rw_cache = None
        self._rs3 = None
        self._centers = None
        self._action_type = None
        self._dagger_id: int | None = None
        self._n_center_keys: int = 0
        self._clear()

    def _clear(self) -> None:
        self.actions: Counter = Counter()
        self.packs: Counter = Counter()
        self.consumables: Counter = Counter()
        self.buy_use: Counter = Counter()
        self.vouchers: Counter = Counter()
        self.skips: list[dict] = []
        self.end: dict = {}
        self.hand: dict = {"max_hand_len": None, "hand_over_8": None, "hand_over_32": None}
        self.dagger: Counter = Counter()
        self.hm_entries_hand: int = 0
        self.hm_entries_pack: int = 0
        self._obs: dict | None = None

    def action_masks(self):
        return self.env.action_masks()

    def reset(self, **kw):
        self._clear()
        obs, info = self.env.reset(**kw)
        self._obs = obs
        return obs, info

    def step(self, action):
        rw = self._rw_cache
        if rw is None:
            from native_eval import run_of
            rw = self._rw_cache = run_of(self.env)
        watch = None
        if not rw.scripted:
            self._count(rw, int(action))
            self._hand_size(rw)
            watch = self._dagger_watch(rw, int(action))
        obs, r, term, trunc, info = self.env.step(action)
        if watch:
            rs3 = self._rs3
            if rs3 is None:
                import rust_shop_state as rs3
                self._rs3 = rs3
            held = {j.get("sort_id") for j in rs3.snapshot_of(rw.cache).d["areas"]["jokers"]}
            self.dagger.update(key for sid, key in watch.items() if sid not in held)
        self._obs = obs
        if term or trunc:
            self.end = {"forced_exits": info.get("run/forced_exits"), "truncated": int(bool(trunc and not term)),
                        "agent_steps": info.get("run/agent_steps"), "hand_ref_overflow": info.get("hand/ref_overflow")}
            if "move/moves" in info:
                self.end["move_moves"] = int(info.get("move/moves", 0))
                self.end["move_undos"] = int(info.get("move/undos", 0))
                self.end["move_cap_hits"] = int(info.get("move/cap_hits", 0))
                self.end["move_ref_overflow"] = int(info.get("move/ref_overflow", 0))
            if "tarot/uses" in info:
                self.end["tarot_uses"] = int(info.get("tarot/uses", 0))
                self.end["tarot_pack_uses"] = int(info.get("tarot/pack_uses", 0))
                self.end["tarot_held_uses"] = int(info.get("tarot/held_uses", 0))
                self.end["tarot_death_uses"] = int(info.get("tarot/death_uses", 0))
                self.end["tarot_death_reorders"] = int(info.get("tarot/death_reorders", 0))
                self.end["tarot_target_steps"] = int(info.get("tarot/target_steps", 0))
            if "hand_move/moves" in info:
                self.end["hand_move_moves"] = int(info.get("hand_move/moves", 0))
                self.end["hand_move_undos"] = int(info.get("hand_move/undos", 0))
                self.end["hand_move_cap_hits"] = int(info.get("hand_move/cap_hits", 0))
                self.end["hand_move_ref_overflow"] = int(info.get("hand_move/ref_overflow", 0))
                self.end["hand_move_plays_after_move"] = int(info.get("hand_move/plays_after_move", 0))
                self.end["hand_move_play_order_changed"] = int(info.get("hand_move/play_order_changed", 0))
                self.end["hand_move_held_order_changed"] = int(info.get("hand_move/held_order_changed", 0))
                self.end["hand_move_score_improved_plays"] = int(info.get("hand_move/score_improved_plays", 0))
                self.end["hand_move_entries_hand"] = int(self.hm_entries_hand)
                self.end["hand_move_entries_pack"] = int(self.hm_entries_pack)
        return obs, r, term, trunc, info

    def _dagger_watch(self, rw, a: int) -> dict:
        """Before a SelectBlind: each Ceremonial Dagger's right neighbour, sort id to key (empty: nothing to watch)."""
        table = rw.action_table
        if a >= len(table) or int(table[a].action_type) != SELECT_BLIND:
            return {}
        o = self._obs
        if o is not None and "joker" in o and "entity_counts" in o:
            n_j = int(round(float(o["entity_counts"][1])))
            if n_j < 2:
                return {}
            jk = o["joker"]
            if n_j < jk.shape[0]:
                did = self._dagger_id
                if did is None:
                    from jackdaw.env.observation import NUM_CENTER_KEYS, center_key_id
                    did = self._dagger_id = int(center_key_id(DAGGER))
                    self._n_center_keys = int(NUM_CENTER_KEYS)
                nk = self._n_center_keys
                maybe_dagger = False
                for i in range(n_j - 1):
                    kid = int(round(float(jk[i, 0]) * nk))
                    if kid == 0 or kid == did:
                        maybe_dagger = True
                        break
                if not maybe_dagger:
                    return {}
        rs3 = self._rs3
        if rs3 is None:
            import rust_shop_state as rs3
            self._rs3 = rs3
        jokers = rs3.snapshot_of(rw.cache).d["areas"]["jokers"]
        return {jokers[i + 1].get("sort_id"): str(jokers[i + 1].get("center") or "")
                for i, j in enumerate(jokers[:-1]) if j.get("center") == DAGGER}

    def _hand_size(self, rw) -> None:
        o = self._obs
        if o is None or "v3" not in o:
            return
        if "pending" in o and float(o["pending"][0]) <= 0.5:
            return
        if "hand_pending" in o and float(o["hand_pending"][0]) <= 0.5:
            return
        if "tarot_pending" in o and float(o["tarot_pending"][0]) > 0.5:
            return
        h = self.hand
        if h["max_hand_len"] is None:
            h.update(max_hand_len=0, hand_over_8=0, hand_over_32=0)
        if o["global"][G_PHASE_HAND] < 0.5:
            return
        n = int(round(float(o["v3"][V3_HAND]) * 16))
        if n >= 16:                                     # v3[V3_HAND] clips at 16 cards
            rs3 = self._rs3
            if rs3 is None:
                import rust_shop_state as rs3
                self._rs3 = rs3
            n = len(rs3.snapshot_of(rw.cache).d["areas"]["hand"])
        h["max_hand_len"] = max(h["max_hand_len"], n)
        h["hand_over_8"] += n > 8
        h["hand_over_32"] += n > 32

    def _count(self, rw, a: int) -> None:
        action_type = self._action_type
        if action_type is None:
            from jackdaw.env import ActionType as action_type
            self._action_type = action_type
        table = rw.action_table
        if a >= len(table):
            self.actions["out_of_table"] += 1
            return
        if (
            self._obs is not None
            and "hand_pending" in self._obs
            and int(table[a].action_type) == 17
            and float(self._obs["hand_pending"][0]) > 0.5
            and "global" in self._obs
        ):
            g = self._obs["global"]
            if float(g[1]) > 0.5:
                self.hm_entries_hand += 1
            elif float(g[4]) > 0.5:
                self.hm_entries_pack += 1
        if self._obs is not None and ("tarot_pending" in self._obs or "hand_pending" in self._obs):
            fa = rw.committed_action(a)
            if fa is None:
                return
        else:
            fa = table[a]
        t = int(fa.action_type)
        # Under --joker-moves, action type 15 is the Move/PickFrom sub-step entry (not a committed game action);
        # type 16 (PickTo -> SwapJokersRight) commits one completed joker move, matching run/action_counts.
        if t == 15 and self._obs is not None and "pending" in self._obs:
            return
        if t == 17 and self._obs is not None and "hand_pending" in self._obs:
            return
        self.actions[action_type(t).name] += 1
        if t == SKIP_BLIND:
            rs3 = self._rs3
            if rs3 is None:
                import rust_shop_state as rs3
                self._rs3 = rs3
            rr = rs3.snapshot_of(rw.cache).d.get("round_resets") or {}
            states = rr.get("blind_states") or {}
            slot = next((s for s in ("Small", "Big") if states.get(s) == "Select"), "unknown")
            self.skips.append({"ante": int(rr.get("ante", 0)), "slot": slot,
                               "tag": str((rr.get("blind_tags") or {}).get(slot) or "unknown")})
            return
        area = {OPEN_BOOSTER: "shop_booster", USE_CONSUMABLE: "consumables", BUY_AND_USE: "shop_jokers",
                REDEEM_VOUCHER: "shop_vouchers"}.get(t)
        if area is None:
            return
        rs3 = self._rs3
        if rs3 is None:
            import rust_shop_state as rs3
            self._rs3 = rs3
        centers = self._centers
        if centers is None:
            centers = self._centers = rs3._centers()  # noqa: SLF001
        pool = rs3.snapshot_of(rw.cache).d["areas"][area]
        e = fa.entity_target
        key, kind = v3_play.item_from_dict(pool[e], centers) if e is not None and e < len(pool) else ("", "")
        if t == OPEN_BOOSTER:
            self.packs[pack_kind(key)] += 1
        elif t == USE_CONSUMABLE:
            self.consumables[kind or "unknown"] += 1
        elif t == REDEEM_VOUCHER:
            self.vouchers[key or "unknown"] += 1
        else:
            self.buy_use[kind or "unknown"] += 1

    def game_row(self, seed: int) -> dict:
        return {"seed": seed, "actions": dict(self.actions), "packs": dict(self.packs),
                "consumables": dict(self.consumables), "buy_use": dict(self.buy_use), "skips": list(self.skips),
                "vouchers": dict(self.vouchers), "dagger_destroyed": dict(self.dagger), **self.end, **self.hand}


def pack_kind(key: str) -> str:
    """p_arcana_normal_1 -> arcana; an unknown key -> its own text."""
    parts = key.split("_")
    return parts[1] if len(parts) > 1 and parts[0] == "p" and parts[1] in PACK_KINDS else (key or "unknown")


# ------------------------------------------------------------------------------------------------------- copies
def copy_name(model: Path, obs_version: str) -> str:
    run = v3_play.training_run_dir(str(model), Path("/")).name
    return f"{run}+ov2" if obs_version == "v2" else run


# A training manifest's args, by what the evaluation does with each (build plan "Flags": a key in none of these tables
# is refused, never dropped). ENV_ARGS: read by env_flags into make_env's flags. FIXED_ARGS: options that change play
# which this route does not reproduce; only the value every v3 run trained with passes (absent counts as that value).
# ARM_ARG: chooses the arm. TRAIN_ARGS: training-only (optimiser, schedules, seeds and deal streams, compute,
# checkpoints, run name, network shape, which the model zip carries); ignored on purpose.
ENV_ARGS = ("obs_version", "reward", "shop_visit_cap", "max_steps", "actions", "discard_menu", "shop_actions",
            "shop_swaps", "discard_draws", "native", "hand_cap", "joker_moves", "tarot_steps", "hand_moves")
FIXED_ARGS = {"honest_menu": True, "scored_menu": False, "hand_features": False, "legacy_encoding": False, "raw": False,
              "shop": "none", "pack_rules": False, "am_rule": False, "spectral_nudge": 0.0}
ARM_ARG = "joker_layer"
TRAIN_ARGS = frozenset({
    "timesteps", "n_envs", "n_steps", "batch_size", "n_epochs", "lr", "lr_schedule", "lr_final", "ent_coef",
    "ent_schedule", "ent_final", "schedule_steps", "ent_schedule_steps", "ent_knots", "gamma", "gae_lambda",
    "jm_substep_gamma", "jm_substep_lambda", "jm_ent_move", "jmove_anchor", "jmove_init_bias", "hmove_anchor", "hmove_init_bias",
    "move_prior_coef", "move_prior_mode", "move_prior_schedule", "move_prior_final", "move_prior_schedule_steps",
    "jm_prior", "hm_prior", "sell_prior_coef", "sell_prior", "sell_prior_schedule", "sell_prior_final", "sell_prior_schedule_steps",
    "move_phase_bias", "slot_center", "compact_actor", "copier_facts",
    "late_starts", "late_frac", "late_cycle",
    "norm_reward", "no_shaping", "seed",
    "seed_in_prefix", "deal_seed", "reseed", "resume", "fork_from", "resume_lr", "resume_ent_coef", "init_from", "freeze_trunk",
    "policy", "net_arch", "activation", "slot_act", "trunk_width", "head_width", "menu_init", "subproc", "shop_pool", "torch_threads", "native_threads", "device",
    "keep_ckpt", "keep_ckpt_at", "keep_ckpt_every", "ckpt_updates", "stop_at", "log_interval", "run_name"})
PLAY_ARGS = (*ENV_ARGS, *FIXED_ARGS, ARM_ARG)             # equal in the launch and every recovery entry


def manifest_arm(args: dict, where: str) -> str:
    """The evaluation arm of one manifest entry's args, after refusing a key in no table, a fixed arg at another value
    and a joker layer with no arm."""
    if unknown := sorted(set(args) - set(PLAY_ARGS) - TRAIN_ARGS):
        raise SystemExit(f"{where}: manifest args {unknown} are not known to v3_eval (neither forwarded to the env nor "
                         f"knowingly ignored); add each to a table in v3_eval.py before evaluating this run")
    if bad := {k: args[k] for k, v in FIXED_ARGS.items() if k in args and args[k] != v}:
        raise SystemExit(f"{where}: manifest args {bad} change play and the evaluation route does not reproduce them "
                         f"(accepted: { {k: FIXED_ARGS[k] for k in bad} })")
    layer = args.get(ARM_ARG)
    if layer not in ARM_BY_JOKER_LAYER:
        raise SystemExit(f"{where}: joker_layer {layer!r} has no evaluation arm (known: "
                         f"{sorted(map(str, ARM_BY_JOKER_LAYER))})")
    return ARM_BY_JOKER_LAYER[layer]


def env_flags(args: dict) -> dict:
    """evaluate.make_env flags of a native training run's manifest args (the native route is honest_menu always,
    train_ppo_baseline.native_vec_env)."""
    flags = {"honest_menu": True, "discard_menu": bool(args.get("discard_menu")), "actions": int(args["actions"]),
             "shop_actions": bool(args.get("shop_actions")), "max_steps": int(args["max_steps"]),
             "obs_version": args.get("obs_version", "v1")}
    if args.get("shop_swaps"):
        flags["shop_swaps"] = True
    if int(args.get("discard_draws", 6)) != 6:
        flags["discard_draws"] = int(args["discard_draws"])
    if args.get("reward") is not None:
        flags["reward_mode"] = args["reward"]
    if args.get("shop_visit_cap") is not None:
        flags["shop_visit_cap"] = int(args["shop_visit_cap"])
    if int(args.get("hand_cap", 8)) != 8:              # v3.1 (--hand-cap 32); 8 stays absent, so v3.0 flags are unchanged
        flags["hand_cap"] = int(args["hand_cap"])
    if args.get("joker_moves"):
        flags["joker_moves"] = True
    if args.get("tarot_steps"):
        flags["tarot_steps"] = True
    if args.get("hand_moves"):
        flags["hand_moves"] = True
    if flags["obs_version"] == "v3" and not {"reward_mode", "shop_visit_cap"} <= set(flags):
        raise SystemExit("an obs v3 run's manifest must record --reward and --shop-visit-cap")
    return flags


def check_make_env(flags: dict) -> None:
    """Refuse a flag the native scoring env does not take (`native_env.NativeEnv`, what `native_eval.make_env` builds;
    unit 6.3: `evaluate.make_env`, the Python route, is cut off from v3_eval)."""
    from native_env import NativeEnv
    missing = sorted(set(flags) - set(inspect.signature(NativeEnv.__init__).parameters))
    if missing:
        raise SystemExit(f"native_env.NativeEnv takes no {missing}: this checkout cannot score these copies on the "
                         f"native route")


def check_engine(model: Path, entries: list[dict]) -> None:
    """Unit 6.3 (adapter_design.md section 4): every manifest entry (launch and recoveries) trained on the native route,
    with this checkout's v2 digest and the jackdaw commit this balatro_native module is built against (G7). A module
    sha256 different from the loaded one is recorded, not refused (engineering call, decision 2)."""
    import balatro_native as bn
    import public_view as pv
    for i, entry in enumerate(entries):
        where = f"{model}: training manifest {'launch' if i == 0 else f'recovery {i}'}"
        eng = entry.get("engine") or {}
        if eng.get("route") != "native":
            raise SystemExit(f"{where} engine route {eng.get('route')!r} is not 'native' (v3_eval scores on the native "
                             f"route only)")
        dig = eng.get("v2_digest")
        if dig is None:
            raise SystemExit(f"{where} has no v2 digest (the obs code it trained on is unknown)")
        if dig != pv.digest():
            raise SystemExit(f"{where} v2 digest {dig[:12]} is not this checkout's {pv.digest()[:12]} (the obs code "
                             f"changed)")
        if eng.get("jackdaw_source_commit") != bn.JACKDAW_SHA:
            raise SystemExit(f"{where} jackdaw commit {str(eng.get('jackdaw_source_commit'))[:12]} is not this "
                             f"module's {bn.JACKDAW_SHA[:12]} (G7: score on the engine the copy trained on)")


def saved_sell_rule(model: Path) -> str | None:
    """The sell rule in a model zip's saved policy_kwargs (`data`), read without loading the model; None when there is
    none. SB3 stores the kwargs of a non-JSON value (an activation class) as one entry per key in `str()` form."""
    import zipfile
    try:
        with zipfile.ZipFile(model) as z:
            data = json.loads(z.read("data"))
    except (OSError, KeyError, ValueError, zipfile.BadZipFile) as e:
        raise SystemExit(f"{model}: not a readable model zip ({e})") from None
    rule = (data.get("policy_kwargs") or {}).get("sell_rule")
    return None if rule in (None, "None") else str(rule)


def copy_spec(model: Path) -> dict:
    """One copy: name, model, make_env flags and trained obs version, from the training manifest (module docstring)."""
    model = model.resolve()
    if not model.is_file():
        raise SystemExit(f"{model}: no such model file")
    mp = v3_play.training_run_dir(str(model), Path("/")) / "manifest.json"
    if not mp.is_file():
        raise SystemExit(f"{model}: no training manifest {mp}")
    try:
        m = json.loads(mp.read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise SystemExit(f"{model}: training manifest {mp} unreadable ({e})") from None
    entries = [m, *(m.get("recoveries") or [])]
    arm = [manifest_arm(e.get("args") or {}, f"{model}: training manifest {'launch' if i == 0 else f'recovery {i}'}")
           for i, e in enumerate(entries)][0]
    first = {k: (m.get("args") or {}).get(k) for k in PLAY_ARGS}
    for i, entry in enumerate(entries[1:], 1):
        got = {k: (entry.get("args") or {}).get(k) for k in PLAY_ARGS}
        if got != first:
            diff = {k: (first[k], got[k]) for k in PLAY_ARGS if first[k] != got[k]}
            raise SystemExit(f"{model}: training manifest recovery {i} changes env flags {diff}")
    if not first["native"]:
        raise SystemExit(f"{model}: not a native training run (v3_eval reads native-route manifests only)")
    if arm != "V3":                                         # unit 6.3, decision 3: a consequence of retiring AO
        raise SystemExit(f"{model}: joker layer {first[ARM_ARG]!r} (arm {arm}): AO is a script the native scoring route "
                         f"does not run; v3_eval on this checkout scores no-reorder (V3) copies only (owner, 16 Dec 2026)")
    trained = v3_play.manifest_obs_version(str(model))     # args and engine agree in every entry, one version
    check_engine(model, entries)
    if trained != "v3":
        raise SystemExit(f"{model}: trained on obs {trained}; the native scoring route scores obs v3 copies only")
    flags = env_flags(m["args"])
    check_make_env(flags)
    if (rule := saved_sell_rule(model)) is not None:       # A7; v3_play.run_job checks the loaded policy too
        raise SystemExit(f"{model}: arm {arm} plays the network's own choices; this policy has sell_rule {rule!r}")
    return {"name": copy_name(model, trained), "arm": arm, "model": str(model), "flags": flags, "trained_obs_version": trained,
            "route": "native", "training_module_sha256s": [(e.get("engine") or {}).get("module_sha256") for e in entries],
            "model_sha256": hashlib.sha256(model.read_bytes()).hexdigest(),
            "manifest_sha256": hashlib.sha256(mp.read_bytes()).hexdigest()}


def one_arm(arms) -> str:
    """The one arm of an evaluation; copies (or results) with different arms are refused."""
    arms = sorted(set(arms))
    if len(arms) != 1:
        raise SystemExit(f"the copies have arms {arms} (from their joker layers): evaluate one recipe per run")
    return arms[0]


def copy_specs(models: list[Path]) -> list[dict]:
    specs = [copy_spec(p) for p in models]
    names = Counter(s["name"] for s in specs)
    if any(c > 1 for c in names.values()):
        raise SystemExit(f"two copies share a name {sorted(n for n, c in names.items() if c > 1)}: one zip per run folder")
    one_arm(s["arm"] for s in specs)
    if len({json.dumps(s["flags"], sort_keys=True) for s in specs}) > 1:
        raise SystemExit("the copies were trained with different env flags: evaluate one recipe per run")
    return specs


# --------------------------------------------------------------------------------------------------------- play
def pin(out: Path, doc: dict) -> None:
    """DIR/v3_eval.json: the first start's block, n and copies; a restart must match it."""
    path = out / "v3_eval.json"
    if path.exists():
        old = json.loads(path.read_text())
        if old != doc:
            raise SystemExit(f"{path} pins another evaluation ({old['block']} n={old['n']}, "
                             f"fast_amx={bool(old.get('fast_amx', False))}, copies {sorted(old['copies'])}); "
                             f"use a new --out")
        return
    out.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, sort_keys=True))


def pin_doc(specs: list[dict], block: str, n: int, joker_order: bool = True, fast_amx: bool = False,
            offer_log: bool = False) -> dict:
    """What DIR/v3_eval.json pins (module docstring): block, deals, arm, route, the engine block, the scoring code's
    sha256s, the mechanics row's version, the joker-order check's setting, optional fast_amx mode and offer log, and per copy its
    model, manifest, flags and the training module sha256 of every manifest entry."""
    import joker_order_check as joc
    import native_eval as ne
    doc = {"block": block, "seed_offset": BLOCKS[block], "n": n, "arm": one_arm(s["arm"] for s in specs),
           "route": "native", "engine": ne.engine_block(), "code": ne.code_pins(), "mech": {"version": MECH_VERSION},
           "joker_order": {"on": bool(joker_order), **joc.config()},
           "copies": {s["name"]: {k: s[k] for k in ("model", "model_sha256", "manifest_sha256", "flags",
                                                    "trained_obs_version", "training_module_sha256s")}
                      for s in specs}}
    if fast_amx:
        doc["fast_amx"] = True
    if offer_log:
        doc["offer_log"] = True
    return doc


def play(specs: list[dict], block: str, n: int, out: Path, workers: int, worker_threads: int = 1, chunks: int = 1,
         mp_context=None, joker_order: bool = True, batch_size: int = 1, fast_amx: bool = False,
         offer_log: bool = False) -> dict:
    from machine import cap_torch_threads
    if block not in BLOCKS:
        raise SystemExit(f"block {block} not in {sorted(BLOCKS)}")
    if not 1 <= n <= BLOCK_SIZE:
        raise SystemExit(f"--n {n} outside 1..{BLOCK_SIZE}")
    if batch_size < 1:
        raise SystemExit(f"--batch-size {batch_size} must be >= 1")
    offset = BLOCKS[block]
    arm = one_arm(s["arm"] for s in specs)
    pin(out, pin_doc(specs, block, n, joker_order, fast_amx=bool(fast_amx), offer_log=bool(offer_log)))
    jobs = [(s["name"], n, offset) for s in specs]
    src = {s["name"]: {**{k: s[k] for k in ("model", "flags", "trained_obs_version")},
                       "joker_order": bool(joker_order), "batch_size": int(batch_size),
                       "fast_amx": bool(fast_amx), "offer_log": bool(offer_log)}
           for s in specs}
    ckpt = str(out / "ckpt")
    tasks = [(j, ckpt, t, src[j[0]]) for j, t in v3_play.chunk_jobs(jobs, chunks)]
    with ProcessPoolExecutor(workers, mp_context=mp_context, initializer=cap_torch_threads,
                             initargs=(worker_threads,)) as pool:
        results = v3_play.merge_chunks(list(pool.map(v3_play._run_job_ckpt, tasks)))   # noqa: SLF001
    data = {"thresholds": v3_play.THRESHOLDS, "seed_offset": offset, "n": n, "block": block, "results": results}
    tmp = out / ".results.json.tmp"
    tmp.write_text(json.dumps(data))
    tmp.replace(out / "results.json")
    return data


# ------------------------------------------------------------------------------------------------------ readout
def wilson(wins: int, n: int, z: float = Z95) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = wins / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, mid - half), min(1.0, mid + half))


def _median(xs: list) -> float | None:
    return float(statistics.median(xs)) if xs else None


def game_records(res: dict) -> dict[int, dict]:
    """Per deal of one copy: the row, its Boss blinds beaten (antes), its distinct blinds beaten ((ante, slot) pairs
    of Antes 1-8, so a blind replayed after Hieroglyph or Petroglyph counts once and an Ante 0 replay not at all), its
    game_end outcome and mechanics row."""
    seeds = Counter(r["seed"] for r in res["rows"])
    if dup := sorted(s for s, c in seeds.items() if c > 1):
        raise SystemExit(f"{res['agent']}: deals {dup[:5]} played more than once")
    games = {r["seed"]: {"row": r, "bosses": set(), "distinct": set(), "outcome": None, "mech": None}
             for r in res["rows"]}
    streams = {k: res.get(k, []) for k in ("blinds", "game_end", "mech")}
    stray = sorted({x["seed"] for rows in streams.values() for x in rows} - set(games))
    if stray:
        raise SystemExit(f"{res['agent']}: stream rows for deals {stray[:5]} without their game rows")
    for b in streams["blinds"]:
        if b.get("outcome") == "beaten":
            if 1 <= int(b["ante"]) <= 8:                   # an Ante 1 Hieroglyph replays Ante 0: not progress
                games[b["seed"]]["distinct"].add((int(b["ante"]), b.get("slot")))
            if b.get("slot") == "Boss":
                games[b["seed"]]["bosses"].add(int(b["ante"]))
    for g in streams["game_end"]:
        games[g["seed"]]["outcome"] = g.get("outcome")
    for m in streams["mech"]:
        games[m["seed"]]["mech"] = m
    return games


def readout(games: list[dict]) -> dict:
    """The readout over a list of game records (one copy, or every copy pooled)."""
    n = len(games)
    rows = [g["row"] for g in games]
    wins = sum(int(r["won"]) for r in rows)
    mech = [g["mech"] for g in games if g["mech"] is not None]
    nm = max(1, len(mech))
    act = Counter()
    packs, cons, buy_use, tags, vouchers, dagger = Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
    by_skips = {b: [0, 0] for b in SKIP_BUCKETS}
    for g in games:
        if (m := g["mech"]) is None:
            continue
        act.update(m.get("actions") or {})
        packs.update(m.get("packs") or {})
        cons.update(m.get("consumables") or {})
        buy_use.update(m.get("buy_use") or {})
        tags.update(s["tag"] for s in m.get("skips") or [])
        vouchers.update(m.get("vouchers") or {})
        dagger.update(m.get("dagger_destroyed") or {})
        bucket = by_skips[SKIP_BUCKETS[min(int((m.get("actions") or {}).get("SkipBlind", 0)), 3)]]
        bucket[0] += 1
        bucket[1] += int(g["row"]["won"])
    forced = [m.get("forced_exits") for m in mech]
    sized = [g for g in games if (g["mech"] or {}).get("max_hand_len") is not None]
    over = [m.get("hand_ref_overflow") for m in mech]
    by_hand = {}
    for name, keep in (("above_8", lambda m: m["max_hand_len"] > 8), ("at_most_8", lambda m: m["max_hand_len"] <= 8)):
        k = [g for g in sized if keep(g["mech"])]
        w = sum(int(g["row"]["won"]) for g in k)
        by_hand[name] = {"games": len(k), "wins": w, "win_rate": w / len(k) if k else None}
    visits = [v for r in rows for v in r.get("visits", [])]
    lo, hi = wilson(wins, n)
    return {
        "games": n, "wins": wins, "win_rate": wins / n if n else float("nan"), "win_rate_wilson95": [lo, hi],
        "mean_blinds": statistics.fmean(int(r["blinds"]) for r in rows) if n else float("nan"),
        "mean_blinds_distinct": statistics.fmean(len(g["distinct"]) for g in games) if n else float("nan"),
        "ante_boss_beaten": {a: sum(a in g["bosses"] for g in games) / n for a in range(1, 9)} if n else {},
        "forced_exits": None if not forced or any(f is None for f in forced) else int(sum(forced)),
        "truncations": sum(g["outcome"] == "truncated" for g in games),
        "dead_ends": sum(int(r.get("dead_end", 0)) for r in rows),
        "masked_taken": sum(int(r.get("masked_taken", 0)) for r in rows),
        "mechanics_per_game": {**{k: act.get(k, 0) / nm for k in MECHANICS},
                               **{f"OpenBooster/{k}": v / nm for k, v in sorted(packs.items())},
                               **{f"UseConsumable/{k}": v / nm for k, v in sorted(cons.items())},
                               **{f"BuyAndUse/{k}": v / nm for k, v in sorted(buy_use.items())},
                               **{f"SkipBlind/{k}": v / nm for k, v in sorted(tags.items())},
                               **{f"RedeemVoucher/{k}": v / nm for k, v in sorted(vouchers.items())}},
        "mechanics_games": len(mech),
        "win_rate_by_skips": {b: {"games": k, "wins": w, "win_rate": w / k if k else None}
                              for b, (k, w) in by_skips.items()},
        "max_hand_len": max((g["mech"]["max_hand_len"] for g in sized), default=None),
        "hand_decisions_over_8": sum(g["mech"]["hand_over_8"] for g in sized) if sized else None,
        "hand_decisions_over_32": sum(g["mech"]["hand_over_32"] for g in sized) if sized else None,
        "hand_ref_overflow": None if not over or any(o is None for o in over) else int(sum(over)),
        "win_rate_by_hand_above_8": by_hand if sized else None,
        "median_dollars_ante5_shop": _median([v["dollars_in"] for v in visits if int(v["ante"]) == 5]),
        "median_dollars_ante8_shop": _median([v["dollars_in"] for v in visits if int(v["ante"]) == 8]),
        "shop_visits_ante5": sum(int(v["ante"]) == 5 for v in visits),
        "shop_visits_ante8": sum(int(v["ante"]) == 8 for v in visits),
        # the job moves each row's ao_log into its own stream; the row keeps the counts (joker_order_rule.Tracker)
        "ao1_firings": sum(int(r.get("ao_firings", 0)) for r in rows),
        "ao1_changed": sum(int(r.get("ao_changing_firings", 0)) for r in rows),
        "dagger_destroyed": (dict(sorted(dagger.items())) if mech and all("dagger_destroyed" in m for m in mech)
                             else None),
        **({"joker_moves": {
            "moves_per_game": sum(int(m.get("move_moves", 0)) for m in mech) / nm,
            "undos_per_game": sum(int(m.get("move_undos", 0)) for m in mech) / nm,
            "cap_hits_total": sum(int(m.get("move_cap_hits", 0)) for m in mech),
            "ref_overflow_total": sum(int(m.get("move_ref_overflow", 0)) for m in mech),
        }} if mech and any("move_moves" in m for m in mech) else {}),
        **({"tarot_steps": {
            "uses_per_game": sum(int(m.get("tarot_uses", 0)) for m in mech) / nm,
            "pack_uses_per_game": sum(int(m.get("tarot_pack_uses", 0)) for m in mech) / nm,
            "held_uses_per_game": sum(int(m.get("tarot_held_uses", 0)) for m in mech) / nm,
            "death_uses_total": sum(int(m.get("tarot_death_uses", 0)) for m in mech),
            "death_reorders_total": sum(int(m.get("tarot_death_reorders", 0)) for m in mech),
            "target_steps_per_game": sum(int(m.get("tarot_target_steps", 0)) for m in mech) / nm,
        }} if mech and any("tarot_uses" in m for m in mech) else {}),
        **({"hand_moves": {
            "moves_per_game": sum(int(m.get("hand_move_moves", 0)) for m in mech) / nm,
            "undos_per_game": sum(int(m.get("hand_move_undos", 0)) for m in mech) / nm,
            "cap_hits_total": sum(int(m.get("hand_move_cap_hits", 0)) for m in mech),
            "ref_overflow_total": sum(int(m.get("hand_move_ref_overflow", 0)) for m in mech),
            "plays_after_move_per_game": sum(int(m.get("hand_move_plays_after_move", 0)) for m in mech) / nm,
            "play_order_changed_per_game": sum(int(m.get("hand_move_play_order_changed", 0)) for m in mech) / nm,
            "held_order_changed_per_game": sum(int(m.get("hand_move_held_order_changed", 0)) for m in mech) / nm,
            "score_improved_plays_per_game": sum(int(m.get("hand_move_score_improved_plays", 0)) for m in mech) / nm,
            **({"entries_hand_per_game": sum(int(m.get("hand_move_entries_hand", 0)) for m in mech) / nm,
                "entries_pack_per_game": sum(int(m.get("hand_move_entries_pack", 0)) for m in mech) / nm}
               if any("hand_move_entries_hand" in m for m in mech) else {}),
        }} if mech and any("hand_move_moves" in m for m in mech) else {}),
    }


def results_arm(data: dict) -> str:
    """The one v3 arm of a results.json (its jobs of other arms are not read)."""
    arms = [r["arm"] for r in data["results"] if r["arm"] in ARM_BY_JOKER_LAYER.values()]
    if not arms:
        raise SystemExit(f"no {' or '.join(ARM_BY_JOKER_LAYER.values())} results")
    return one_arm(arms)


def summarize(data: dict) -> dict:
    """Per copy and pooled readouts of a results.json (module docstring): one v3 arm, no deal twice in a copy, every
    copy on the requested range (seed_offset, n) when the file records it, and the copies on one deal set."""
    arm = results_arm(data)
    per = {r["agent"]: game_records(r) for r in data["results"] if r["arm"] == arm}
    deals = {name: sorted(g) for name, g in per.items()}
    if data.get("seed_offset") is not None and data.get("n") is not None:    # each copy covers the requested range
        want = list(range(int(data["seed_offset"]), int(data["seed_offset"]) + int(data["n"])))
        for name, d in deals.items():
            if d != want:
                gone, extra = sorted(set(want) - set(d)), sorted(set(d) - set(want))
                raise SystemExit(f"{name}: deals do not cover {want[0]}..{want[-1]} (missing {gone[:5]}, outside "
                                 f"{extra[:5]})")
    first = next(iter(deals.values()))
    if any(d != first for d in deals.values()):
        raise SystemExit("the copies played different deals: the readout is paired by deal")
    copies = {name: readout(list(g[s] for s in first)) for name, g in per.items()}
    pooled = readout([per[name][s] for name in per for s in first])
    jo = {r["agent"]: joker_order_group(r, set(first)) for r in data["results"] if r["arm"] == arm}
    for name, group in jo.items():
        copies[name]["joker_order"] = None if group is None else check_readout(name, [group])
    pooled["joker_order"] = (None if not jo or any(g is None for g in jo.values())
                             else check_readout("pooled", list(jo.values())))
    k = len(copies)
    mb = [c["mean_blinds"] for c in copies.values()]
    wr = [c["win_rate"] for c in copies.values()]
    won = {s: sum(int(per[name][s]["row"]["won"]) for name in per) for s in first}
    pooled.update({
        "copies": k, "deals": len(first), "deal_range": [first[0], first[-1]] if first else None,
        "copy_mean_blinds": {"mean": statistics.fmean(mb), "sd": statistics.stdev(mb) if k > 1 else None},
        "copy_win_rate": {"mean": statistics.fmean(wr), "sd": statistics.stdev(wr) if k > 1 else None},
        "deals_won_by_any_copy": sum(v > 0 for v in won.values()),
        "deals_won_by_every_copy": sum(v == k for v in won.values()),
    })
    return {"block": data.get("block"), "seed_offset": data.get("seed_offset"), "n": data.get("n"),
            "copies": copies, "pooled": pooled}


def joker_order_group(res: dict, deals: set) -> tuple | None:
    """One copy's (name, joker_order, hands, blinds) rows on the summary's deals, after
    `joker_order_check.check_complete`; None when its identity does not pin the check on (off, or an output written
    before unit 6.4). Pinned on, a missing stream is refused, never read as no data."""
    import joker_order_check as joc
    if ((res.get("identity") or {}).get("joker_order") or {}).get("on") is not True:
        return None
    name = res["agent"]
    if not isinstance(res.get("joker_order"), list):
        raise SystemExit(f"{name}: the joker-order check is pinned on but the output has no joker_order stream; the "
                         f"joker-order readout is withheld (incomplete data)")
    rows = res["joker_order"]
    if stray := sorted({r["seed"] for r in rows} - deals):
        raise SystemExit(f"{name}: joker_order rows for deals {stray[:5]} without their game rows")
    pick = lambda k: [x for x in res.get(k, []) if x["seed"] in deals]   # noqa: E731
    hands, blinds = pick("hands"), pick("blinds")
    joc.check_complete(name, deals, rows, hands, blinds, pick("game_end"), pick("mech"))
    return (name, rows, hands, blinds)


def check_readout(name: str, groups: list[tuple]) -> dict:
    """The joker-order readout of one copy (or pooled); a self-check mismatch refuses the summary (section 3)."""
    import joker_order_check as joc
    out = joc.readout(groups)
    if out["selfcheck_mismatch"]:
        raise SystemExit(f"{name}: {out['selfcheck_mismatch']} joker-order self-check mismatches (the agent's-order "
                         f"replay did not land on the live game); this copy is not summarised")
    return out


def _round(x):
    if isinstance(x, float):
        return round(x, 4)
    if isinstance(x, dict):
        return {k: _round(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_round(v) for v in x]
    return x


def report(summary: dict, arm: str) -> None:
    print(f"block {summary['block']} deals {summary['seed_offset']}..+{summary['n']} arm {arm}")
    import joker_order_check as joc
    for name, c in summary["copies"].items():
        print(json.dumps({"copy": name, **_round(c)}))
    print(json.dumps({"copy": "pooled", **_round(summary["pooled"])}))
    for name, c in (*summary["copies"].items(), ("pooled", summary["pooled"])):
        if c.get("joker_order") is not None:
            print(joc.headline(name, c["joker_order"]))


def summary_only(out: Path) -> dict:
    from raw_files import read_bytes
    data = json.loads(read_bytes(out / "results.json"))
    s = summarize(data)
    report(s, results_arm(data))
    return s


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--models", nargs="+", type=Path, help="one model zip per copy")
    p.add_argument("--block", choices=sorted(BLOCKS))
    p.add_argument("--n", type=int, default=BLOCK_SIZE, help="the first N deals of the block")
    p.add_argument("--out", type=Path, help="the resumable checkpoint, results.json and summary.json")
    p.add_argument("--workers", type=int, default=None)
    p.add_argument("--worker-threads", type=int, default=1, help="torch threads per worker (0: torch's default)")
    p.add_argument("--chunks", type=int, default=1, help="split each copy's deals into K jobs")
    p.add_argument("--batch-size", type=int, default=1, help="in-flight games per worker (default 1)")
    p.add_argument("--fast-amx", action="store_true",
                   help="opt-in full C++ AMX policy trunk + shop head with 1e-3 margin guard")
    p.add_argument("--summary-only", type=Path, metavar="OUT", help="re-read a finished output and print its readout")
    p.add_argument("--offer-log", action="store_true",
                   help="also record what every shop shelf and pack showed and what was taken (reads only)")
    p.add_argument("--no-joker-order", action="store_true", help="turn the joker-order check off (for timing)")
    a = p.parse_args(argv)
    if a.summary_only:
        summary_only(a.summary_only)
        return
    if not (a.models and a.block and a.out):
        p.error("--models, --block and --out are required (or --summary-only OUT)")
    from machine import resolve_workers
    specs = copy_specs(a.models)
    data = play(specs, a.block, a.n, a.out, resolve_workers(a.workers), a.worker_threads, a.chunks,
                joker_order=not a.no_joker_order, batch_size=a.batch_size, fast_amx=a.fast_amx,
                offer_log=a.offer_log)
    s = summarize(data)
    (a.out / "summary.json").write_text(json.dumps(_round(s), indent=2))
    report(s, results_arm(data))


if __name__ == "__main__":
    main()
