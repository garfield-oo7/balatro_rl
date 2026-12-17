"""The scripted-shop panel driver on jackdaw 0.2.3: the "+ C" rows and arm A's own-shop events (first Rust campaign,
plan step 8). The port of 42404f6's `scripted_shop.py` command line (`run_job`, `--chunks`, the resumable `--out`
checkpoint, `summarize`, `--record`, the arm A check) over builder A's `rust_scripted_shop.play_seed`.

    rust_shop_panel.py --agents ft01_s1@1M shop03_s1 --arms A C [--seeds N] [--seed-offset O] [--workers W]
                       [--worker-threads 1] [--chunks K] [--out DIR] [--record --entry "entry 44"]
    rust_shop_panel.py --agents ... --arms ... --record --record-from DIR/results.json [--export-arm-a] [--entry E]
                       (shop09: record a finished, validated run without playing or rewriting its results.json)

- Agents come from `reevaluate.ROWS` (greedy rows): the model path and the evaluate.make_env flags the plain rows use,
  so arm A is the same game as the plain row and can be checked against it.
- Arm A: the model plays its own shop; a harness check (it must reproduce the agent's recorded plain row in
  data/jackdaw_<version>/per_seed.csv when --record is given). Arm C: shop C plays the shop phases, the model the rest;
  recorded as `<agent>+shopC`.
- Hand-phase events (shop03 round 4 Q5, the Spectral guard): `HandEventWrapper` also logs SellJoker and UseConsumable
  taken during `selecting_hand` (key of the sold joker or the used consumable), which `play_seed` (shop phases only)
  does not. It reads the state and passes every call through unchanged.
- Crash capture (shop04 plan R5): `crash_capture.CrashCaptureWrapper` sits under `HandEventWrapper`; on a refused
  action it writes a capture file and the original exception continues (no behaviour change).
- The default seed range is the panel (100000-100299): run it only under a pre-registration. Tests use 796xxx.
- Per-blind recorder (shop06 plan section 2, G1): `blind_recorder.BlindRecorder` sits under `HandEventWrapper` in
  every arm; its streams (`blinds`, `hands`, `game_end`) and arm AF's (`af_changes`, `af_sales`) are written to the
  JSONL checkpoint, merged across chunks and exported as CSVs. The recorder's schema version (and AF's rule config) is in
  the cache identity, and a cached line without the streams is refused. `record()` never overwrites an existing
  shop_baseline folder unless `--overwrite` is given; `--ownshop-name` names arm A's folder (G1: `+ownshopG1`).
- Manifest-bound identity (shop10, plan section 3 "Registry"): `identity()` refuses (SystemExit) a model of a run in
  `reevaluate.MANIFEST_BOUND_RUNS` (shop10v) unless `reevaluate.TRAINED_OBS_VERSION` registers its trained obs
  version and the training manifest beside the model records the same version (launch and every recovery, args and
  engine agreeing). A missing or unreadable manifest refuses too. Other models read no manifest; nothing is added to
  the identity.
- Round 27 (round27_plan.md section 8): `--round27-head SHA` (the logged build head) puts a run on the Round 27 route:
  `--out` with a strict manifest (round27_manifest), counts and timing only at the end, no `--record`.
  `--round27-production A|B|I` admits the Round 27 blocks (A needs `--lh-deal-list` and `--list-sha256`);
  `--lh-deal-list` gives each copy its own deals for LH arms, skipping a copy without any.
- Round 28 (round28_plan.md sections 4, 7 and 9): `--round28-head SHA` puts a run on the Round 28 route (a strict
  manifest with its own `round28` key, counts and timing only, no `--record`, LH2RR78AOa4 / LH2RR78B1AOa4 only, no other
  production flag). `--round28-production 1` admits the committed Stage 1 list (`--lh-deal-list` + `--list-sha256`) on
  964000-965249 / 966000-966599; `--round28-production 2` admits Stage 2 (976200-976219 smoke, the first N_run deals
  from 977000) with the committed sizing record (`--round28-sizing` + `--sizing-sha256`); without a production flag B1
  plays 963000-963059, or 100000-100299 with the logged Stage 2 HELPS verdict (`--round28-verdict` +
  `--verdict-sha256`). The verified admission reaches every worker (rust_scripted_shop.ROUND28_ADMISSION_ENV), which
  admits only a named copy. A route that waits on a gate needs that gate's round28_check receipt (`--round28-receipt`
  + `--receipt-sha256`): smoke1 before B1 on smoke deals, smoke2 before Stage 1a, identity-1a (same list) before Stage
  1b, stage2-smoke (same sizing record) before a measured Stage 2 chunk. A measured Stage 2 launch is one arm on one
  aligned 50-deal chunk (a control on all three copies); Stage 2 runs on the Mac, on Linux only with a logged amendment
  (`--round28-amendment` + `--amendment-sha256`). After HELPS the descriptive B1 panel row is exported with
  `--record --record-from <panel out>/results.json --round28-head H --round28-verdict ... --verdict-sha256 ...
  --round28-receipt <round28_check panel receipt> --receipt-sha256 ...` (round28_record_precheck).
- shop26 Stage C (shop26/stageC_prereg.md section 6): `--stage-c-manifest M --stage-c-manifest-sha256 SHA` puts a run
  on the Stage C route, checked before every other route (the generic `--deal-list` path is Stage B's). The manifest
  (`shop26_stage_c.check_manifest`) binds the stage, the cells (exactly --agents x --arms; arms AO1C and AO1SC only),
  one ordered deal list per agent inside the stage's blocks (`shop26_stage_c.STAGE_BLOCKS`), the model and code
  sha256s; `<out>/manifest.json` pins the launch for restarts and finalize_panel.py, results.json carries the same
  `stage_c` binding; counts and timing only at the end. Rows are recorded only by `--record --record-from <out>/
  results.json(.gz)` with the same manifest, after `ao_check` passes; C1 rows only from the cohort receipt
  (`--record --stage-c-cohort C --stage-c-cohort-sha256 SHA`, no manifest: each complete, valid cell once, from the
  union of its shards). Stage C arms are refused on every other route, and every other route's flags and arms on this
  one.
- Not ported: `--pilot`, `--versus`, the stage-2 report; the shop recipes' verdicts use logs/shop01c_primary.py.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path

import gymnasium as gym
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

PANEL = dict(seeds=300, offset=100_000)
SELL_JOKER, USE_CONSUMABLE = 9, 11
HAND_PHASE_TYPES = {SELL_JOKER: "SellJoker", USE_CONSUMABLE: "UseConsumable"}


class HandEventWrapper(gym.Wrapper):
    """Logs SellJoker / UseConsumable taken in `selecting_hand` into `self.events` (a list the caller resets per game);
    every call passes through unchanged (the identity test plays arm A with and without it)."""

    def __init__(self, env: gym.Env) -> None:
        super().__init__(env)
        self.events: list[dict] = []
        self.seed = None
        self.record_step = False                     # Round 29 routes: each event gets its pre-action engine step
        self.n_steps = 0                             # every env.step since reset (the play loop's `steps`)
        self.exec_log: list[dict] | None = None      # Round 30 routes: every executed action (a list per game)
        self.exec_label = ""                         # the rule label of the next step (rust_scripted_shop._exec_label)

    def action_masks(self):
        return self.env.action_masks()

    def reset(self, **kw):
        self.seed = kw.get("seed")
        self.n_steps = 0
        return self.env.reset(**kw)

    def step(self, action):
        from native_eval import RunFace, run_of
        rw = run_of(self.env)
        if self.exec_log is not None:                # Round 30 (plan 3.6): the executed-action stream
            self.exec_log.append(exec_row(rw, int(action), self.seed, self.n_steps, self.exec_label))
        if rw._phase() == "selecting_hand":  # noqa: SLF001
            table = rw.action_table
            fa = table[int(action)] if int(action) < len(table) else None
            t = int(fa.action_type) if fa is not None else -1
            if t in HAND_PHASE_TYPES:
                e = fa.entity_target
                fields = (snapshot_hand_event if isinstance(rw, RunFace) else game_hand_event)(rw, t, e)
                self.events.append({"seed": self.seed, "ante": fields["ante"], "phase": "selecting_hand",
                                    "action": HAND_PHASE_TYPES[t], "key": fields["key"], "edition": fields["edition"],
                                    "dollars": fields["dollars"], "boss": fields["boss"],
                                    **({"step": self.n_steps} if self.record_step else {})})
        self.n_steps += 1
        return self.env.step(action)


def game_hand_event(rw, t: int, e: int | None) -> dict:
    """A hand event's fields from the Python route's game objects (the RunWrapper's `cache.game`)."""
    g = rw.cache.game
    pool = list(g.jokers) if t == SELL_JOKER else list(g.consumables)
    card = pool[e] if e is not None and e < len(pool) else None
    return {"ante": int(g.ante), "key": getattr(card, "key", "") or getattr(card, "center_key", ""),
            "edition": str(getattr(card, "edition", "") or ""), "dollars": int(g.dollars),
            "boss": bool(g.blind.boss) if g.blind is not None else False}


def snapshot_hand_event(rw, t: int, e: int | None) -> dict:
    """The same fields from the decision's snapshot dict (the native face, adapter_design.md section 1): the card's
    `center` and its edition's type as `blind_recorder` writes it."""
    import blind_recorder as br
    import rust_shop_state as rs3
    d = rs3.snapshot_of(rw.cache).d
    pool = d["areas"]["jokers"] if t == SELL_JOKER else d["areas"]["consumables"]
    card = pool[e] if e is not None and e < len(pool) else {}
    return {"ante": int(d["round_resets"]["ante"]), "key": str(card.get("center") or ""),
            "edition": br._edition(card.get("edition")), "dollars": int(d["game"]["dollars"]),  # noqa: SLF001
            "boss": bool((d.get("blind") or {}).get("boss", False))}


SKIP_BLIND, REDEEM_VOUCHER = 3, 12
EXEC_KEYS = ("seed", "step", "phase", "type", "entity", "cards", "rule", "scripted", "key")


def exec_row(rw, action: int, seed, step: int, label: str) -> dict:
    """Round 30 (plan 3.6): one executed action before it is stepped: pre-action step, phase, the table entry (type,
    entity, cards), the rule label (empty: the network; `scripted` marks AO / RR / DC steps), and for a RedeemVoucher
    the voucher's key, for a SkipBlind the skipped blind's tag."""
    table = rw.action_table
    fa = table[action] if action < len(table) else None
    t = -1 if fa is None else int(fa.action_type)
    key = ""
    if t == REDEEM_VOUCHER and fa.entity_target is not None:
        vs = list(rw.cache.game.shop_vouchers)
        e = int(fa.entity_target)
        key = getattr(vs[e], "key", "") or getattr(vs[e], "center_key", "") if e < len(vs) else ""
    elif t == SKIP_BLIND:                               # the skipped blind's tag (3.6)
        import rust_shop_state as rs3
        d = rs3.snapshot_of(rw.cache).d
        key = str((d["round_resets"].get("blind_tags") or {}).get(d["game"]["blind_on_deck"]) or "")
    return {"seed": seed, "step": step, "phase": rw._phase(), "type": t,  # noqa: SLF001
            "entity": None if fa is None else fa.entity_target,
            "cards": None if fa is None or fa.card_target is None else list(fa.card_target),
            "rule": label, "scripted": int(bool(rw.scripted)), "key": key}


def agent_row(agent: str) -> tuple[str, dict]:
    """(model path, evaluate.make_env flags) of an agent's greedy row in reevaluate.ROWS."""
    import reevaluate
    for a, path, mode, flags in reevaluate.ROWS:
        if a == agent and mode == "greedy" and path is not None:
            return path, dict(flags)
    raise SystemExit(f"{agent}: no greedy row in reevaluate.ROWS")


EVENT_COLUMNS = ("seed", "ante", "phase", "action", "key", "set", "cost", "dollars", "rule")
HAND_EVENT_COLUMNS = ("seed", "ante", "phase", "action", "key", "edition", "dollars", "boss")
AF_CHANGE_COLUMNS = ("seed", "step", "visit", "phase", "ante", "dollars", "base_action", "base_type", "base_key",
                     "af_action", "af_type", "af_key", "removed")
AF_SALE_COLUMNS = ("seed", "step", "visit", "sold", "n_jokers", "offers", "changed_step")
RECORDER_STREAMS = ("blinds", "hands", "game_end")     # shop06 G1, every arm
AF_STREAMS = ("af_changes", "af_sales")                 # shop06 AF (empty for other arms)
AO_STREAMS = ("ao_log",)                                # shop07 AO only (written for arm AO alone)
LH_STREAMS = ("lh_log",)                                # shop07 LH only (written for arm LH alone)
SWAP_STREAMS = ("swap_log",)                            # shop08: agent swaps, every arm of a shop_swaps agent (swaps.csv)
OH_STREAMS = ("oh_log",)                                # shop14 OH only (written for the oh-flag arms alone)
OWNER_STREAMS = ("oh_owner_log",)                       # shop16 variant O only (written for oh="O" arms alone)
RAO_STREAMS = ("rao_log", "rao_track")                  # shop21 R only (written for the rao-flag arms alone)
RB_STREAMS = ("rb_log", "rb_track")                     # shop22 RB only (written for the rb-flag arms alone)
RR_STREAMS = ("rr_log", "rr_track")                     # shop25 RR only (written for the rr-flag arms alone)
B1_STREAMS = ("b1_log", "b1_track")                     # Round 28 B1 only (written for the b1-flag arms alone)
S26_STREAMS = ("s26_exits", "ao2_log", "k_log")         # shop26 Stage B only (written for the s26-flag arms alone)
LHF_STREAMS = ("lhf_exec",)                             # Round 29 LHF only: the executed action at every F-blind step
R30_STREAMS = ("dc_entries", "dc_exec")                 # Round 30 routes, both arms: visit entries, executed actions
DC_STREAMS = ("dc_log",)                                # Round 30 DC only: purchase, reroll, Retcon, diagnostic, gates
LD_STREAMS = ("ld_log",)                                # Round 31 LD only: LD and declined rows at candidate states
C26_STREAMS = ("c_acq", "c_sales", "c_removed", "c_entries", "c_shop", "c_opp", "c_visits", "c_packs")   # Stage C AO1C
R33_STREAMS = ("r33_log",)                              # Round 33 Step 1 shadow only (the r33sh-flag arm)
V3_STREAMS = ("mech",)                                  # v3.0 arms only: one mechanics row per game (scripts/v3_eval.py)
JO_STREAMS = ("joker_order",)                           # unit 6.4: arm V3 (the native route) only (joker_order_check.py)
STREAMS = ("events", "hand_events", "offers", *RECORDER_STREAMS, *AF_STREAMS, *AO_STREAMS, *LH_STREAMS, *SWAP_STREAMS,
           *OH_STREAMS, *OWNER_STREAMS, *RAO_STREAMS, *RB_STREAMS, *RR_STREAMS, *S26_STREAMS, *B1_STREAMS, *LHF_STREAMS,
           *R30_STREAMS, *DC_STREAMS, *LD_STREAMS, *C26_STREAMS, *R33_STREAMS, *V3_STREAMS, *JO_STREAMS)


def arm_streams(arm: str, flags: dict | None = None) -> tuple[str, ...]:
    """The streams one arm's games carry: the recorder's and AF's in every arm (shop06), AO's / LH's only in theirs, so
    every earlier arm's checkpoint lines and CSVs stay as they were. shop08: a `shop_swaps` agent's games
    also carry the agent-swap log, in every arm (flag-off agents' streams unchanged)."""
    import rust_scripted_shop as rss
    return (*RECORDER_STREAMS, *AF_STREAMS, *(AO_STREAMS if rss.ARMS[arm].get("ao") or rss.ARMS[arm].get("ao2") else ()),
            *(LH_STREAMS if rss.ARMS[arm].get("lh") else ()), *(SWAP_STREAMS if (flags or {}).get("shop_swaps") else ()),
            *(OH_STREAMS if rss.ARMS[arm].get("oh") else ()), *(OWNER_STREAMS if owner_arm(arm) else ()),
            *(RAO_STREAMS if rss.ARMS[arm].get("rao") else ()), *(RB_STREAMS if rss.ARMS[arm].get("rb") else ()),
            *(RR_STREAMS if rss.rr_arm(arm) else ()), *(S26_STREAMS if rss.ARMS[arm].get("s26") else ()),
            *(B1_STREAMS if rss.b1_arm(arm) else ()), *(LHF_STREAMS if rss.lhf_arm(arm) else ()),
            *(R30_STREAMS if (rss.dc_arm(arm) or rss.round30_admission() is not None) else ()),
            *(DC_STREAMS if rss.dc_arm(arm) else ()), *(LD_STREAMS if rss.ld_arm(arm) else ()),
            *(stage_c_streams(arm) if rss.stage_c_arm(arm) else ()),
            *(R33_STREAMS if rss.ARMS[arm].get("r33sh") else ()), *(V3_STREAMS if arm in rss.V3_ARMS else ()),
            *(JO_STREAMS if arm == "V3" else ()))


def stage_c_streams(arm: str) -> tuple[str, ...]:
    """shop26 Stage C: the recorder's streams (AO1C) or the scan's exit rows (AO1SC)."""
    import rust_scripted_shop as rss
    import shop26_stage_c as sc
    return sc.STREAMS[rss.ARMS[arm]["s26c"]]


def owner_arm(arm: str) -> bool:
    """shop16: an arm running OH variant O (its owner-test log is carried and written as oh_owner.csv)."""
    import rust_scripted_shop as rss
    v = rss.ARMS[arm].get("oh")
    return isinstance(v, str) and v == "O"


def training_run_dir(model_path: str, root: Path | None = None) -> Path:
    """The training run folder of a model path: the zip's folder, or its parent for a `ckpt/` milestone checkpoint."""
    p = Path(ROOT if root is None else root) / model_path
    return p.parent.parent if p.parent.name == "ckpt" else p.parent


def manifest_bound(model_path: str) -> bool:
    """shop10: True when the model's run folder is `<run>_sK` for a run of reevaluate.MANIFEST_BOUND_RUNS (shop10v)."""
    import re

    import reevaluate
    name = training_run_dir(model_path, Path("/")).name
    return any(re.fullmatch(rf"{re.escape(r)}_s[0-9]+", name) for r in reevaluate.MANIFEST_BOUND_RUNS)


def manifest_obs_version(model_path: str, root: Path | None = None) -> str:
    """The obs version the training manifest beside the model records: `args.obs_version` (v1 by absence, as the trainer
    writes it) and `engine.obs_version` (native provenance, v1 by absence) must agree, in the first launch and in every
    recovery entry; a missing or unreadable manifest refuses (SystemExit)."""
    mp = training_run_dir(model_path, root) / "manifest.json"
    if not mp.exists():
        raise SystemExit(f"{model_path}: no training manifest {mp} (shop10: a shop10v identity is bound to it)")
    try:
        m = json.loads(mp.read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise SystemExit(f"{model_path}: training manifest {mp} unreadable ({e})") from None
    seen = set()
    for i, entry in enumerate([m, *(m.get("recoveries") or [])]):
        a = (entry.get("args") or {}).get("obs_version", "v1")
        e = (entry.get("engine") or {}).get("obs_version", "v1")
        if a != e:
            raise SystemExit(f"{model_path}: training manifest {'launch' if i == 0 else f'recovery {i}'} records "
                             f"args.obs_version {a!r} but engine.obs_version {e!r}")
        seen.add(a)
    if len(seen) != 1:
        raise SystemExit(f"{model_path}: training manifest records several obs versions {sorted(seen)}")
    return seen.pop()


def check_trained_version(model_path: str, root: Path | None = None) -> None:
    """shop10 (plan section 3, Registry): for a manifest-bound run, the registry's trained version must exist and equal
    the training manifest's obs_version; otherwise SystemExit. Other models: nothing is read."""
    if not manifest_bound(model_path):
        return
    import reevaluate
    want = reevaluate.TRAINED_OBS_VERSION.get(model_path)
    if want is None:
        raise SystemExit(f"{model_path}: no trained_obs_version registered (reevaluate.TRAINED_OBS_VERSION)")
    got = manifest_obs_version(model_path, root)
    if got != want:
        raise SystemExit(f"{model_path}: the registry says trained on obs {want} but the training manifest says {got}")


def identity(model_path: str, flags: dict, arm: str = "A", trained: str | None = None, route: str = "python",
             joker_order: bool = True) -> dict:
    """What a cached game depends on besides the seed and the thresholds: the model file's sha256, the engine (wheel
    and hash) and the evaluate.make_env flags; for an arm with pack rules (shop04's AS) also the rules' version and
    configuration (shop04 plan R4). A checkpoint line is reused only when it matches (Sol r2 finding 3). shop10: a
    shop10v model is refused unless its registry entry agrees with its training manifest (`check_trained_version`);
    nothing is added to the identity. v3.0 (`trained`, scripts/v3_eval.py): the trained obs version read from the
    model's training manifest, for models outside reevaluate's registry. Unit 6.3 (`route="native"`, v3_eval's arm V3;
    adapter_design.md section 4): the engine is the native module's block (`native_eval.engine_block`), the bell guard
    the crate's `BELL_GUARD_VERSION`, and `code` pins the native scoring modules. Unit 6.4 (native route): the
    joker-order check's setting and configuration (`joker_order`, on or off) and the mechanics row's version (`mech`,
    the Ceremonial Dagger field)."""
    import hashlib

    check_trained_version(model_path)
    import rust_scripted_shop as rss
    native = route == "native"
    if native:
        import native_eval as ne
        engine = ne.engine_block()
    else:
        from balatro_wrappers import engine_provenance
        eng = engine_provenance()
        engine = {k: eng[k] for k in ("version", "wheel", "wheel_sha256")}
    out = {"model_sha256": hashlib.sha256((ROOT / model_path).read_bytes()).hexdigest(),
           "engine": engine, "flags": dict(sorted(flags.items()))}
    if rss.ARMS[arm].get("pack_rules"):
        import spectral_layer as sl
        out["pack_rules"] = sl.RULES_CONFIG
    if native:                                                          # the crate's guard (table::wrapper_mask)
        import balatro_native as bn
        out["bell_guard"] = int(bn.BELL_GUARD_VERSION)
        out["code"] = ne.code_pins()
        import joker_order_check as joc
        import v3_eval as ve
        out["joker_order"] = {"on": bool(joker_order), **joc.config()}
        out["mech"] = {"version": ve.MECH_VERSION}
    else:
        import balatro_wrappers as bw
        out["bell_guard"] = bw.BELL_GUARD_VERSION if bw.BELL_GUARD else 0     # shop05 crash guard, every arm
    if rss.ARMS[arm].get("search"):
        import shop_search_rule as sr
        out["search"] = {"form": rss.ARMS[arm]["search"], **sr.CONFIG}
    if rss.ARMS[arm].get("af"):
        import fading_ban_rule as fbr
        out["af"] = fbr.CONFIG
    import blind_recorder as br
    out["recorder"] = br.CONFIG                                          # shop06 G1, every arm
    if rss.ARMS[arm].get("ao"):                                          # shop07 AO: rule version and value table
        import joker_order_rule as jor
        out["ao"] = jor.config(rss.ARMS[arm].get("ao_antes", jor.ANTES))   # shop26 Stage C: AO1's scope by flag
    if rss.ARMS[arm].get("lh"):                                          # shop07 LH: the full lookahead configuration
        out["lh"] = rss.lh_config(arm)                                   # shop20: a variant arm carries its own
    if rss.lhf_arm(arm):                                                 # Round 29 LHF: its block + the module hash
        import lhf_rule
        out["lhf"] = lhf_rule.config(*rss.ARMS[arm]["lh_var"][:2])
    if rss.dc_arm(arm):                                                  # Round 30 DC: its block + the module hash
        import dc_rule
        out["dc"] = dc_rule.config()
    if rss.ld_arm(arm):                                                  # Round 31 LD: its block + the module hash
        import ld_rule
        out["ld"] = ld_rule.config(rss.ARMS[arm]["ld"])
    if rss.ARMS[arm].get("aov"):                                         # shop19 AOV (flag on only)
        import voucher_rule as vr
        out["aov"] = vr.CONFIG
    if rss.ARMS[arm].get("lh_kind"):                                     # shop18 LHK (flag on only)
        out["lh_kind"] = rss.LHK_CONFIG
    if rss.ARMS[arm].get("lh_shadow"):                                   # shop18 AOS (flag on only)
        out["lh_shadow"] = rss.LHS_CONFIG
    if flags.get("shop_swaps"):                                         # shop08: the agent swap rule (flag on only)
        import shop_swap_rule as ssr
        out["swaps"] = ssr.CONFIG
    if flags.get("obs_version", "v1") != "v1":                          # shop09: versions and digest, v2 identities only
        import public_view as pv
        import reevaluate
        trained = trained or reevaluate.TRAINED_OBS_VERSION.get(model_path)
        if trained is None:
            raise SystemExit(f"{model_path}: no trained_obs_version registered (reevaluate.TRAINED_OBS_VERSION)")
        out["obs"] = {"eval_obs_version": flags["obs_version"], "trained_obs_version": trained,
                      "v2_digest": pv.digest(), "exposure": flags["obs_version"] == "v2"}   # run_job's readout
    if rss.ARMS[arm].get("oh"):                                          # shop14 OH: lists, guards, sale rank
        import owner_habits_rule as ohr
        out["oh"] = ohr.config(rss.ARMS[arm]["oh"])                     # shop15: the variant's config (True = OH's)
    if rss.ARMS[arm].get("rao"):                                         # shop21 R: margin, z, samples, reserve, classes
        import replacement_rule as rao
        out["rao"] = rao.config()
    if rss.ARMS[arm].get("rb"):                                          # shop22 RB: R's config + the boss-rule table
        import replacement_rule as rao
        out["rb"] = rao.rb_config()
    if rss.rr_arm(arm):                                                  # shop25 RR: R's config + RR's constants
        import replacement_rule as rao
        out["rr"] = rao.rr_config()
    if rss.ARMS[arm].get("rr78"):                                        # Round 27 RR78: RR's block + its scope
        import replacement_rule as rao
        out["rr78"] = rao.rr78_config()
    if rss.b1_arm(arm):                                                  # Round 28 B1: RR78's block + B1's constants
        import replacement_rule as rao
        out["b1"] = rao.b1_config()
    if rss.ARMS[arm].get("s26"):                                         # shop26: recorder, AO2 and K configs
        import copier_trade_rule as kr
        import joker_order_rule as jor
        import shop26_stage_b as s26
        out["s26"] = {"recorder": s26.config(), **({"ao2": jor.config_v2()} if rss.ARMS[arm].get("ao2") else {}),
                      **({"k": kr.config(rss.ARMS[arm]["k"], rss.ARMS[arm]["kfam"])} if rss.ARMS[arm].get("k") else {}),
                      "thresholds": asdict(rss.ARM_THRESHOLDS[arm] if rss.ARMS[arm]["scripted"] else rss.THRESHOLDS),
                      "code": s26.code_pins(), "deps": s26.dep_versions()}        # Sol r2 M1: bound to the expectation
    if rss.stage_c_arm(arm):                                            # shop26 Stage C: recorder or scan, code pins
        import shop26_stage_b as s26
        import shop26_stage_c as sc
        out["s26c"] = {"config": sc.config(rss.ARMS[arm]["s26c"]), "thresholds": asdict(rss.THRESHOLDS),
                       "code": sc.code_pins(), "deps": s26.dep_versions()}
    return out


def route_records() -> dict[str, bool]:
    """What the active production route records per game: hand-event steps on Round 29, 30, 31 and 32 routes; the
    per-step (step, action, state hash) trace on Round 31's route P (plan sections 3 F6 and 7) and Round 32's route S;
    the post-reset hash on route S (round32_plan.md 3.2)."""
    import rust_scripted_shop as rss
    r31 = rss.round31_admission() is not None
    r32 = rss.round32_admission() is not None
    out = {"steps": rss.round29_admission() is not None or rss.round30_admission() is not None or r31 or r32,
           "trace": r31 or r32}
    if r32:                                              # the Round 29-31 routes keep their two-key shape
        out["reset_hash"] = True
    return out


def round32_line_failures(path, d: dict, capture: bool, capture_dir) -> list[str]:
    """Round 32 resume: a cached line counts only with its post-reset hash, the same capture flag, and (capture on)
    every capture part on disk with the sha256 the line binds."""
    import hashlib
    where = f"{path}: deal {d['row']['seed']}"
    r32 = d.get("round32")
    if not isinstance(d.get("reset_hash"), str) or not isinstance(r32, dict):
        return [f"{where} cached without its post-reset hash or Round 32 block"]
    if bool(r32.get("capture")) != bool(capture):
        return [f"{where} cached with capture {bool(r32.get('capture'))}, this run has capture {bool(capture)}"]
    if capture:
        parts = r32.get("parts") or {}
        if not {"records", "public", "hidden"} <= set(parts):
            return [f"{where} cached without its capture parts"]
        for part, meta in parts.items():
            f = Path(capture_dir) / meta["file"]
            if not f.exists() or hashlib.sha256(f.read_bytes()).hexdigest() != meta["sha256"]:
                return [f"{where}: capture part {f} missing or not the bytes the line binds"]
    return []


def refuse_scripted_policy(arm: str, model, where: str) -> None:
    """A V3_ARMS arm plays the network's greedy choice everywhere but AO1 (v3 build plan A7): a policy whose
    deterministic prediction applies a sell rule (`shop_head.ShopHeadPolicy.sell_rule`) is refused before any game is
    played or any cached row is used. Historical arms keep their sell-rule copies."""
    import rust_scripted_shop as rss
    if arm not in rss.V3_ARMS:
        return
    rule = getattr(model.policy, "sell_rule", None)
    if rule is not None:
        raise SystemExit(f"{where}: arm {arm} plays the network's own choices; this policy has sell_rule {rule!r}")


def run_job(job: tuple, ckpt: str | None = None, tag: str = "", offer_log: bool = False, capture: bool = False,
            capture_dir: str | None = None, source: dict | None = None) -> dict:
    """One (agent, arm) over a seed range, in order, on a fresh env. With `ckpt`, each finished game is appended to
    <ckpt>/<agent>_<arm><tag>.jsonl and a restarted job skips the seeds already there (each game is seeded by its own
    seed, so a resumed job gives the same rows). Round 32 (route S only): `capture` writes each game's capture parts
    under `capture_dir` (default <ckpt>/../capture) before its line; the line carries the post-reset hash and a
    `round32` block (the capture flag and each part's file and sha256). v3.0 (scripts/v3_eval.py): `source` gives the
    copy's model path, make_env flags and trained obs version (from its training manifest) instead of reevaluate.ROWS;
    a V3_ARMS game also carries its `mech` row (v3_eval.MechanicsWrapper). Unit 6.3: `source["route"] == "native"`
    plays on the native face (`native_eval.make_env`); arm V3 is scored on that route only, the route scores arm V3 on
    obs v3 only, and every other arm keeps the Python route (closed rounds). Unit 6.4: on the native route the
    joker-order check runs unless `source["joker_order"]` is False; its rows are the `joker_order` stream."""
    agent, arm, n_seeds, offset, th = job
    route = (source or {}).get("route", "python")
    if (route == "native") != (arm == "V3"):
        raise SystemExit(f"{agent} {arm}: route {route!r}; arm V3 is scored on the native route only and the native "
                         f"route scores arm V3 only (adapter_design.md section 4)")
    deals = list(offset) if isinstance(offset, (list, tuple)) else list(range(offset, offset + n_seeds))   # shop26 lists
    import rust_scripted_shop as rss
    if capture and rss.round32_admission() is None:
        raise SystemExit(f"{agent} {arm}: the Round 32 capture runs on route S only")
    from sb3_contrib import MaskablePPO
    if source is None:
        model_path, flags = agent_row(agent)
        ident = identity(model_path, flags, arm)
    else:
        model_path, flags = source["model"], dict(source["flags"])
        if route == "native" and flags.get("obs_version") != "v3":
            raise SystemExit(f"{agent} {arm}: the native route scores obs v3 copies only (obs "
                             f"{flags.get('obs_version', 'v1')}: its exposure counters are Python-route code)")
        ident = identity(model_path, flags, arm, trained=source["trained_obs_version"], route=route,
                         joker_order=route == "native" and bool(source.get("joker_order", True)))
    strict = bool(rss.ARMS[arm].get("s26") or rss.stage_c_arm(arm))   # shop26 Stage B and C: fail-closed cache
    if rss.ARMS[arm].get("rao") or rss.ARMS[arm].get("r33sh"):   # shop21: R plays (Round 33: or decides) only its
                                                                    # frozen config (tests may change it)
        import replacement_rule as rao
        if rao.ACTIVE != rao.CONFIG:
            raise SystemExit(f"{agent} {arm}: replacement_rule.ACTIVE {rao.ACTIVE} is not the frozen CONFIG")
    if rss.ARMS[arm].get("rb"):                         # shop22: RB plays only its frozen config, builder on
        import replacement_rule as rao
        if rao.ACTIVE != rao.CONFIG or rao.RB_BUILDER is not True:
            raise SystemExit(f"{agent} {arm}: replacement_rule.ACTIVE {rao.ACTIVE} / RB_BUILDER {rao.RB_BUILDER} is "
                             f"not the frozen RB")
    if rss.rr_arm(arm):                                 # shop25: RR plays only its frozen configs (test 1 changes them)
        import replacement_rule as rao
        if rao.ACTIVE != rao.CONFIG or rao.RR_ACTIVE != rao.RR_CONFIG:
            raise SystemExit(f"{agent} {arm}: replacement_rule.ACTIVE {rao.ACTIVE} / RR_ACTIVE {rao.RR_ACTIVE} is not "
                             f"the frozen RR")
    if rss.b1_arm(arm):                                 # Round 28: B1 plays only its frozen config
        import replacement_rule as rao
        if rao.B1_ACTIVE != rao.B1_CONFIG:
            raise SystemExit(f"{agent} {arm}: replacement_rule.B1_ACTIVE {rao.B1_ACTIVE} is not the frozen B1")
    for seed in deals:                                  # Round 30 r1 finding 8: every deal admitted before any cached
        rss.admit_deal(seed, arm, agent)                # row is accepted or the engine resets one
    import obs_version as ov
    v2 = flags.get("obs_version", "v1") != "v1"
    if rss.ARMS[arm].get("lh") == 2 and not v2:         # shop09 plan 3: LH v2 runs on obs v2 only (shop11: by flag)
        raise SystemExit(f"{agent}: arm {arm} needs an obs v2 agent (+ov2)")
    if v2 or ov.has_ov2(agent):                         # shop09: the name must match the provenance (obs_version.py)
        ov.name_matches_provenance(agent, ident)
    done: dict[int, dict] = {}
    path = None
    rec_route = route_records()                          # Round 29 / 30 / 31 routes: hand events carry their step
    r29_steps = rec_route["steps"]                       # (Round 29 section 5, Round 30 5.3); Round 31: the trace too
    r32 = rec_route.get("reset_hash", False)                      # Round 32 route S: post-reset hash, capture flag, parts
    if capture and capture_dir is None:
        if not ckpt:
            raise SystemExit(f"{agent} {arm}: the Round 32 capture needs --ckpt or a capture directory")
        capture_dir = str(Path(ckpt).parent / "capture")
    if ckpt:
        path = Path(ckpt) / f"{agent}_{arm}{tag}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            for i, line in enumerate(open(path)):
                if line.strip():
                    try:
                        d = json.loads(line)
                    except json.JSONDecodeError as e:          # Fable r5: a line cut by a kill
                        raise SystemExit(f"{path} line {i + 1} is not a whole JSON line ({e}); the cell cannot be "
                                         f"resumed: restart the whole --out from its deal list into a new --out")
                    if d.get("thresholds") == th and d.get("identity") == ident:
                        if strict and d["row"]["seed"] in done:      # Sol r2 M1: one line per deal
                            raise SystemExit(f"{path}: deal {d['row']['seed']} cached twice; use a new --out")
                        if strict and not all(isinstance(d.get(k), list)
                                                                for k in ("events", "hand_events")):
                            raise SystemExit(f"{path}: deal {d['row']['seed']} cached without its event streams")
                        if rec_route["trace"] and not isinstance(d.get("trace"), list):
                            raise SystemExit(f"{path}: deal {d['row']['seed']} cached without its step trace; use a "
                                             f"new --out")
                        if r32 and (bad := round32_line_failures(path, d, capture, capture_dir)):
                            raise SystemExit(f"{bad[0]}; Round 32 resumes only under the same capture flag; use a "
                                             f"new --out")
                        if offer_log and "offers" not in d:
                            raise SystemExit(f"{path}: cached games without the offer log; use a new --out")
                        if any(k not in d for k in arm_streams(arm, flags)):
                            raise SystemExit(f"{path}: cached games without the recorder streams; use a new --out")
                        if r29_steps and (bad := round29_hand_step_failures(f"{path} deal {d['row']['seed']}", d)):
                            raise SystemExit(f"{bad[0]}; a Round 29 route records every hand event's step; use a new "
                                             f"--out")
                        done[d["row"]["seed"]] = d
                    elif d.get("thresholds") == th or strict:    # shop26: every line must match
                        raise SystemExit(f"{path}: cached games from another model, engine, flags or thresholds; use a new --out")
    side_dir = None if not ckpt else Path(ckpt).parent / "side" / f"{agent}_{arm}"   # shop26 snapshots and labels
    if strict and done:                                  # shop26: a game counts only with its rows and side record
        stray = sorted(set(done) - set(deals))
        if stray:
            raise SystemExit(f"{path}: cached games {stray[:5]} outside this cell's deal list; use a new --out")
        for sd in [x for x, g in done.items() if g["row"].get("s26_exits_n", 0) or g["row"].get("k_labels", 0)]:
            f = None if side_dir is None else side_dir / f"{sd}.json.gz"
            if f is None or not f.exists():                # Sol r3 1: fail closed, never a second line for the deal
                raise SystemExit(f"{path}: deal {sd} is cached but its side record {f} is missing; use a new --out")
            import gzip
            try:                                          # Sol r2 M1: readable, this deal and arm, one snapshot per row
                side = json.loads(gzip.open(f, "rt").read())
            except (OSError, EOFError, ValueError) as e:
                raise SystemExit(f"{f}: unreadable side record ({e}); use a new --out")
            if not (isinstance(side, dict) and isinstance(side.get("snapshots"), list)
                    and isinstance(side.get("labels"), list)):
                raise SystemExit(f"{f}: malformed side record; use a new --out")
            if (side.get("deal"), side.get("arm"), len(side.get("snapshots", [])), len(side.get("labels", []))) != \
                    (sd, arm, done[sd]["row"]["s26_exits_n"], done[sd]["row"].get("k_labels", 0)):
                raise SystemExit(f"{f}: side record does not match the cached game (deal, arm, snapshot or label count)")
    model = MaskablePPO.load(str(ROOT / model_path), device="cpu")
    refuse_scripted_policy(arm, model, f"{agent} {arm} {model_path}")
    if route == "native":
        import native_eval as ne
        base_env = ne.make_env(**flags)
    else:
        from evaluate import make_env
        base_env = make_env(**flags)
    exposure = None
    if flags.get("obs_version") == "v2":                 # shop09: exposure counters and the shadow v1 (descriptive;
        from obs_exposure import ExposureWrapper        # defined on obs v2 only, so v3 copies play without it)
        base_env = exposure = ExposureWrapper(base_env)
    env, rec, mech, jo = reader_stack(base_env, f"rust_shop_panel {agent} {arm}", arm,
                                      joker_order=route == "native" and bool(source.get("joker_order", True)))
    env.record_step = r29_steps                          # Round 29 (plan section 5): hand events carry their step
    r30 = "dc_exec" in arm_streams(arm, flags)           # Round 30 routes: the executed-action stream (plan 3.6)
    ctrl = rss.ShopController(arm, rss.Thresholds(**th), agent=agent)
    rows, events, hand_events, offers = [], [], [], []
    extra: dict[str, list] = {k: [] for k in arm_streams(arm, flags)}
    t0 = time.perf_counter()
    seconds = sum(d.get("seconds", 0.0) for d in done.values())
    for seed in deals:
        if seed in done:
            rows.append(done[seed]["row"])
            events += done[seed]["events"]
            hand_events += done[seed].get("hand_events", [])
            offers += done[seed].get("offers", [])
            for k in extra:
                extra[k] += done[seed][k]                 # present: checked when the cache was read
            continue
        t1, ev = time.perf_counter(), []
        of = [] if offer_log else None
        env.events = []
        env.exec_log = [] if r30 else None
        tr = [] if rec_route["trace"] else None
        rh = [] if r32 else None
        cap = None
        if capture:                                       # Round 32: the capture (reads only; round32_capture.py)
            import round32_capture as rcap
            cp = rcap.copy_of(agent)
            cap = rcap.Capture(cp, seed, rcap.anchors_for(cp, seed))
        row = rss.play_seed(env, model, ctrl, seed, ev, offer_log=of, trace=tr, capture=cap, reset_hash=rh)
        r32_block = None
        if r32:
            parts = {} if cap is None else rcap.write_parts(capture_dir, agent, seed, cap.finish())   # before the line
            r32_block = {"capture": bool(capture), "parts": parts}
        if r30:
            row["dc_exec"] = env.exec_log
        side = row.pop("s26_side", None)
        if side_dir is not None and side is not None and (side["snapshots"] or side["labels"]):   # written before the line
            import gzip
            side_dir.mkdir(parents=True, exist_ok=True)
            tmp = side_dir / f".{seed}.json.gz.tmp"
            with gzip.open(tmp, "wt") as f:
                json.dump(side, f)
            os.replace(tmp, side_dir / f"{seed}.json.gz")
        if exposure is not None:
            row.update(exposure.game_fields())
        if mech is not None:
            row["mech"] = [mech.game_row(seed)]
        if "joker_order" in extra:                       # unit 6.4 (arm V3): empty with the check off
            row["joker_order"] = [] if jo is None else list(jo.rows)
        got = {**rec.streams(), **{k: row.pop(k, []) for k in arm_streams(arm, flags) if k not in RECORDER_STREAMS}}
        rows.append(row)
        events += ev
        hand_events += env.events
        offers += of or []
        for k in extra:
            extra[k] += got[k]
        if path is not None:
            with open(path, "a") as f:
                f.write(json.dumps({"thresholds": th, "identity": ident, "row": rows[-1], "events": ev, "hand_events": env.events,
                                    **({"offers": of} if offer_log else {}), **({"trace": tr} if tr is not None else {}),
                                    **({"reset_hash": rh[0], "round32": r32_block} if r32 else {}),
                                    **got, "seconds": time.perf_counter() - t1}) + "\n")
    return {"agent": agent, "arm": arm, "model": model_path, "identity": ident, "rows": rows, "events": events, "hand_events": hand_events,
            "offers": offers, "offer_log": offer_log,
            **{k: [] for k in (*AO_STREAMS, *LH_STREAMS)}, **extra, "seconds": seconds + time.perf_counter() - t0}


def reader_stack(base_env: gym.Env, source: str, arm: str, joker_order: bool = False) -> tuple:
    """run_job's readers over a base env: `HandEventWrapper(MechanicsWrapper(BlindRecorder(JokerOrderRecorder(
    CrashCaptureWrapper(base_env)))))`, with the mechanics wrapper for V3_ARMS only and the joker-order recorder (unit
    6.4) only with `joker_order`. Returns (env, recorder, mechanics or None, joker-order recorder or None)."""
    import rust_scripted_shop as rss
    from blind_recorder import BlindRecorder
    from crash_capture import CrashCaptureWrapper
    inner = CrashCaptureWrapper(base_env, source=source)
    jo = None
    if joker_order:
        import joker_order_check as joc
        inner = jo = joc.JokerOrderRecorder(inner)
    rec = BlindRecorder(inner)
    mech = None
    if arm in rss.V3_ARMS:                               # v3.0: mechanics counts and end flags per game
        from v3_eval import MechanicsWrapper
        mech = MechanicsWrapper(rec)
    return HandEventWrapper(rec if mech is None else mech), rec, mech, jo


def _run_job_ckpt(args: tuple) -> dict:
    return run_job(*args)


def chunk_jobs(jobs: list[tuple], chunks: int) -> list[tuple[tuple, str]]:
    """(job, tag) pairs: each job split into `chunks` contiguous seed ranges (larger first); chunks=1 keeps it whole."""
    out = []
    for agent, arm, n, offset, th in jobs:
        k = max(1, min(chunks, n))
        if k == 1:
            out.append(((agent, arm, n, offset, th), ""))
            continue
        start = 0
        for c in range(k):
            size = n // k + (1 if c < n % k else 0)
            if isinstance(offset, (list, tuple)):            # shop26: an explicit deal list, split in order
                out.append(((agent, arm, size, tuple(offset[start:start + size]), th), f"_part{c}of{k}"))
            else:
                out.append(((agent, arm, size, offset + start, th), f"_part{c}of{k}"))
            start += size
    return out


def merge_chunks(results: list[dict]) -> list[dict]:
    merged: dict[tuple[str, str], dict] = {}
    for r in results:
        key = (r["agent"], r["arm"])
        if key not in merged:
            merged[key] = {**r, "rows": list(r["rows"]), **{k: list(r.get(k, [])) for k in STREAMS if k in r or k not in (*SWAP_STREAMS, *OH_STREAMS, *OWNER_STREAMS, *RAO_STREAMS, *RB_STREAMS, *RR_STREAMS, *S26_STREAMS, *B1_STREAMS, *LHF_STREAMS, *R30_STREAMS, *DC_STREAMS, *C26_STREAMS, *R33_STREAMS, *V3_STREAMS, *JO_STREAMS)}}
        else:
            m = merged[key]
            if m.get("identity") != r.get("identity"):
                raise SystemExit(f"{key}: chunks played by different models, engines or flags")
            m["rows"] += r["rows"]
            for k in STREAMS:                            # every stream, so a later chunk's rows never vanish
                if k in m:                               # (swap_log only for shop_swaps agents: flag-off results unchanged)
                    m[k] += r.get(k, [])
            m["seconds"] += r["seconds"]
    for m in merged.values():
        order = {x["seed"]: i for i, x in enumerate(sorted(m["rows"], key=lambda x: x["seed"]))}
        m["rows"].sort(key=lambda x: x["seed"])
        for k in (s for s in STREAMS if s in m):         # stable: a game's rows keep their order
            m[k].sort(key=lambda e: order.get(e["seed"], 0))
    return list(merged.values())


def summarize(res: dict) -> dict:
    import joker_order_rule as jor
    import owner_habits_rule as ohr
    import rust_scripted_shop as rss
    rows = res["rows"]
    b = np.array([r["blinds"] for r in rows])
    visits = [v for r in rows for v in r["visits"]]
    nv = max(1, len(visits))
    tot = lambda k: sum(v[k] for v in visits)  # noqa: E731
    ante = Counter(r["ante"] for r in rows)
    hand = Counter((e["action"], e["key"]) for e in res.get("hand_events", []))
    ao, lh = rss.ARMS[res["arm"]].get("ao"), rss.ARMS[res["arm"]].get("lh")   # shop11: AO / LH fields by flag
    oh = rss.ARMS[res["arm"]].get("oh")                                     # shop14: OH fields by flag
    return {
        "agent": res["agent"], "arm": res["arm"], "n": len(rows), "mean_blinds": float(b.mean()),
        "blinds_ci95": 1.96 * float(b.std(ddof=1)) / math.sqrt(len(b)) if len(b) > 1 else 0.0,
        "wins": int(sum(r["won"] for r in rows)), "mean_steps": float(np.mean([r["steps"] for r in rows])),
        "visits": len(visits), "joker_buys_per_visit": tot("joker_buys") / nv, "rerolls_per_visit": tot("rerolls") / nv,
        "dollars_at_entry": float(np.mean([v["dollars_in"] for v in visits])) if visits else 0.0,
        "interest_per_round": float(np.mean([int(x) for r in rows for x in r["interest"].split()] or [0])),
        "ante_hist": dict(sorted(ante.items())), "masked_taken": sum(r["masked_taken"] for r in rows),
        "dead_ends": sum(r["dead_end"] for r in rows),
        "hand_phase_events": {f"{a} {k}": c for (a, k), c in sorted(hand.items())},
        "blind_rows": len(res.get("blinds", [])), "hand_rows": len(res.get("hands", [])),
        **({f"af_{k}": sum(r.get(f"af_{k}", 0) for r in rows) for k in ("removed", "changed", "step_asides", "dead_ends",
                                                                     "prior_sales", "invariant_violations")}
           if res["arm"] == "AF" else {}),
        **({"af_games_changed": sum(1 for r in rows if r.get("af_changed", 0) > 0)} if res["arm"] == "AF" else {}),
        **({f"ao_{k}": sum(r.get(f"ao_{k}", 0) for r in rows) for k in jor.Tracker.COLUMNS}
           if ao else {}),
        **({"ao_games_changed": sum(1 for r in rows if r.get("ao_changing_firings", 0) > 0),
            "truncated": sum(1 for g in res.get("game_end", []) if g.get("outcome") == "truncated")}
           if ao or lh or oh else {}),
        **({f"oh_{k}": sum(r.get(f"oh_{k}", 0) for r in rows) for k in ohr.Tracker.columns_of(oh)} if oh else {}),
        **({"oh_games_changed": sum(1 for r in rows if r.get("oh_changed_firings", 0) > 0)} if oh else {}),
        **({f"lh_{k}": sum(r.get(f"lh_{k}", 0) for r in rows) for k in ("decisions", "replaced", "changed", "face_down")}
           if lh else {}),
        **({"lh_stepped_aside": sum(r.get("lh_stepped_aside", 0) for r in rows)} if lh == 2 else {}),
        **({f"lhk_{k}": sum(r.get(f"lhk_{k}", 0) for r in rows) for k in rss.LHK_COUNTERS}
           if rss.ARMS[res["arm"]].get("lh_kind") else {}),                 # shop18 LHK only
        **({f"lhs_{k}": sum(r.get(f"lhs_{k}", 0) for r in rows) for k in rss.LHS_COUNTERS}
           if rss.ARMS[res["arm"]].get("lh_shadow") else {}),               # shop18 AOS only
        **({k: sum(r.get(k, 0) for r in rows) for k in ("aov_redeems", "aov_missed")}
           if rss.ARMS[res["arm"]].get("aov") else {}),                     # shop19 AOV only
        **({**{f"rao_{k}": sum(r.get(f"rao_{k}", 0) for r in rows) for k in ("firings", "swaps", "steps", "current_fails",
                                                                               "preflight_fail", "scorer_fail")},
            "rao_games_swapped": sum(1 for r in rows if r.get("rao_swaps", 0) > 0)}
           if rss.ARMS[res["arm"]].get("rao") else {}),                     # shop21 R only
        **({**{f"rb_{k}": sum(r.get(f"rb_{k}", 0) for r in rows) for k in ("firings", "swaps", "steps", "divergent",
                                                                             "tainted", "boss_changed", "current_fail",
                                                                             "shadow_current_fail", "preflight_fail",
                                                                             "scorer_fail", "shadow_scorer_fail")},
            "rb_games_swapped": sum(1 for r in rows if r.get("rb_swaps", 0) > 0),
            "rb_games_divergent": sum(1 for r in rows if r.get("rb_divergent", 0) > 0)}
           if rss.ARMS[res["arm"]].get("rb") else {}),                      # shop22 RB only
        **({**{f"rr_{k}": sum(r.get(f"rr_{k}", 0) for r in rows) for k in ("firings", "evaluations", "rerolls", "spend",
                                                                             "swaps", "swaps_k0", "swaps_rr", "steps",
                                                                             "current_fails", "preflight_fail",
                                                                             "scorer_fail")},
            "rr_games_rerolled": sum(1 for r in rows if r.get("rr_rerolls", 0) > 0),
            "rr_games_rr_swap": sum(1 for r in rows if r.get("rr_swaps_rr", 0) > 0)}
           if rss.rr_arm(res["arm"]) else {}),                              # shop25 RR, Round 27 RR78
        **{f"score_{k}": sum(r.get(f"score_{k}", 0) for r in rows) for k in rss.SCORE_CHECK},
        **({k: sum(r.get(k, 0) for r in rows) for k in ("exposure_decisions", "exposure_conditions", "exposure_diff_any",
                                                        "exposure_diff_core")}
           if rows and "exposure_decisions" in rows[0] else {}),          # shop09 obs v2 agents only
    }


def _write_csv(path: Path, rows: list[dict], columns: tuple = ()) -> None:
    """Always (re)writes the file: an empty stream gives a header-only file, so no earlier recording's rows survive
    (Sol r2 finding 4). Recorded streams are `<name>.csv.gz` (raw_files.write_csv_gz; data_csv_gz): the bytes the
    plain writer wrote, gzipped; a plain name is refused."""
    from raw_files import write_csv_gz
    write_csv_gz(path, rows, columns)


def baseline_folder(out: Path, agent: str, arm: str, ownshop: str = "+ownshop") -> Path:
    """The shop_baseline folder of one (agent, arm): `<agent><ownshop>` for arm A, `<agent>+shop<arm>` otherwise."""
    return out / "shop_baseline" / (f"{agent}{ownshop}" if arm == "A" else f"{agent}+shop{arm}")


def record(results: list[dict], th: dict, entry: str, out: Path | None = None, ownshop: str = "+ownshop",
           overwrite: bool = False, export_a: bool = False) -> Path:
    """Arms other than A as rows <agent>+shop<arm> in data/jackdaw_<version>/ (eval_summary, eval_histogram, per_seed,
    merged by agent as reevaluate.py merges); every arm's events (shop phases and hand phase), the recorder's streams
    and AF's logs under shop_baseline/. An existing shop_baseline folder is refused unless `overwrite` (shop06 plan
    step 1: recording must not overwrite evidence); every folder is checked before anything is written."""
    import reevaluate
    from balatro_wrappers import engine_label
    import rust_scripted_shop as rss
    peek = sorted({r["arm"] for r in results if (rss.ARMS[r["arm"]].get("lh_var") or (0, 0, 0, False))[3]})
    if peek:                                             # shop20: the peek arms are diagnostics, never recorded rows
        raise SystemExit(f"{peek}: peek arms are diagnostics and are never recorded")
    out = out or reevaluate.data_dir()
    import obs_version as ov
    bad = [r["agent"] for r in results if export_a and r["arm"] == "A" and not ov.has_ov2(r["agent"])]
    if bad:                                              # shop09: only +ov2 agents export arm A (never a v1 plain row);
        raise SystemExit(f"{bad}: --export-arm-a is for +ov2 agents only")   # checked before anything is written
    out.mkdir(parents=True, exist_ok=True)
    taken = [str(f) for r in results if (f := baseline_folder(out, r["agent"], r["arm"], ownshop)).exists()]
    if taken and not overwrite:
        raise SystemExit("refusing to overwrite recorded evidence (use a new --ownshop-name, or --overwrite): " + ", ".join(taken))
    summary, hist, per_seed = [], [], []
    for r in results:
        agent = r["agent"] if r["arm"] == "A" else f"{r['agent']}+shop{r['arm']}"
        d = baseline_folder(out, r["agent"], r["arm"], ownshop)
        d.mkdir(parents=True, exist_ok=True)
        runs = [{k: v for k, v in x.items() if k != "visits"} for x in r["rows"]]
        visits = [{"seed": x["seed"], **v} for x in r["rows"] for v in x["visits"]]
        import blind_recorder as br
        for name, rows, cols in (("events.csv.gz", r["events"], EVENT_COLUMNS), ("hand_events.csv.gz", r["hand_events"], HAND_EVENT_COLUMNS),
                                 ("runs.csv.gz", runs, ()), ("visits.csv.gz", visits, ("seed",)),
                                 ("blinds.csv.gz", r["blinds"], br.BLIND_COLUMNS), ("hands.csv.gz", r["hands"], br.HAND_COLUMNS),
                                 ("game_end.csv.gz", r["game_end"], br.GAME_END_COLUMNS),
                                 ("af_changes.csv.gz", r["af_changes"], AF_CHANGE_COLUMNS),
                                 ("af_sales.csv.gz", r["af_sales"], AF_SALE_COLUMNS)):
            _write_csv(d / name, rows, cols)
        import rust_scripted_shop as rss                 # shop11: both logs keyed on the arm's flags (LH2AO writes both)
        if rss.ARMS[r["arm"]].get("ao"):                 # shop07: AO's firing log, AO arms only
            import joker_order_rule as jor
            _write_csv(d / "ao_firings.csv.gz", r["ao_log"], jor.FIRING_COLUMNS)
        if rss.ARMS[r["arm"]].get("lh"):                 # shop07 LH, shop09 LH2: the decision log, LH arms only
            import lookahead_hand_rule as lhr
            _write_csv(d / "lh_decisions.csv.gz", r["lh_log"], lhr.DECISION_COLUMNS)
        if rss.ARMS[r["arm"]].get("oh"):                 # shop14: OH's step log, oh-flag arms only
            import owner_habits_rule as ohr
            _write_csv(d / "oh_log.csv.gz", r["oh_log"], ohr.LOG_COLUMNS)
        if owner_arm(r["arm"]):                          # shop16: variant O's owner-test log, O arms only
            _write_csv(d / "oh_owner.csv.gz", r["oh_owner_log"], ohr.OWNER_LOG_COLUMNS)
        if rss.ARMS[r["arm"]].get("rao"):                # shop21: R's firing log and retention tracker, rao arms only
            import replacement_rule as rao
            _write_csv(d / "rao_log.csv.gz", r["rao_log"], rao.LOG_COLUMNS)
            _write_csv(d / "rao_track.csv.gz", r["rao_track"], rao.TRACK_COLUMNS)
        if rss.ARMS[r["arm"]].get("rb"):                 # shop22: RB's firing log and retention tracker, rb arms only
            import replacement_rule as rao
            _write_csv(d / "rb_log.csv.gz", r["rb_log"], rao.RB_LOG_COLUMNS)
            _write_csv(d / "rb_track.csv.gz", r["rb_track"], rao.TRACK_COLUMNS)
        if rss.rr_arm(r["arm"]):                         # shop25: RR's firing log (both row kinds) and retention tracker
            import replacement_rule as rao
            _write_csv(d / "rr_log.csv.gz", r["rr_log"], rao.RR_LOG_COLUMNS)
            _write_csv(d / "rr_track.csv.gz", r["rr_track"], rao.RR_TRACK_COLUMNS)
        if rss.b1_arm(r["arm"]):                         # Round 28: B1's log (both row kinds) and retention tracker
            import replacement_rule as rao
            _write_csv(d / "b1_log.csv.gz", r["b1_log"], rao.B1_LOG_COLUMNS)
            _write_csv(d / "b1_track.csv.gz", r["b1_track"], rao.B1_TRACK_COLUMNS)
        if rss.ARMS[r["arm"]].get("s26"):                # shop26: recorder rows, AO2 log, K log
            import copier_trade_rule as kr
            import joker_order_rule as jor
            import shop26_stage_b as s26
            _write_csv(d / "s26_exits.csv.gz", r["s26_exits"], s26.EXIT_COLUMNS)
            _write_csv(d / "ao2_log.csv.gz", r["ao2_log"], jor.AO2_COLUMNS)
            _write_csv(d / "k_log.csv.gz", r["k_log"], kr.LOG_COLUMNS)
        if rss.stage_c_arm(r["arm"]):                    # shop26 Stage C: the recorder's or the scan's streams
            import shop26_stage_b as s26
            import shop26_stage_c as sc
            for name in stage_c_streams(r["arm"]):
                _write_csv(d / f"{name}.csv.gz", r[name], s26.EXIT_COLUMNS if name == "s26_exits" else sc.COLUMNS[name])
        if r["identity"]["flags"].get("shop_swaps"):    # shop08: the agent-swap log, shop_swaps agents only
            import shop_swap_rule as ssr
            _write_csv(d / "swaps.csv.gz", r["swap_log"], ssr.SWAP_COLUMNS)
        if r.get("offer_log"):                           # shop05 light offer log (--offer-log): always (re)written,
            import rust_scripted_shop as rss              # header-only when nothing was shown
            _write_csv(d / "offers.csv.gz", r["offers"], rss.OFFER_COLUMNS)
        else:                                            # no offer log in this recording: no stale file beside it
            (d / "offers.csv").unlink(missing_ok=True)   # (either form; a plain one is from before data_csv_gz)
            (d / "offers.csv.gz").unlink(missing_ok=True)
        (d / "identity.json").write_text(json.dumps({"model": r["model"], **r["identity"], "thresholds": th}, indent=1) + "\n")
        if r["arm"] == "A" and not export_a:
            continue
        s = summarize(r)
        b = [x["blinds"] for x in r["rows"]]
        ante = [x["ante"] for x in r["rows"]]
        summary.append({"agent": agent, "mode": "greedy", "n_seeds": len(b), "mean_blinds": round(s["mean_blinds"], 2),
                        "blinds_ci95": round(s["blinds_ci95"], 2), "mean_ante": round(float(np.mean(ante)), 2),
                        "ante_ci95": round(1.96 * float(np.std(ante, ddof=1)) / math.sqrt(len(ante)), 2) if len(ante) > 1 else 0.0,
                        "max_blinds": max(b), "max_ante": max(ante),
                        "win_rate": round(float(np.mean([x["won"] for x in r["rows"]])), 4), "mean_steps": round(s["mean_steps"]),
                        "note": f"scripted shop arm {r['arm']} ({entry}) with {r['model']} hand play, honest menu, "
                                f"{engine_label()}, model sha256 {r['identity']['model_sha256'][:12]}; thresholds {th}"})
        hist += [{"agent": f"{agent} greedy", "blinds_beaten": k, "seeds": c} for k, c in sorted(Counter(b).items())]
        per_seed += [{"agent": agent, "mode": "greedy", "seed": x["seed"], "blinds": x["blinds"]} for x in r["rows"]]
    if summary:
        names = {s["agent"] for s in summary}
        for name, new in (("eval_summary.csv", summary), ("eval_histogram.csv", hist), ("per_seed.csv", per_seed)):
            key = (lambda row: row["agent"].rsplit(" ", 1)[0]) if name == "eval_histogram.csv" else (lambda row: row["agent"])
            keep = [row for row in csv.DictReader(open(out / name)) if key(row) not in names] if (out / name).exists() else []
            with open(out / name, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(new[0]))
                w.writeheader()
                w.writerows(keep + new)
    return out


def arm_a_check(results: list[dict], per_seed: Path) -> list[str]:
    """Arm A must reproduce each agent's recorded plain greedy row seed for seed (the controller changes nothing
    outside the shop). Returns the failures; an agent with no recorded row is a failure."""
    bad = []
    recorded = list(csv.DictReader(open(per_seed))) if per_seed.exists() else []
    for res in results:
        if res["arm"] != "A":
            continue
        rec = {int(r["seed"]): int(r["blinds"]) for r in recorded if r["agent"] == res["agent"] and r["mode"] == "greedy"}
        got = {x["seed"]: x["blinds"] for x in res["rows"]}
        if not rec:
            bad.append(f"{res['agent']}: no recorded plain row (run reevaluate.py --agents {res['agent']} first)")
            continue
        diff = [s for s in got if rec.get(s) != got[s]]
        print(f"arm A check {res['agent']}: {'identical' if not diff else 'DIFFERS'} ({len(diff)} seeds differ)")
        if diff:
            bad.append(f"{res['agent']}: arm A differs from the plain row on {len(diff)} seeds")
    return bad


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--agents", nargs="+", required=True, help="reevaluate.ROWS agent names, e.g. ft01_s1@1M shop03_s1")
    p.add_argument("--arms", nargs="+", default=["A", "C"])
    p.add_argument("--seeds", type=int, default=PANEL["seeds"])
    p.add_argument("--seed-offset", type=int, default=PANEL["offset"])
    p.add_argument("--workers", type=int, default=None)
    p.add_argument("--worker-threads", type=int, default=1)
    p.add_argument("--chunks", type=int, default=1)
    p.add_argument("--out", default=None, help="directory for the resumable checkpoint and results.json")
    p.add_argument("--record", action="store_true", help="write the rows to data/jackdaw_<version>/ (after the arm A check)")
    p.add_argument("--entry", default="", help="notebook entry named in recorded rows' notes")
    p.add_argument("--fresh", action="store_true", help="refuse an --out that already exists (acceptance: no cached games)")
    p.add_argument("--ownshop-name", default="+ownshop", help="suffix of arm A's shop_baseline folder (shop06 G1: +ownshopG1)")
    p.add_argument("--overwrite", action="store_true", help="allow --record to replace existing shop_baseline folders")
    p.add_argument("--export-arm-a", action="store_true", help="shop09: also write arm A's rows <agent> (eval_summary, "
                   "eval_histogram, per_seed) for +ov2 agents, which have no plain reevaluate.py row")
    p.add_argument("--record-from", default=None, help="shop09: record the rows of this results.json (a finished, "
                   "validated run) without playing or rewriting it, so its sha256 stays the one validity examined; needs "
                   "--record and the same --agents, --arms, --seeds and --seed-offset")
    p.add_argument("--offer-log", action="store_true", help="shop05: log every shop decision's offers (keys, costs, "
                   "sort_ids; no valuation) into results and offers.csv")
    p.add_argument("--aov-production", action="store_true", help="shop19: allow arm AOV on its reserved deals "
                   "(950000-950999, 970000-971999); the production run only")
    p.add_argument("--shop20-production", action="store_true", help="shop20: allow deals 951000-951799 (arms LH2AO "
                   "and LH2AOa4 only, deals inside the block only); notes/decisions/rust_port/shop20/results/pipeline.sh")
    p.add_argument("--shop21-production", choices=("A", "B"), default=None, help="shop21: allow Stage A's deals "
                   "933150-933299 (arms AO, RAO) or Stage B's 952000-952999 (arms LH2AOa4, LH2RAOa4), deals inside "
                   "the stage's block only")
    p.add_argument("--shop22-production", choices=("A", "B"), default=None, help="shop22: allow Stage A's deals "
                   "961100-961249 (arms RAO, RBAO) or Stage B's 962000-962999 (arms LH2RAOa4, LH2RBAOa4), deals inside "
                   "the stage's block only")
    p.add_argument("--shop25-production", choices=("A", "B"), default=None, help="shop25: allow Stage A's deals "
                   "963100-963249 (arms RAO, RRAO) or Stage B's 964000-965249 (amendment A1; arms LH2RAOa4, LH2RRAOa4), deals inside "
                   "the stage's block only")
    p.add_argument("--expect", default=None, help="shop26: an expected-identity file (shop26_expected_identity.py); "
                   "every (agent, arm) identity must match it before any game")
    p.add_argument("--deal-list", default=None, help="shop26: a file of 'agent deal' lines; each agent plays its own "
                   "deals in file order (replaces --seeds and --seed-offset); the --out manifest pins it")
    p.add_argument("--round27-production", choices=("A", "B", "I"), default=None, help="Round 27: allow Stage A's "
                   "964000-965249 (with --lh-deal-list and --list-sha256), Stage B's 966000-967999 or the identity "
                   "check's 968000-968059, arms LH2RRAOa4 and LH2RR78AOa4 only, deals inside the stage's block only")
    p.add_argument("--lh-deal-list", default=None, help="Round 27: a file of 'agent deal' lines for LH arms; each agent "
                   "plays its own deals in file order, an agent without a line is skipped (not shop26's --deal-list)")
    p.add_argument("--list-sha256", default=None, help="Round 27: the logged sha256 of the --lh-deal-list file's bytes "
                   "(required with --round27-production A)")
    p.add_argument("--round27-head", default=None, help="Round 27: the frozen build head logged at launch; the --out "
                   "manifest requires git HEAD to equal it at every start (needed on every Round 27 route)")
    p.add_argument("--round28-production", choices=("1", "2"), default=None, help="Round 28: Stage 1 (the committed "
                   "list on 964000-965249 / 966000-966599) or Stage 2 (976200-976219, 977000 + N_run with the sizing "
                   "record); arms LH2RR78AOa4 and LH2RR78B1AOa4 only")
    p.add_argument("--round28-head", default=None, help="Round 28: the frozen build head; puts the run on the Round 28 "
                   "route (strict --out manifest, counts and timing only)")
    p.add_argument("--round28-sizing", default=None, help="Round 28 Stage 2: the committed sizing record")
    p.add_argument("--sizing-sha256", default=None, help="Round 28 Stage 2: the logged sha256 of --round28-sizing")
    p.add_argument("--round28-verdict", default=None, help="Round 28: the logged Stage 2 readout (route HELPS) that "
                   "admits B1 on the panel 100000-100299")
    p.add_argument("--verdict-sha256", default=None, help="Round 28: the logged sha256 of --round28-verdict")
    p.add_argument("--round28-receipt", default=None, help="Round 28: the round28_check receipt of the gate this route "
                   "waits on (smoke1 before B1 smoke deals, smoke2 before Stage 1a, identity-1a before Stage 1b, "
                   "stage2-smoke before a measured Stage 2 chunk, panel before --record-from)")
    p.add_argument("--receipt-sha256", default=None, help="Round 28: the logged sha256 of --round28-receipt")
    p.add_argument("--round28-amendment", default=None, help="Round 28 Stage 2: a logged amendment authorizing Linux "
                   "(JSON with \"round28_stage2_linux\": true)")
    p.add_argument("--amendment-sha256", default=None, help="Round 28: the logged sha256 of --round28-amendment")
    p.add_argument("--round29-production", choices=("smoke", "A", "B"), default=None, help="Round 29: the smoke "
                   "(committed smoke list), Stage A (committed lists, after the smoke receipt) or a Stage B chunk (the "
                   "sizing record, the chunk schedule, the chunk's control or treatment list)")
    p.add_argument("--round29-head", default=None, help="Round 29: the frozen build head; puts the run on the Round 29 "
                   "route (strict manifest)")
    for name, what in (("receipt", "a round29_check gate receipt"), ("sizing", "the Stage A sizing record"),
                       ("schedule", "the approved Stage B chunk schedule (chunks.tsv)"),
                       ("approval", "the council's logged approval of N above 1,800"),
                       ("reassignment", "a Stage B chunk's logged reassignment record (plan section 9: one unstarted "
                        "chunk moved to the other machine; the schedule and its sha256 stay the original)"),
                       ("verdict", "the Stage B readout with verdict HELPS (the panel route)")):
        p.add_argument(f"--round29-{name}", default=None, help=f"Round 29: {what}")
        p.add_argument(f"--round29-{name}-sha256", default=None, help=f"Round 29: the logged sha256 of --round29-{name}")
    p.add_argument("--round30-production", choices=("smoke", "A", "B"), default=None, help="Round 30: the smoke "
                   "(committed smoke list, Mac and Linux), Stage A (committed lists on the Mac, after the smoke receipt) "
                   "or a Stage B chunk (the sizing record, the chunk schedule, the chunk's control or treatment list)")
    p.add_argument("--round30-head", default=None, help="Round 30: the frozen build head; puts the run on the Round 30 "
                   "route (strict manifest, counts and timing only)")
    for name, what in (("receipt", "a round30_check gate receipt"), ("sizing", "the Stage A sizing record"),
                       ("schedule", "the Stage B chunk schedule (chunks.tsv from round30_check schedule)"),
                       ("approval", "the council's logged confirmation of N_off in the council region"),
                       ("amendment", "the dated 7.6 (ii) amendment of a two-block schedule"),
                       ("reassignment", "a Stage B chunk's logged reassignment record"),
                       ("verdict", "the Stage B readout with verdict HELPS (the panel route)")):
        p.add_argument(f"--round30-{name}", default=None, help=f"Round 30: {what}")
        p.add_argument(f"--round30-{name}-sha256", default=None, help=f"Round 30: the logged sha256 of --round30-{name}")
    p.add_argument("--stage-c-manifest", default=None, help="shop26 Stage C: the launch manifest (JSON; "
                   "shop26_stage_c.check_manifest) binding the stage, cells, models, code and ordered deal lists; puts "
                   "the run on the Stage C route (AO1C / AO1SC only)")
    p.add_argument("--stage-c-manifest-sha256", default=None, help="shop26 Stage C: the logged sha256 of the manifest")
    p.add_argument("--stage-c-cohort", default=None, help="shop26 Stage C1 --record: the cohort receipt "
                   "(shop26_stage_c.py close); each complete, valid C1 cell of --agents x --arms is exported once from "
                   "the union of the receipt's shards (no manifest, no --record-from)")
    p.add_argument("--stage-c-cohort-sha256", default=None, help="shop26 Stage C1: the logged sha256 of the receipt")
    p.add_argument("--stage-c-receipt", default=None, help="shop26 Stage C2O / C2: the C2-O eligibility receipt "
                   "(shop26_stage_c.py c2o-eligibility) or the approved C2 amendment that the manifest binds")
    p.add_argument("--stage-c-receipt-sha256", default=None, help="shop26 Stage C2O / C2: its logged sha256")
    args = p.parse_args()
    import rust_scripted_shop as rss
    if rss.ROUND30_ADMISSION_ENV in os.environ:        # Round 30: the admission comes from round30_precheck only
        raise SystemExit(f"{rss.ROUND30_ADMISSION_ENV} is set in the environment; only the Round 30 precheck sets it")
    if rss.ROUND28_ADMISSION_ENV in os.environ:        # Round 28: the admission comes from round28_precheck only
        raise SystemExit(f"{rss.ROUND28_ADMISSION_ENV} is set in the environment; only the Round 28 precheck sets it")
    if rss.ROUND29_ADMISSION_ENV in os.environ:        # Round 29: the admission comes from round29_precheck only
        raise SystemExit(f"{rss.ROUND29_ADMISSION_ENV} is set in the environment; only the Round 29 precheck sets it")
    if args.stage_c_manifest or args.stage_c_manifest_sha256 or args.stage_c_cohort or args.stage_c_cohort_sha256 \
            or args.stage_c_receipt or args.stage_c_receipt_sha256:
        stage_c_main(args)                             # (the generic --deal-list path is Stage B's)
        return
    if any(rss.stage_c_arm(a) for a in args.arms):
        raise SystemExit("shop26 Stage C: arms AO1C and AO1SC play only on the Stage C route (--stage-c-manifest)")
    r30 = any(getattr(args, k) for k in ROUND30_FLAGS)
    if r30 and any(getattr(args, k) for k in ROUND29_FLAGS):
        raise SystemExit("Round 30: --round30-production is mutually exclusive with the Round 29 flags")
    r29 = not r30 and any(getattr(args, k) for k in ROUND29_FLAGS)
    r28 = not (r29 or r30) and bool(args.round28_production or args.round28_head or args.round28_sizing or args.sizing_sha256 or
                           args.round28_verdict or args.verdict_sha256 or args.round28_receipt or args.receipt_sha256 or
                           args.round28_amendment or args.amendment_sha256)
    r27 = not (r28 or r29 or r30) and bool(args.round27_production or args.lh_deal_list or args.round27_head or
                                    args.list_sha256)
    if not r30 and any(rss.dc_arm(a) for a in args.arms):
        raise SystemExit("Round 30: LHF2RR78DCAOa4 plays only on a Round 30 route (--round30-head)")
    if not (r29 or r30) and any(rss.lhf_arm(a) for a in args.arms):
        raise SystemExit("Round 29: LHF2RR78AOa4 plays only on a Round 29 route (--round29-head)")
    lh_lists = round30_precheck(args) if r30 else round29_precheck(args) if r29 else round28_precheck(args) if r28 else round27_precheck(args) if r27 \
        else None
    lists = read_deal_list(args.deal_list, args.agents) if args.deal_list else None
    s26_run = bool(lists) or any(rss.ARMS[a].get("s26") for a in args.arms)
    if s26_run:                                        # shop26 (Sol r2 M1): fail closed before any game
        import shop26_stage_b as s26
        if not (args.out and args.expect and lists):
            raise SystemExit("shop26: a Stage B run needs --out, --expect and --deal-list")
        if args.record or args.record_from:
            raise SystemExit("shop26: Stage B rows are exported by the Stage B readout, not --record")
        over = [k for k in ("BALATRO_SCORE_GUARD", "BALATRO_SCORE_ROUTE", "BALATRO_SCORE_RNG") if k in os.environ]
        if over:                                       # Fable r5: scorer overrides are in no identity
            raise SystemExit(f"shop26: a Stage B run starts without scorer overrides; unset {over}")
        if len(args.arms) != 1:                        # Sol r5 5: the readouts read one arm per out
            raise SystemExit("shop26: a Stage B run plays one arm per --out (Kk and Kf in separate outs)")
        for deal in {x for v in lists.values() for x in v}:
            s26.check_stage_b_deal(deal)
    if args.aov_production:                            # shop19: read by voucher_rule.check_deal in every worker
        import voucher_rule as vr
        os.environ[vr.PRODUCTION_ENV] = "1"
    if args.shop20_production:                         # shop20: read by rss.check_shop20_deal in every worker
        lo, hi = rss.SHOP20_RESERVED
        if set(args.arms) - set(rss.SHOP20_ARMS) or not (lo <= args.seed_offset and args.seed_offset + args.seeds - 1 <= hi):
            raise SystemExit(f"--shop20-production: arms {rss.SHOP20_ARMS} on deals {lo}-{hi} only")
        os.environ[rss.SHOP20_PRODUCTION_ENV] = "1"
    if args.shop21_production:                         # shop21: read by rss.check_shop21_deal in every worker
        st = args.shop21_production
        lo, hi = rss.SHOP21_BLOCKS[st]
        if set(args.arms) - set(rss.SHOP21_ARMS[st]) or not (lo <= args.seed_offset and args.seed_offset + args.seeds - 1 <= hi):
            raise SystemExit(f"--shop21-production {st}: arms {rss.SHOP21_ARMS[st]} on deals {lo}-{hi} only")
        os.environ[rss.SHOP21_PRODUCTION_ENV] = st
    if args.shop22_production:                         # shop22: read by rss.check_shop22_deal in every worker
        st = args.shop22_production
        lo, hi = rss.SHOP22_BLOCKS[st]
        if set(args.arms) - set(rss.SHOP22_ARMS[st]) or not (lo <= args.seed_offset and args.seed_offset + args.seeds - 1 <= hi):
            raise SystemExit(f"--shop22-production {st}: arms {rss.SHOP22_ARMS[st]} on deals {lo}-{hi} only")
        os.environ[rss.SHOP22_PRODUCTION_ENV] = st
    if args.shop25_production:                         # shop25: read by rss.check_shop25_deal in every worker
        st = args.shop25_production
        lo, hi = rss.SHOP25_BLOCKS[st]
        if set(args.arms) - set(rss.SHOP25_ARMS[st]) or not (lo <= args.seed_offset and args.seed_offset + args.seeds - 1 <= hi):
            raise SystemExit(f"--shop25-production {st}: arms {rss.SHOP25_ARMS[st]} on deals {lo}-{hi} only")
        os.environ[rss.SHOP25_PRODUCTION_ENV] = st
    all_deals = sorted({x for v in (lists or lh_lists).values() for x in v}) if (lists or lh_lists) else \
        range(args.seed_offset, args.seed_offset + args.seeds)
    for s in all_deals:                                # every reserved block before any game (the workers' table;
        for arm in args.arms:                          # any copy here, each named copy in the per-job check below)
            rss.check_deal(s, arm, any_copy=True)
    if args.record_from:                               # shop09 freeze r1.1: record an already validated results.json
        if not args.record:
            raise SystemExit("--record-from needs --record")
        th, results = getattr(args, "round28_record", None) or \
            load_results_for_record(args.record_from, args.agents, args.arms, args.seeds, args.seed_offset)
        record_results(args, results, th)
        return
    if args.fresh and (not args.out or Path(args.out).exists()):
        raise SystemExit(f"--fresh needs a new --out directory ({args.out} exists or is not given)")
    if any(rss.ARMS[a].get("aov") for a in args.arms):   # shop19 AOV: refuse reserved deals before any game
        import voucher_rule as vr
        for s in range(args.seed_offset, args.seed_offset + args.seeds):
            vr.check_deal(s)
    from machine import cap_torch_threads, resolve_workers
    args.workers = resolve_workers(args.workers)
    frozen = {rss.ARM_THRESHOLDS[a] for a in args.arms if rss.ARMS[a]["scripted"]}
    if len(frozen) > 1:
        raise SystemExit("these scripted arms were frozen with different thresholds; run them separately")
    th = asdict(frozen.pop() if frozen else rss.THRESHOLDS)
    if lists:
        jobs = [(agent, arm, len(lists[agent]), tuple(lists[agent]), th) for agent in args.agents for arm in args.arms]
    elif lh_lists:                                     # Round 27: an agent with an empty list has no job
        jobs = [(agent, arm, len(lh_lists[agent]), tuple(lh_lists[agent]), th) for agent in args.agents
                for arm in args.arms if lh_lists[agent]]
    else:
        jobs = [(agent, arm, args.seeds, args.seed_offset, th) for agent in args.agents for arm in args.arms]
    if args.out and (lists or any(rss.ARMS[a].get("s26") for a in args.arms)):
        pin_manifest(Path(args.out), args, lists)       # shop26: a restart must match the first start exactly
    if r29:                                            # Round 29: host, wheel, models, thresholds, out state
        round29_launch_check(Path(args.out), args, th)
    if r30:                                            # Round 30: the same, Stage A on the Mac
        round30_launch_check(Path(args.out), args, th)
    if r28 or r29 or r30:                              # Round 28 / 29 / 30: each (copy, arm, deal) as a worker checks it
        for agent, arm, n, offset, _ in jobs:
            for s in (offset if isinstance(offset, tuple) else range(offset, offset + n)):
                rss.check_deal(s, arm, agent)
        (round30_manifest if r30 else round29_manifest if r29 else round28_manifest)(Path(args.out), args, lh_lists)
    if r27:
        round27_manifest(Path(args.out), args, lh_lists)
    ckpt = str(Path(args.out) / "ckpt") if args.out else None
    with ProcessPoolExecutor(args.workers, initializer=cap_torch_threads, initargs=(args.worker_threads,)) as pool:
        results = merge_chunks(list(pool.map(_run_job_ckpt, [(j, ckpt, t, args.offer_log) for j, t in chunk_jobs(jobs, args.chunks)])))
    if args.out:
        Path(args.out).mkdir(parents=True, exist_ok=True)
        some = lists or lh_lists
        head = ({"seed_offset": None, "n": sum(len(v) for v in some.values()),
                 "deal_list_sha256": deal_list_sha(some)} if some else {"seed_offset": args.seed_offset, "n": args.seeds})
        json.dump({"thresholds": th, **head, "results": results}, open(Path(args.out) / "results.json", "w"))
    if s26_run:                                        # shop26 (Sol r2 M4, S4): sealed, counts and deal ranges only
        print(f"thresholds {th}; deal list {args.deal_list} " +
              ", ".join(f"{a} {len(v)} deals {min(v)}..{max(v)}" for a, v in lists.items()))
        for res in results:
            print(json.dumps(s26.sealed_summary(res)))
        return
    if r27 or r28 or r29 or r30:                       # Round 27 / 28 / 29 / 30 (no interim looks): counts and timing only
        print(f"thresholds {th}; " + (f"lh deal list {args.lh_deal_list} " + ", ".join(
            f"{a} {len(v)} deals" for a, v in lh_lists.items()) if lh_lists else
            f"seeds {args.seed_offset}..{args.seed_offset + args.seeds - 1}"))
        for res in results:
            n = len(res["rows"])
            print(json.dumps({"agent": res["agent"], "arm": res["arm"], "games": n, "seconds": round(res["seconds"], 1),
                              "seconds_per_game": round(res["seconds"] / n, 2) if n else None}))
        return
    print(f"thresholds {th}; seeds {args.seed_offset}..{args.seed_offset + args.seeds - 1}")
    for res in results:
        s = summarize(res)
        print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()}))
    if args.record:
        record_results(args, results, th)


