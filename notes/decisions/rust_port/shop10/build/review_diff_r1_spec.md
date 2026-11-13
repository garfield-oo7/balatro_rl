# shop10 review-diff r1, Spec axis

Diff `c3ee263...HEAD` (16 commits, to 921e91d); spec `shop09_next_plan.md` sections 3, 4, 6 and Sol r3 finding 6. Read-only; nothing run.

## (c) Implemented, implementation looks wrong

1. **Should-fix: the pin chain is not closed.** Spec: "both full expected identities pass the readout's pin chain". The templates file is never checked against `pins.sha256`. The shop08c cells are compared only with `--expected`. `stage_two` loads both pin files on tool name and shape and records their hashes without comparing them. The capability's `expected` is `--expected` itself (`shop10_check.py:1074-1075`). Only the separate `verify-pins` closes the chain. Fix: call `verify_pins` in `finals`, `validity` and `readout`, and compare `expected["pins"]` in the readout.
2. **Should-fix: `record` accepts a non-panel or smoke validity.** Spec: "Production validity and the pair capability stay strict"; "Smoke identities are bound separately from production ones". `validity` takes its range from `--seeds/--seed-offset`. `cmd_record` uses `load_validity(..., panel=False)` and never checks the expected file's tool. Section 5.8 records before the readout runs, so a smoke PASS can land in `data/`. Fix: require the panel range and the finals tool unless `--smoke` is given.
3. **Non-blocking: the lane allows an attempt when `nrec0 > 0`.** Spec: "one recovery per copy". Stage two catches this case; refuse at `shop10_mac_lanes.sh:249`.

Checked correct:
- the final-counter arithmetic (START + 1,000,960; C = T gives T);
- the allow-list: exactly 12 R1-R3 pairs;
- `check_pair`'s default path, unchanged;
- the CI, equal to `logs/shop01c_primary.py:78`;
- the readout's range check;
- the attempt file, written under the lock before the spawn;
- the launcher's refuse-then-`env -u` policy;
- the `DRY=1` exit, before any out file or nohup;
- T_smoke and B, bound in the smoke harness.

## (a) Missing or partial

4. **Should-fix: the final S1-S3 readout is not guaranteed.** Spec: "S1-S3 there are a mandatory readout". The lane runs it with `|| true` (`:305`, inherited from shop08). Neither `lane_done` nor stage two requires its record. Require it in stage two, or name it a run-thread duty.
5. **Pending.** Spec 4.4-4.6: no candidate `shop10/freeze.sha256` exists yet, and the regression and Sol reviews have not run.

## (b) Scope creep (non-blocking; disclose in the pre-registration)

6. **A new stop:** the fired gate `rollout_sK_<milestone>`. Spec: "A fired milestone gate, a failed final untrunk, a second crash ... stops that copy". It traces to Sol r3 finding 6.
7. **Launcher extras.** Spec: "Preflight checks: the frozen commit, a clean checkout, ...". The build adds a native-tree pin, the clone `~/jru/shop10_run`, a run-folder allow-list, artefact refusals, and a refusal of RECOVER. All of them are stricter.
8. **A new `record` subcommand.** Spec: "`--record-from` as shop09". It replaces `rust_shop_panel --record-from` and binds the record to validity's sha256.
9. **A shop09 test was edited** (`test_shop09_versioning.py:70`). Spec: "`TRAINED_OBS_VERSION` gains `shop10v_sK/final.zip: v2`". The registry change requires it.
