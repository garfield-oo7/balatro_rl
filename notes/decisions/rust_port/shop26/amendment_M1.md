# shop26 Stage B amendment M1 (draft r2): the MacBook for arms not yet started

Run thread, 20 Nov 2026, about 02:30 SGT. Status: r2 for council round 2 (Sol + Opus). Nothing takes effect until the
council passes it and a dated amendment row is written. r1 and the round-1 reviews
(`advisor/shop26_M1_{sol,opus}_r1.md`) are in git history; the r1 -> r2 map is at the end.

## Why

The owner asked at about 01:52 SGT (relayed by the shop25 thread) to move the shop26 scan to the MacBook to finish
sooner. The owner says the Mac stays on until about 10:00 SGT 20 Nov. shop25's Mac queue ends about 05:30-05:45 SGT and
has priority until then. shop25's timings put the Mac at about 2.5-2.95x Linux per worker (LH arms; not measured on
shop26 arms, which the fixture below measures).

## The scan does not move

The AO26 scan (unit `shop26-scan-initial`, one out, 15,000 games, list sha256 f543ec8f...) stays on Linux and ends
about 06:40 SGT. This is a limit of the current run and procedure: its manifest pins the list, chunks and identity
digests, so a Mac restart into it is refused (`rust_shop_panel.py:858`), one cell cannot mix engines
(`rust_shop_panel.py:430`), the readout refuses a deal in two outs (`shop26_readout.py:265`), and `shop22_plan.md`
section 6 moves only work that has not started. A fresh full Mac scan from 05:45 would end after 07:15 SGT.

## 1. Identity fixture (before any Mac game counts)

Spent deals 972010-972029 (the test fixtures; the runner allows them), all three lineages: list
`stageB/lists/fixture_972010_972029.txt` (60 lines, sha256 6672b08e...). Six arms, one out each, on both machines, the
same `--chunks 4`: AO26, AO2, KkAO, KfAO, KkAO2, KfAO2 (script `jobs/shop26/run/fixture.sh`). Linux runs it at W=2,
nice 19, beside the scan (preparation on spent deals, started 02:20 SGT, plays no Stage B deal). The Mac runs it only
when shop25's Mac queue is idle (or on at most 3 spare cores while shop25 runs; spent deals only), on AC or with the
owner's permission (`pmset -g batt` line in the row), from the Mac job copy `jobs/shop26/build` (head 0314a13b2,
code-equal to 97fa9d015; `--expect` binds the code) with `--expect expected_identity_mac.json` (sha256
1711e0a4baa47e348b233217095203ccb71f9ace0cf81da89175682c4b11f5b4, committed). The fixture list goes to the Mac by git
pull of this branch's pushed head, its sha256 checked there.

**Comparison** (`stageB/compare_platforms.py`, its sha256 in the amendment row; run on Linux on the received Mac outs):
per arm, the same cell set; each cell's unhashed `identity` equal except exactly `engine.wheel`,
`engine.wheel_sha256`, `s26.deps.python` and `s26.deps.torch` (Linux 3.13.16 and 2.14.1+cpu, Mac 3.13.14 and 2.14.1;
both CPU builds run single-threaded; the arm64 versus x86 float risk is what the game comparison tests); every other
cell key equal after removing keys named `seconds` or ending in `_seconds` at any depth, with the streams `rows`,
`events`, `hand_events`, `blinds`, `hands`, `game_end`, `af_changes`, `af_sales`, `ao_log`, `s26_exits`, `ao2_log`,
`k_log`, `offers`, `lh_log`, `offer_log` required on both sides (`ao2_*`, `k_*`, `kk_*` kept in); the same checkpoint
file names and each file's parsed lines equal; the same side-file set and each decompressed record (snapshots, rebuild
state, labels) equal. `model` (path) and `manifest.json` are provenance, printed. This amends `shop22_plan.md` section
6's "only the wheel name and hash" for shop26 to these four fields. **Rebuild:** every valid sale-funded label group
of the Mac Kk outs is rebuilt on Linux with `shop26_stage_b.sale_reaches_buy` and must reproduce the buy decision.