def read_deal_list(path: str, agents: list[str], allow_empty: bool = False, text: str | None = None) -> dict[str, list[int]]:
    """shop26 `--deal-list`: 'agent deal' lines ('#' comments) -> agent -> deals in file order. Every --agents entry
    needs at least one deal (Round 27's `--lh-deal-list`: `allow_empty`, at least one deal in all); a deal twice for one
    agent, or an agent not in --agents, is refused. `text` (Round 28): parse these already hashed bytes, not the file."""
    out: dict[str, list[int]] = {a: [] for a in agents}
    for n, line in enumerate(open(path) if text is None else text.splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        agent, deal = line.split()
        if agent not in out:
            raise SystemExit(f"{path}:{n}: agent {agent} not in --agents")
        if int(deal) in out[agent]:
            raise SystemExit(f"{path}:{n}: deal {deal} twice for {agent}")
        out[agent].append(int(deal))
    empty = [a for a, v in out.items() if not v]
    if empty and (not allow_empty or len(empty) == len(out)):
        raise SystemExit(f"{path}: no deals for {empty}")
    return out


SCORER_OVERRIDES = ("BALATRO_SCORE_GUARD", "BALATRO_SCORE_ROUTE", "BALATRO_SCORE_RNG")


def round27_precheck(args) -> dict[str, list[int]] | None:
    """Round 27 (round27_plan.md sections 4 and 8): every Round 27 route (a --round27-production stage, the LH deal
    list, or a --round27-head opt-in such as the smoke's control range) fails closed before any game. Sets
    ROUND27_PRODUCTION for the workers' checks. Returns the parsed LH deal list, or None for a range."""
    import hashlib

    import rust_scripted_shop as rss
    if not (args.out and args.round27_head):
        raise SystemExit("Round 27: a run needs --out and --round27-head (the logged build head)")
    if args.record or args.record_from or args.deal_list or args.expect:
        raise SystemExit("Round 27: no --record, --record-from, --deal-list or --expect (the checker reads the outs)")
    if args.aov_production or args.shop20_production or args.shop21_production or args.shop22_production or \
            args.shop25_production:
        raise SystemExit("Round 27: no other production flag")
    if over := [k for k in SCORER_OVERRIDES if k in os.environ]:
        raise SystemExit(f"Round 27: a run starts without scorer overrides; unset {over}")
    if bad := [a for a in args.arms if rss.ARMS[a].get("s26") or not rss.ARMS[a].get("lh")]:
        raise SystemExit(f"Round 27: LH arms only, never shop26's: {bad}")
    lists = read_deal_list(args.lh_deal_list, args.agents, allow_empty=True) if args.lh_deal_list else None
    if args.list_sha256 is not None:
        if not args.lh_deal_list:
            raise SystemExit("--list-sha256 needs --lh-deal-list")
        got = hashlib.sha256(Path(args.lh_deal_list).read_bytes()).hexdigest()
        if got != args.list_sha256:
            raise SystemExit(f"--lh-deal-list {args.lh_deal_list}: sha256 {got} is not the logged {args.list_sha256}")
    st = args.round27_production
    if st:
        lo, hi = rss.ROUND27_BLOCKS[st]
        deals = [x for v in lists.values() for x in v] if lists else \
            range(args.seed_offset, args.seed_offset + args.seeds)
        if set(args.arms) - set(rss.ROUND27_ARMS) or not deals or not all(lo <= x <= hi for x in deals):
            raise SystemExit(f"--round27-production {st}: arms {rss.ROUND27_ARMS} on deals {lo}-{hi} only")
        if st == "A" and not (lists and args.list_sha256):
            raise SystemExit("--round27-production A: plays a committed list only (--lh-deal-list and --list-sha256)")
        os.environ[rss.ROUND27_PRODUCTION_ENV] = st
    return lists


def git_state() -> tuple[str, list[str]]:
    """(git HEAD, tracked gameplay paths with uncommitted changes: scripts/, native/, requirements*)."""
    import subprocess
    g = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True)
    st = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain=v1", "-z", "--untracked-files=no"],
                        capture_output=True, text=True)
    if g.returncode != 0 or st.returncode != 0:
        raise SystemExit(f"Round 27: git failed: {g.stderr.strip()} {st.stderr.strip()}")
    paths = [e[3:] if len(e) > 3 and e[2] == " " else e for e in st.stdout.split("\0") if e]
    return g.stdout.strip(), [x for x in paths if x.startswith(("scripts/", "native/", "requirements"))]


