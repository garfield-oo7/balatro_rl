# Independent review of the ft01 trail

Reviewer: a fresh sub-agent that did not do the ft01 work. Written 31 Oct 2026 (about 20:15 SGT).
Inputs: `notes/decisions/ft01_campaign.tsv` (35 rows), the ft01 thread's transcript (session 0df0c700, main thread and
its three sub-agents), and the artifacts the rows point to. Only light reads were done (CSV and JSON reads, the
thread's own `logs/ft01_primary.py`), on one core at `nice 19`.

## What checks out

- **Frozen pre-registration.** The sha256 is `ae1c6b69...6ad1`, the same at commit a99c83d and in the working tree.
  The file has not changed since the freeze. The freeze (21:45:17Z) came before the launch (21:45:40Z).
- **Primary and comparison numbers.** `logs/ft01_primary.py 1M` and `500k` reproduce every number in the verdict row,
  entry 36 and the README row from `data/jackdaw_ca0c061/per_seed.csv`. The differences against the clone are
  +0.09 / +0.49 / +0.80, with copies-mean +0.46 ± 0.36 (CI +0.10 to +0.82). Against run07 + C they are
  −0.15 / −0.50 / −0.08 (copies −0.24 ± 0.32). Against the lookahead + C the copies-mean is −1.89 ± 0.46. The @500k
  readings are +0.27 / +0.47 / +0.96, and wins are 4 / 2 / 4 (clone 2 / 2 / 3). The slope from 500k to 1M
  (−0.18 / +0.02 / −0.16, copies −0.11 ± 0.26) also reproduces, as do the clone correlations (0.535 / 0.552 / 0.545),
  zero-blind counts (7 / 9 / 7 → 2 / 3 / 2) and games below 6 blinds (48 / 55 / 63 → 52 / 49 / 49). In
  `eval_summary.csv` the plain rows and the + C means and antes match the README.
- **Verdict rule applied correctly.** The frozen rule reads IMPROVES. The panel tool's run08 rule reads no measured
  difference. The entry and the README report both readings and say which one counts. The extension rule correctly
  did not trigger.
- **Readouts 1 and 5 against the raw files.** Exact agreement in the batch-2 JSONs is 0.350 / 0.363 / 0.353 at 1M.
  The share of the gap lost is 0.327 / 0.269 / 0.260, and the discard share is 0.302 / 0.326 / 0.356. Five-card
  discards from the hand-play text are 205/497, 78/536 and 185/549 (41 / 15 / 34%). The failure analysis gives 133
  deaths holding a discard, 177 of 296 cleared by the lookahead, and 200 / 86 / 10 by label.
- **Tests.** The transcript shows red-then-green for both test files and a full suite of `151 passed`.
- **CPU after the owner's 18:15 SGT instruction (10:14Z).** No new CPU-heavy work started. After 10:14Z the thread
  ran only CSV and JSON reads, `curl`, two small test files, `git`, and the close-out advisor. The advisor's sub-agent
  ran only reads and `ft01_primary.py`. All compute after 10:14Z came from the `ft01-eval1M` unit, which started at
  08:21Z. Its script (`logs/ft01_eval1M.sh`, last changed 16:21 SGT) was not edited afterwards. See flag 7 for timing.

## Attention

1. **Entry 36 does not report every pre-registered readout or prediction.** Moment: entry 36 (12:10:48Z) and the
   write-up row (12:11:28Z). The frozen text says "Every readout is reported as measured or as not measured". Entry 36
   leaves out the following:
   - readout 4 (SellJoker and other non-hand actions, under 1%: met at 0.04 / 0.16 / 0.11%);
   - the 300k monitoring checks;
   - the status of the primary prediction (+0.4 per seed, range −0.3 to +1.2: met);
   - the status of the prediction against run07 (about −0.3: met);
   - the 500k gate prediction (−0.3 to +0.4: met for s1, with s2 and s3 above the range);
   - readout 6's prediction (within ±0.5: met);
   - the run08 + C comparison, which was pre-registered as "reported beside it" (−0.47 / −0.04 / −0.05, copies
     −0.19 ± 0.32).

   All of these exist only in the close-out advisor's table and in the TSV, and readout 4 is missing from the TSV too.
   The gapw01 handoff had already warned about exactly this ("gapw01 missed readout 4").
   *Action:* add a one-line "predictions and readouts" list to entry 36, or link the advisor's table, with readout 4,
   the run08 row and the prediction outcomes.

2. **The frozen "prior erased" criterion was met on seed 1 at 500k, and the entry does not say so.** Rows: readout
   1 (11:33:57Z) and entry 36. The pre-registration's Risks section defines erasure as "exact agreement below 0.35 at
   500k and the panel at run07's level". ft01_s1@500k reads exact 0.347 and +0.04 against run07_s1 + C. At 1M all
   three seeds sit at 0.35 to 0.36. Entry 36 instead says "'Catastrophic forgetting' is the wrong word" and lists
   "the prior saves time" as supported. Both can be true, but the reader should see the pre-registered definition
   and its result. Also, seed 1's starting share (0.236) was the lowest of four λ candidates, so selection bias makes
   part of its "rise" to 0.327 regression to the mean. *Action:* state the frozen erasure test and its result per
   seed in entry 36.

3. **"Supported: starting PPO from a clone saves training time (about 1.5M to 4M steps)" rests on weak evidence.**
   Moment: close-out advisor, section 3, carried into entry 36's "Supported" and "Learn" lines. The evidence has
   three problems:
   - the training-curve comparison is ft01 against run08_s1, which is one seed in a different environment
     (run08's, not run10's);
   - the panel comparison is against run10_s1@1M + C (10.29), which is one seed;
   - the pre-registration itself says this environment with shop C was never trained from scratch, so the prior's
     share of the gain is not identified, a point entry 36 also makes elsewhere.

   The speed claim needs that same caveat. *Action:* downgrade it to "suggestive" or "consistent with", and name the
   cross-environment, single-seed comparison.

4. **"Better hand play cannot raise the win rate" is stronger than the data.** Moment: entry 36's "Under the new aim"
   paragraph and the shop01 choice. The basis is the lookahead + C at 2 wins of 300 (Wilson CI about 0.2% to 2.4%)
   against PPO + C at 1%, with counts this small. Readout 2's own result line says "hand play still the main killer":
   68% of ft01_s1's deaths were in reach, and the lookahead clears 177 of 296 fatal blinds. The reconciliation is that
   hand play limits blinds while the shop limits wins, but the entry never states it. *Action:* reword to "with shop
   C, even near-oracle hand play wins about 1%", and keep the blinds and wins distinction explicit. The decision to
   move to L2 still stands.

5. **Gate (a) and gate (b) were never self-enforcing, and for about 2.5 days nothing would have stopped the lanes.**
   Rows: 29 Oct 01:56:45Z ("watch stopped ... not re-armed") and the 31 Oct incident row. `logs/ft01_gate.sh` ran
   the panel but computed no gate and stopped no unit. `ft01_watch.py` only prints alerts, and it stopped at 242k. So
   gate (a) was unmonitored from 242k to 500k, and a firing gate (b) would have gone unread while all seeds trained on
   to 1M, against the frozen "stop all seeds". Neither gate fired: the retroactive maximum kl12 was 0.0098 and clip
   0.078, and gate (b) read +0.27. The heartbeat fix wakes the thread but still leaves the stop to an agent. The
   decision to let the watch lapse was logged at the time without a fallback. *Action:* in `campaign_protocol.md`,
   make gate units compute their own line and `systemctl stop` the lanes when it fires, then log, as well as keeping
   the heartbeat.

6. **The freeze relied on an unanswered scope question.** Row: freeze, 28 Oct 21:45:17Z. At that point the handoff
   listed "Scope of the standing instruction" (may an advisor freeze?) as "still not answered". The owner said yes on
   29 Oct 02:29Z, after the launch. The freeze row cites "the owner's standing instruction (28 Oct)" and does not say
   the scope was still open. The owner ratified it, so the only issue is how the row presents it. *Action:* none
   needed now. Next time, note an open scope question in the freeze row.

7. **The owner's 18:15 SGT instruction: compliant, though the box could have been freed about 1.6 h sooner.** At
   10:14Z the unit's remaining steps had not started: the batch-2 and hand-play readouts and the failure analysis at
   4 workers began at about 10:21Z and ended at 12:00:25Z. The owner's words allowed them ("Let the jobs already
   running (ft01-eval1M, the 500k panels and readouts) finish"). The thread did not tell the owner that about 1.6 h
   of 4-worker work was still queued inside the unit, or offer to cut it. The stop row (12:00:59Z, "20:00 SGT") is
   correct. *Action:* in future, report what remains queued inside a running unit when the owner reassigns the box.

8. **The heartbeat is still armed.** Row: 08:21:51Z ("deleted or handed on at close-out"). No
   `delete_scheduled_task` call appears in the transcript up to this review. It fires every 2 h and tells the thread
   to "carry on with the next step" when results are waiting, which could wake ft01 while the box belongs to the
   jackdaw upgrade. *Action:* delete it, log the deletion before the handoff closes, and record "deleted" in the
   handoff.

9. **Publishing was checked only on localhost.** Moment: 12:11:10Z (`curl 127.0.0.1:8090`). AGENTS.md asks the
   thread to republish and give the owner the published URLs. The tailnet URL (`lostcase.taile462c1.ts.net:8080`)
   probably serves the same `site/` folder, but it was not fetched. The claude.ai artifact links in the README (the
   lab notebook and the results page) were not updated in this session. *Action:* fetch the tailnet URLs once, say
   whether the artifact copies are stale, and put both URLs in the owner's reply.

10. **Minor wording points.**
    - Entry 36 says ft01 "sits at the low end of the 11.1 to 11.8 band". Seed 1 (11.06) is just below it. Say
      "at or just below".
    - Three lanes side by side go against AGENTS.md ("one training run already fills the cores, so seeds run one
      after the other"). The deviation is justified: measured 48 against 29 steps/s, with bit-identical policies
      (facts row, 21:19:54Z). AGENTS.md's rule is stale for lockstep shop-C runs. *Action:* update that line in
      AGENTS.md or the README machine notes.
