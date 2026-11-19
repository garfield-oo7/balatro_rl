# shop26 Stage B amendment M1 (draft r3): the MacBook for arms not yet started

**Outcome (20 Nov about 02:20 SGT): NOT ADOPTED.** Council round 3 (the last): Sol DISAGREE with four must-fixes
(`advisor/shop26_M1_sol_r3.md`); the round could not pass, so the conservative option holds and all of Stage B stays
on Linux. The text below is kept as the record.

Run thread, 20 Nov 2026, about 02:15 SGT. Status: r3 for council round 3, the last (Sol + Opus). Nothing takes effect
until the council passes it and a dated amendment row is written. Earlier drafts and the reviews
(`advisor/shop26_M1_{sol,opus}_r{1,2}.md`) are in git history; the maps are at the end. If round 3 does not pass,
the conservative option holds: all of Stage B stays on Linux.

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
nice 19, beside the scan (preparation on spent deals, started 02:06 SGT, plays no Stage B deal). The Mac runs it only
when shop25's Mac queue is idle (no spare-core use, Sol r1 5), on AC or with the owner's permission (`pmset -g batt` line in the row), from the Mac job copy `jobs/shop26/build` (head 0314a13b2,
code-equal to 97fa9d015; `--expect` binds the code) with `--expect expected_identity_mac.json` (sha256
1711e0a4baa47e348b233217095203ccb71f9ace0cf81da89175682c4b11f5b4, committed). The fixture list goes to the Mac by git
pull of this branch's pushed head, its sha256 checked there.

