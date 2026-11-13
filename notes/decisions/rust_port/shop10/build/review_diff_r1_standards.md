# shop10 build: review-diff round 1, Standards axis

Diff `c3ee263...HEAD` (HEAD 2fcfae2; 921e91d..2fcfae2 changes only `idsmoke.sh` and smoke outputs). Read-only; nothing was run.

## Hard violations

None.
- **bash 3.2:** the four scripts use no associative arrays, `mapfile`, `${v,,}`, `wait -n`, `&>>` or `|&`.
- **Pitfalls:** no `pkill -f`. The lane script runs only from a clean checkout at the frozen commit. Logs are read behind `-e` or `2>/dev/null`.
- **Pins:** `verify-pins` refuses a missing or empty `pins.sha256`.

## Bugs

1. **Fixed in 2fcfae2:** at 921e91d the idsmoke negative check popped a top-level `obs_version` that the manifest does not have, so it tested nothing.
2. **Fail-open:** idsmoke's `*-expect-refusal` steps accept any non-zero exit, so a traceback passes. Fix: grep the output for the expected message.
3. **Lenient parser:** `parse_attempt` keeps the last value of a repeated key, and the "listed milestones" test relies on this. Fix: refuse duplicate keys.

## Judgement calls

- **No panel guard in `record`.** Neither `record` (`panel=False`, no check of `V["expected"]["tool"]`) nor `rsp.record` checks the seed range. A 10-deal smoke can land in `data/jackdaw_0.2.3`. AGENTS.md ("After every training run", step 1) records panel rows in `data/`. Fix: refuse `SMOKE_TOOL` when `--data-out` is `DEFAULT_DATA`.
- **Speculative Generality:** no producer writes `parse_attempt`'s JSON branch (tests use only `"{}"`). The `"copy" in at` check in `attempt_failures` is dead.
- **`obs_version.py` docstring drift:**
  - It says "nothing returns a soft 'unknown'", but `split_name` returns `None`.
  - It calls OBS_KEY and V2_FIELDS the only place the keys are named, but new code repeats `"v2_digest"` (`obs_version.py:169,193,199`; `shop10_check.py:208`).
  - The import line omits `CrossTrained`, `check_cross_trained` and `split_name`.
- **`rust_shop_panel.py`:** the module docstring does not mention the new `identity()` refusal.
- **Shotgun Surgery:** five places say shop10v is v2-trained: `TRAINED_OBS_VERSION`, `MANIFEST_BOUND_RUNS`, `CrossTrained.v2_trained_runs`, `shop10_check.TRAINED` and the `startswith("shop10v_")` test.
- **Duplicated Code:**
  - three run-name parsers (`split_name`, `parse_cell`, the regex in `manifest_bound`);
  - MODULE, NATIVE_TREE and DIGEST in four files;
  - near-identical preflight and checkpoint loops in the launcher and the smoke harness.
- **Mysterious code:** idsmoke line 28 pops keys through an `or` side effect in a list comprehension.
- **Out of scope:** 2fcfae2 commits macOS `._*.json` files under `idsmoke/`.

## RL smells

- **Missing-as-zero (close to Library-label trust):** R4 `diagnostics()` uses `r.get(key, 0)`, so a missing field prints as 0. Validity checks `masked_taken`, `dead_end` and AO's `rule_swaps`, but nothing checks `exposure_*`.
- **Unexplained number (mild):** R4 is labelled "counts, no CIs" but prints `mean blinds`.
- **None found:** comparability drift (`identity()` adds nothing), train/eval drift, reward leak, idle-action escape, number in markup, seed collision (the smoke uses deals 909600-909609).