def round27_manifest(out: Path, args, lists: dict | None, want_head: str | None = None, tag: dict | None = None,
                     label: str = "Round 27", file_sha256: str | None = None) -> None:
    """Round 27 (round27_plan.md section 4 gate 2): `<out>/manifest.json` binds every start, list or range, to the logged
    build head: git HEAD must equal --round27-head, tracked gameplay files clean, no scorer override; a restart into
    the same --out must match the first start exactly (the head included). Round 28 (`round28_manifest`) passes its own
    head, its `round28` tag in place of `round27`, its label, and the sha256 of the list bytes its precheck parsed."""
    import hashlib

    import shop26_stage_b as s26
    from balatro_wrappers import engine_provenance
    want_head = args.round27_head if want_head is None else want_head
    head, dirty = git_state()
    if head != want_head:
        raise SystemExit(f"{label}: git HEAD {head} is not the logged build head {want_head}")
    if dirty:
        raise SystemExit(f"{label}: uncommitted changes to tracked gameplay files:\n" + "\n".join(dirty))
    idents = {}
    for agent in args.agents:
        model_path, flags = agent_row(agent)
        for arm in args.arms:
            idents[f"{agent}|{arm}"] = hashlib.sha256(json.dumps(identity(model_path, flags, arm), sort_keys=True)
                                                      .encode()).hexdigest()
    eng = engine_provenance()
    deals = ({"lists": lists, "list_sha256": deal_list_sha(lists),
              "file_sha256": file_sha256 or hashlib.sha256(Path(args.lh_deal_list).read_bytes()).hexdigest()} if lists
             else {"offset": args.seed_offset, "n": args.seeds})
    man = {**({"round27": args.round27_production or ""} if tag is None else tag), "deals": deals, "chunks": args.chunks,
           "offer_log": bool(args.offer_log), "agents": list(args.agents), "arms": list(args.arms),
           "identities": idents, "git": head, "engine": {k: eng[k] for k in ("version", "wheel", "wheel_sha256")},
           "deps": s26.dep_versions(), "scorer_overrides": []}
    path = out / "manifest.json"
    if path.exists():
        old = json.loads(path.read_text())
        if old != man:
            diff = sorted(k for k in set(old) | set(man) if old.get(k) != man.get(k))
            raise SystemExit(f"{path}: this start differs from the pinned manifest in {diff}; use a new --out")
        return
    out.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(man, indent=1, sort_keys=True))


