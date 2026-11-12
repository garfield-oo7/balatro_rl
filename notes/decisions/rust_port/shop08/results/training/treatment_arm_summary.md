# shop08 treatment arm (shop08r_s1-s3): training finished, every gate passed

Source: Mac `~/jru/wt_launch` at b30a44a, launch attempt 20261112T072027Z (same lanes as the control; lane K ran
shop08c_sK then shop08r_sK). Files here copied from `logs/shop08/` (`.log`/`.out` renamed `.txt`), the run folders'
`manifest.json`, and `finals_shop08r.sha256`. Times UTC.

| Copy | Trained | Steps/s (incl. training) | Final counter | final.zip sha256 |
|---|---|---|---|---|
| shop08r_s1 | 07:42:27-08:03:20 | 799 | 4,004,352 | 87a44e2c... |
| shop08r_s2 | 07:42:24-08:03:17 | 799 | 4,003,952 | 02b9b351... |
| shop08r_s3 | 07:42:18-08:02:59 | 807 | 4,004,352 | 9d660922... |

Manifests: engine module a29e497e, repo b30a44a, native tree 2f88e84b not dirty, scripts_dirty false, shop_swaps true,
swap_layer {version 1, cap 10, type 15, phase shop, max_index 32, native rule version 1}; `swap_layer.module_sha256`
a880e9bf is the sha256 of `scripts/shop_swap_rule.py` (= its freeze.sha256 entry), not the engine module; init_from the
AM1 zips.

Gates (prereg 4 T): untrunk at +250k/+500k/+750k and final, health at +250k/+500k (+750k `applies: false`), stop with
`--s2-noswap treatment` at +250k/+500k/+750k: all pass (30 pass records), no `.fired`, `lane_done` x3, checks.err empty.
Final stop call is a readout.

| Copy | +k | blinds_ref | blinds | steps_ref | steps (noswap) | trunc | episodes |
|---|---|---|---|---|---|---|---|
| s1 | 250k / 500k / 750k / final | 13.29 | 13.39 / 12.91 / 13.13 / 13.72 | 103.9 | 105.8 / 105.3 / 105.1 / 107.4 | 0 | 2335 / 2332 / 2291 / 2290 |
| s2 | 250k / 500k / 750k / final | 13.43 | 12.73 / 13.15 / 13.33 / 13.09 | 102.7 | 97.2 / 100.5 / 102.0 / 97.8 | 0 | 2455 / 2476 / 2458 / 2417 |
| s3 | 250k / 500k / 750k / final | 13.41 | 13.40 / 13.61 / 13.33 / 13.59 | 102.2 | 106.1 / 107.4 / 102.4 / 103.0 | 0 | 2319 / 2316 / 2411 / 2469 |

Health (last-12-update gate means; fires above approx_kl 0.02 or clip 0.15): approx_kl 0.00426-0.00601, clip 0.0265-0.0402.

Swap readouts (per episode over the same buffer; monitoring, not stop rules; early-warning lines: swap share > 20% of
shop actions, undos > half of swaps):

| Copy | +k | agent swaps/ep | visits at cap/ep | undos/ep | over_cap | swap share | undo share | swap/bias | early warning |
|---|---|---|---|---|---|---|---|---|---|
| s1 | 250k / 500k / 750k / final | 3.24 / 2.51 / 2.26 / 3.68 | 0.097 / 0.057 / 0.046 / 0.097 | 0.72 / 0.49 / 0.37 / 0.73 | 0 | 7.1 / 5.1 / 5.0 / 7.9% | 22 / 19 / 16 / 20% | -22.204 -> -22.187 | none |
| s2 | 250k / 500k / 750k / final | 1.50 / 1.36 / 1.74 / 1.90 | 0.018 / 0.011 / 0.020 / 0.021 | 0.17 / 0.16 / 0.28 / 0.25 | 0 | 4.3 / 3.8 / 4.7 / 5.3% | 11 / 12 / 16 / 13% | -15.660 -> -15.659 | none |
| s3 | 250k / 500k / 750k / final | 0.95 / 0.75 / 0.78 / 0.35 | 0.019 / 0.007 / 0.007 / 0.002 | 0.12 / 0.08 / 0.08 / 0.03 | 0 | 2.2 / 1.7 / 1.9 / 0.9% | 13 / 10 / 10 / 7% | -21.332 -> -21.331 | none |

OpenBooster share (protocol 2% early-warning line, monitoring): above 2% only at s1 +500k (2.10%).

Observations, not conclusions: (1) the treatment trained faster than the control (799-807 vs 761-766 steps/s), the
opposite of the A6 smoke (683-692 vs 786-790); wall-clock speed depends on other load on the Mac and does not enter any
gate; the swap layer was active (shop_swaps true, nonzero swaps). (2) The learnable swap bias barely moved (< 0.02).
(3) s3's swap rate fell over training (0.95 -> 0.35 per episode, sampled); exposure (prereg 4 E: >= 30 of 300 greedy AO-on
games with a swap) is read only on the panel. (4) `child setpgid ... Operation not permitted` in the lane outputs is the
bash 3.2 job-control warning shop04's lanes also printed; nothing was killed.