**Comparison** (`stageB/compare_platforms.py ARM LINUX_OUT MAC_OUT`, its sha256 in the amendment row; run on Linux on
the received Mac outs; its docstring is the specification). In order:
1. manifests only, before any result file is opened: arm, lineages, `--chunks 4`, no offer log, the pinned fixture list
   (file sha256 6672b08e..., equal parsed-list digests), and identity digests equal to their own platform's committed
   expectation file (Linux 28c8713d..., Mac 1711e0a4..., both files' sha256 checked);
2. inventory per side: the results header (n 60, the manifest's list digest), the exact cell set, each cell's 20 deals
   once, the 12 checkpoint shards with 60 unique lines covering the list, and the exact side-file set the rows imply
   (snapshot and label counts equal to the rows'); required streams present as lists;
3. identity: every cell's and every checkpoint line's `identity` hashes to its own platform's expected digest; across
   machines the identities differ only in `engine.wheel`, `engine.wheel_sha256`, `s26.deps.python` and
   `s26.deps.torch`, each holding its platform's pinned value (Linux 3.13.16 and 2.14.1+cpu, Mac 3.13.14 and 2.14.1;
   both CPU builds run single-threaded; the arm64 versus x86 float risk is what the game comparison tests). This
   amends `shop22_plan.md` section 6's "only the wheel name and hash" for shop26 to these four fields;
4. equality: the results header, every cell key and stream (key sets explicit, a missing key differs from null), each
   checkpoint line without its `identity`, and each decompressed side record (snapshots, rebuild state, labels), after
   removing only the timer keys `seconds`, `decision_seconds`, `valuation_seconds`, `rao_seconds`, `rb_seconds`;
5. rebuild (Kk arms): every K trade's label group passes `shop26_readout.trade_labels`; every valid sale-funded group of
   the Mac out is rebuilt on Linux with `shop26_stage_b.sale_reaches_buy` and must reproduce the buy decision. A
   malformed group or a failed rebuild is a FAIL.

**Coverage required to move each arm** (the `RESULT` line, counted after equality passes; a board counts only if the
scorer ran: status `changed`, `margin_refused` or `baseline_best`, two or more candidates, `unsupported` empty):
- AO2 replays (initial and extension): at least one live AO2 firing scored in the AO2 fixture;
- the extension's AO26 scan: at least one AO26 shadow row scored in the AO26 fixture;
- a family's K arms (Kk and Kf together): in that family's Kk fixture at least one executed Blueprint trade, one
  executed sale-funded trade, one ranked trade with two or more scored trades, and one Mac sale-funded label group
  rebuilt on Linux; for family AO2 also at least one live AO2 firing scored in the KkAO2 and KfAO2 fixtures.

Missing coverage keeps that arm on Linux. **Any FAIL:** nothing runs on the Mac; diagnose and report.

## 2. What may move, and the rules

After a PASS, whole unstarted arms may run on the Mac, each out wholly on one machine:
- AO2 replays on the initial block (one out);
- the K arms of the recorded family per partition, Kk and Kf of one partition always on the same machine;
- the extension block's scan, AO2 replays and K arms, if the extension is taken.

Rules:
1. **Assignment before launch, independent of outcomes.** Each arm's machine is logged in its launch row before it
   starts, from the PASS, the coverage gates, shop25's queue state, power and the 09:30 rule only. A Mac arm starts
   only if its estimated end, from the fixture's Mac worker-seconds per game for that arm plus 25%, is before 09:30
   SGT. For a K partition the rule tests both arms together (Kk and Kf run on one machine, one after the other).
2. **Machines.** Every Stage B arm on the Mac waits until shop25's Mac queue is idle (no chunk running or queued); no
   spare-core use for Stage B. Power rule: `pmset -g batt` showing AC in the launch row, or the owner's permission
   (ask, 5-minute timer, then Linux). W=12, `--chunks` set so every worker is busy (about 50 shards per lineage).
   The Mac job copy pulls branch `jackdaw-rust-upgrade` at a pushed head whose `scripts/ native/ requirements*` equal
   97fa9d015 (checked), so the lists and this amendment are present; the fixture script checks the list sha256.
3. **Runs.** Frozen code, committed lists (git pull, sha256 checked), `--expect expected_identity_mac.json`, `--out`
   under `~/personal_projects/balatro_rl/jobs/shop26/mac/`, `--fresh`. Monitor by line counts and DONE/FAILED markers
   only. On arrival on Linux (rsync of an explicit inventory: results.json, manifest.json, ckpt/*, side/**; sender's
   sha256 list checked): `manifest.json` identities equal the Mac expected digests, its list sha256 equals the
   committed list, `chunks` and `arms` as launched. Then the usual checks and readouts, on Linux only, in prereg order.
4. **Failure paths.** If a Mac out fails transfer, its manifest check or `validity`, or is abandoned (the Mac leaves,
   power), that out is replaced whole on Linux in a fresh out; for a K partition both K outs are replaced on Linux. If
   a joint check (`control`, `pairs`) fails, the next contrast is withheld; the Mac outs in it are replaced on Linux
   and the check rerun; if it still fails, stop and return to the council. A Mac out may instead resume on the Mac
   (same out) only if the Mac returns before any Linux rerun starts and it still fits the 09:30 rule; once a Linux rerun
   starts, the Mac out is excluded for good. Excluded outs are kept, named in a row and never passed to a readout. The
   rerun decision cites only checker PASS/FAIL lines and operational facts. **Any Mac failure ends Mac use for arms not
   yet launched.** If a decision record has already bound a Mac out, stop and return to the council.
5. **Disclosure.** Every readout row and the gate report name the machine of each out actually read, per block: the
   scan, AO2's replays (AO26 games standing in for AO2 off the union come from the scan's machine), and each K
   partition's outs. Where K outs and their baseline come from different machines, the report says that Kk - base and
   Kf - base cross machines after the trade, and that the cross-machine evidence for play after the trade is the
   fixture.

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

## r2 -> r3

| Finding | Change |
|---|---|
| Sol r2 1, Opus r2 1: checkpoint identity, platform binding | comparer steps 1 and 3: identities hashed against each platform's expectation in cells and checkpoint lines; the four allowed fields hold their pinned values |
| Sol r2 2: inventories, header, key sets, timer allowlist | comparer steps 2 and 4 |
| Sol r2 3, Opus r2 2: scored paths only | coverage gates: status scored, `unsupported` empty; ranked scored K trades; live AO2 in KkAO2/KfAO2; separate gates per arm |
| Sol r2 4: rebuild mandatory, `trade_labels` | comparer step 5; coverage needs one rebuilt group per K family |
| Sol r2 5: manifests before results; transfer binding | comparer step 1; rule 3 unchanged (arrival checks) |
| Sol r2 6, Opus r2 3: whole K partition, joint failures, end Mac use | rules 1, 4, 5 |
| Sol r1 5 (fixture spare cores) | removed: the Mac fixture waits for an idle shop25 queue |
| Opus r2 should-fixes | start time 02:06 SGT; 25% margin on the 09:30 estimate; list sha256 check in `fixture.sh`; header digest and missing identity fields covered by steps 1-4 |

## Comparer tests (r3, 20 Nov about 02:15 SGT)

On the finished Linux AO26 fixture out (`jobs/shop26/run/fixture_linux/AO26`, spent deals) with
`stageB/fake_mac_test.py` (a copy with only the four allowed identity fields set to the Mac pins and the manifest
digests recomputed; those recomputed digests equal the committed Mac expectation's, so the platforms' identities differ
only in the four fields):
- unchanged copy: PASS (`shadow_scored` 34, so the AO26 shadow scorer ran on the fixture);
- one row field changed: FAIL at that field; one side file removed: FAIL; one checkpoint line removed: FAIL; one other
  identity field changed (numpy): FAIL (the cell identity no longer hashes to the Mac expectation).
The first test run found that NaN values (`best_value` and others on visits without a swap) never compare equal in
Python; the comparer now treats NaN on both sides as equal. Comparer sha256 78af79fc209b062113ec897f426856624ff5e6c3e56402a1ac068a5506976ebc.