**Coverage required to move each arm** (counted on the matched fixture; `COVERAGE` line):
- AO2 replays and the extension's AO26 scan and AO2 replays: at least one AO2 firing (live, `ao2_log`) or AO26 shadow
  row scoring two or more candidates;
- a family's K arms (Kk and Kf together): that family's Kk fixture holds at least one executed Blueprint trade and at
  least one executed sale-funded trade, both matched, and the rebuild above passes on at least one Mac label group.

Missing coverage keeps that arm on Linux. **Any FAIL:** nothing runs on the Mac; diagnose and report.

## 2. What may move, and the rules

After a PASS, whole unstarted arms may run on the Mac, each out wholly on one machine:
- AO2 replays on the initial block (one out);
- the K arms of the recorded family per partition, Kk and Kf of one partition always on the same machine;
- the extension block's scan, AO2 replays and K arms, if the extension is taken.

Rules:
1. **Assignment before launch, independent of outcomes.** Each arm's machine is logged in its launch row before it
   starts, from the PASS, the coverage gates, shop25's queue state, power and the 09:30 rule only. A Mac arm starts
   only if its estimated end (from the fixture's Mac worker-seconds per game for that arm) is before 09:30 SGT.
2. **Machines.** Every Stage B arm on the Mac waits until shop25's Mac queue is idle (no chunk running or queued); no
   spare-core use for Stage B. Power rule: `pmset -g batt` showing AC in the launch row, or the owner's permission
   (ask, 5-minute timer, then Linux). W=12, `--chunks` set so every worker is busy (about 50 shards per lineage).
3. **Runs.** Frozen code, committed lists (git pull, sha256 checked), `--expect expected_identity_mac.json`, `--out`
   under `~/personal_projects/balatro_rl/jobs/shop26/mac/`, `--fresh`. Monitor by line counts and DONE/FAILED markers
   only. On arrival on Linux (rsync of an explicit inventory: results.json, manifest.json, ckpt/*, side/**; sender's
   sha256 list checked): `manifest.json` identities equal the Mac expected digests, its list sha256 equals the
   committed list, `chunks` and `arms` as launched. Then the usual checks and readouts, on Linux only, in prereg order.
4. **Failure paths.** If a Mac out fails transfer, its manifest check, `validity`, `control` or `pairs`, or is
   abandoned (the Mac leaves, power), the arm is rerun whole on Linux into a fresh out (the Mac out may instead resume
   on the Mac, same out, if the Mac returns first); the Mac out is kept, named excluded in a row and never passed to a
   readout. The rerun decision cites only checker PASS/FAIL lines. If a decision record has already bound a Mac out,
   stop and return to the council.
5. **Disclosure.** Every readout row and the gate report name which outs came from which machine, and that for moved
   K arms Kk - base and Kf - base pair a Mac K game with a Linux baseline; the cross-machine evidence for post-trade play
   is the fixture, and for a Mac extension block its controls compare Mac with Mac.

## 3. Time

Linux scan ends about 06:40 SGT; Mac fixture from about 05:45 (a few minutes), comparison by about 06:00. Estimates
(to be replaced by the fixture's timings): AO2 initial about 40 min Linux vs 10-15 min Mac; two K arms on 1,000
eligible games about 1.4 h Linux vs 20-30 min Mac; the extension scan (9,000 games) about 3.3 h Linux vs about 50 min
Mac, which is where most of the gain lies. The 09:30 rule keeps a Mac arm from being stranded when the Mac leaves.

## r1 -> r2

| Finding | Change |
|---|---|
| Sol 1, Opus 1: identity fields, unhashed compare | section 1 comparison, four allowed fields named, script named |
| Sol 2, Opus 2, 3: scored paths, AO2-family K arms, Blueprint | six arms on 972010-972029 both machines; coverage gates per arm |
| Sol 3: equality over all saved records | streams, checkpoint lines, side files named |
| Sol 4: Linux rebuild of Mac labels; bind transferred outs | rebuild gate; arrival checks (rule 3) |
| Sol 5, Opus 4, 5: assignment, failure paths, spare cores | rules 1, 2, 4 |
| Sol should 1, 2, 3; Opus should 1-7 | scan paragraph; time section; Kk and Kf same machine; disclosure (rule 5) |
