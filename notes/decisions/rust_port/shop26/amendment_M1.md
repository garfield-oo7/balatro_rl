# shop26 Stage B amendment M1 (draft r1): the MacBook for arms not yet started

Run thread, 20 Nov 2026, about 02:00 SGT. Status: draft for the council (Sol + Opus). Nothing in it takes effect until
the council passes it and a dated amendment row is written.

## Why

The owner asked at about 01:52 SGT (relayed by the shop25 thread) to move the shop26 scan to the MacBook to finish
sooner. The Mac is about 2.7x faster per worker than Linux (shop25: one 50-deal chunk takes about 44-48 min at Mac W=12
and about 3 h at Linux W=8). The owner says the Mac stays on until about 10:00 SGT 20 Nov. shop25's Mac queue ends about
05:30-05:45 SGT and has priority until then.

## What does not move: the scan

The AO26 scan (unit `shop26-scan-initial`, one out, 15,000 games, deal list sha256 f543ec8f...) has run on Linux since
23:51 SGT; it had 4,434 games at 01:53 SGT and finishes about 06:40 SGT. It stays on Linux:
- its deal list and `--chunks` are pinned in its manifest, so no deals can be taken off the running job, and the
  frozen two-machine procedure (`shop22_plan.md` section 6, which prereg section 11 names) "may move only copies whose
  Stage B games have not started";
- a fresh Mac scan of all 15,000 games from 05:45 SGT at W=12 takes about 15,000 x 10.5 / 2.7 / 12 s = 1.35 h
  (estimate) plus the identity check, so it ends after 07:15 SGT, later than Linux's 06:40.

## What may move: whole arms that have not started

After the identity check below passes, the run thread may play these arms on the Mac, each arm's out wholly on one
machine:
- AO2's replays on the initial block (union and controls, `ao2_list_initial.txt`);
- the K arms (`Kk` and `Kf` of the recorded family, per partition);
- the extension block's scan and AO2 replays, if the extension is taken.

Rules:
1. **Identity check first** (shop22 section 6 method on spent deals, so no Stage B deal is spent). On the Mac job copy
   `jobs/shop26/build` (frozen code 97fa9d015, its `expected_identity_mac.json` sha256 1711e0a4...), run the smoke's
   game steps exactly as `jobs/shop26/smoke/smoke.sh` did on Linux, each into its own out with `--expect
   expected_identity_mac.json`: AO26 on 972000-972009 (3 lineages), AO2 on the smoke's `ao2_list_initial.txt`, KkAO and
   KfAO on the smoke's `k_AO_tranche.txt`, and AO26, KkAO, KfAO on 972018 (shop13c_s1). Bring the outs to Linux by
   explicit file list with sha256, and compare each cell with the Linux smoke's cell: equal after removing only keys
   named `seconds`, `*_seconds` and `timing` at any depth; every stream present on both sides; side files equal after
   the same removal. Also compare the two expected-identity files: every identity equal except the engine wheel's name
   and sha256 (Linux 07d093d1..., Mac cded1ff5...) and fields derived from it. **Pass:** all equal. **Fail:** nothing
   runs on the Mac; diagnose and report.
2. **Machines.** A Mac launch needs `ssh mac 'pmset -g batt'` showing AC (line in the launch row) or the owner's
   permission, and shop25's Mac queue idle (no shop25 chunk running or queued there). W=12 at most, or the spare cores
   while shop25 runs. A Mac arm starts only if its estimated end is before 09:30 SGT; otherwise it runs on Linux.
3. **Runs.** Same frozen code, the committed lists (copied to the Mac by git pull of the committed head; sha256 of
   each list checked against the Linux copy), `--expect expected_identity_mac.json`, `--out` under
   `~/personal_projects/balatro_rl/jobs/shop26/mac/`, `--fresh`. Then `finalize_panel.py` is not run; the outs are
   rsynced to Linux by explicit file list (results.json, manifest.json, ckpt/*, side/**), sha256 checked on arrival.
   All checks and readouts run on Linux, on the Linux copies. The built-in cross-machine checks stay in force:
   `control` compares AO2 games (Mac) with AO26 games (Linux) on 300 controls; `pairs` compares the K arms' prefix
   fields and state hashes with the baseline's.
4. **Interruption.** If the Mac leaves mid-arm, the arm resumes only on the Mac (same out), or is rerun whole on Linux
   into a fresh out. An out is never split across machines.

## Gain

Estimates from the smoke's worker-seconds (Linux) and the 2.7x per-worker factor: AO2 on about 1,800 games, about 40 min
on Linux vs about 10 min on the Mac; K arms, about 20 worker-s per game on Linux, so for 1,000 eligible games two arms
take about 1.4 h on Linux vs about 20 min on the Mac. With the scan ending 06:40 SGT the K arms would start about
07:45 SGT, inside the Mac window.
