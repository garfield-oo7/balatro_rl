# shop04 results review — Sol round 2

Reviewer: fresh independent GPT-6.1-Sol reviewer, 10 November 2026. Verdict: **AGREE on the results**, with no remaining blocking objection. This does not approve campaign close-out, notebook publication, the win panel, or a new experiment.

Scope: read-only review of the frozen pre-registration, round 1 review, corrected exposure checker and training summary, Spectral report, campaign rows, relevant Spectral-layer implementation, and committed panel CSV. Single-process standard-library Python diagnostics only; no training, panels, SSH, simulator replay or inspection of win-panel results. Only this report was written; it is not committed. Corrected inputs match HEAD. The pre-registration SHA256 remains `547dfbddfef08fad04388a57e917b0d7917d681bd7533844763c22bd7f5c9712`.

## Blocking issue from round 1: resolved

`exposure_check.py` v2 increments `agent_all` before branching on `nudged`. Each episode contributes to exactly one of `agent_nudged` and `agent_unnudged`. It still restricts the nudge numerator and denominator to nudged episodes, correctly. Agent card-pick counters are accumulated outside the branch across every `episode_end`, separately from scripted Soul/Black Hole rule counters. Non-episode event rows are ignored. These fields match what `scripts/spectral_layer.py` writes: agent opens are recorded on entry to a Spectral pack without a scripted open; agent picks are recorded for policy picks in Spectral packs, including packs opened by the nudge. Thus card picks do not imply self-initiated purchases.

The committed `training_spectral.txt`, `spectral_use.txt`, and campaign supersession at 14:58:05Z agree:

| Training copy | Completed games | Nudged games | Nudge opens | Agent opens: all / nudged / unnudged | Opens per completed game |
|---|---:|---:|---:|---|---:|
| s1 | 9,685 | 2,448 | 2,605 | 63 / 0 / 63 | 0.65% |
| s2 | 9,990 | 2,554 | 2,553 | 177 / 0 / 177 | 1.77% |
| s3 | 9,880 | 2,405 | 2,419 | 7 / 0 / 7 | 0.07% |

Nudge rates round to 1.064 / 1.000 / 1.006. Soul totals 22 / 26 / 11, Celestial Black Hole totals 7 / 28 / 0, and Soul-illegal totals 9 / 19 / 12 match between the output and report; the supersession correctly names the final s2 values. The reported leading card-pick counts match the full dictionaries in `training_spectral.txt`.

The superseding log row explicitly calls the earlier all-training-zero statements WRONG and identifies both affected rows (14:09Z and 14:54Z). It also identifies s2's earlier whole-run values as mid-run. This is sufficient correction of the historical record.

The 250k agent-open counts are 13 / 37 / 0. The checker's docstring and report correctly describe the first episode record crossing 250,000 cumulative completed-episode policy steps, rather than an exact checkpoint. Episodes in flight at the end are explicitly excluded.

Raw production JSONL remains unavailable locally. I verified the aggregation logic and consistency of its committed output, not an independent recomputation from raw records. The appended line counts (12,328 / 12,619 / 12,323) establish the reported source sizes, not the records' contents. This evidentiary limit is disclosed and is not a renewed blocking objection.

## Numerical verdicts: independently reproduced

Required exactly one greedy row per relevant agent/deal and the complete deal range 100000–100299. Using the frozen copies-mean rule:

- Primary, shop04s+shopAS minus shop04c: per-copy differences +0.736667 / −0.120000 / −0.303333; mean +0.104444, half-width 0.276159, interval [−0.171714, +0.380603]. **NO MEASURED READING**.
- Secondary 1, shop04c minus shop03: per-copy differences +0.373333 / +0.573333 / +0.150000; mean +0.365556, half-width 0.316375, interval [+0.049181, +0.681930]. **HELPS** under the frozen rule.
- All 1,800 treatment/control on/off paired blinds outcomes are identical. Calculated interaction is zero on every deal. The hard-coded interaction report is correct for these inputs.

These intervals describe the shared panel deals for these particular trained copies, not future-copy uncertainty. The accepted wording for secondary 1 is appropriately qualified: continuing these control copies improved mean blinds on this fixed panel; recovered s2 has a different training history; no win-rate improvement is established.

## Remaining non-blocking limits

1. **Rate terminology:** training percentages are pack-opening events divided by completed games. The checker does not count games with at least one open. Therefore retain “opens per training game”; avoid claiming exactly 0.65% / 1.77% / 0.07% of training games contained an open without an episode-level indicator. This affects the superseding row's shorthand and the brief's wording, not the totals or mechanism verdict. Multiple opens in a game are possible. The test-time headline remains the previously verified 1 / 6 / 0 opens per 300 games; round 1 also verified these test counts equal unique games.
2. **Guard:** Ankh at full slots or retaining Negative remains undecidable from the committed evidence. The 14:58:31Z row accepts this as outstanding. Pre/post snapshots are needed; it is a review trigger, not an input to the statistical verdict. Training pick counts do not resolve the guard.
3. **Process:** retain disclosure of late shop04s manifest and exposure checks and control s2's recovery, rollback and replayed training deals. Acceptance of results does not erase these deviations. The accepted response adequately carries them forward for reporting.
4. **Robustness:** calculate or assert the attribution interaction in future uses rather than printing a fixed zero. No result change is needed here.

The corrected training count removes the sole blocking reporting issue. Rare self-initiated Spectral opening at test time still supports the frozen mechanism interpretation that this pass failed its Spectral hypothesis; it does not prove Spectral cards are bad or rule out a useful effect in other settings. No retraining, replacement copy, extra panel or verdict-rule change is required by this review.

AGREE
