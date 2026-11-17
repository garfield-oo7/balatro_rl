# shop17 loophole review (panel 100000-100299, LH2AO vs AO on shop13c_s1-s3; coordinator, 14 Nov 2026 16:52Z, 00:52 SGT)

Verdict: **clean** (given to `confirm.sh` as `clean` at 16:52:30Z). Numbers from `out/readout.txt` and
`out/validity.txt` (results sha in `out/results.sha256`).

- LH acts only where it is meant to: lowest LH ante 5 in every copy; LH action types only PlayHand (0) and Discard (1);
  face-down cards seen by LH 0; LH-scope failures 0. Antes 1-4 identical to AO on every deal (blinds, hands, events,
  hand events, AO log; D +0.000 exactly); games ending before Ante 5 identical throughout.
- No stalling or idle play: steps per blind reached LH2AO 7.27 / 6.96 / 6.96 vs AO 7.26 / 6.99 / 6.99; mean steps per
  game 115 / 112 / 113 vs 113 / 110 / 109 (the small rise = more blinds played); sort/swap shop actions 0.
- Engine integrity: masked actions taken 0, dead ends 0, truncated 0 in all 6 cells; AO rerun equal to shop13's record
  in game, blind and hand rows.
- The gain is game progress, counted from the game state: games reaching a final ante of 8 or 9 are 21 / 25 / 36 under
  LH2AO vs 13 / 18 / 23 under AO; wins 13 vs 8 of 900 (descriptive).
- LH is the same honest lookahead shop11 reviewed clean (`shop11/results/loophole_review.md`); its identity block equals
  shop11's recorded LH2AO (validity identity check). It is a test-time scripted hand player, not a better network.

## Confirmation block 910000-910299 (coordinator, 14 Nov 2026 19:20Z, 03:20 SGT; Sol eval r1 should-fix 1)

Verdict: **clean** (given to `decide` as `--confirm-loophole clean`; `out_confirm/decide_final.txt`). From
`out_confirm/readout.txt` and `out_confirm/validity.txt`: lowest LH ante 5, LH types only 0/1, face-down 0 in every copy;
steps per blind reached 7.20 / 6.98 / 6.96 (AO's range on the panel); masked 0, dead ends 0, truncated 0 in all 6 cells;
Antes 1-4 identical to the block's AO rerun on every deal.

Independence from the panel (Sol eval r1 should-fix 2; Sol's own read-only checks in `advisor/shop17_eval_sol_r1.md`):
the equal changed-game totals in copies 1-2 (239 / 237 in both blocks) are not duplicated trajectories. Aligning deal
positions by offset, the changed-game indicators differ on 98 / 92 / 116 deals per copy; the first AO hand per deal
differs (deal label dropped) on 290 / 292 / 290 of 300; LH decision totals differ (5,005 vs 4,949; 4,753 vs 4,899).
The runner seeds each game with offset + k. The confirmation stays conditional on the same three networks.