ROUND28_SMOKE_AGENT = "shop13c_s1+ov2"                  # the Stage 2 smoke plays copy s1 only (plan section 9)
ROUND28_AGENTS = ("shop13c_s1+ov2", "shop13c_s2+ov2", "shop13c_s3+ov2")   # the frozen copies (plan section 2)
ROUND28_SIZING_TOOL, ROUND28_VERDICT_TOOL = "round28_check sizing", "round28_check stage2"
ROUND28_RECEIPT_TOOL, ROUND28_AMENDMENT_KEY = "round28_check receipt", "round28_stage2_linux"
ROUND28_N_MIN, ROUND28_N_STEP, ROUND28_N_RUN_MAX = 600, 50, 2000


def _hashed_doc(path: str | None, sha: str | None, what: str) -> dict:
    """A committed JSON record whose bytes hash to the logged sha256 (else SystemExit)."""
    import hashlib
    if not (path and sha):
        raise SystemExit(f"Round 28: {what} needs the file and its logged sha256")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise SystemExit(f"Round 28: {path}: sha256 {hashlib.sha256(raw).hexdigest()} is not the logged {sha}")
    return json.loads(raw)


def round28_n_run(sz: dict) -> int:
    """The Stage 2 deal count of a go sizing record (round28_plan.md section 7 condition 5 and Q4b), shared by the
    panel and round28_check: integer N, a multiple of 50 and at least 600, and N_run = min(N, 2,000); else SystemExit."""
    n, n_run = sz.get("N"), sz.get("N_run")
    ints = all(isinstance(x, int) and not isinstance(x, bool) for x in (n, n_run))
    if sz.get("tool") != ROUND28_SIZING_TOOL or sz.get("go") is not True or not ints or n < ROUND28_N_MIN or \
            n % ROUND28_N_STEP or n_run != min(n, ROUND28_N_RUN_MAX):
        raise SystemExit(f"Round 28: not a go sizing record with N a multiple of {ROUND28_N_STEP} >= {ROUND28_N_MIN} "
                         f"and N_run = min(N, {ROUND28_N_RUN_MAX}) (tool {sz.get('tool')!r}, go {sz.get('go')!r}, "
                         f"N {n!r}, N_run {n_run!r})")
    return n_run


