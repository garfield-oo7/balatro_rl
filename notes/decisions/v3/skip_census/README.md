# Which blinds v3.0 skips, and for which tags (13 Dec 2026)

Question from the owner: which blinds do the v3.0 copies skip, what do they get for it, and where does the skipping
come from? This is a read-only census, not an evaluation. On the Mac, at job copy e89087c3, `choice_tags.py` replayed
the first 150 V3_DEV deals per 30M copy, greedy with arm V3AO1, exactly as `v3_eval` plays them. At every blind
choice it recorded the tag on offer and whether the network skipped. Wins in the replay: 9, 20 and 7 of 150, close to
the evaluation's per-copy rates. Raw: `choices_s{1,2,3}.json`. The training curve comes from each copy's TensorBoard
`actions/SkipBlind` and `actions/SelectBlind` per-episode shares (`tb_skip.py`), so it is approximate.

## Skip rate per offered tag (3 copies, 150 games each; skipped / offered)

| Tag | Skipped / offered | | Tag | Skipped / offered |
|---|---|---|---|---|
| Polychrome | 195/240 = 81% | | Negative | 42/263 = 16% |
| Foil | 213/295 = 72% | | Garbage | 27/181 = 15% |
| Holographic | 199/278 = 72% | | Coupon | 19/214 = 9% |
| Buffoon | 120/180 = 67% | | Standard | 9/197 = 5% |
| Orbital | 92/171 = 54% | | Charm | 12/270 = 4% |
| Meteor | 89/203 = 44% | | Economy | 10/245 = 4% |
| Investment | 91/241 = 38% | | D6 | 11/272 = 4% |
| Handy | 44/209 = 21% | | Double | 8/252 = 3% |
| Speed (`tag_skip`) | 37/203 = 18% | | Rare | 7/249 = 3% |
| Top-up | 33/196 = 17% | | Uncommon, Voucher | 2% each |
| | | | Ethereal, Boss, Juggle | 0-1% |

Overall it skipped 1,271 of 5,539 Small/Big choices (23%).

## Skip rate by ante and blind (skipped / offered)

| Ante | Small | Big |
|---|---|---|
| 1 | 27% | 16% |
| 2 | 40% | 27% |
| 3 | 37% | 25% |
| 4 | 35% | 16% |
| 5 | 26% | 16% |
| 6 | 19% | 7% |
| 7 | 19% | 3% |
| 8 | 9% | 0% |

## Skip share over training (approximate; skip / (skip + select) from TensorBoard)

| Steps | s1 | s2 | s3 |
|---|---|---|---|
| 0.1M | 0.11 | 0.04 | 0.04 |
| 1M | 0.00 | 0.00 | 0.01 |
| 4M | 0.17 | 0.14 | 0.04 |
| 8M | 0.38 | 0.27 | 0.27 |
| 12M | 0.33 | 0.28 | 0.35 |
| 20M | 0.27 | 0.18 | 0.19 |
| 29.9M | 0.20 | 0.12 | 0.22 |
