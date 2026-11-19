# shop26 Stage B smoke (19 Nov 2026, 23:36-23:43 SGT)

The smoke of `stageB_prereg.md` section 10 ran on the Linux box as the systemd user unit `shop26-smoke` (W=8, idle
box: shop25's Linux unit had ended). It used the frozen code (97fa9d015; the worktree head 2fb951771 adds only notes)
and `--expect expected_identity.json`. Script and raw outputs: `~/personal_projects/balatro_rl/jobs/shop26/smoke/`
(`smoke.sh`, `smoke.log`, `mem.tsv`, `bytes.txt`, `out/`, `lists/`, `records/`; git-ignored).

## Result

Every step exited 0, with 452 PASS lines and no FAIL. Deals 972000-972009 on the three lineages:

| Step | What happened |
|---|---|
| Scan (AO26), 30 games | `validity` PASS |
| `lists --smoke` | union and controls cover all 30 games (with 10 deals the controls take every non-union deal) |
| AO2, 30 games | `validity` PASS; `control` PASS on 9 controls per lineage, every control stream present on both sides |
| `extension --smoke` | record written, `extend: false` ("smoke: no extension block"); 0 Blueprint-only eligible games |
| `o2 --smoke` | record written, `reorder: AO` (N = 0 held-copier games, so the production thresholds keep AO) |
| `k-lists AO` | 3 eligible games, one per lineage (all Brainstorm), one tranche list |
| KkAO and KfAO, separate outs | `validity` PASS on both; `pairs` PASS (prefix identity, one firing at the first eligible exit, the same trade in Kk and Kf); `rank-order` PASS on 2 ranked trades, NOT EXERCISED for shop13c_s1 (no ranked trade) |
| `tranche`, `gate`, `bank` | ran from disk; `gate` routes HOLD (coverage 0 of 40 purchases per lineage, as expected on 3 Brainstorm games), breakdown by copier, path and exit target present; `bank` hashed 5 labels |
| 972018, shop13c_s1: AO26, KkAO, KfAO | each in its own out; `validity`, `pairs` (partition 972018-972018) and `rank-order` PASS, so K arms and their side files were read from disk |
| Resume | the KkAO 972018 cell rerun into its own out without `--fresh`: every game came from the checkpoint, rows unchanged |

The smoke had no Blueprint-only game and no probe range, so coverage counted no purchase or probe path. The probe
rebuild is covered by the test on the 972018 labels held in memory (section 10).

## Time (idle Linux, W=8)

| Arm | Worker-seconds per game | Recorder |
|---|---|---|
| AO26 scan | 10.5 | 0.026 s per recorded exit |
| AO2 | 10.5 | 0.073 s per recorded exit |
| KkAO | 20.8 | 0.012 s per recorded exit |
| KfAO | 18.8 | 0.014 s per recorded exit |

Projection: the 15,000-game scan takes about 15,000 x 10.5 / 8 = 5.5 hours on the idle Linux box (the prereg's
estimate was 7.8 hours at 15 worker-seconds). Under shop25's load the shop22 scan took 36 worker-seconds per game.

## Memory and disk

Peak resident memory (`/usr/bin/time`, main process): runner 313 MB, checkers and readouts 246-260 MB, of which
about 245 MB is the interpreter and imports. Each runner worker is about the same size as the runner.

The scan's `results.json` is 85 KB per game (the blind recorder's stream is 60 KB of it), so 1.27 GB for 15,000
games. Parsing 100 copies of the smoke's file (3,000 games) took 390 MB, so the parsed scan is about 2.0 GB. The
digest's canonical JSON adds a transient string about the size of the largest out's file (up to 1.3 GB). A readout
over the full scan therefore peaks at about 4-5 GB, within the 14.5 GB box beside shop25's 8 workers (about 2.5 GB).
Splitting the scan into several outs (one per chunk) lowers the transient part.

Disk: the scan's out is 175 KB per game (results, checkpoints, side files), so about 2.6 GB for 15,000 games before
`finalize_panel.py`, in line with the prereg's 2.5 GB.