def round28_chunk(deals, n_run: int) -> int | None:
    """The aligned 50-deal Stage 2 chunk (its first deal) holding every deal, inside the first N_run; else None."""
    import rust_scripted_shop as rss
    e0 = rss.ROUND28_EXPERIMENT[0]
    starts = {e0 + (int(d) - e0) // ROUND28_N_STEP * ROUND28_N_STEP for d in deals}
    if len(starts) != 1 or not all(e0 <= int(d) < e0 + n_run for d in deals):
        return None
    return starts.pop()


def round28_receipt(path: str | None, sha: str | None, gate: str, head: str | None, **binds) -> dict:
    """A round28_check gate receipt (written only on that gate's PASS) whose bytes hash to the logged sha256, for
    `gate` at build head `head`, binding each of `binds` (list_sha256, sizing_sha256, verdict_sha256, ...); else
    SystemExit. Shared by the panel precheck and the ordered B1-playing tests."""
    doc = _hashed_doc(path, sha, f"the {gate} receipt")
    bad = [k for k, v in binds.items() if (doc.get("binds") or {}).get(k) != v]
    if doc.get("tool") != ROUND28_RECEIPT_TOOL or doc.get("gate") != gate or doc.get("status") != "PASS" or \
            not head or doc.get("build_head") != head or bad:
        raise SystemExit(f"Round 28: {path} is not a PASS {gate} receipt at build head {head} binding {binds} "
                         f"(tool {doc.get('tool')!r}, gate {doc.get('gate')!r}, status {doc.get('status')!r}, head "
                         f"{doc.get('build_head')!r}, unbound {bad})")
    return doc


def round28_machine() -> str:
    return "mac" if sys.platform == "darwin" else "linux"


def round28_precheck(args) -> dict[str, list[int]] | None:
    """Round 28 (round28_plan.md section 9, the frozen deal permissions; Sol r2 B4): every Round 28 route fails closed
    before any game. Verifies the route's hashes (list, sizing record, verdict), the receipt of the gate the route
    waits on (Sol code review MUST-FIX 1: smoke 1's Linux PASS before B1 on smoke deals, which run on Linux only,
    smoke 2 before Stage 1a, identity-1a on the same list before Stage 1b, the Stage 2 smoke on the same sizing record
    before a measured control, lists-2's stage2-chunk receipt for the chunk's committed list before its B1 launch),
    Stage 2's
    shape (one aligned 50-deal chunk, the three frozen copies on a control, the committed list on B1, the Mac unless a
    logged amendment), builds the admission ({route, pairs: {arm: {agent: [deals]}}}) and passes it to the workers in
    rust_scripted_shop.ROUND28_ADMISSION_ENV. Returns the parsed LH deal list, or None for a range."""
    import hashlib

    import rust_scripted_shop as rss
    if args.record_from:                               # the descriptive panel's export after HELPS (no game)
        return round28_record_precheck(args)
    if not (args.out and args.round28_head):
        raise SystemExit("Round 28: a run needs --out and --round28-head (the logged build head)")
    if args.record or args.record_from or args.deal_list or args.expect:
        raise SystemExit("Round 28: no --record, --record-from, --deal-list or --expect (the checker reads the outs)")
    if args.aov_production or args.shop20_production or args.shop21_production or args.shop22_production or \
            args.shop25_production or args.round27_production or args.round27_head:
        raise SystemExit("Round 28: no other production flag (--round28-production and the Round 27 / shop25 flags are "
                         "mutually exclusive)")
    if over := [k for k in SCORER_OVERRIDES if k in os.environ]:
        raise SystemExit(f"Round 28: a run starts without scorer overrides; unset {over}")
    if bad := [a for a in args.arms if a not in rss.ROUND28_ARMS]:
        raise SystemExit(f"Round 28: arms {rss.ROUND28_ARMS} only, not {bad}")
    if bad := [a for a in args.agents if a not in ROUND28_AGENTS]:
        raise SystemExit(f"Round 28: the frozen copies {ROUND28_AGENTS} only, not {bad}")
    lists = None
    if args.lh_deal_list or args.list_sha256 is not None:
        if not (args.lh_deal_list and args.list_sha256):
            raise SystemExit("Round 28: --lh-deal-list needs its logged --list-sha256 (and the reverse)")
        raw = Path(args.lh_deal_list).read_bytes()      # read once: these bytes are hashed, parsed and sent to workers
        got = hashlib.sha256(raw).hexdigest()
        if got != args.list_sha256:
            raise SystemExit(f"--lh-deal-list {args.lh_deal_list}: sha256 {got} is not the logged {args.list_sha256}")
        lists = read_deal_list(args.lh_deal_list, args.agents, allow_empty=True, text=raw.decode())
    per = lists if lists is not None else {a: list(range(args.seed_offset, args.seed_offset + args.seeds))
                                           for a in args.agents}
    deals = [x for v in per.values() for x in v]
    inside = lambda rng: bool(deals) and all(rng[0] <= x <= rng[1] for x in deals)  # noqa: E731
    b1 = any(rss.b1_arm(a) for a in args.arms)
    head = args.round28_head
    receipt = lambda gate, **binds: round28_receipt(args.round28_receipt, args.receipt_sha256, gate, head,  # noqa: E731
                                                    **binds)
    if (args.round28_sizing or args.sizing_sha256) and args.round28_production != "2":
        raise SystemExit("Round 28: the sizing record belongs to --round28-production 2")
    if (args.round28_amendment or args.amendment_sha256) and args.round28_production != "2":
        raise SystemExit("Round 28: a Linux amendment belongs to --round28-production 2")
    if (args.round28_verdict or args.verdict_sha256) and args.round28_production:
        raise SystemExit("Round 28: the HELPS verdict admits the panel without a production flag")
    route = None
    if args.round28_production == "1":
        if lists is None:
            raise SystemExit("--round28-production 1: plays the committed Stage 1 list only (--lh-deal-list and "
                             "--list-sha256)")
        if not all(any(lo <= x <= hi for lo, hi in rss.ROUND28_ROUTES["stage1"]) for x in deals) or not deals:
            raise SystemExit(f"--round28-production 1: deals in {rss.ROUND28_ROUTES['stage1']} only")
        if b1:                                         # Stage 1b: after identity-1a passed on this list
            receipt("identity-1a", list_sha256=args.list_sha256)
        else:                                          # Stage 1a: after smoke 2 passed
            receipt("smoke2")
        route = "stage1"
    elif args.round28_production == "2":
        sz = _hashed_doc(args.round28_sizing, args.sizing_sha256, "--round28-production 2 (the sizing record)")
        n_run = round28_n_run(sz)
        if round28_machine() != "mac":                 # plan section 7, Machines: Linux only by a logged amendment
            am = _hashed_doc(args.round28_amendment, args.amendment_sha256, "Stage 2 off the Mac (a logged amendment)")
            if am.get(ROUND28_AMENDMENT_KEY) is not True:
                raise SystemExit(f"Round 28: {args.round28_amendment} does not authorize Stage 2 on Linux "
                                 f"({ROUND28_AMENDMENT_KEY!r}: true)")
        exp = (rss.ROUND28_EXPERIMENT[0], rss.ROUND28_EXPERIMENT[0] + n_run - 1)
        if inside(rss.ROUND28_SMOKE2):
            smoke = list(range(rss.ROUND28_SMOKE2[0], rss.ROUND28_SMOKE2[1] + 1))
            if list(per) != [ROUND28_SMOKE_AGENT] or (b1 and (lists is None or sorted(lists[ROUND28_SMOKE_AGENT]) != smoke)):
                raise SystemExit(f"Round 28 Stage 2 smoke: {ROUND28_SMOKE_AGENT} only, B1 on the committed full list "
                                 f"{smoke[0]}-{smoke[-1]}")
        elif inside(exp):
            if len(args.arms) != 1:
                raise SystemExit("Round 28 Stage 2: one arm per launch (a chunk's B1 list comes from its control)")
            if round28_chunk(deals, n_run) is None:
                raise SystemExit(f"Round 28 Stage 2: the deals are not inside one aligned {ROUND28_N_STEP}-deal chunk "
                                 f"of {exp[0]}-{exp[1]}")
            if b1 and lists is None:
                raise SystemExit("Round 28 Stage 2: B1 plays the committed chunk list only (--lh-deal-list and "
                                 "--list-sha256)")
            if not b1 and (lists is not None or sorted(args.agents) != list(ROUND28_AGENTS) or
                           args.seeds != ROUND28_N_STEP or round28_chunk([args.seed_offset], n_run) != args.seed_offset):
                raise SystemExit(f"Round 28 Stage 2: a control plays one whole aligned {ROUND28_N_STEP}-deal chunk "
                                 f"(--seed-offset 977000 + 50 i, --seeds 50) on all three copies {ROUND28_AGENTS}")
            if b1:                                     # Sol r2 finding 2: lists-2 validated this chunk's control
                receipt("stage2-chunk", sizing_sha256=args.sizing_sha256, machine=round28_machine(),
                        chunk_start=round28_chunk(deals, n_run), list_sha256=args.list_sha256)
            else:
                receipt("stage2-smoke", sizing_sha256=args.sizing_sha256)   # the Stage 2 smoke passed on this record
        else:
            raise SystemExit(f"--round28-production 2: deals {rss.ROUND28_SMOKE2[0]}-{rss.ROUND28_SMOKE2[1]} or the "
                             f"first N_run = {n_run} from {exp[0]} ({exp[0]}-{exp[1]}) only")
        route = "stage2"
    elif args.round28_verdict or args.verdict_sha256:
        v = _hashed_doc(args.round28_verdict, args.verdict_sha256, "B1 on the panel (the Stage 2 verdict)")
        if v.get("tool") != ROUND28_VERDICT_TOOL or v.get("route") != "HELPS":
            raise SystemExit(f"Round 28: {args.round28_verdict} is not a Stage 2 readout with route HELPS")
        if not inside(rss.ROUND28_ROUTES["panel"][0]):
            raise SystemExit(f"Round 28: the HELPS verdict admits the panel {rss.ROUND28_ROUTES['panel'][0]} only")
        route = "panel"
    elif inside(rss.ROUND28_ROUTES["smoke"][0]):
        if round28_machine() != "linux":               # Sol r2 finding 1: the Linux cross-machine smoke only
            raise SystemExit("Round 28: smoke 1, smoke 2 and its supplement (963000-963059) run on Linux only")
        if b1:                                         # smoke 2 (and its supplement): after smoke 1 passed on Linux
            receipt("smoke1", platform="linux")
        route = "smoke"
    elif b1:
        raise SystemExit("Round 28: B1 plays only Stage 1's list, Stage 2, 963000-963059, or the panel after HELPS")
    if route is not None:
        adm = {"route": route, "pairs": {arm: {a: [int(x) for x in v] for a, v in per.items() if v} for arm in args.arms}}
        os.environ[rss.ROUND28_ADMISSION_ENV] = json.dumps(adm, sort_keys=True)
    return lists


ROUND29_FLAGS = ("round29_production", "round29_head", "round29_receipt", "round29_receipt_sha256", "round29_sizing",
                 "round29_sizing_sha256", "round29_schedule", "round29_schedule_sha256", "round29_approval",
                 "round29_approval_sha256", "round29_verdict", "round29_verdict_sha256", "round29_reassignment",
                 "round29_reassignment_sha256")
ROUND29_AGENTS = ROUND28_AGENTS                          # the frozen copies (plan section 2)
ROUND29_RECEIPT_TOOL, ROUND29_SIZING_TOOL = "round29_check receipt", "round29_check sizing"
ROUND29_VERDICT_TOOL, ROUND29_APPROVAL_KEY = "round29_check stageB", "round29_stageB_N"
ROUND29_REASSIGN_TOOL = "round29 reassignment"
ROUND29_N_MIN, ROUND29_N_STEP, ROUND29_N_AUTO, ROUND29_N_MAX = 600, 50, 1800, 2500
ROUND29_STOPS = ("S1", "S2", "S3", "S4", "S5")
ROUND29_H2_ROUTES = ("smoke",)                         # the live H2 debug check runs in the smoke only
# The frozen lists (plan section 7; round29_check.py lists on the pinned Round 27 archive, committed under
# notes/decisions/rust_port/round29/lists/): a smoke or Stage A launch plays one of these exact files, whatever sha256
# the operator logs with it (review must-fix 5). The smoke's extension is played only after the initial list lacked
# coverage (round29_check smoke enforces it and the whole extension).
ROUND29_LIST_DIR = "notes/decisions/rust_port/round29/lists"
ROUND29_LISTS = {"smoke": {"smoke.txt": "65014d390944631ecfed4461ff9fea1750b357c19af7bc2009e450539a4d845b",
                           "smoke_ext.txt": "c5d97325242e3794bd8a28d519e4e7526c78823810bf65e5ee381ea78ddd3946"},
                 "A": {"stageA_treatment.txt": "ace8db0680423a44ea17191464049b70e644102b1b6b2a1e7faf45831d849892",
                       "stageA_rerun.txt": "570f30a57e850676f27d78e5662af420ff9e30a55c80c2e36c07ad6edc119650"}}
ROUND29_A_LIST = {"LHF2RR78AOa4": "stageA_treatment.txt", "LH2RR78AOa4": "stageA_rerun.txt"}
ROUND29_H2_ENV = "LHF_H2_CHECK"                        # = lhf_rule.H2_ENV (read here without importing lhf_rule)


def round29_h2() -> bool:
    return os.environ.get(ROUND29_H2_ENV) == "1"


def round29_hand_step_failures(lab: str, game: dict) -> list[str]:
    """Plan section 5's hand-event step on a Round 29 game (run_job on resume, round29_check on every new game): every
    hand event carries an integer pre-action step, strictly increasing, inside the [entry_step, end_step) of exactly
    one recorded blind row of its ante and Boss flag."""
    def num(x):
        return x if isinstance(x, int) and not isinstance(x, bool) else None
    bad, prev = [], -1
    blinds = game.get("blinds") or []
    for i, e in enumerate(game.get("hand_events") or []):
        s = num(e.get("step"))
        if s is None or s <= prev:
            return bad + [f"{lab}: hand event {i + 1} has step {e.get('step')!r} (an integer after {prev} is required)"]
        prev = s
        inside = [b for b in blinds if (num(b.get("entry_step")) or 0) <= s < (num(b.get("end_step")) or -1)
                  and str(b.get("ante")) == str(e.get("ante")) and bool(b.get("boss")) == bool(e.get("boss"))]
        if len(inside) != 1:
            bad.append(f"{lab}: hand event {i + 1} at step {s} is not inside one recorded blind of Ante {e.get('ante')}"
                       f" (Boss {bool(e.get('boss'))})")
    return bad


def round29_admission_doc(route: str, arm: str, per: dict) -> dict:
    """The verified admission a Round 29 precheck passes to the workers (its sha256 is the manifest's
    admission_sha256; round29_check recomputes it from the manifest's own lists or range)."""
    return {"route": route, "pairs": {arm: {a: [int(x) for x in v] for a, v in per.items() if v}}}


def round29_doc(path: str | None, sha: str | None, what: str) -> dict:
    """A committed Round 29 JSON record whose bytes hash to the logged sha256 (else SystemExit)."""
    import hashlib
    if not (path and sha):
        raise SystemExit(f"Round 29: {what} needs the file and its logged sha256")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise SystemExit(f"Round 29: {path}: sha256 {hashlib.sha256(raw).hexdigest()} is not the logged {sha}")
    return json.loads(raw)


def round29_receipt(path: str | None, sha: str | None, gate: str, head: str | None, need: tuple = (), **binds) -> dict:
    """A round29_check gate receipt (written only on that gate's PASS) whose bytes hash to the logged sha256, for
    `gate` at build head `head`, binding each of `binds` and naming every key of `need`; else SystemExit."""
    doc = round29_doc(path, sha, f"the {gate} receipt")
    got = doc.get("binds") or {}
    bad = [k for k, v in binds.items() if got.get(k) != v] + [k for k in need if not got.get(k)]
    if doc.get("tool") != ROUND29_RECEIPT_TOOL or doc.get("gate") != gate or doc.get("status") != "PASS" or \
            not head or doc.get("build_head") != head or bad:
        raise SystemExit(f"Round 29: {path} is not a PASS {gate} receipt at build head {head} binding {binds} "
                         f"(tool {doc.get('tool')!r}, gate {doc.get('gate')!r}, status {doc.get('status')!r}, head "
                         f"{doc.get('build_head')!r}, unbound {bad})")
    return doc


def round29_n(sz: dict, head: str | None) -> int:
    """The Stage B deal count of a passed Stage A sizing record bound to the build (plan sections 7-8): tool, PASS,
    every stop rule S1-S5 clear, `go`, N an integer multiple of 50 in 600-2,500; else SystemExit."""
    n, stops = sz.get("N"), sz.get("stop_rules") or {}
    ok = sz.get("tool") == ROUND29_SIZING_TOOL and sz.get("status") == "PASS" and sz.get("go") is True and \
        sz.get("build_head") == head and sorted(stops) == list(ROUND29_STOPS) and \
        all(v is False for v in stops.values()) and isinstance(n, int) and not isinstance(n, bool) and \
        ROUND29_N_MIN <= n <= ROUND29_N_MAX and n % ROUND29_N_STEP == 0
    if not ok:
        raise SystemExit(f"Round 29: not a passed Stage A sizing record at build head {head} with S1-S5 clear and N a "
                         f"multiple of {ROUND29_N_STEP} in {ROUND29_N_MIN}-{ROUND29_N_MAX} (tool {sz.get('tool')!r}, "
                         f"status {sz.get('status')!r}, go {sz.get('go')!r}, head {sz.get('build_head')!r}, stops "
                         f"{stops}, N {n!r})")
    return n


def round29_chunk(deals, n: int) -> int | None:
    """The aligned 50-deal Stage B chunk (its first deal) holding every deal, inside the first N; else None."""
    import rust_scripted_shop as rss
    e0 = rss.ROUND29_RESERVED[0]
    starts = {e0 + (int(d) - e0) // ROUND29_N_STEP * ROUND29_N_STEP for d in deals}
    if len(starts) != 1 or not all(e0 <= int(d) < e0 + n for d in deals):
        return None
    return starts.pop()


def round29_schedule(path: str | None, sha: str | None, n: int) -> dict[int, str]:
    """The approved chunk schedule (chunks.tsv: chunk, start, machine), hashed, covering exactly the N/50 aligned
    chunks from 980000 with machine mac or linux; chunk start -> machine."""
    import hashlib

    import rust_scripted_shop as rss
    if not (path and sha):
        raise SystemExit("Round 29 Stage B: the chunk schedule needs the file and its logged sha256")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise SystemExit(f"Round 29: {path}: sha256 {hashlib.sha256(raw).hexdigest()} is not the logged {sha}")
    lines = [x.split("\t") for x in raw.decode().splitlines() if x.strip() and not x.startswith("#")]
    if not lines or lines[0] != ["chunk", "start", "machine"]:
        raise SystemExit(f"Round 29: {path}: header must be chunk, start, machine")
    out = {}
    for i, (c, s, m) in enumerate(lines[1:]):
        if int(c) != i or int(s) != rss.ROUND29_RESERVED[0] + ROUND29_N_STEP * i or m not in ("mac", "linux"):
            raise SystemExit(f"Round 29: {path}: row {i} is not chunk {i}, start 980000 + 50 x {i}, mac|linux")
        out[int(s)] = m
    if len(out) != n // ROUND29_N_STEP:
        raise SystemExit(f"Round 29: {path}: {len(out)} chunks, the sizing record's N = {n} needs {n // ROUND29_N_STEP}")
    return out


def round29_host(sched: dict[int, str], start: int, head: str | None, sizing_sha: str | None, schedule_sha: str | None,
                 path, sha: str | None) -> tuple[str, str]:
    """Stage B chunk `start`'s machine and the sha256 of its reassignment record ('' for none: the schedule's machine).
    Plan section 9 (review r3 blocker 2): the schedule and its sha256 never change; moving one whole unstarted chunk
    to the other machine is a logged JSON record whose bytes hash to `sha` and which binds the original schedule's
    sha256, the build head, the sizing record's sha256, the chunk start, `from` (the schedule's machine) and `to` (the
    other one), with `unstarted` true, `prior_launches` empty and a dated `logged` (YYYY-MM-DD...) from the campaign
    log; else SystemExit. The launch, lists-b, chunk and the Stage B readout all resolve the chunk's host here."""
    import re
    if not (path or sha):
        return sched[start], ""
    doc = round29_doc(path, sha, f"chunk {start}'s reassignment record")
    want = {"tool": ROUND29_REASSIGN_TOOL, "schedule_sha256": schedule_sha, "build_head": head,
            "sizing_sha256": sizing_sha, "chunk_start": start, "from": sched.get(start), "prior_launches": []}
    bad = sorted(k for k, v in want.items() if doc.get(k) != v or v in (None, ""))
    bad += [k for k, ok in (("unstarted", doc.get("unstarted") is True),
                            ("to", doc.get("to") in ("mac", "linux") and doc.get("to") != doc.get("from")),
                            ("logged", bool(re.match(r"\d{4}-\d{2}-\d{2}", str(doc.get("logged") or ""))))) if not ok]
    if bad:
        raise SystemExit(f"Round 29: {path} is not a reassignment record of unstarted chunk {start} from "
                         f"{sched.get(start)} under schedule {str(schedule_sha)[:16]}, build {head} and sizing "
                         f"{str(sizing_sha)[:16]} (differs in {bad})")
    return doc["to"], sha


def round29_precheck(args) -> dict[str, list[int]] | None:
    """Round 29 (plan section 10, the frozen deal permissions and admission; Sol r1 B5): every Round 29 route fails
    closed before any game. Verifies the logged build head is named, the committed list and gate-artifact hashes (the
    smoke receipt before Stage A; the passed sizing record, the approved chunk schedule and, for N above 1,800, the
    council's approval before any Stage B job; a control receipt bound to the chunk, machine, wheel, sizing record and
    treatment list before a chunk's treatment; the HELPS receipt and readout before the panel), the admitted
    arm / copy / deal set, then passes the verified admission ({route, pairs: {arm: {agent: [deals]}}}) to the
    workers in rust_scripted_shop.ROUND29_ADMISSION_ENV. Returns the parsed list, or None for the panel's range."""
    import hashlib

    import rust_scripted_shop as rss
    if dup := sorted({a for a in args.agents if args.agents.count(a) > 1}):
        raise SystemExit(f"Round 29: --agents names {dup} more than once (repeated copies would play each pair twice)")
    if args.record_from:                               # the descriptive panel's export after HELPS (no game)
        return round29_record_precheck(args)
    head = args.round29_head
    if not (args.out and head):
        raise SystemExit("Round 29: a run needs --out and --round29-head (the logged build head)")
    if args.record or args.deal_list or args.expect:
        raise SystemExit("Round 29: no --record, --record-from, --deal-list or --expect (the checker reads the outs)")
    other = [k for k in ("aov_production", "shop20_production", "shop21_production", "shop22_production",
                         "shop25_production", "round27_production", "round27_head", "round28_production",
                         "round28_head", "round28_sizing", "sizing_sha256", "round28_verdict", "verdict_sha256",
                         "round28_receipt", "receipt_sha256", "round28_amendment", "amendment_sha256")
             if getattr(args, k)]
    if other:
        raise SystemExit(f"Round 29: no other round's route flag ({other}); --round29-production is mutually exclusive "
                         f"with the Round 27, Round 28 and shop25 production flags")
    if over := [k for k in SCORER_OVERRIDES if k in os.environ]:
        raise SystemExit(f"Round 29: a run starts without scorer overrides; unset {over}")
    if len(args.arms) != 1 or args.arms[0] not in rss.ROUND29_ARMS:
        raise SystemExit(f"Round 29: one arm per launch, one of {rss.ROUND29_ARMS} (not {args.arms})")
    arm = args.arms[0]
    lhf = rss.lhf_arm(arm)
    if bad := [a for a in args.agents if a not in ROUND29_AGENTS]:
        raise SystemExit(f"Round 29: the frozen copies {ROUND29_AGENTS} only, not {bad}")
    route = args.round29_production or ("panel" if (args.round29_verdict or args.round29_verdict_sha256) else None)
    if route is None:
        raise SystemExit("Round 29: name the route: --round29-production smoke|A|B, or the panel's HELPS verdict")
    stray = {"smoke": ("sizing", "schedule", "approval", "verdict", "reassignment"),
             "A": ("sizing", "schedule", "approval", "verdict", "reassignment"),
             "B": ("verdict",), "panel": ("sizing", "schedule", "approval", "reassignment")}[route]
    if bad := [x for x in stray if getattr(args, f"round29_{x}") or getattr(args, f"round29_{x}_sha256")]:
        raise SystemExit(f"Round 29 route {route}: {bad} do not belong to it")
    receipt = lambda gate, need=(), **b: round29_receipt(args.round29_receipt, args.round29_receipt_sha256,  # noqa: E731
                                                         gate, head, need, **b)
    lists = None
    if route != "panel":
        if not (args.lh_deal_list and args.list_sha256):
            raise SystemExit(f"Round 29 route {route}: plays a committed list only (--lh-deal-list and --list-sha256)")
        raw = Path(args.lh_deal_list).read_bytes()      # read once: these bytes are hashed, parsed and sent to workers
        got = hashlib.sha256(raw).hexdigest()
        if got != args.list_sha256:
            raise SystemExit(f"--lh-deal-list {args.lh_deal_list}: sha256 {got} is not the logged {args.list_sha256}")
        if route in ROUND29_LISTS:                     # smoke and A: one of the frozen lists, by its bytes
            names = {sha: n for n, sha in ROUND29_LISTS[route].items()}
            if got not in names or (route == "A" and names[got] != ROUND29_A_LIST[arm]):
                raise SystemExit(f"Round 29 route {route}: --lh-deal-list is not the frozen "
                                 f"{ROUND29_A_LIST[arm] if route == 'A' else 'smoke or smoke extension'} list "
                                 f"({ROUND29_LIST_DIR}; sha256 {got})")
        lists = read_deal_list(args.lh_deal_list, args.agents, allow_empty=True, text=raw.decode())
    elif args.lh_deal_list or args.list_sha256:
        raise SystemExit("Round 29 panel: the 300-deal range, no list")
    per = lists if lists is not None else {a: list(range(args.seed_offset, args.seed_offset + args.seeds))
                                           for a in args.agents}
    deals = [x for v in per.values() for x in v]
    if not deals:
        raise SystemExit("Round 29: no listed game (an empty list completes its chunk after validation; no launch)")
    if not all(any(lo <= x <= hi for lo, hi in rss.ROUND29_ROUTES[route]) for x in deals):
        raise SystemExit(f"Round 29 route {route}: deals in {rss.ROUND29_ROUTES[route]} only")
    if arm not in rss.ROUND29_ROUTE_ARMS[route]:
        raise SystemExit(f"Round 29 route {route}: arms {rss.ROUND29_ROUTE_ARMS[route]} only")
    if route == "smoke":                               # the extension only on the admission of uncovered initial outs
        if args.list_sha256 == ROUND29_LISTS["smoke"]["smoke_ext.txt"]:
            receipt("smoke-extension", need=("initial_results",), list_sha256=ROUND29_LISTS["smoke"]["smoke.txt"],
                    extension_sha256=ROUND29_LISTS["smoke"]["smoke_ext.txt"])
        elif args.round29_receipt or args.round29_receipt_sha256:
            raise SystemExit("Round 29 smoke: the initial list launches without a receipt")
    if route == "A":                                   # Stage A requires the passed smoke receipt of the frozen list
        receipt("smoke", list_sha256=ROUND29_LISTS["smoke"]["smoke.txt"])
    elif route == "B":
        sz = round29_doc(args.round29_sizing, args.round29_sizing_sha256, "Stage B (the Stage A sizing record)")
        n = round29_n(sz, head)
        if n > ROUND29_N_AUTO:                         # the council confirmed this exact N
            ap = round29_doc(args.round29_approval, args.round29_approval_sha256, f"N = {n} > {ROUND29_N_AUTO}")
            if ap.get(ROUND29_APPROVAL_KEY) != n or ap.get("sizing_sha256") != args.round29_sizing_sha256:
                raise SystemExit(f"Round 29: {args.round29_approval} does not approve N = {n} for this sizing record")
        sched = round29_schedule(args.round29_schedule, args.round29_schedule_sha256, n)
        start = round29_chunk(deals, n)
        if start is None:
            raise SystemExit(f"Round 29 Stage B: the deals are not inside one aligned {ROUND29_N_STEP}-deal chunk of "
                             f"the first N = {n} from {rss.ROUND29_RESERVED[0]}")
        host, moved = round29_host(sched, start, head, args.round29_sizing_sha256, args.round29_schedule_sha256,
                                   args.round29_reassignment, args.round29_reassignment_sha256)
        if host != round28_machine():
            raise SystemExit(f"Round 29 Stage B: chunk {start} is scheduled on {host}"
                             f"{' (reassigned)' if moved else ''}, not {round28_machine()}")
        if not lhf:                                    # the control: all three copies on the exact 50-deal chunk
            whole = list(range(start, start + ROUND29_N_STEP))
            if sorted(args.agents) != list(ROUND29_AGENTS) or any(sorted(per[a]) != whole for a in args.agents) or \
                    args.round29_receipt or args.round29_receipt_sha256:
                raise SystemExit(f"Round 29 Stage B: a control list holds all three copies {ROUND29_AGENTS} on the "
                                 f"whole chunk {start}-{start + ROUND29_N_STEP - 1}")
        else:                                          # the treatment: the chunk's passed control receipt
            receipt("chunk-control", need=("control_results_sha256",), chunk_start=start, machine=round28_machine(),
                    wheel_sha256=round29_engine()["wheel_sha256"], sizing_sha256=args.round29_sizing_sha256,
                    schedule_sha256=args.round29_schedule_sha256, approval_sha256=args.round29_approval_sha256 or "",
                    reassignment_sha256=moved, list_sha256=args.list_sha256)
    elif route == "panel":
        v = round29_doc(args.round29_verdict, args.round29_verdict_sha256, "LHF on the panel (the Stage B readout)")
        if v.get("tool") != ROUND29_VERDICT_TOOL or v.get("verdict") != "HELPS" or v.get("build_head") != head:
            raise SystemExit(f"Round 29: {args.round29_verdict} is not a Stage B readout with verdict HELPS at {head}")
        receipt("helps", verdict_sha256=args.round29_verdict_sha256)
        if not lhf or sorted(args.agents) != list(ROUND29_AGENTS) or (args.seed_offset, args.seeds) != (100000, 300):
            raise SystemExit(f"Round 29 panel: {rss.ROUND29_ARMS[1]} x {ROUND29_AGENTS} on 100000 + 300 only")
    if round29_h2() != (route in ROUND29_H2_ROUTES):
        raise SystemExit(f"Round 29: the live H2 debug check ({ROUND29_H2_ENV}=1) runs in the smoke and only there "
                         f"(route {route}, check {'on' if round29_h2() else 'off'})")
    adm = round29_admission_doc(route, arm, per)
    os.environ[rss.ROUND29_ADMISSION_ENV] = json.dumps(adm, sort_keys=True)
    return lists


ROUND29_STAGE_A_MACHINE = "mac"                         # section 7: Stage A (both arms) on the Mac; S5 prices Mac hours


def round29_engine() -> dict:
    from balatro_wrappers import engine_provenance
    return engine_provenance()


def round29_launch_check(out: Path, args, th: dict) -> None:
    """Review r2 F and G, before anything is written to --out or any worker starts: the scheduled host (Stage A on the
    Mac), this machine's exact platform wheel, each copy's model sha256 and the thresholds equal the frozen pins the
    checker reads (shop22_check.PLATFORM_ENGINES, shop20_check.PINS, Round 27's recorded identities); an output that
    already holds checkpoint or result evidence needs its matching manifest (round27_manifest refuses a stale one)."""
    import hashlib

    import round28_check as r28
    import shop20_check as s20
    import shop22_check as c22
    route, machine = args.round29_production or "panel", round28_machine()
    if route == "A" and machine != ROUND29_STAGE_A_MACHINE:
        raise SystemExit(f"Round 29 Stage A runs on the {ROUND29_STAGE_A_MACHINE} (section 7), not {machine}")
    eng, want = round29_engine(), c22.PLATFORM_ENGINES[machine]
    if {k: eng.get(k) for k in want} != want:
        raise SystemExit(f"Round 29: the engine {({k: eng.get(k) for k in want})} is not the pinned {machine} wheel")
    for agent in args.agents:
        k = ROUND29_AGENTS.index(agent) + 1
        got = hashlib.sha256((ROOT / agent_row(agent)[0]).read_bytes()).hexdigest()
        if got != s20.PINS[k]:
            raise SystemExit(f"Round 29: {agent}'s model sha256 {got[:16]} is not the pin {s20.PINS[k][:16]}")
        if th != r28.recorded_identity(k).get("thresholds"):
            raise SystemExit(f"Round 29: thresholds {th} are not Round 27's recorded thresholds of copy {k}")
    if not (out / "manifest.json").exists() and ((out / "results.json").exists() or
                                                 (out / "results.json.gz").exists() or any((out / "ckpt").glob("*"))):
        raise SystemExit(f"Round 29: {out} holds checkpoints or results but no manifest; use a new --out")


def round29_record_precheck(args) -> None:
    """Round 29's export of the descriptive 300-deal LHF panel after HELPS: `--record-from` the panel's results with
    `--record`, the logged HELPS readout and the PASS `panel` receipt of round29_check (the panel validity gate passed;
    it binds the readout and the results file's sha256). The results bytes are read once. Plays nothing."""
    import gzip
    import hashlib

    import rust_scripted_shop as rss
    if not (args.record and args.round29_head):
        raise SystemExit("Round 29: --record-from needs --record and --round29-head (the panel's build head)")
    if args.round29_production or args.deal_list or args.lh_deal_list or args.expect or args.out:
        raise SystemExit("Round 29: --record-from records the HELPS panel only (no production flag, list or --out)")
    if args.arms != [rss.ROUND29_ARMS[1]] or sorted(args.agents) != list(ROUND29_AGENTS) or \
            (args.seed_offset, args.seeds) != (100000, 300):
        raise SystemExit(f"Round 29: the panel row is {rss.ROUND29_ARMS[1]} x {ROUND29_AGENTS} on 100000 + 300")
    v = round29_doc(args.round29_verdict, args.round29_verdict_sha256, "the panel export (the Stage B readout)")
    if v.get("tool") != ROUND29_VERDICT_TOOL or v.get("verdict") != "HELPS" or v.get("build_head") != args.round29_head:
        raise SystemExit(f"Round 29: {args.round29_verdict} is not a Stage B readout with verdict HELPS")
    raw = Path(args.record_from).read_bytes()
    round29_receipt(args.round29_receipt, args.round29_receipt_sha256, "panel", args.round29_head,
                    verdict_sha256=args.round29_verdict_sha256, results_sha256=hashlib.sha256(raw).hexdigest())
    text = gzip.decompress(raw) if str(args.record_from).endswith(".gz") else raw
    args.round28_record = check_results_for_record(json.loads(text), args.record_from, args.agents, args.arms,
                                                   args.seeds, args.seed_offset)
    per = {a: list(range(args.seed_offset, args.seed_offset + args.seeds)) for a in args.agents}
    adm = {"route": "panel", "pairs": {arm: per for arm in args.arms}}   # the reserved-block scan before recording
    os.environ[rss.ROUND29_ADMISSION_ENV] = json.dumps(adm, sort_keys=True)
    return None


def round29_manifest(out: Path, args, lists: dict | None) -> None:
    """Round 29: Round 27's strict manifest at --round29-head, tagged `round29` with the route, the admission's sha256
    and the hashes of the inputs that admitted it (list, receipt, sizing record, schedule, approval, verdict)."""
    import hashlib

    import rust_scripted_shop as rss
    adm = os.environ.get(rss.ROUND29_ADMISSION_ENV, "")
    tag = {"round29": json.loads(adm)["route"] if adm else "",
           "admission_sha256": hashlib.sha256(adm.encode()).hexdigest() if adm else "",
           "inputs": {"list_sha256": args.list_sha256 or "", "h2_check": "1" if round29_h2() else "0",
                      **{f"{x}_sha256": getattr(args, f"round29_{x}_sha256") or ""
                         for x in ("receipt", "sizing", "schedule", "approval", "verdict", "reassignment")}}}
    round27_manifest(out, args, lists, want_head=args.round29_head, tag=tag, label="Round 29",
                     file_sha256=args.list_sha256 if lists else None)


def round28_record_precheck(args) -> None:
    """Round 28's export of the descriptive 300-deal B1 panel (plan section 8, Stage 2 HELPS): `--record-from` the
    panel's results file with `--record`, the logged HELPS verdict and the PASS `panel` receipt of round28_check (which
    validated that complete, verdict-authorized out and binds the verdict and the results file's sha256). The results
    bytes are read once: hashed against the receipt, then parsed and checked as the ordinary --record-from does; the
    parsed results ride on `args.round28_record`. Plays nothing."""
    import gzip
    import hashlib

    import rust_scripted_shop as rss
    if not (args.record and args.round28_head):
        raise SystemExit("Round 28: --record-from needs --record and --round28-head (the panel's build head)")
    if args.round28_production or args.deal_list or args.lh_deal_list or args.expect or args.out or \
            args.round27_production or args.round27_head or args.shop25_production:
        raise SystemExit("Round 28: --record-from records the HELPS panel only (no production flag, list or --out)")
    if args.arms != [rss.ROUND28_ARMS[1]] or sorted(args.agents) != list(ROUND28_AGENTS) or \
            (args.seed_offset, args.seeds) != (rss.ROUND28_ROUTES["panel"][0][0], 300):
        raise SystemExit(f"Round 28: the panel row is {rss.ROUND28_ARMS[1]} x {ROUND28_AGENTS} on 100000 + 300")
    v = _hashed_doc(args.round28_verdict, args.verdict_sha256, "the panel export (the Stage 2 verdict)")
    if v.get("tool") != ROUND28_VERDICT_TOOL or v.get("route") != "HELPS":
        raise SystemExit(f"Round 28: {args.round28_verdict} is not a Stage 2 readout with route HELPS")
    raw = Path(args.record_from).read_bytes()          # read once: hashed against the receipt, then parsed
    round28_receipt(args.round28_receipt, args.receipt_sha256, "panel", args.round28_head,
                    verdict_sha256=args.verdict_sha256, results_sha256=hashlib.sha256(raw).hexdigest())
    text = gzip.decompress(raw) if str(args.record_from).endswith(".gz") else raw
    args.round28_record = check_results_for_record(json.loads(text), args.record_from, args.agents, args.arms,
                                                   args.seeds, args.seed_offset)
    per = {a: list(range(args.seed_offset, args.seed_offset + args.seeds)) for a in args.agents}
    adm = {"route": "panel", "pairs": {arm: per for arm in args.arms}}   # the reserved-block scan before recording
    os.environ[rss.ROUND28_ADMISSION_ENV] = json.dumps(adm, sort_keys=True)
    return None


def round28_manifest(out: Path, args, lists: dict | None) -> None:
    """Round 28: Round 27's strict manifest at --round28-head, tagged `round28` with the route, the admission's sha256
    and the hashes of the inputs that admitted it (list, sizing record, verdict, gate receipt, Linux amendment)."""
    import hashlib

    import rust_scripted_shop as rss
    adm = os.environ.get(rss.ROUND28_ADMISSION_ENV, "")
    tag = {"round28": json.loads(adm)["route"] if adm else "", "admission_sha256": hashlib.sha256(adm.encode()).hexdigest()
           if adm else "", "inputs": {"list_sha256": args.list_sha256 or "", "sizing_sha256": args.sizing_sha256 or "",
                                      "verdict_sha256": args.verdict_sha256 or "", "receipt_sha256": args.receipt_sha256
                                      or "", "amendment_sha256": args.amendment_sha256 or ""}}
    round27_manifest(out, args, lists, want_head=args.round28_head, tag=tag, label="Round 28",
                     file_sha256=args.list_sha256 if lists else None)


ROUND30_FLAGS = ("round30_production", "round30_head", *(f"round30_{x}{s}" for x in (
    "receipt", "sizing", "schedule", "approval", "amendment", "reassignment", "verdict") for s in ("", "_sha256")))
ROUND30_AGENTS = ROUND28_AGENTS                          # the frozen copies (plan section 2)
ROUND30_RECEIPT_TOOL, ROUND30_SIZING_TOOL = "round30_check receipt", "round30_check sizing"
ROUND30_VERDICT_TOOL, ROUND30_APPROVAL_KEY = "round30_check stageB", "round30_stageB_N_off"
ROUND30_REASSIGN_TOOL, ROUND30_AMENDMENT_TOOL = "round30 reassignment", "round30 amendment 7.6 (ii)"
ROUND30_N_STEP, ROUND30_N_MIN, ROUND30_N_LAUNCH, ROUND30_N_MAX = 50, 400, 1200, 2440
ROUND30_BLOCK_OFFERED = 1220                            # offered deals of 983000-985999 on the F1 list (8.1)
ROUND30_STOPS = ("S1", "S2", "S3")
ROUND30_REGIONS = ("launch", "council")
ROUND30_STAGE_A_MACHINE = "mac"                         # section 7: Stage A on the Mac
ROUND30_CRASH_MARKER = "round30_crash_dir.json"         # A1.6: the run's own BALATRO_CRASH_DIR, bound by this file
# The frozen lists (plan section 7; round30_check.py lists on the pinned Round 29 archive and the F1 list, committed
# under notes/decisions/rust_port/round30/lists/): a smoke or Stage A launch plays one of these exact files.
ROUND30_LIST_DIR = "notes/decisions/rust_port/round30/lists"
ROUND30_LISTS = {"smoke": {"smoke.txt": "a37551d5fb3a1fd306d345a04a2e03d98ea3c477931e104d059a590fb1a40513",
                           "smoke_ext.txt": "f2d0e54a0e5f1fe549c7dd82549a5eb8e371bf4615e5bacd1e71cf60a27261c7"},
                 "A": {"stageA_treatment.txt": "1c30da66742507ce80c5b45010114e635f53862132adf856bdba253f9eba029d",
                       "stageA_skip.txt": "fcf42423b8677607d632d03434560da560314133ec944e103292e3e072b8cf6a",
                       "stageA_rerun.txt": "1c0ee68cc1fc2cac84baedcf4b21b36da1afa7eeb5e718bb2b437b9c60f4f258"}}
ROUND30_A_LIST = {"LHF2RR78DCAOa4": ("stageA_treatment.txt", "stageA_skip.txt"), "LHF2RR78AOa4": ("stageA_rerun.txt",)}


def round30_doc(path: str | None, sha: str | None, what: str) -> dict:
    """A committed Round 30 JSON record whose bytes hash to the logged sha256 (else SystemExit)."""
    import hashlib
    if not (path and sha):
        raise SystemExit(f"Round 30: {what} needs the file and its logged sha256")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise SystemExit(f"Round 30: {path}: sha256 {hashlib.sha256(raw).hexdigest()} is not the logged {sha}")
    return json.loads(raw)


def round30_receipt(path: str | None, sha: str | None, gate: str, head: str | None, need: tuple = (), **binds) -> dict:
    """A round30_check gate receipt (written only on that gate's PASS) whose bytes hash to the logged sha256, for
    `gate` at build head `head`, binding each of `binds` and naming every key of `need`; else SystemExit."""
    doc = round30_doc(path, sha, f"the {gate} receipt")
    got = doc.get("binds") or {}
    bad = [k for k, v in binds.items() if got.get(k) != v] + [k for k in need if not got.get(k)]
    if doc.get("tool") != ROUND30_RECEIPT_TOOL or doc.get("gate") != gate or doc.get("status") != "PASS" or \
            not head or doc.get("build_head") != head or bad:
        raise SystemExit(f"Round 30: {path} is not a PASS {gate} receipt at build head {head} binding {binds} "
                         f"(tool {doc.get('tool')!r}, gate {doc.get('gate')!r}, status {doc.get('status')!r}, head "
                         f"{doc.get('build_head')!r}, unbound {bad})")
    return doc


def round30_n_off(sz: dict, head: str | None) -> tuple[int, str]:
    """(N_off, region) of a passed Stage A sizing record bound to the build (7.6): tool, PASS, `go`, S1-S3 clear, the
    region launch or council, N_off a multiple of 50 in 400-2,440 (at most 1,200 in the launch region); else
    SystemExit."""
    n, stops, region = sz.get("N_off"), sz.get("stop_rules") or {}, sz.get("region")
    ok = sz.get("tool") == ROUND30_SIZING_TOOL and sz.get("status") == "PASS" and sz.get("go") is True and \
        sz.get("build_head") == head and sorted(stops) == list(ROUND30_STOPS) and \
        all(v is False for v in stops.values()) and region in ROUND30_REGIONS and isinstance(n, int) and \
        not isinstance(n, bool) and ROUND30_N_MIN <= n <= ROUND30_N_MAX and n % ROUND30_N_STEP == 0 and \
        (region == "council" or n <= ROUND30_N_LAUNCH)
    if not ok:
        raise SystemExit(f"Round 30: not a passed Stage A sizing record at build head {head} with S1-S3 clear, a launch "
                         f"or council region and N_off a multiple of {ROUND30_N_STEP} in {ROUND30_N_MIN}-"
                         f"{ROUND30_N_MAX} (tool {sz.get('tool')!r}, status {sz.get('status')!r}, go {sz.get('go')!r}, "
                         f"head {sz.get('build_head')!r}, stops {stops}, region {region!r}, N_off {n!r})")
    return n, region


def round30_parse_schedule(raw: bytes) -> tuple[dict, list[dict]]:
    """chunks.tsv of `round30_check schedule`: '# key value' binding lines (sizing_sha256, amendment_sha256 or '-',
    N_off), then the header chunk, block, machine, offered, screen and one row per chunk (deals space-separated,
    '-' for none)."""
    meta, rows = {}, []
    lines = raw.decode().splitlines()
    body = [x for x in lines if x.strip() and not x.startswith("#")]
    for x in lines:
        if x.startswith("# "):
            k, _, v = x[2:].partition(" ")
            meta[k] = v.strip()
    if not body or body[0].split("\t") != ["chunk", "block", "machine", "offered", "screen"]:
        raise SystemExit("Round 30: the schedule's header must be chunk, block, machine, offered, screen")
    for i, x in enumerate(body[1:]):
        c, b, m, off, scr = x.split("\t")
        if int(c) != i or m not in ("mac", "linux") or b not in ("983000", "953000"):
            raise SystemExit(f"Round 30: schedule row {i} is not chunk {i} in block 983000|953000 on mac|linux")
        rows.append({"chunk": i, "block": int(b), "machine": m, "offered": [int(d) for d in off.split()],
                     "screen": [] if scr == "-" else [int(d) for d in scr.split()]})
    return meta, rows


def round30_schedule(path: str | None, sha: str | None, n_off: int, sizing_sha: str | None,
                     amendment_sha: str | None) -> list[dict]:
    """The hashed chunk schedule, bound to the sizing record (and on a two-block schedule to the amendment), holding
    exactly N_off offered deals; else SystemExit. round30_check verifies the deals against the F1 lists and hash rules."""
    import hashlib
    if not (path and sha):
        raise SystemExit("Round 30 Stage B: the chunk schedule needs the file and its logged sha256")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise SystemExit(f"Round 30: {path}: sha256 {hashlib.sha256(raw).hexdigest()} is not the logged {sha}")
    meta, rows = round30_parse_schedule(raw)
    two = n_off > ROUND30_BLOCK_OFFERED
    if meta.get("sizing_sha256") != sizing_sha or meta.get("N_off") != str(n_off) or \
            meta.get("amendment_sha256") != (amendment_sha if two else "-"):
        raise SystemExit(f"Round 30: {path} does not bind this sizing record, N_off {n_off} and "
                         f"{'the amendment' if two else 'no amendment'} ({meta})")
    if sum(len(r["offered"]) for r in rows) != n_off or (not two and any(r["block"] != 983000 for r in rows)):
        raise SystemExit(f"Round 30: {path} does not schedule exactly N_off = {n_off} offered deals in its blocks")
    return rows


def round30_exact_schedule(rows: list[dict], n_off: int, sz: dict, args) -> None:
    """Review r1 finding 5, at the launch boundary: the schedule's chunks are exactly the ones the pinned F1 lists and
    the hash rules give for N_off (round30_schedule, which imports no dc_rule); on a two-block schedule every check on
    the dated amendment's own evidence passes (complete second F1 and boss lists, the two-machine block check, the 25%
    offer floor and N_off - 1,220 offered deals, the exact schedule's body hash, M and T). Else SystemExit."""
    import round30_schedule as rs30
    try:
        L1, L2 = rs30.f1_list(rs30.F1_B), None
        if n_off > ROUND30_BLOCK_OFFERED:
            am = round30_doc(args.round30_amendment, args.round30_amendment_sha256, "a two-block Stage B schedule")
            bad, L2, _ = rs30.two_block_failures(am, n_off, sz.get("inputs") or {}, L1,
                                                 Path(args.round30_amendment).parent)
            if bad:
                raise SystemExit(f"Round 30: the 7.6 (ii) amendment's checks fail: {'; '.join(bad[:5])}")
        bad = rs30.schedule_failures(rows, n_off, L1, L2)
    except rs30.Refused as e:
        raise SystemExit(f"Round 30: the schedule cannot be rebuilt ({e})") from None
    if bad:
        raise SystemExit(f"Round 30: the chunk schedule is not the exact schedule of N_off {n_off}: {'; '.join(bad[:3])}")


def round30_host(row: dict, head: str | None, sizing_sha: str | None, schedule_sha: str | None, path,
                 sha: str | None) -> tuple[str, str]:
    """A Stage B chunk's machine and the sha256 of its reassignment record ('' for none), as Round 29's: one whole
    unstarted chunk moved to the other machine by a logged, dated record bound to the schedule, build and sizing."""
    import re
    if not (path or sha):
        return row["machine"], ""
    doc = round30_doc(path, sha, f"chunk {row['chunk']}'s reassignment record")
    want = {"tool": ROUND30_REASSIGN_TOOL, "schedule_sha256": schedule_sha, "build_head": head,
            "sizing_sha256": sizing_sha, "chunk": row["chunk"], "from": row["machine"], "prior_launches": []}
    bad = sorted(k for k, v in want.items() if doc.get(k) != v or v in (None, ""))
    bad += [k for k, ok in (("unstarted", doc.get("unstarted") is True),
                            ("to", doc.get("to") in ("mac", "linux") and doc.get("to") != doc.get("from")),
                            ("logged", bool(re.match(r"\d{4}-\d{2}-\d{2}", str(doc.get("logged") or ""))))) if not ok]
    if bad:
        raise SystemExit(f"Round 30: {path} is not a reassignment record of unstarted chunk {row['chunk']} (differs "
                         f"in {bad})")
    return doc["to"], sha


def round30_admission_doc(route: str, arm: str, per: dict, amendment_sha: str = "") -> dict:
    """The verified admission a Round 30 precheck passes to the workers (its sha256 is the manifest's
    admission_sha256; round30_check recomputes it)."""
    return {"route": route, "pairs": {arm: {a: [int(x) for x in v] for a, v in per.items() if v}},
            **({"amendment_sha256": amendment_sha} if amendment_sha else {})}


def round30_precheck(args) -> dict[str, list[int]] | None:
    """Round 30 (plan section 10, the frozen deal permissions and admission): every Round 30 route fails closed before
    any game. Verifies the logged build head, the committed list (smoke, Stage A) and gate-artifact hashes (the smoke
    receipt before Stage A and before the smoke extension; the passed sizing record, the council's confirmation in the
    council region, the dated amendment on a two-block schedule and the bound chunk schedule before any Stage B job;
    the chunk-control receipt before a chunk's treatment; the HELPS receipt and readout before the panel), the admitted
    arm / copy / deal set, then passes the verified admission to the workers in ROUND30_ADMISSION_ENV."""
    import hashlib

    import rust_scripted_shop as rss
    if dup := sorted({a for a in args.agents if args.agents.count(a) > 1}):
        raise SystemExit(f"Round 30: --agents names {dup} more than once")
    if args.record_from:
        return round30_record_precheck(args)
    head = args.round30_head
    if not (args.out and head):
        raise SystemExit("Round 30: a run needs --out and --round30-head (the logged build head)")
    if args.record or args.deal_list or args.expect:
        raise SystemExit("Round 30: no --record, --deal-list or --expect (the checker reads the outs)")
    other = [k for k in ("aov_production", "shop20_production", "shop21_production", "shop22_production",
                         "shop25_production", "round27_production", "round27_head", "round28_production",
                         "round28_head", "round28_sizing", "sizing_sha256", "round28_verdict", "verdict_sha256",
                         "round28_receipt", "receipt_sha256", "round28_amendment", "amendment_sha256", *ROUND29_FLAGS)
             if getattr(args, k)]
    if other:
        raise SystemExit(f"Round 30: no other round's route flag ({other}); --round30-production is mutually exclusive")
    if over := [k for k in SCORER_OVERRIDES if k in os.environ]:
        raise SystemExit(f"Round 30: a run starts without scorer overrides; unset {over}")
    if len(args.arms) != 1 or args.arms[0] not in rss.ROUND30_ARMS:
        raise SystemExit(f"Round 30: one arm per launch, one of {rss.ROUND30_ARMS} (not {args.arms})")
    arm = args.arms[0]
    dc = rss.dc_arm(arm)
    if bad := [a for a in args.agents if a not in ROUND30_AGENTS]:
        raise SystemExit(f"Round 30: the frozen copies {ROUND30_AGENTS} only, not {bad}")
    route = args.round30_production or ("panel" if (args.round30_verdict or args.round30_verdict_sha256) else None)
    if route is None:
        raise SystemExit("Round 30: name the route: --round30-production smoke|A|B, or the panel's HELPS verdict")
    stray = {"smoke": ("sizing", "schedule", "approval", "amendment", "verdict", "reassignment"),
             "A": ("sizing", "schedule", "approval", "amendment", "verdict", "reassignment"),
             "B": ("verdict",), "panel": ("sizing", "schedule", "approval", "amendment", "reassignment")}[route]
    if bad := [x for x in stray if getattr(args, f"round30_{x}") or getattr(args, f"round30_{x}_sha256")]:
        raise SystemExit(f"Round 30 route {route}: {bad} do not belong to it")
    receipt = lambda gate, need=(), **b: round30_receipt(args.round30_receipt, args.round30_receipt_sha256,  # noqa: E731
                                                         gate, head, need, **b)
    lists, amend = None, ""
    if route != "panel":
        if not (args.lh_deal_list and args.list_sha256):
            raise SystemExit(f"Round 30 route {route}: plays a committed list only (--lh-deal-list and --list-sha256)")
        raw = Path(args.lh_deal_list).read_bytes()      # read once: these bytes are hashed, parsed and sent to workers
        got = hashlib.sha256(raw).hexdigest()
        if got != args.list_sha256:
            raise SystemExit(f"--lh-deal-list {args.lh_deal_list}: sha256 {got} is not the logged {args.list_sha256}")
        if route in ROUND30_LISTS:                     # smoke and A: one of the frozen lists, by its bytes
            names = {sha: n for n, sha in ROUND30_LISTS[route].items()}
            if got not in names or (route == "A" and names[got] not in ROUND30_A_LIST[arm]):
                raise SystemExit(f"Round 30 route {route}: --lh-deal-list is not a frozen "
                                 f"{ROUND30_A_LIST[arm] if route == 'A' else 'smoke or smoke extension'} list "
                                 f"({ROUND30_LIST_DIR}; sha256 {got})")
        lists = read_deal_list(args.lh_deal_list, args.agents, allow_empty=True, text=raw.decode())
    elif args.lh_deal_list or args.list_sha256:
        raise SystemExit("Round 30 panel: the 300-deal range, no list")
    per = lists if lists is not None else {a: list(range(args.seed_offset, args.seed_offset + args.seeds))
                                           for a in args.agents}
    deals = [x for v in per.values() for x in v]
    if not deals:
        raise SystemExit("Round 30: no listed game (an empty list completes its chunk after validation; no launch)")
    if not all(any(lo <= x <= hi for lo, hi in rss.ROUND30_ROUTES[route]) for x in deals):
        raise SystemExit(f"Round 30 route {route}: deals in {rss.ROUND30_ROUTES[route]} only")
    if arm not in rss.ROUND30_ROUTE_ARMS[route]:
        raise SystemExit(f"Round 30 route {route}: arms {rss.ROUND30_ROUTE_ARMS[route]} only")
    if route == "smoke":                               # the extension only on the admission of uncovered initial outs
        if args.list_sha256 == ROUND30_LISTS["smoke"]["smoke_ext.txt"]:
            receipt("smoke-extension", need=("initial_results",), list_sha256=ROUND30_LISTS["smoke"]["smoke.txt"],
                    extension_sha256=ROUND30_LISTS["smoke"]["smoke_ext.txt"])
        elif args.round30_receipt or args.round30_receipt_sha256:
            raise SystemExit("Round 30 smoke: the initial list launches without a receipt")
    if route == "A":                                   # Stage A requires the passed smoke receipt of the frozen list
        receipt("smoke", list_sha256=ROUND30_LISTS["smoke"]["smoke.txt"])
    elif route == "B":
        sz = round30_doc(args.round30_sizing, args.round30_sizing_sha256, "Stage B (the Stage A sizing record)")
        n, region = round30_n_off(sz, head)
        if region == "council":                        # the council confirmed this exact N_off and schedule
            ap = round30_doc(args.round30_approval, args.round30_approval_sha256, f"N_off = {n} (council region)")
            if ap.get(ROUND30_APPROVAL_KEY) != n or ap.get("sizing_sha256") != args.round30_sizing_sha256 or \
                    ap.get("schedule_sha256") != args.round30_schedule_sha256:
                raise SystemExit(f"Round 30: {args.round30_approval} does not confirm N_off = {n} for this sizing record "
                                 f"and this exact schedule")
        elif args.round30_approval or args.round30_approval_sha256:
            raise SystemExit("Round 30: the launch region needs no council confirmation")
        if n > ROUND30_BLOCK_OFFERED:                  # 7.6 (ii): the dated amendment admits the two-block schedule
            am = round30_doc(args.round30_amendment, args.round30_amendment_sha256, "a two-block Stage B schedule")
            if am.get("tool") != ROUND30_AMENDMENT_TOOL or am.get("N_off") != n or not am.get("logged") or \
                    not sz.get("pending_sizing_sha256") or am.get("sizing_sha256") != sz.get("pending_sizing_sha256") or \
                    region != "council" or sz.get("amendment_sha256") != args.round30_amendment_sha256:
                raise SystemExit(f"Round 30: {args.round30_amendment} is not the dated 7.6 (ii) amendment for N_off "
                                 f"{n} that this sizing record names (bound to the pending record it came from)")
            amend = args.round30_amendment_sha256
        elif args.round30_amendment or args.round30_amendment_sha256:
            raise SystemExit("Round 30: a one-block schedule needs no amendment")
        rows = round30_schedule(args.round30_schedule, args.round30_schedule_sha256, n, args.round30_sizing_sha256,
                                amend or None)
        round30_exact_schedule(rows, n, sz, args)
        ds = set(deals)
        row = next((r for r in rows if ds <= set(r["offered"]) | set(r["screen"])), None)
        if row is None:
            raise SystemExit("Round 30 Stage B: the deals are not inside one scheduled chunk")
        host, moved = round30_host(row, head, args.round30_sizing_sha256, args.round30_schedule_sha256,
                                   args.round30_reassignment, args.round30_reassignment_sha256)
        if host != round28_machine():
            raise SystemExit(f"Round 30 Stage B: chunk {row['chunk']} is scheduled on {host}"
                             f"{' (reassigned)' if moved else ''}, not {round28_machine()}")
        whole = sorted(row["offered"] + row["screen"])
        if not dc:                                     # the control: all three copies on the chunk's whole deal set
            if sorted(args.agents) != list(ROUND30_AGENTS) or any(sorted(per[a]) != whole for a in args.agents) or \
                    args.round30_receipt or args.round30_receipt_sha256:
                raise SystemExit(f"Round 30 Stage B: a control list holds all three copies {ROUND30_AGENTS} on chunk "
                                 f"{row['chunk']}'s offered and screen-check deals, without a receipt")
        else:                                          # the treatment: the chunk's passed control receipt
            receipt("chunk-control", need=("control_results_sha256",), chunk=row["chunk"], machine=round28_machine(),
                    wheel_sha256=round29_engine()["wheel_sha256"], sizing_sha256=args.round30_sizing_sha256,
                    schedule_sha256=args.round30_schedule_sha256, approval_sha256=args.round30_approval_sha256 or "",
                    amendment_sha256=amend, reassignment_sha256=moved, list_sha256=args.list_sha256)
    elif route == "panel":
        v = round30_doc(args.round30_verdict, args.round30_verdict_sha256, "DC on the panel (the Stage B readout)")
        if v.get("tool") != ROUND30_VERDICT_TOOL or v.get("verdict") != "HELPS" or v.get("build_head") != head:
            raise SystemExit(f"Round 30: {args.round30_verdict} is not a Stage B readout with verdict HELPS at {head}")
        receipt("helps", verdict_sha256=args.round30_verdict_sha256)
        if not dc or sorted(args.agents) != list(ROUND30_AGENTS) or (args.seed_offset, args.seeds) != (100000, 300):
            raise SystemExit(f"Round 30 panel: {rss.ROUND30_ARMS[1]} x {ROUND30_AGENTS} on 100000 + 300 only")
    adm = round30_admission_doc(route, arm, per, amend)
    os.environ[rss.ROUND30_ADMISSION_ENV] = json.dumps(adm, sort_keys=True)
    return lists


def round30_launch_check(out: Path, args, th: dict) -> None:
    """Before anything is written to --out or any worker starts: Stage A on the Mac, this machine's exact platform
    wheel, each copy's model sha256 and the thresholds equal the frozen pins, and an out holding evidence has its
    manifest (Round 29's checks, Round 30's route)."""
    import hashlib

    import round28_check as r28
    import shop20_check as s20
    import shop22_check as c22
    route, machine = args.round30_production or "panel", round28_machine()
    if route == "smoke" and not os.environ.get("BALATRO_CRASH_DIR"):
        raise SystemExit("Round 30 smoke: each run sets its own BALATRO_CRASH_DIR (A1.6)")
    if route == "A" and machine != ROUND30_STAGE_A_MACHINE:
        raise SystemExit(f"Round 30 Stage A runs on the {ROUND30_STAGE_A_MACHINE} (section 7), not {machine}")
    eng, want = round29_engine(), c22.PLATFORM_ENGINES[machine]
    if {k: eng.get(k) for k in want} != want:
        raise SystemExit(f"Round 30: the engine {({k: eng.get(k) for k in want})} is not the pinned {machine} wheel")
    for agent in args.agents:
        k = ROUND30_AGENTS.index(agent) + 1
        got = hashlib.sha256((ROOT / agent_row(agent)[0]).read_bytes()).hexdigest()
        if got != s20.PINS[k]:
            raise SystemExit(f"Round 30: {agent}'s model sha256 {got[:16]} is not the pin {s20.PINS[k][:16]}")
        if th != r28.recorded_identity(k).get("thresholds"):
            raise SystemExit(f"Round 30: thresholds {th} are not the recorded thresholds of copy {k}")
    if not (out / "manifest.json").exists() and ((out / "results.json").exists() or
                                                 (out / "results.json.gz").exists() or any((out / "ckpt").glob("*"))):
        raise SystemExit(f"Round 30: {out} holds checkpoints or results but no manifest; use a new --out")


def round30_record_precheck(args) -> None:
    """Round 30's export of the descriptive 300-deal DC panel after HELPS: `--record-from` the panel's results with
    `--record`, the logged HELPS readout and the PASS `panel` receipt of round30_check. Plays nothing."""
    import gzip
    import hashlib

    import rust_scripted_shop as rss
    if not (args.record and args.round30_head):
        raise SystemExit("Round 30: --record-from needs --record and --round30-head (the panel's build head)")
    if args.round30_production or args.deal_list or args.lh_deal_list or args.expect or args.out:
        raise SystemExit("Round 30: --record-from records the HELPS panel only (no production flag, list or --out)")
    if args.arms != [rss.ROUND30_ARMS[1]] or sorted(args.agents) != list(ROUND30_AGENTS) or \
            (args.seed_offset, args.seeds) != (100000, 300):
        raise SystemExit(f"Round 30: the panel row is {rss.ROUND30_ARMS[1]} x {ROUND30_AGENTS} on 100000 + 300")
    v = round30_doc(args.round30_verdict, args.round30_verdict_sha256, "the panel export (the Stage B readout)")
    if v.get("tool") != ROUND30_VERDICT_TOOL or v.get("verdict") != "HELPS" or v.get("build_head") != args.round30_head:
        raise SystemExit(f"Round 30: {args.round30_verdict} is not a Stage B readout with verdict HELPS")
    raw = Path(args.record_from).read_bytes()
    round30_receipt(args.round30_receipt, args.round30_receipt_sha256, "panel", args.round30_head,
                    verdict_sha256=args.round30_verdict_sha256, results_sha256=hashlib.sha256(raw).hexdigest())
    text = gzip.decompress(raw) if str(args.record_from).endswith(".gz") else raw
    args.round28_record = check_results_for_record(json.loads(text), args.record_from, args.agents, args.arms,
                                                   args.seeds, args.seed_offset)
    per = {a: list(range(args.seed_offset, args.seed_offset + args.seeds)) for a in args.agents}
    adm = {"route": "panel", "pairs": {arm: per for arm in args.arms}}
    os.environ[rss.ROUND30_ADMISSION_ENV] = json.dumps(adm, sort_keys=True)
    return None


def round30_crash_marker(out: Path) -> str:
    """A1.6 (review r1 finding 6): this run's own crash dir. The first start writes ROUND30_CRASH_MARKER (the tool and
    this --out) into an empty $BALATRO_CRASH_DIR; a resume into the same --out finds it unchanged; a dir that holds
    another run's marker or other files is refused. Returns the marker's sha256 (the manifest binds it; the checker
    matches each transferred dir by it). '' when the variable is unset (routes other than the smoke)."""
    import datetime as dt
    import hashlib
    raw = os.environ.get("BALATRO_CRASH_DIR")
    if not raw:
        return ""
    d = Path(raw)
    d.mkdir(parents=True, exist_ok=True)
    f, want = d / ROUND30_CRASH_MARKER, {"tool": "round30 crash dir", "out": str(Path(out).resolve())}
    if f.exists():
        doc = json.loads(f.read_text())
        if {k: doc.get(k) for k in want} != want:
            raise SystemExit(f"Round 30: crash dir {d} belongs to another run ({doc.get('out')}); one dir per run")
    elif any(d.iterdir()):
        raise SystemExit(f"Round 30: crash dir {d} is not empty; each run starts with its own empty crash dir")
    else:
        f.write_text(json.dumps({**want, "created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")},
                                sort_keys=True))
    return hashlib.sha256(f.read_bytes()).hexdigest()


def round30_manifest(out: Path, args, lists: dict | None) -> None:
    """Round 30: Round 27's strict manifest at --round30-head, tagged `round30` with the route, the admission's sha256
    and the hashes of the inputs that admitted it, plus the DC module and recorder digests (7.3 code binding)."""
    import hashlib

    import blind_recorder as br
    import public_view as pv
    import rust_scripted_shop as rss
    adm = os.environ.get(rss.ROUND30_ADMISSION_ENV, "")
    dc_sha = hashlib.sha256((ROOT / "scripts" / "dc_rule.py").read_bytes()).hexdigest()
    tag = {"round30": json.loads(adm)["route"] if adm else "",
           "admission_sha256": hashlib.sha256(adm.encode()).hexdigest() if adm else "",
           "inputs": {"list_sha256": args.list_sha256 or "",
                      **{f"{x}_sha256": getattr(args, f"round30_{x}_sha256") or ""
                         for x in ("receipt", "sizing", "schedule", "approval", "amendment", "reassignment", "verdict")}},
           "code": {"dc_rule_sha256": dc_sha, "recorder": hashlib.sha256(json.dumps(br.CONFIG, sort_keys=True)
                                                                         .encode()).hexdigest(),
                    "v2_digest": pv.digest()},
           "crash_marker_sha256": round30_crash_marker(out)}
    round27_manifest(out, args, lists, want_head=args.round30_head, tag=tag, label="Round 30",
                     file_sha256=args.list_sha256 if lists else None)


def deal_list_sha(lists: dict[str, list[int]]) -> str:
    import hashlib
    return hashlib.sha256(json.dumps(lists, sort_keys=True).encode()).hexdigest()


def pin_manifest(out: Path, args, lists: dict | None) -> None:
    """shop26: `<out>/manifest.json` with the deals, agents, arms, every (agent, arm) identity digest, the git commit
    and the engine. Written at the first start; a restart into the same --out refuses unless it matches exactly, except
    that a Stage B (deal-list) restart ignores the git commit and dirty notes: the code sha256s inside each identity
    bind the code (stageB_prereg.md section 8)."""
    import hashlib
    import subprocess
    g = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True)
    if lists and g.returncode != 0:
        raise SystemExit(f"shop26: git rev-parse failed: {g.stderr.strip()}")
    git = g.stdout.strip()
    dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"],
                           capture_output=True, text=True).stdout.strip()
    idents = {}
    for agent in args.agents:
        model_path, flags = agent_row(agent)
        for arm in args.arms:
            idents[f"{agent}|{arm}"] = hashlib.sha256(json.dumps(identity(model_path, flags, arm), sort_keys=True)
                                                      .encode()).hexdigest()
    if getattr(args, "expect", None):                   # shop26 B1: the committed expected identities
        exp = json.loads(Path(args.expect).read_text())["identities"]
        bad = sorted(k for k, v in idents.items() if k not in exp or exp[k] != v)
        if bad:
            raise SystemExit(f"--expect {args.expect}: identities differ for {bad}")
    if lists:                                           # Sol r2 M1: the supplied file's bytes, besides the parsed lists
        file_sha = hashlib.sha256(Path(args.deal_list).read_bytes()).hexdigest()
    man = {"deals": {"list_sha256": deal_list_sha(lists), "file_sha256": file_sha} if lists
           else {"offset": args.seed_offset, "n": args.seeds},
           **({"chunks": args.chunks, "offer_log": bool(args.offer_log)} if lists else {}),   # Sol r3 1: same shards
           "agents": list(args.agents), "arms": list(args.arms), "identities": idents, "git": git,
           "git_dirty": bool(dirty)}
    if lists:                                           # shop26: a Stage B game runs committed code only
        st = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain=v1", "-z", "--untracked-files=no"],
                            capture_output=True, text=True)
        if st.returncode != 0:
            raise SystemExit(f"shop26: git status failed: {st.stderr.strip()}")
        paths = [e[3:] if len(e) > 3 and e[2] == " " else e for e in st.stdout.split("\0") if e]   # renames: both
        code = [x for x in paths if x.startswith(("scripts/", "native/", "requirements"))]
        if code:
            raise SystemExit(f"shop26: uncommitted changes to tracked code:\n" + "\n".join(code))
    path = out / "manifest.json"
    # shop26: the code pins inside each identity bind the code, so a later commit of notes or logs in the run checkout
    # (git head, dirty notes) does not block a restart; the first start's head stays recorded
    loose = ("git", "git_dirty") if lists else ()
    if path.exists():
        old = json.loads(path.read_text())
        if {k: v for k, v in old.items() if k not in loose} != {k: v for k, v in man.items() if k not in loose}:
            diff = sorted(k for k in set(old) | set(man) if k not in loose and old.get(k) != man.get(k))
            raise SystemExit(f"{path}: this start differs from the pinned manifest in {diff}; use a new --out")
        return
    out.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(man, indent=1, sort_keys=True))


