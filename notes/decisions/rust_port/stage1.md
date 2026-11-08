# Stage 1: env layer (in progress)

Plan row 1 (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:158`), sections 4 and 5. Facts: `stage1/facts.md`;
build plan: `stage1/plan_draft.md` (steps 0-9). Decision log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.

## Decisions taken before the build (council confirms at the gate)

Taken by the coordinator after the advisor (9 Nov, built-in advisor tool); each can be objected to at the Stage 1 gate.

1. **Q1 test and model packages:** install the frozen checkout's `requirements.txt` pins except jackdaw into
   `py-rust023` on both machines (plan section 8 already makes `requirements.txt` the frozen pins with jackdaw swapped);
   check the jackdaw wheel hash is unchanged afterwards. Not an owner question.
2. **Q2 base observation in T: (A), measured.** `stage1/obsdiff/report.md`: on the same state the encoders agree on
   2,251/2,251 transferred states; in native lockstep 354/888 steps differ, all in 16 `global` columns, only outside a
   round, all known timing conventions (Stage 0 classes B, C, D, H, A), none an encoding difference or rule fix. Stage 1
   builds the base-key compatibility encoder (a per-episode last-round record + the D and A rules, plan:327-336
   outcome (ii)) and gates it in T: 0 differing columns in lockstep, the transferred states stay equal.
3. **Q3 `RunWrapper.raw_state`:** removed in Stage 1 (a shim would make the one-`Game.hand`-read-per-step test K2 pass
   trivially). The 22 later-stage readers are listed in the report as Stage 2/3 dependencies; until their stage they stay
   green in the frozen checkout.
4. **Q4 converter:** Stage 1 uses the Stage 0 prototype `stage0/convert.py` as frozen test tooling, pinned by sha256 in
   this report; Stage 2 reruns the Stage 1 table gate with the final converter.
5. **Refining R1-R7:** the draft's recommendations (ported tests seed 710001 upwards, 42404f6 tests unchanged as the
   record; the mask-fallback test as worded in the draft; a `run_dir(name)` helper for `runs/jackdaw_0.2.3/<name>/` now,
   manifests in Stage 4; Aura table side now, `shop_view` row content at Stage 3; `sim_smoke.py` two labelled lines; both
   readings of "targeted cards in Buffoon/Celestial packs"; rule fixes found in T admitted only with source line and a
   transferred-state reproducer, else an owner question (the standing Stage 0 rule)).
6. **T acceptance:** the P1 tapes (fixed policy recorded on 42404f6, replayed on Rust) may diverge at named rule fixes
   (G38, G22, Sixth Sense debuffed six, ...); classified first divergences pass, any unclassified one blocks.
7. **Test-only plumbing:** installing a converted `Game` into upstream's adapter goes through one named test helper,
   commented as test-only and pinned to the 0.2.3 wheel; no production code reaches into upstream's private attributes.
