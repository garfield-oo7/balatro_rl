# shop10 build, sub-agent B report: registry, `check_pair` capability, `shop10_check.py`, stage-one pins

14 Nov 2026. Scope: plan (`rust_port/../shop09_next_plan.md`) sections 3 (Registry, Readouts, Version exception, Validity
first, Pins in two stages), 4.1 and 4.3 (my part), 6. Linux box: git and edits only. Every run below was on the Mac, in
`~/jru/shop10_work/devB` (a clone made from a bundle of the pushed branch; `runs/jackdaw_0.2.3+scoreapi.597d581` is a
read-only symlink into `~/jru/wt_launch/runs`), with `~/jru/venvs/py-rust023/bin/python` (Python 3.13.14, official
jackdaw 0.2.3 wheel). `~/jru/wt_launch` stayed at `4bbcc87`, clean.

## Files and commits

| Commit | What |
|---|---|
| `2f47c94` | blast radius `../blast/B_registry_readout.md`; shop09 freeze check at `c3ee263` (`../pins/freeze_check_shop09.txt`) |
| `77bdc43` | tests first: `tests/test_shop10_registry.py`, `tests/test_shop10_check.py`; one assertion in `tests/test_shop09_versioning.py` (deviation 1) |
| `1120e87` | `scripts/reevaluate.py` (rows, registry, `MANIFEST_BOUND_RUNS`), `scripts/rust_shop_panel.py` (manifest-bound identity), `scripts/obs_version.py` (`CrossTrained`, `check_cross_trained`), `scripts/shop10_check.py` |
| `6b9ef5a` | stage-two recovery binding reads A's real attempt line and `recovery_reconciled` file |
| `37279dc` | stage-one pins `../pins/` generated at `6b9ef5a`; freeze check after the edits (`../pins/freeze_check_shop09_after_edits.txt`) |
| `fcf90a4`, `64504ea` | this report; `B_finals_on_smoke_runs.txt` |
| `1940c35` | R4 blinds-beaten histogram and tail; tests for the readout's own coverage and blinds binding, and a 512 x 4 rollout |
| this commit | test logs `B_test_logs/`, `expect-smoke` on the real smoke models, blast note sections 4-5 rewritten (A's attempt format; the safety fact and its proof) |

None of the edited files is in `public_view.V2_SOURCES` or the native crate: `public_view.digest()` on the Mac after the
edits is still `7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357` (`../pins/v2_digest.txt`).

## What was built

- **Registry.** `ROWS` gains `shop10v_sK+ov2` and `shop08c_sK+ov2` (flags equal to shop09's `shop04c_sK+ov2`), panel-only:
  a full re-evaluation excludes them and `evaluate_row` refuses them. `TRAINED_OBS_VERSION` gains
  `shop10v_sK/final.zip: v2` and `shop08c_sK/final.zip: v1`.
- **Panel identity.** For a model whose run folder is `shop10v_sK` (final or `ckpt/`), `identity()` first reads
  `manifest.json` in the run folder and refuses (SystemExit) a missing or unreadable manifest, a registry entry that is
  missing or disagrees, or a manifest whose `args.obs_version` (v1 by absence) and `engine.obs_version` disagree, in the
  launch or any recovery entry. Nothing is added to the identity; every other path is untouched.
- **`check_pair(..., *, cross_trained=None)`.** Without the keyword the old body runs unchanged. With it,
  `check_cross_trained` admits a pair only when: both sides carry the three v2 fields and match their names; eval v2 on
  both; trained v2 against v1 exactly, the v2-trained side a `shop10v` run and the v1 side not; same K; same arm suffix;
  (v2-trained, v1-trained) in the frozen allow-list (the 12 R1-R3 pairs); both digests equal the frozen digest; both full
  identities equal their pinned expected identities (which carry the frozen digest). `allow_pinned` with
  `cross_trained` is refused. A static test checks that only `scripts/shop10_check.py` passes `cross_trained=`.
- **`scripts/shop10_check.py`** subcommands: `pins`, `verify-pins`, `freeze-check`, `finals` (stage two),
  `expect-smoke` (plan 4.3a), `validity` (deal range a parameter, default exactly the panel), `record` (from the validated
  bytes, explicit `--data-out`), `readout` (R1, R2, R3 x 2, R4). The module docstring states every rule.

## Test results (Mac)

- `tests/test_shop10_registry.py` + `tests/test_shop10_check.py` + `tests/test_shop09_check.py` +
  `tests/test_shop09_versioning.py` at `1940c35`: **132 passed, 0 skipped** (67 shop10, 65 shop09; `B_test_logs/suite_shop10_shop09.log`; 131 at `37279dc`). This includes the
  shop09 tests that read the real shop04c finals (`test_v1_identity_equals_the_recorded_one` x6, `test_expect_writes_the_panel_identities`),
  the engine-backed `record` test, and `test_committed_stage_one_pins_verify` against the committed pins.
- Wider regression (the ROWS readers: `test_reevaluate_modes`, `test_rs_first_campaign`, `test_slot_head`,
  `test_shop01_tooling`, `test_shop01b_lanes`, with the four above) at `37279dc`: 159 passed, 11 failed, 4 skipped. The
  **same 11 tests fail at the baseline `c3ee263`** (same suites, clean clone `devB_base`: 93 passed, 11 failed, 4
  skipped, the shop10 tests absent). They are pre-existing: seven fail with `ImportError: cannot import name 'card' from 'jackdaw.engine'`
  (not in the 0.2.3 wheel) and two more fail in a subprocess or lane (a teacher-recording script, the shop01b pipeline);
  one lane test gets exit 127 from a check command; and
  `test_agents_without_modes_selects_only_greedy_rows` asserts `len(select_rows(None, None)) == len(ROWS)`, which
  shop09's panel-only rows already broke (249 vs 252 at the baseline; 249 vs 258 now, the six new panel-only rows).
- Identity-related suites (`test_rs_shop_panel`, `test_shop07_ao`, `test_shop06_recorder`, `test_shop08_check`,
  `test_shop09_h6_chunking`, `test_panel_compare`): 167 passed, 24 skipped, identical to the baseline (below).

## shop09 freeze check

Regenerated with `rust_shop_panel.identity` from the shop04c finals and compared like with like (recorded
`identity.json` minus `model` and `thresholds`; and the shop09 `expected_identities.json`, sha256 `aa597138...`):
**all six cells EQUAL, both before the edits (`c3ee263`) and after them (`6b9ef5a`)**. No mismatch, so no re-run branch.
Identity canonical sha256: s1 A `41e23898`, s1 AO `0796dd07`, s2 A `dcc9862f`, s2 AO `bf8491f0`, s3 A `68f8d91d`,
s3 AO `ca94305c`.

## Stage-one pins (`notes/decisions/rust_port/shop10/pins/`, generated at `6b9ef5a`, copied back, sha256 equal on both machines)

| File | sha256 |
|---|---|
| `pins.sha256` (listing of the four below) | `3bf6a1cce4aec7871fb72c209a0f0817824a503e026769cd53d7139cefa59e74` |
| `shop08c_expected.json` (six shop08c+ov2 identities; model hashes equal `finals_shop08c.sha256`: b4386e22, 5f6b72ca, 07e9e703; that file also `shasum -c` OK in wt_launch) | `11947299e7832dd191d1e16bf8d78f926c1350f060031bed6d6d6e04e4c408bf` |
| `shop10v_templates.json` (six templates, `model_sha256` null) | `65d0a2e3d1876dccf243574b565b7165dac3f11e8404b66cc2b7cf1baf145516` |
| `v2_digest.txt` (`7d6e2895...`) | `48f534419841bcac48b0f98957109f04b0a4f386d1b55c363ed95dd66fd3b4d1` |
| `shop09_reference_manifest.json` (six shop09 cells: row hash, deal range, identity.json sha256, canonical identity, runs.csv) | `6c034567e36454720b8abaa6b9992ed6dca81f54e29717a86338b1930f01d6ca` |

`verify-pins` OK on the Mac. The reference manifest binds each cell's rows by their canonical row hash, not the
`per_seed.csv` file hash, so recording the shop10 rows later leaves it valid (tested).

**The templates are derived, not generated:** `identity()` needs a model file, so each template is the shop08c identity
of the same copy and arm with `model_sha256` null and `trained_obs_version` v2. The two runs share every other input.
`expect-smoke` checks the derivation on the real smoke models (4.3a below), and `validity` checks every shop10v cell
against its template.

## Stage-two check on A's real smoke runs (read-only sanity run)

`shop10_check.py finals --runs ~/jru/shop10_work/smoke/wt/runs/jackdaw_0.2.3+scoreapi.597d581` (record:
`B_finals_on_smoke_runs.txt`). It refuses, as it must for a 102,400-step budget. Every refusal is a budget item: the target
(`args.timesteps`), the final counter, the +250k/500k/750k gate records, and, for the recovered copy 2, the attempt line's
`target`. Everything else checked passed on real lane output: the recipe args, init_from, engine (module `a6471310`, v2,
digest, clean tree), effective lr and entropy, the anchor, the rollout size of every zip read, and copy 2's recovery
binding (checkpoint, C, sha256, sidecar, attempt line, `recovery_reconciled`, recovery args, runtime).

## Identity suites

`test_rs_shop_panel`, `test_shop07_ao`, `test_shop06_recorder`, `test_shop08_check`, `test_shop09_h6_chunking`, `test_panel_compare`:
**167 passed, 24 skipped at `37279dc`; 167 passed, 24 skipped at the baseline `c3ee263`** (same suites, run side by side on
the Mac, about 110 s each; skips are tests whose models or runs are absent from the clone). No change.

## `expect-smoke` on the real smoke models (plays nothing; `B_test_logs/expect_smoke_real_models.txt`)

This ran in an isolated clone at `1940c35` (`~/jru/shop10_work/devB_idsmoke/wt`), with `shop10v_sK` linked to A's smoke
runs and `shop08c_sK` linked read-only to the wt_launch finals.

- `verify-pins` reported OK.
- `expect-smoke` wrote `smoke_expected.json` (sha256 `a62444f8...`, exit 0). The three smoke shop10v models read
  trained v2 from their manifests (obs `('v2', 'v2')`).
- **Each smoke shop10v identity equals its stage-one template except for the model hash.** This checks the template
  derivation on real models. The six shop08c identities read v1 and equal `shop08c_expected.json`.
- **Negative check.** With `shop10v_s1` linked to a copy whose manifest has no `obs_version`, `expect-smoke` stopped
  with "the registry says trained on obs v2 but the training manifest says v1".

The panel, validity, record and readout steps of 4.3a were not run by B.

## Commands for the 4.3a identity smoke (for the build thread; not run by B)

At the candidate code commit, in an isolated clone; smoke models from A's lane smoke, shop08c finals read-only.

```bash
R=~/jru/shop10_work/idsmoke; mkdir -p $R && cd $R && git clone -q -b jackdaw-rust-upgrade "$BUNDLE" wt && cd wt
F=runs/jackdaw_0.2.3+scoreapi.597d581; mkdir -p $F
for k in 1 2 3; do ln -s ~/jru/shop10_work/smoke/wt/$F/shop10v_s$k $F/shop10v_s$k; ln -s ~/jru/wt_launch/$F/shop08c_s$k $F/shop08c_s$k; done
P=~/jru/venvs/py-rust023/bin/python
$P scripts/shop10_check.py verify-pins
$P scripts/shop10_check.py expect-smoke --out $R/smoke_expected.json      # shop10v reads trained v2 from each manifest,
                                                                          # shop08c v1; each shop10v identity = template but the hash
A="shop10v_s1+ov2 shop10v_s2+ov2 shop10v_s3+ov2 shop08c_s1+ov2 shop08c_s2+ov2 shop08c_s3+ov2"
$P scripts/rust_shop_panel.py --agents $A --arms A AO --seeds 10 --seed-offset 909600 --workers 4 --out $R/panel --fresh
$P scripts/shop10_check.py validity --expected $R/smoke_expected.json --results $R/panel/results.json \
    --seeds 10 --seed-offset 909600 --json-out $R/validity.json           # PASS expected
shasum -a 256 $R/panel/results.json > $R/results.sha256
$P scripts/shop10_check.py record --validity $R/validity.json --results $R/panel/results.json --data-out $R/data --entry "shop10 4.3a smoke"
shasum -a 256 -c $R/results.sha256                                        # unchanged
$P scripts/shop10_check.py readout --validity $R/validity.json --expected $R/smoke_expected.json \
    --results $R/panel/results.json --out $R/readout                      # expected: REFUSED, not on the panel
# R4 on real rows (the readout refuses the smoke, so run the diagnostics directly):
$P -c 'import json, sys; sys.path.insert(0, "scripts"); import shop10_check as s; import shop09_check as c
for j in json.load(open(sys.argv[1]))["results"]: print("\n".join(s.diagnostics(c.cell_name(j["agent"], j["arm"]), j)))' $R/panel/results.json
```

A negative check worth adding there: temporarily point one `shop10v_sK` link at a folder whose `manifest.json` lacks
`obs_version`; `expect-smoke` must refuse ("registry says trained on obs v2 but the training manifest says v1").

Production order after training (panel thread): `finals --out <E> --report <R>` (stage two, then review), panel 12 cells,
`validity --expected <E>`, `record --data-out data/jackdaw_0.2.3`, `readout`.

## Deviations and open issues

1. **"Latest completed milestone" (plan section 3, stage two) rests on the lane's code.** A resumed run re-saves every
   later milestone, so the run folder cannot show which checkpoints existed when the attempt was made. Stage two binds
   the recovery to two files:
   - A's attempt line, which the lane writes before the spawn. It records the `latest_ckpt` choice: checkpoint,
     milestone, C, sha256, target, START and `recoveries_before 0`.
   - `recovery_reconciled`.

   A trainer resumed by hand has no attempt line and is refused. So is a resume from a checkpoint other than the one
   the lane recorded. "Latest" itself is guaranteed only by reviewed lane code (`scripts/shop10_mac_lanes.sh:173-181`).

   **Proposal for the build thread:** A adds `complete_milestones M1,M2,...` to the attempt line (a one-line change in
   A's file). The check already enforces the key when it is present; once the lane writes it, make it required in
   `attempt_failures`.
2. **An existing test changed.** `tests/test_shop09_versioning.py::test_trained_version_registry_covers_ov2_models`
   asserted that every v2 row was trained on v1. It now expects v2 for `shop10v_` rows and v1 for the rest. The plan's
   registry makes this change unavoidable.
3. **`logs/shop01c_primary.py` is not guarded for R1-R3.** It checks names only. It would pair
   `shop10v_sK+ov2(+shopAO)` with `shop04c_sK+ov2(+shopAO)` or `shop08c_sK+ov2(+shopAO)` and print a VERDICT line
   without validity or identities. The panel thread must use `shop10_check.py readout` only. B did not edit the file.
4. **R4 covers the panel diagnostics only:**
   - exposure counters;
   - the blinds-beaten histogram and its tail (18+ blinds);
   - the final-ante and game-end histograms;
   - shop and hand-phase actions;
   - loophole counts: masked actions, dead ends, truncations, Sort/Swap shop actions, AO rule swaps.

   Training curves and the final S1-S3 readout come from the training thread (`logs/shop10/checks.jsonl`,
   TensorBoard). The R4 code has run only on fixtures; the 4.3a commands include one line that runs it on real smoke
   rows.
5. **"Only after validity" is a calling convention.** `shop10_check readout` builds the capability only after it has
   loaded a PASS validity JSON and checked every binding. `obs_version` cannot itself verify that validity ran.
6. **`record` takes an explicit `--data-out`** and never defaults to the checkout's `data/`. Production passes
   `data/jackdaw_0.2.3`.
7. **Pre-existing failures** in the ROWS-reader suites (11, identical at `c3ee263`) are not B's. They predate shop10.
8. **Mac paths B created**, all outside `~/jru/wt_launch`, for the cleanup at close:
   - `~/jru/shop10_work/devB` (working clone);
   - `devB_base` (baseline clone at `c3ee263`);
   - `devB_idsmoke` (the `expect-smoke` clone);
   - `devB_pins` (the generated pins, also committed);
   - `devB_logs`;
   - `freeze_check_B.py`;
   - `shop10B.bundle`.

   On the Linux box: `/tmp/shop10B*`. `~/jru/wt_launch` was rechecked after every run: `4bbcc87`, clean, and its run
   folder lists the same 36 entries as at pick-up, with no `shop10v*`.