def record_results(args, results: list[dict], th: dict) -> None:
    """--record: the arm A check (skipped for exported +ov2 agents), then `record`."""
    import reevaluate
    import obs_version as ov
    checked = [r for r in results if not (args.export_arm_a and ov.has_ov2(r["agent"]))]
    bad = arm_a_check(checked, reevaluate.data_dir() / "per_seed.csv")
    if bad:
        raise SystemExit("nothing recorded: " + "; ".join(bad))
    print(f"wrote {record(results, th, args.entry, ownshop=args.ownshop_name, overwrite=args.overwrite, export_a=args.export_arm_a)}")


def load_results_for_record(path: str, agents: list[str], arms: list[str], seeds: int, offset: int) -> tuple[dict, list[dict]]:
    """(thresholds, results) of a finished results.json, read only (never rewritten). Refuses a file whose jobs are not
    exactly agents x arms, once each, over deals offset..offset+seeds-1 once each."""
    from raw_files import read_bytes                   # results.json or, after finalize_panel.py, results.json.gz
    return check_results_for_record(json.loads(read_bytes(path)), path, agents, arms, seeds, offset)


def check_results_for_record(data: dict, path: str, agents: list[str], arms: list[str], seeds: int,
                             offset: int) -> tuple[dict, list[dict]]:
    """load_results_for_record's checks on an already parsed results document (shop10_check.py record parses the
    bytes it hashed once, Sol shop10 code r1 finding 2); `path` only labels the messages."""
    if (data.get("seed_offset"), data.get("n")) != (offset, seeds):
        raise SystemExit(f"{path}: deals {data.get('seed_offset')}+{data.get('n')}, expected {offset}+{seeds}")
    got = sorted((r["agent"], r["arm"]) for r in data["results"])
    want = sorted((a, m) for a in agents for m in arms)
    if got != want:
        raise SystemExit(f"{path}: jobs {got} are not exactly --agents x --arms {want}")
    for r in data["results"]:
        if sorted(int(x["seed"]) for x in r["rows"]) != list(range(offset, offset + seeds)):
            raise SystemExit(f"{path}: {r['agent']} {r['arm']} does not cover the deals once each")
    return data["thresholds"], data["results"]


