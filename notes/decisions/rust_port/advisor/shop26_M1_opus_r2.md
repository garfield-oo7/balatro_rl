DISAGREE

# shop26 amendment M1 r2: Opus council seat, round 2

Opus 5.5 (high), 20 Nov 2026, about 02:10 SGT, read-only. Read: M1 r2, both r1 reviews, `compare_platforms.py`
(sha256 3e04c117... confirmed), `fixture.sh`, the fixture list (sha256 6672b08e... confirmed), `shop26_stage_b.py`,
`joker_order_rule.py`, `copier_trade_rule.py`, `shop26_readout.py`, prereg sections 7 and 11. I ran the comparer on
copies of the spent smoke out `smoke/out/k972018_KkAO` in my scratchpad. I opened nothing under `jobs/shop26/run/out/`.
This review covers the committed comparer (3e04c117...). While I wrote it, an uncommitted rewrite appeared in the
worktree (d733397e..., about 200 lines changed). I did not review it. Whatever version M1 pins must pass the tests in
must-fix 1.

Verdict: r2 answers every r1 must-fix in its text. Its rules on assignment, the 09:30 cutoff and disclosure are sound,
but three findings stay open on the points below. The comparer as committed cannot pass a
true Linux/Mac match (must-fix 1, shown by a test). It fails closed, so it is safe, but M1 binds this comparer by its
sha256 and cannot work until the comparer is fixed. Two small rule gaps remain (must-fixes 2 and 3).

## Round-1 findings

| r1 finding | Status | Why |
|---|---|---|
| Sol 1 / Opus 1: platform fields, unhashed compare | open (must-fix 1) | M1:35-37 names the four fields and amends shop22 section 6. Results identity is compared correctly (`compare_platforms.py:79`). Checkpoint lines carry the same identity and are compared whole (must-fix 1). |
| Sol 2: exercise scored paths (972018 sale, 972025 direct, AO2 family, Blueprint) | open (must-fix 2) | Six arms on 972010-972029, which include 972018 and 972025 (M1:24-26). Per-arm coverage gates (M1:46-52). Missing coverage keeps the arm on Linux. Scorer-failure rows count as scored (must-fix 2). |
| Sol 3: equality over all saved records | open (must-fix 1) | Streams, checkpoint lines and side files named (M1:38-42). Code: all cell keys (`:85`), required streams (`:82`), side set and contents (`:107-112`). Gaps in should-fixes 1-2. |
| Sol 4: Linux rebuild of Mac labels; bind transferred outs | closed | `--rebuild` runs `sale_reaches_buy(flags, sale, buy)` on Mac labels, filtered by `pair_valid`, sorted by `k_step`, `kind` == [sale, buy] (`:121-131`). These match `shop26_stage_b.py:229,244,278` and `shop26_readout.py:563-568`. On the spent 972018 Kk game: `REBUILD tried 1, reproduced 1`. Arrival checks: M1 rule 3. |
| Sol 5: assignment independent of outcomes, failure paths | open (must-fix 3) | Rule 1 (machine logged before launch, from non-outcome inputs only), rule 4 (whole rerun, Mac out kept and excluded, PASS/FAIL lines only; stop if a record has bound it). r2 did not adopt Sol's "idle queue for the fixture too": the fixture may use 3 spare cores beside shop25 (M1:28), on spent deals only. I do not object: its timings then overstate Mac time, the safe direction. Whether shop25's priority allows it is Sol's call. |
| Opus 2: AO2-family K arms | closed | KkAO2 and KfAO2 are in the fixture (`fixture.sh:9`). |
| Opus 3: no Blueprint trade | closed | The K gate needs an executed Blueprint trade and a sale-funded trade per family, otherwise the arms stay on Linux (M1:49-52). |
| Opus 4: failure paths | open (must-fix 3) | Rule 4 covers one arm only. |
| Opus 5: spare cores vs prereg 11 | closed | Rule 2: no spare-core use for Stage B; this matches `stageB_prereg.md:517`. |
| Sol should 1-3, Opus should 1-7 | closed | Scan paragraph M1:16-20; time section; Kk and Kf on one machine (M1:58); arrival checks; line-count monitoring; fixture timings for the 09:30 rule; extension priced; disclosure (rule 5). |

Coverage field names are real: `ao2_log` rows have `kind` == "copier" and `n_cands_protected`
(`joker_order_rule.py:503,658`); `s26_exits` shadow rows have `ao2_n_cands` = `n_cands_protected`
(`shop26_stage_b.py:274`), present only on AO26 copier boards (`:212`); `k_log` has `outcome`, `buy_key` and `path`
(`copier_trade_rule.py:55-56,371-373`). An "or" between the AO2 and shadow counts is acceptable: before the first
copier board AO2 and AO26 play the same game, and both call `decide_v2` with the default scorer on that board
(live: `fire_v2`, `joker_order_rule.py:730`; shadow: `shop26_stage_b.py:267`).

