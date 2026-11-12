# shop08 control arm (shop08c_s1-s3): training finished, every gate passed

Source: Mac `~/jru/wt_launch` at b30a44a, launch attempt 20261112T072027Z; files in this folder copied from (`.log` files renamed `.txt` so git keeps them; manifests and finals_shop08c.sha256 added after Sol control r1)
`logs/shop08/` (checks.jsonl, shop08c_lanes.log, launch.txt, drift jsons, trainer log head and tail). Times UTC.

| Copy | Trained | Steps/s (incl. training) | Final counter | final.zip sha256 |
|---|---|---|---|---|
| shop08c_s1 | 07:20:28-07:42:24 | 761 | 4,004,352 (START 3,003,392 + 1,000,960) | b4386e22... |
| shop08c_s2 | 07:20:28-07:42:22 | 762 | 4,003,952 (START 3,002,992 + 1,000,960) | 5f6b72ca... |
| shop08c_s3 | 07:20:28-07:42:14 | 766 | 4,004,352 (START 3,003,392 + 1,000,960) | 07e9e703... |

Gates (prereg 4 T; `scripts/shop02_checks.py` via `scripts/shop08_mac_lanes.sh`): untrunk at +250k/+500k/+750k and on
the final, health at +250k/+500k/+750k, stop (S1-S3, `--s2-noswap control`) at +250k/+500k/+750k: all pass, no
`.fired` file, `lane_done` for all three, `checks.err` empty. Final `stop` call is a readout.

Stop readouts (training blinds and agent steps per episode over the completed-episode buffer; reference window START + (20k, 50k]):

| Copy | +k | blinds_ref | blinds | steps_ref | steps (noswap) | truncated | episodes |
|---|---|---|---|---|---|---|---|
| s1 | 250k / 500k / 750k / final | 12.69 | 13.07 / 12.98 / 12.99 / 13.25 | 98.82 | 103.5 / 103.8 / 101.9 / 106.3 | 0 | 2404 / 2404 / 2336 / 2363 |
| s2 | 250k / 500k / 750k / final | 13.79 | 13.63 / 13.18 / 12.55 / 13.19 | 107.99 | 108.8 / 104.9 / 100.2 / 105.2 | 0 | 2359 / 2347 / 2354 / 2399 |
| s3 | 250k / 500k / 750k / final | 13.21 | 13.56 / 13.07 / 13.29 / 13.56 | 102.86 | 103.2 / 101.8 / 103.0 / 106.6 | 0 | 2403 / 2441 / 2422 / 2341 |

S1 fires at blinds 1.5 below blinds_ref (lowest margin: s2 at +750k, 12.55 vs 13.79, 1.24 below); S2 at 1.5x steps_ref;
S3 above 1% truncations. Control agent swaps 0 in every record (S2 check sound).

Health (first 500k; fires at approx_kl > 0.02 or clip fraction > 0.15; values are last-12-update gate means): approx_kl 0.00452-0.00554, clip fraction 0.0288-0.0316. Monitoring (not stop rules): OpenBooster share above the protocol 2% early-warning line at s2 +250k (2.08%), s3 +750k (2.05%), s2 final (2.20%), s1 final (2.01%; added after the fact, campaign-log addendum 2026-11-12T08:09:51Z); no separate +300k record exists (gates read +250k/+500k/+750k).

Untrunk: 11 trunk tensors listed as moved against the shop04c final, as expected for a continuation (gate passed).