# ------------------------------------------------------------------------------------------------ shop26 Stage C route
STAGE_C_FOREIGN = ("deal_list", "expect", "lh_deal_list", "list_sha256", "round27_production", "round27_head",
                   "round28_production", "round28_head", "round28_sizing", "sizing_sha256", "round28_verdict",
                   "verdict_sha256", "round28_receipt", "receipt_sha256", "round28_amendment", "amendment_sha256",
                   "aov_production", "shop20_production", "shop21_production", "shop22_production",
                   "shop25_production", "export_arm_a", "offer_log")
STAGE_C_RESULT = "shop26 stage C result"


def stage_c_refuse_foreign(args) -> None:
    foreign = [k for k in (*STAGE_C_FOREIGN, *ROUND29_FLAGS, *ROUND30_FLAGS) if getattr(args, k, None)]
    if foreign:
        raise SystemExit(f"shop26 Stage C: the Stage C route takes no {sorted(foreign)} (Stage B and round routes)")


def stage_c_record(args, results: list[dict], th: dict, stage: str) -> None:
    """Record Stage C cells, each in its sample's own folder (`shop26_stage_c.SAMPLES`: reevaluate.data_dir()/shop26c/
    <sample>; Sol code review r3 finding 6), so no export replaces another sample's folder or summary rows. Before
    anything is written: every cell of a counted sample passes `shop26_stage_c.validity` (the C1 close's per-game
    checks; scans without the recorder's), and an existing folder of the cell is replaced (--overwrite) only by the same
    deals."""
    import raw_files as rf
    import reevaluate
    import shop26_stage_c as sc
    groups: dict[str, list[dict]] = {}
    for r in results:
        if (stage, r["arm"]) not in sc.SAMPLES:
            raise SystemExit(f"shop26 Stage C: no recording destination for arm {r['arm']} in stage {stage}")
        groups.setdefault(sc.SAMPLES[(stage, r["arm"])], []).append(r)
    root = reevaluate.data_dir() / sc.RECORD_FOLDER
    for sample, rs in groups.items():
        for r in rs:
            where = f"{r['agent']}|{r['arm']} ({sample})"
            if sample not in sc.DIAGNOSTIC_SAMPLES and (bad := sc.validity(r, scan=r["arm"] == "AO1SC")):
                raise SystemExit(f"shop26 Stage C: {where} is not valid; nothing is recorded: {'; '.join(bad)}")
            f = baseline_folder(root / sample, r["agent"], r["arm"]) / "runs.csv"
            if rf.exists(f) and sorted(int(x["seed"]) for x in csv.DictReader(rf.open_text(f))) != \
                    sorted(int(x["seed"]) for x in r["rows"]):
                raise SystemExit(f"shop26 Stage C: {f.parent} holds other deals than {where}; a recording is never "
                                 f"replaced by another sample, --overwrite or not")
    for sample, rs in groups.items():
        print(f"wrote {record(rs, th, args.entry, out=root / sample, overwrite=args.overwrite)}")


