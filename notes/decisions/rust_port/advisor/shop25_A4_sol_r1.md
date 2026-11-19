# shop25 amendment A4 council review, Sol round 1

## Blocking items

None.

## Q1. Final Stage B validity

Yes, provided items 1–4 are followed. The final analysis uses all 1,250 deals in A1's fixed block, 964000–965249. Interim outcomes must have no influence on stopping, dispatch, which games count, or any change to the analysis or decision rules. Under those conditions, repeated descriptive looks do not require a correction to the single prespecified final interval. The completed chunks can differ from the full block, so the interim interval is descriptive. The campaign log records A4 before the first saved look, and its recorded SHA-256 matches the amendment. [A4](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round25/amendment_A4.md:14) · [A1](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round25/amendment_A1.md:24) · [Campaign log](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/jackdaw_rust_upgrade_campaign.tsv:883)

At close-out, run `validity` with the reconciled manifest, then `stage-b` against the same results. The frozen order puts validity first, then HURTS if the upper bound is below zero regardless of exposure. A lower bound above zero yields HELPS only with at least 125 RR-only swap games in every copy. A4 requires the final readout and write-up to list every look by time and deal coverage, state that the owner saw it, and confirm that no look influenced the run or verdict if that remains true. The checker does not generate this disclosure. [Plan §5](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/shop25_plan.md:150) · [Final checker](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/shop25_check.py:1149)

## Q2. Interim calculation

Yes for production rows. Both paths compute RR minus R in blinds beaten within each copy and deal, average the three differences per deal, then average across deals. Both use sample SD across deals and half-width `1.96 × SD / sqrt(n)`. Exposure counts RR-arm games per copy with `rr_rerolls > 0` or `rr_swaps_rr > 0`, once per game for each count. The final checker casts both fields to integers and also reports pooled totals. The interim script relies on the caller to supply finished, spot-checked chunks.

I replayed the first saved look (20 Nov, 01:50 SGT) using its 20 named local files. All six expected cells had complete manifest ranges covering 950 unique in-block deals. The output reproduced the saved look. The final checker's metric functions agreed on P, SD, interval, and per-copy differences at displayed precision, and on the exposure counts exactly. [Interim script](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/shop25_interim.py:11) · [Final exposure counts](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/shop25_check.py:927) · [Final primary calculation](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/shop20_check.py:422) · [Saved look](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/round25/interim/interim_20261119T1750Z.txt)

Optional wording fix. Split off “No amendment may cite an interim number” as its own sentence in item 2. The heading and campaign log already establish the intended prohibition.

VERDICT: AGREE
