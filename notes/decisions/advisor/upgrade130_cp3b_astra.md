# Checkpoint 3 re-check of the No-AO overnight jobs at `5f26326e`

Three blockers remain for keeping jobs inside the approved window and recording only the approved panel.

## 1. A dead leader can leave evaluation workers running past 08:00 SGT

`notes/decisions/v3/noao_baseline/supervisor_v3noao.sh:57-67,148-150`

If the evaluation parent dies at 07:49 while a pool worker is stuck, `termed` is still empty. Line 60 skips the group check. The supervisor waits only for the dead parent, logs an incomplete evaluation and exits. The guard watches training names only. The worker misses both deadline signals. A zero exit from a leader would instead let the next stage proceed with the group still alive.

I checked the real line 60 condition in macOS Bash with a simulated dead leader and live group. It left the loop before TERM and stayed in it after TERM. Dry run 16 keeps the leader alive through TERM.

**Minimal fix.** Check the leader or the group on every poll, including before TERM. Keep the leader check for startup before `setpgrp`. Reap the leader and preserve its exit status. If it dies with surviving workers, terminate the group, escalate if needed and confirm the group is gone before returning.

## 2. The gate can accept another model or deal set and skip the joker-order check

`scripts/panel_valid.py:77-99`, `scripts/v3_eval.py:576-584,616-617`

I ran the gate and exporter on synthetic records in memory. With the correct finals, ledgers and pin, each of these changes passed separately.

- Copy 1's result named copy 2's model and SHA-256. The exporter credited copy 1's pinned hash.
- One result disabled the joker-order check and omitted its stream. The pin still said the check was on.
- The results used deals 1200000 through 1200999 and the matching offset. The pin still named 1100000 through 1100999. The exporter recorded the wrong deals as V3_DEV.

The gate checks the files against the pin, then compares only the engine and scoring code in each result. The summary trusts the result's own offset and check setting.

**Minimal fix.** Match each result's model hash to its pinned copy and its arm to the pin. For native panels require the result's joker-order settings to match the enabled pin. Require both offsets to equal `ve.BLOCKS[BLOCK]` before calling `summarize`, which already checks every deal in that range.

## 3. The exporter can record a stale summary

`scripts/panel_valid.py:98-111`, `notes/decisions/v3/ablation_a/export_rows.py:35-47`

The gate discards the summary it recomputes from `results.json`. The exporter then reads a separate `summary.json`. A stale summary with the same copy names can therefore supply the recorded wins. In an in-memory check, the raw rows had zero wins for copy 1. Changing only the saved summary to 42 wins passed the gate and exported 42.

**Minimal fix.** Build the CSV rows from the validated summary, using the evaluator's rounding and JSON key format. Alternatively, refuse export if the saved summary differs from the recomputed one in any exported field.