def stage_c_record_cohort(args) -> None:
    """The C1 record route (prereg 5.3; Sol code review r2 new finding 2): `--record --stage-c-cohort C
    --stage-c-cohort-sha256 SHA --agents ... --arms AO1C`, no manifest and no --record-from. The receipt must be the
    logged one and still hold (its shards re-closed, each re-admitted); each named cell is exported once, from the union
    of its rows and streams over every shard of the receipt (each shard read by the content sha256 the receipt names),
    and only when the receipt has it complete (both fixed blocks) and valid. So no export holds one block, and an
    --overwrite cannot replace a two-block cell with fewer games. `ao_check` passes on the union before anything is
    written."""
    import hashlib

    import ao_check
    import shop26_stage_c as sc
    from raw_files import read_bytes
    stage_c_refuse_foreign(args)
    if not args.record or args.out or args.record_from or not args.stage_c_cohort_sha256 or args.stage_c_receipt \
            or args.stage_c_receipt_sha256:
        raise SystemExit("shop26 Stage C: C1 rows are recorded with --record --stage-c-cohort C --stage-c-cohort-sha256 "
                         "SHA only (no --out, no --record-from, no manifest)")
    rec = sc.check_receipt(args.stage_c_cohort, args.stage_c_cohort_sha256, None,
                           lambda paths: sc.close(paths, stage_c_reverify))
    want = [f"{a}|{m}" for a in args.agents for m in args.arms]
    if off := [c for c in want if c not in rec["cells"]]:
        raise SystemExit(f"shop26 Stage C: {off} is not a cell of the cohort receipt {args.stage_c_cohort}")
    if bad := [c for c in want if not (rec["cells"][c]["complete"] and rec["cells"][c]["valid"])]:
        raise SystemExit(f"shop26 Stage C: {bad} are not complete and valid in the cohort receipt (both fixed blocks, "
                         f"every game valid); nothing is recorded")
    parts, th = [], None
    for s in rec["shards"]:
        raw = read_bytes(s["path"])
        if hashlib.sha256(raw).hexdigest() != s["content_sha256"]:
            raise SystemExit(f"shop26 Stage C: {s['path']} is not the content the cohort receipt binds")
        data = json.loads(raw)
        th = data["thresholds"]
        parts += [r for r in data["results"] if f"{r['agent']}|{r['arm']}" in want]
    results = merge_chunks(parts)
    full = sorted(d for lo, hi in sc.C1_BLOCKS for d in range(lo, hi + 1))
    if sorted((r["agent"], r["arm"]) for r in results) != sorted(tuple(c.split("|")) for c in want) or any(
            sorted(int(x["seed"]) for x in r["rows"]) != full for r in results):
        raise SystemExit("shop26 Stage C: the union of the receipt's shards is not each cell's two fixed blocks")
    ao_check.refuse({"results": results}, str(args.stage_c_cohort))
    print(f"shop26 Stage C C1 cohort: {json.dumps({k: v['verdict'] for k, v in rec['arms'].items()})}")
    stage_c_record(args, results, th, "C1")


def stage_c_admission(args) -> tuple[dict, dict[str, list[int]]]:
    """The Stage C launch manifest checked before any game (prereg section 6): its bytes against the logged sha256,
    then `shop26_stage_c.check_manifest` (stage, cells = --agents x --arms, Stage C arms only, each deal inside its
    stage's blocks, model and code sha256s) and every other experiment's reserved blocks per (copy, arm, deal); every
    other route's flags are refused. Returns (manifest, {agent: ordered deals})."""
    import hashlib

    import rust_scripted_shop as rss
    import shop26_stage_c as sc
    stage_c_refuse_foreign(args)
    if not (args.stage_c_manifest and args.stage_c_manifest_sha256):
        raise SystemExit("shop26 Stage C: --stage-c-manifest needs its logged --stage-c-manifest-sha256")
    if bad := [a for a in args.arms if not rss.stage_c_arm(a)]:
        raise SystemExit(f"shop26 Stage C: arms {bad} are not Stage C arms ({rss.SHOP26C_ARMS} only)")
    over = [k for k in SCORER_OVERRIDES if k in os.environ]
    if over:
        raise SystemExit(f"shop26 Stage C: a Stage C run starts without scorer overrides; unset {over}")
    raw = Path(args.stage_c_manifest).read_bytes()
    if hashlib.sha256(raw).hexdigest() != args.stage_c_manifest_sha256:
        raise SystemExit(f"shop26 Stage C: {args.stage_c_manifest} is not the logged sha256 {args.stage_c_manifest_sha256}")
    doc = json.loads(raw)
    receipt, path, sha = None, getattr(args, "stage_c_receipt", None), getattr(args, "stage_c_receipt_sha256", None)
    if path or sha:                                    # C2O / C2: the receipt the manifest binds
        if not (path and sha):
            raise SystemExit("shop26 Stage C: --stage-c-receipt needs its logged --stage-c-receipt-sha256")
        receipt = Path(path).read_bytes()
        if hashlib.sha256(receipt).hexdigest() != sha:
            raise SystemExit(f"shop26 Stage C: {path} is not the logged sha256 {sha}")
    shas = {a: hashlib.sha256((ROOT / agent_row(a)[0]).read_bytes()).hexdigest() for a in dict.fromkeys(args.agents)}
    lists = sc.check_manifest(doc, args.agents, args.arms, shas, ROOT, receipt)
    for agent, deals in lists.items():
        for arm in args.arms:
            for deal in deals:
                rss.check_deal(deal, arm, agent)
    return doc, lists


def identity_digest(ident: dict) -> str:
    """sha256 of a cell identity (`identity`) as sorted-key JSON; equal for a fresh identity and one read back."""
    import hashlib
    return hashlib.sha256(json.dumps(ident, sort_keys=True).encode()).hexdigest()


def stage_c_binding(args, doc: dict, lists: dict[str, list[int]], envs: dict[str, dict] | None = None) -> dict:
    """What the launch and the result bind (prereg section 6): the manifest's sha256, stage, cells, ordered deal lists
    (and their hash), models and code, and each cell's identity digest; with `envs` ({cell: environment}, a finished
    result re-admitted), each identity under the environment its cell recorded (Sol code review r3 finding 4)."""
    import shop26_stage_c as sc
    idents = {}
    for a in args.agents:
        for m in args.arms:
            ident = identity(*agent_row(a), m)
            idents[f"{a}|{m}"] = identity_digest(ident if envs is None else sc.with_environment(ident, envs[f"{a}|{m}"]))
    return {"tool": STAGE_C_RESULT, "manifest_sha256": args.stage_c_manifest_sha256, "stage": doc["stage"],
            "cells": sorted(idents), "lists": lists, "list_sha256": deal_list_sha(lists), "models": doc["models"],
            "code": doc["code"], "identities": idents,
            **({"receipt": doc["receipt"]} if "receipt" in doc else {})}     # C2O / C2: the receipt's sha256


def stage_c_verify(data: dict, bind: dict, th: dict, where: str) -> None:
    """A Stage C result against the launch binding, before it is written and before `--record-from` exports it (Sol
    code review r1 finding 3): the envelope binds this manifest (stage, cells, lists, models, code, identities), its
    thresholds are the launch's, each cell plays its deals once each, and every cell's own provenance (the digest of
    its embedded identity, its model sha256 and model path, which the export writes) is the binding's. SystemExit on
    any conflict, whatever the AO evidence says."""
    if data.get("stage_c") != bind or data.get("deal_list_sha256") != bind["list_sha256"]:
        raise SystemExit(f"shop26 Stage C: {where} does not bind this manifest, its cells, lists, models, code and "
                         f"identities")
    if data.get("thresholds") != th:
        raise SystemExit(f"shop26 Stage C: {where}: thresholds {data.get('thresholds')} conflicts with the launch "
                         f"binding {th}")
    got = sorted((r["agent"], r["arm"], sorted(int(x["seed"]) for x in r["rows"])) for r in data["results"])
    if got != sorted((a, m, sorted(bind["lists"][a])) for a, m in (c.split("|") for c in bind["cells"])):
        raise SystemExit(f"shop26 Stage C: {where} does not hold each cell's deals once each")
    for r in data["results"]:
        cell = f"{r['agent']}|{r['arm']}"
        bad = [k for k, ok in (("identity digest", identity_digest(r["identity"]) == bind["identities"][cell]),
                               ("model sha256", r["identity"].get("model_sha256") == bind["models"][r["agent"]]),
                               ("model path", r.get("model") == agent_row(r["agent"])[0])) if not ok]
        if bad:
            raise SystemExit(f"shop26 Stage C: {where}: cell {cell} ({', '.join(bad)}) conflicts with the launch "
                             f"binding")


def stage_c_reverify(data: dict, where: str) -> None:
    """A finished Stage C result re-admitted from its own binding with today's files (the C1 cohort close): the launch
    manifest's checks (`shop26_stage_c.check_manifest`: roles, lane copies, blocks, model and code sha256s) on the bound
    stage, cells, lists, models and code, then `stage_c_verify` against a binding recomputed from the model files, each
    cell's identity under the environment it recorded when that is an approved one (Sol code review r3 finding 4: a
    shard from the other evaluation machine is checked against its own launch, not the closing machine's)."""
    import hashlib
    from types import SimpleNamespace

    import rust_scripted_shop as rss
    import shop26_stage_c as sc
    b = data["stage_c"]
    pairs = [c.split("|") for c in b["cells"]]
    agents, arms = list(dict.fromkeys(a for a, _ in pairs)), list(dict.fromkeys(m for _, m in pairs))
    doc = {"tool": sc.MANIFEST_TOOL, "stage": b["stage"], "cells": pairs, "deals": b["lists"], "models": b["models"],
           "code": b["code"], **({"receipt": b["receipt"]} if "receipt" in b else {})}   # (a C2 result is refused:
    #                                                                     the close is C1's and has no receipt bytes)
    shas = {a: hashlib.sha256((ROOT / agent_row(a)[0]).read_bytes()).hexdigest() for a in agents}
    lists = sc.check_manifest(doc, agents, arms, shas)
    envs = {}                                         # Sol code review r3 finding 4: each cell under the environment
    for r in data["results"]:                         # it was played in (an approved one), not the closing machine's
        cell = f"{r['agent']}|{r['arm']}"
        envs[cell] = sc.environment(r.get("identity") or {})
        sc.check_environment(envs[cell], f"{where} {cell}")
    if sorted(envs) != sorted(b["cells"]):
        raise SystemExit(f"shop26 Stage C: {where} does not hold each bound cell once")
    ns = SimpleNamespace(agents=agents, arms=arms, stage_c_manifest_sha256=b["manifest_sha256"])
    stage_c_verify(data, stage_c_binding(ns, doc, lists, envs), asdict(rss.THRESHOLDS), where)


def stage_c_main(args) -> None:
    """shop26 Stage C route: launch (`--out`, a resumable checkpoint pinned by `<out>/manifest.json`, whose layout
    finalize_panel.py reads; counts and timing only, the readouts open the rows) or `--record --record-from
    <out>/results.json(.gz)` (the result must bind the same manifest, and `ao_check` must pass before anything is
    written)."""
    import ao_check
    import rust_scripted_shop as rss
    import shop26_stage_c as sc
    if args.stage_c_cohort and not (args.stage_c_manifest or args.stage_c_manifest_sha256):
        stage_c_record_cohort(args)                      # C1 rows: from the cohort receipt's validated union
        return
    doc, lists = stage_c_admission(args)
    th = asdict(rss.THRESHOLDS)
    bind = stage_c_binding(args, doc, lists)
    if args.record_from:
        if not args.record or args.out:
            raise SystemExit("shop26 Stage C: --record-from needs --record and no --out")
        if doc["stage"] == "C1" or args.stage_c_cohort or args.stage_c_cohort_sha256:
            raise SystemExit("shop26 Stage C: C1 rows are recorded only from the cohort receipt, each cell once from "
                             "the union of its shards (--record --stage-c-cohort C --stage-c-cohort-sha256 SHA, no "
                             "manifest), and only C1 rows take one")
        from raw_files import read_bytes
        data = json.loads(read_bytes(args.record_from))
        envs = {f"{r['agent']}|{r['arm']}": sc.environment(r.get("identity") or {}) for r in data.get("results", [])}
        if sorted(envs) == sorted(bind.get("cells", [])):  # Sol code review r3 finding 4: each cell under the approved
            for cell, env in envs.items():                 # environment it was played in, not the recording machine's
                sc.check_environment(env, f"{args.record_from} {cell}")
            bind = stage_c_binding(args, doc, lists, envs)
        stage_c_verify(data, bind, th, str(args.record_from))
        ao_check.refuse(data, str(args.record_from))     # AGENTS.md: no Stage C row is recorded without AO evidence
        stage_c_record(args, data["results"], data["thresholds"], doc["stage"])
        return
    if args.record:
        raise SystemExit("shop26 Stage C: rows are recorded from a finished out (--record --record-from), after ao_check")
    if args.stage_c_cohort or args.stage_c_cohort_sha256:
        raise SystemExit("shop26 Stage C: the cohort receipt goes with the C1 record route only (--record "
                         "--stage-c-cohort C --stage-c-cohort-sha256 SHA, no manifest)")
    if not args.out:
        raise SystemExit("shop26 Stage C: a Stage C run needs --out")
    if args.fresh and Path(args.out).exists():
        raise SystemExit(f"--fresh needs a new --out directory ({args.out} exists)")
    out = Path(args.out)
    man = {"deals": {"lists": lists, "list_sha256": bind["list_sha256"]}, "agents": list(args.agents),
           "arms": list(args.arms), "chunks": args.chunks, "stage_c": bind}
    pin = out / "manifest.json"
    if pin.exists():
        if json.loads(pin.read_text()) != man:
            raise SystemExit(f"{pin}: this start differs from the pinned Stage C launch; use a new --out")
    else:
        out.mkdir(parents=True, exist_ok=True)
        pin.write_text(json.dumps(man, indent=1, sort_keys=True))
    from machine import cap_torch_threads, resolve_workers
    args.workers = resolve_workers(args.workers)
    jobs = [(a, m, len(lists[a]), tuple(lists[a]), th) for a in args.agents for m in args.arms]
    ckpt = str(out / "ckpt")
    with ProcessPoolExecutor(args.workers, initializer=cap_torch_threads, initargs=(args.worker_threads,)) as pool:
        results = merge_chunks(list(pool.map(_run_job_ckpt, [(j, ckpt, t, False) for j, t in chunk_jobs(jobs, args.chunks)])))
    data = {"thresholds": th, "seed_offset": None, "n": sum(len(v) for v in lists.values()),
            "deal_list_sha256": bind["list_sha256"], "stage_c": bind, "results": results}
    stage_c_verify(json.loads(json.dumps(data)), stage_c_binding(args, doc, lists), th, f"{out} (before results.json)")
    with open(out / "results.json", "w") as f:
        json.dump(data, f)
    print(f"shop26 Stage C stage {doc['stage']}; manifest {args.stage_c_manifest_sha256[:12]}")
    for res in results:
        n = len(res["rows"])
        print(json.dumps({"agent": res["agent"], "arm": res["arm"], "games": n, "seconds": round(res["seconds"], 1),
                          "masked_taken": sum(int(x.get("masked_taken", 0)) for x in res["rows"]),
                          "dead_end": sum(int(x.get("dead_end", 0)) for x in res["rows"])}))


if __name__ == "__main__":
    main()