**Other run-dependent fields: none found on Linux.** Two independent Linux runs of AO26 s1 972018 (smoke
`k972018_AO26`, one game; `fixture_linux/AO26` part1of4, W=2, chunks 4) give equal checkpoint lines and equal side
files after `strip`, the pickled `obs_compat` and `table_rng` included. One process writes each part file in seed
order (`rust_shop_panel.py:402-416,765`), so line order is the same at any W. The pickle across Python 3.13.14 and
3.13.16 is not tested until the Mac fixture. If it differs, the comparer fails, which is the safe direction.

**Sealed outcomes: not compromised.** The fixture plays spent deals 972010-972029 only. The comparer exits before
printing anything if a deal is out of range (`compare_platforms.py:76-78`). Arrival checks read only `manifest.json`
(rule 3). Monitoring uses line counts and markers. Assignment uses no outcome (rule 1). The rerun decision cites only
PASS/FAIL lines (rule 4).

## Must-fixes

1. **The checkpoint comparison fails every true cross-machine match.** Each checkpoint line holds the full `identity`
   dict, `engine.wheel` and `s26.deps` included (smoke `k972018_KkAO/ckpt/*.jsonl`). `compare_platforms.py:103-106`
   compares parsed lines after `strip`, which removes only timing keys. Test: a copy of the spent out against itself
   gives PASS. The same copy with the four allowed fields set to Mac values (results and checkpoints) gives
   `FAIL checkpoint shop13c_s1+ov2_KkAO.jsonl differs`. **Fix:** require each checkpoint line's `identity` to equal
   its own side's cell `identity` (same agent and arm, from the part file name), drop it, then compare the rest. Re-pin
   the comparer's sha256 in M1 and the amendment row. Re-run the self-comparison and the patched-identity test on a
   finished Linux fixture out, and log both results.
2. **The coverage counts include scorer failures.** A copier row whose scorer raised still has
   `n_cands_protected` >= 2 and records the error in `unsupported` (`joker_order_rule.py:658-673`). Shadow rows record
   it in `ao2_unsupported` (`shop26_stage_b.py:274`). `compare_platforms.py:90,93` counts these rows as scored. If
   every scored board in the fixture failed the same way on both machines, the AO2 gate would pass with the
   estimator never run. **Fix:** count only rows with `unsupported` == "" (shadow rows: `ao2_unsupported` == ""), and
   with `mean_base` set for `ao2_log` rows.
3. **A Mac failure must withdraw the fixture PASS for later arms.** Rule 4 reruns only the failed arm. Rule 1 still
   assigns later arms "from the PASS" (M1:63). Example: the Mac AO2 out fails `control`, which means Mac and Linux
   played differently. The K arms, whose post-trade play no production check compares across machines, could then
   still go to the Mac. **Fix (one sentence in rule 4):** any Mac out that fails transfer, the manifest check,
   `validity`, `control` or `pairs` ends Mac use for every Stage B arm not yet launched. Arms already running finish,
   but no Mac out enters a readout until the council has ruled. Also in rule 4: an abandoned arm may resume on the
   Mac or be rerun on Linux (M1:74-75), which could leave two outs for one arm. Add that once the Linux rerun
   launches, the Mac out is excluded for good, even if the Mac returns.

## Should-fixes

1. **Comparer gaps that can pass a real difference (test results):**
   - The top-level `results.json` keys are not compared: a changed `deal_list_sha256` gave PASS. Compare `n`,
     `seed_offset` and `deal_list_sha256`, and require the latter to equal the committed list's 6672b08e....
   - An allowed field missing on one side passes (`engine.wheel` deleted: PASS). Require every allowed field to be
     present on both sides.
   - Check that each cell has 20 rows with unique seeds equal to the list's deals for that lineage.
2. **Rebuild robustness.** A valid sale-funded trade whose label group is not `[sale, buy]` is skipped (`:127`), but
   `shop26_readout.trade_labels` stops with an error on the same group. Make it a FAIL. In the K gate, name the
   evidence line as `REBUILD tried N, reproduced N` with N >= 1 from a `--rebuild` run.
3. **M1 says `manifest.json` is "printed" (M1:42); the comparer never reads it.** Print both manifests' `identities`
   and list digests, or change the text.
4. **Launch time.** M1:27 says the Linux fixture started at 02:20 SGT. systemd and campaign row
   2026-11-19T18:06:37Z (02:06 SGT) give 02:05:50 SGT. Correct it.
5. **`fixture.sh` checks a clean tree but not the list or the head.** Add a `sha256sum` check of the list against
   6672b08e... (the Mac step M1:32 depends on it), and print `git rev-parse HEAD`. The Linux fixture runs from the
   run thread's own worktree. Its later arms load code at launch, so a commit to `scripts/` mid-fixture would be
   caught only by `--expect`. Do not commit code changes to this worktree until the Linux fixture is done.
6. **09:30 rule margin.** Base the estimated end on the fixture's Mac worker-seconds per game at W=12, not on the
   fixture's W, plus the transfer and arrival checks. Add a stated margin (for example x1.25), because the
   fixture's 60 games are a small sample.
