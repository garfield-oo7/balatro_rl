# shop09 build step 2: blast radius, summary and decisions

Plan `notes/decisions/shop09_plan.md` section 7 step 2. Three read-only Opus 5.5 readers mapped the change; their reports
are in this folder: `python_route.md` (evaluation route), `native_route.md` (training route), `versioning_readers.md`
(obs_version plumbing, provenance, the readout, LH and AO). This file records what the build thread checked itself and
decided from them. The built-in advisor (Fable) reviewed the decisions before they were written down.

## The one fact v1 safety rests on

With `obs_version` unset or "v1", every reset, step and injection on both routes makes today's calls, with the same
arguments and the same random draws, so every observation key, the table, the mask, reward, info, wrapper state and the
table generator are byte-identical to today (H4). No existing test proves this end to end (native reader 11: fixture tests
call pieces and pass silently without their data files; F_vector compares a build with itself). **Status: unproven.**
Proof planned before any code edit: v1 goldens recorded at the pre-change commit on both routes by the shop09 harness
(built on `rust_port/native_obs/build/inject_steps.py`, which compares every key, table, mask, info and wrapper state
between routes), over natural games and the injected shop09 cases, then re-run at v1 after the change and compared byte
for byte. The native baseline is the shop08 module (`git diff 5093ba5 HEAD -- native/` is empty at 79fe2c2).

## Checked by the build thread (evidence)

- **Column 13 (scoring membership).** `jackdaw-env/src/observation/analysis.rs:120-245`: membership is by rank masks or a
  suit mask, so every card of the chosen ranks/suit is marked; flushes and straights are only tested with 4-5 face-up
  cards (`:166-167`), so there is no surplus pick. Only High Card picks one card (`:220-236`, first strictly greatest
  `get_nominal`). High Card is the best type only when no two non-Stone face-up cards share a rank; distinct ranks have
  distinct `get_nominal` (nominal plus face_nominal), and a Stone always ranks below a non-Stone (suit_nominal x -1000,
  `card.lua:950-955`, `card.rs:928-932`). So v1's column 13 reads private data only in all-Stone face-up areas, which the
  plan's frozen rule (first visible Stone) already covers. Outside Stones v1's column 13 is a function of public data;
  H3 stays as approved (no column-13 exception).
- **Hand order is public.** The installed game sorts the hand after a draw by `get_nominal` (`functions/common_events.lua:418-420`
  `to:sort()`, `cardarea.lua:577-580`), and `get_nominal` has no facing exception and orders Stones by their hidden base
  (`card.lua:950-955`). The real game therefore shows the same order the engine gives (face-down cards in their rank
  position, Stones ordered among themselves by hidden suit and rank). v2 keeps row order; this is disclosed residual
  information. It qualifies owner decision 2 ("Stone fully hidden"): v2 hides every Stone field but cannot hide where
  the game itself places a Stone in the hand. H1 pairs hold the hand order fixed (no re-sort).
- **Aura.** Only Aura reads a hand card's edition for legality (`jackdaw-core/src/consumables.rs:240-248`); its table
  targets read editionlessness too (native `table.rs:194-199`, Python `compat_env.py:316-319`). Sol audit finding 8
  classed it as not a leak (the player can select the card and see whether Use lights up without spending Aura). Kept,
  disclosed. The Wheel of Fortune, Ectoplasm and Hex read "any editionless joker" (`consumables.rs:228,251,309-317`),
  which does not depend on the hidden order under Acorn.
- **Arm-A reference (plan section 6).** `data/jackdaw_0.2.3/per_seed.csv` has no `+ownshopG0` rows. The v1 arm-A
  reference is the plain greedy row `shop04c_sK` (300 deals per copy); its (seed, blinds) pairs equal
  `shop_baseline/shop04c_sK+ownshopG0/runs.csv` for all three copies (sorted md5 bd0cc7bf / 52c469f3 / ac111cfc). The
  descriptive A-arm readout pins those plain rows plus the G0 folders.

## Decisions (named clarifications inside the approved design, for the pre-registration and the Sol code review)

1. **Stone preview suppression reads every playing card the player owns** (deck + hand + discard + play), not "hand or
   draw pile" (plan section 2). The narrower reading leaks under gate F: a Stone dealt face down and discarded face down
   would switch the suppression off (Python reader, plan-level issue). The full card set is public (deck view). Cost:
   previews stay off while the only Stones sit in the discard pile. LH v2's step-aside uses the same predicate. New H1
   pair: a Stone dealt and discarded face down vs still undrawn, Vampire on the board.
2. **S9 on every reset.** v2 reseeds the table generator to one shared constant at every reset, seeded or unseeded,
   both routes, including native vector autoresets (inserted between the engine reset and the table enumeration,
   `native.rs:146-147`; Python `compat_env.reset`). H6 covers seeded, unseeded and vector-autoreset cases.
3. **Aura fixtures.** H1's face-down/undrawn exchanges swap whole cards constrained to equal edition presence; one extra
   pair with Aura held and edition presence differing, its difference confined to Aura's target rows, mask bits and
   usable bit, as a documented boundary.
4. **Arm-A export opt-in** (`versioning_readers.md` 6): always exporting would break `test_rs_shop_panel.py:82-83` and the
   callers of `record()`.
5. **Versions in identity only for v2** (`versioning_readers.md` 4): v1 identities stay byte-identical (no `obs_version`
   key written for v1); `trained_obs_version` comes from a registry keyed by model path; the `+ov2` name check lives in
   `run_job`. `evaluate_row`/`run_panel` refuse a flag key they do not forward, so a v2 row cannot run as v1 silently.
6. **AO** gets an assertion in `fire()` that no joker is face down (`versioning_readers.md` 10).
7. **LH v2 is a new version** of `lookahead_hand_rule` (its config is in the LH identity; tests pin v1), with the shared
   public key (which also drops `suit_nominal_original`, `times_played`, Stone bases from its canonical key).

## Disclosures

- The Python-route reader ran `python3 -c 1` once on the Linux box (it imported nothing and printed nothing), against
  the rule. No file or result was affected.
