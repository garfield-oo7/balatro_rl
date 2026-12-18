# v3.1: steps queued for after the V3_DEV evaluation

From the skip-watch thread (owner's request, 15 Dec about 14:10 SGT). Nothing here changes training or the launch.

1. **Skip watch row (no approval needed, seconds, read-only):** after the V3_DEV evaluation, fetch
   `origin/v3-skip-watch` (or ask that thread to merge it), run `python scripts/skip_watch.py <eval_out>/results.json`
   (or the `.gz` once finalized) and add one row to the watch table in `notes/decisions/v3/skip_watch.md`. Flag to the
   owner if any copy goes past A2's worst copy: late (Antes 5-8) Small-blind skip rate above 52%; late edition tags
   never used above 30%; Ante 8 skips that cannot pay off above 25 per 1,000 games.
2. **"No late skips" diagnostic evaluation (NOT approved):** same 1,000 V3_DEV deals per final copy, SkipBlind masked
   in Antes 5-8, about 15 minutes. The skip-watch thread builds the evaluator flag only if the owner says go. Leave
   room for it after the main evaluation and curves; run it only with the owner's approval for that run.
