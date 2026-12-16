## Check 1: deals, uniqueness, Ante 5 Boss share and SkipBlind against summary.json
A2 s1: games 200 unique 200 seeds 1100000-1100199 | boss5 mine 0.285 summary 0.285 | skips/game mine 3.765 summary 3.765 | wins 0 dead_ends 0 masked 0
A2 s2: games 200 unique 200 seeds 1100000-1100199 | boss5 mine 0.390 summary 0.390 | skips/game mine 3.280 summary 3.280 | wins 2 dead_ends 0 masked 0
A2 s3: games 200 unique 200 seeds 1100000-1100199 | boss5 mine 0.385 summary 0.385 | skips/game mine 2.835 summary 2.835 | wins 0 dead_ends 0 masked 0
v3.1 s1: games 200 unique 200 seeds 1100000-1100199 | boss5 mine 0.260 summary 0.260 | skips/game mine 0.000 summary 0.000 | wins 0 dead_ends 0 masked 0
v3.1 s2: games 200 unique 200 seeds 1100000-1100199 | boss5 mine 0.285 summary 0.285 | skips/game mine 0.000 summary 0.000 | wins 1 dead_ends 0 masked 0
v3.1 s3: games 200 unique 200 seeds 1100000-1100199 | boss5 mine 0.185 summary 0.185 | skips/game mine 3.145 summary 3.145 | wins 0 dead_ends 0 masked 0
L s1: games 200 unique 200 seeds 1100000-1100199 | boss5 mine 0.345 summary 0.345 | skips/game mine 3.575 summary 3.575 | wins 0 dead_ends 0 masked 0
L s2: games 200 unique 200 seeds 1100000-1100199 | boss5 mine 0.440 summary 0.440 | skips/game mine 2.540 summary 2.540 | wins 1 dead_ends 0 masked 0
L s3: games 200 unique 200 seeds 1100000-1100199 | boss5 mine 0.235 summary 0.235 | skips/game mine 3.255 summary 3.255 | wins 0 dead_ends 0 masked 0
S s1: games 200 unique 200 seeds 1100000-1100199 | boss5 mine 0.180 summary 0.180 | skips/game mine 2.535 summary 2.535 | wins 0 dead_ends 0 masked 0
S s2: games 200 unique 200 seeds 1100000-1100199 | boss5 mine 0.265 summary 0.265 | skips/game mine 2.545 summary 2.545 | wins 0 dead_ends 0 masked 0
S s3: games 200 unique 200 seeds 1100000-1100199 | boss5 mine 0.280 summary 0.280 | skips/game mine 2.210 summary 2.210 | wins 0 dead_ends 0 masked 0
same 200 deals in all 12 copies: True

## Bar 2 and outcome per copy (600 curve games, greedy)
| Recipe | copy | Ante 4 Boss beaten | Ante 5 Boss beaten (Wilson 95%) | wins | mean ante reached |
|---|---|---|---|---|---|
| A2 | 1 | 0.680 | 0.285 (0.227-0.351) | 0 | 4.82 |
| A2 | 2 | 0.710 | 0.390 (0.325-0.459) | 2 | 5.01 |
| A2 | 3 | 0.730 | 0.385 (0.320-0.454) | 0 | 5.04 |
| A2 | pooled | 0.707 | 0.353 (0.316-0.392) | 2 | 4.96 |
| v3.1 | 1 | 0.675 | 0.260 (0.204-0.325) | 0 | 4.84 |
| v3.1 | 2 | 0.665 | 0.285 (0.227-0.351) | 1 | 4.92 |
| v3.1 | 3 | 0.570 | 0.185 (0.137-0.245) | 0 | 4.55 |
| v3.1 | pooled | 0.637 | 0.243 (0.211-0.279) | 1 | 4.77 |
| L | 1 | 0.780 | 0.345 (0.283-0.413) | 0 | 5.12 |
| L | 2 | 0.740 | 0.440 (0.373-0.509) | 1 | 5.25 |
| L | 3 | 0.670 | 0.235 (0.182-0.298) | 0 | 4.74 |
| L | pooled | 0.730 | 0.340 (0.303-0.379) | 1 | 5.04 |
| S | 1 | 0.565 | 0.180 (0.133-0.239) | 0 | 4.51 |
| S | 2 | 0.660 | 0.265 (0.209-0.330) | 0 | 4.84 |
| S | 3 | 0.650 | 0.280 (0.222-0.346) | 0 | 4.82 |
| S | pooled | 0.625 | 0.242 (0.209-0.277) | 0 | 4.72 |

## Paired by deal: Ante 5 Boss beaten, S minus reference (per-deal mean over 3 copies), bootstrap over deals
S - A2: -0.112  (deal bootstrap 95% -0.160 to -0.062)
S - v3.1: -0.002  (deal bootstrap 95% -0.043 to +0.040)
S - L: -0.098  (deal bootstrap 95% -0.140 to -0.058)
twin s1: S 0.180  v3.1 0.260  A2 0.285  L 0.345
twin s2: S 0.265  v3.1 0.285  A2 0.390  L 0.440
twin s3: S 0.280  v3.1 0.185  A2 0.385  L 0.235

## Shop behaviour per visit (shop phase only), by ante band of the visit
| Recipe | copy | band | visits | joker buys/visit | joker sells/visit | consumable sells/visit | rerolls/visit | packs opened/visit | Buffoon joker picks/visit | pack-phase joker sells (total) |
|---|---|---|---|---|---|---|---|---|---|---|
| A2 | s1 | 1-3 | 901 | 0.70 | 0.063 | 0.002 | 0.45 | 0.56 | 0.28 | 5 |
| A2 | s1 | 4-6 | 901 | 0.26 | 0.160 | 0.008 | 0.23 | 0.75 | 0.04 | 15 |
| A2 | s2 | 1-3 | 987 | 0.75 | 0.188 | 0.012 | 0.42 | 0.43 | 0.28 | 9 |
| A2 | s2 | 4-6 | 1011 | 0.49 | 0.429 | 0.035 | 0.55 | 0.29 | 0.05 | 12 |
| A2 | s3 | 1-3 | 1124 | 0.73 | 0.149 | 0.022 | 0.50 | 0.33 | 0.20 | 2 |
| A2 | s3 | 4-6 | 968 | 0.35 | 0.251 | 0.072 | 0.68 | 0.67 | 0.02 | 8 |
| v3.1 | s1 | 1-3 | 1549 | 0.43 | 0.000 | 0.020 | 0.16 | 0.54 | 0.16 | 1 |
| v3.1 | s1 | 4-6 | 1022 | 0.10 | 0.001 | 0.013 | 0.34 | 0.61 | 0.01 | 2 |
| v3.1 | s2 | 1-3 | 1536 | 0.52 | 0.079 | 0.006 | 0.26 | 0.35 | 0.17 | 14 |
| v3.1 | s2 | 4-6 | 1037 | 0.23 | 0.146 | 0.003 | 0.39 | 0.41 | 0.03 | 25 |
| v3.1 | s3 | 1-3 | 1026 | 0.70 | 0.166 | 0.006 | 0.28 | 0.55 | 0.23 | 3 |
| v3.1 | s3 | 4-6 | 761 | 0.41 | 0.265 | 0.007 | 0.56 | 0.49 | 0.02 | 8 |
| L | s1 | 1-3 | 958 | 0.62 | 0.003 | 0.006 | 0.17 | 0.54 | 0.25 | 0 |
| L | s1 | 4-6 | 1028 | 0.15 | 0.002 | 0.012 | 0.37 | 0.67 | 0.01 | 0 |
| L | s2 | 1-3 | 1123 | 0.79 | 0.346 | 0.013 | 0.26 | 0.45 | 0.25 | 0 |
| L | s2 | 4-6 | 1086 | 0.60 | 0.530 | 0.037 | 0.57 | 0.45 | 0.05 | 2 |
| L | s3 | 1-3 | 1003 | 0.59 | 0.000 | 0.010 | 0.14 | 0.57 | 0.25 | 0 |
| L | s3 | 4-6 | 877 | 0.12 | 0.001 | 0.033 | 0.29 | 0.48 | 0.01 | 1 |
| S | s1 | 1-3 | 1073 | 0.57 | 0.002 | 0.009 | 0.21 | 0.40 | 0.23 | 4 |
| S | s1 | 4-6 | 807 | 0.14 | 0.017 | 0.010 | 0.40 | 0.25 | 0.02 | 5 |
| S | s2 | 1-3 | 1183 | 0.64 | 0.117 | 0.014 | 0.29 | 0.40 | 0.22 | 5 |
| S | s2 | 4-6 | 898 | 0.31 | 0.227 | 0.010 | 0.40 | 0.32 | 0.03 | 17 |
| S | s3 | 1-3 | 1151 | 0.67 | 0.151 | 0.004 | 0.27 | 0.48 | 0.24 | 16 |
| S | s3 | 4-6 | 940 | 0.38 | 0.286 | 0.004 | 0.48 | 0.39 | 0.04 | 20 |

NextRound events 25675 vs visits recorded 25675

## Entry cash at Ante 4-6 shops (visit ante 4-6)
| Recipe | copy | visits | median $ | mean $ | share >= $60 | share >= $25 (5 interest) |
|---|---|---|---|---|---|---|
| A2 | s1 | 901 | 22 | 27.9 | 0.10 | 0.46 |
| A2 | s2 | 1011 | 15 | 24.2 | 0.09 | 0.35 |
| A2 | s3 | 968 | 12 | 17.8 | 0.04 | 0.22 |
| v3.1 | s1 | 1022 | 16 | 23.6 | 0.07 | 0.36 |
| v3.1 | s2 | 1037 | 30 | 35.9 | 0.19 | 0.57 |
| v3.1 | s3 | 761 | 14 | 21.7 | 0.06 | 0.31 |
| L | s1 | 1028 | 29 | 34.1 | 0.16 | 0.56 |
| L | s2 | 1086 | 32 | 35.9 | 0.16 | 0.60 |
| L | s3 | 877 | 30 | 34.8 | 0.16 | 0.58 |
| S | s1 | 807 | 40 | 42.5 | 0.25 | 0.73 |
| S | s2 | 898 | 27 | 33.8 | 0.16 | 0.54 |
| S | s3 | 940 | 22 | 29.3 | 0.11 | 0.47 |

## Skips: share of Small/Big blinds skipped, by ante
| Recipe | copy | skip share all | skips/game | skips Ante 1-3 /game | skips Ante 4-6 /game | games with 0 skips |
|---|---|---|---|---|---|---|
| A2 | s1 | 0.394 | 3.77 | 3.11 | 0.66 | 4 |
| A2 | s2 | 0.330 | 3.28 | 2.65 | 0.61 | 12 |
| A2 | s3 | 0.284 | 2.83 | 2.04 | 0.78 | 18 |
| v3.1 | s1 | 0.000 | 0.00 | 0.00 | 0.00 | 200 |
| v3.1 | s2 | 0.000 | 0.00 | 0.00 | 0.00 | 200 |
| v3.1 | s3 | 0.349 | 3.15 | 2.54 | 0.60 | 23 |
| L | s1 | 0.352 | 3.58 | 2.97 | 0.60 | 10 |
| L | s2 | 0.244 | 2.54 | 2.08 | 0.46 | 28 |
| L | s3 | 0.346 | 3.25 | 2.61 | 0.65 | 19 |
| S | s1 | 0.285 | 2.54 | 2.17 | 0.37 | 46 |
| S | s2 | 0.265 | 2.54 | 1.86 | 0.68 | 49 |
| S | s3 | 0.233 | 2.21 | 1.87 | 0.34 | 43 |

## Joker buys in the shop: top keys per recipe (pooled copies), and distinct keys
A2: 3284 buys, 134 distinct; top 12: gros_michel 3.4%, even_steven 3.3%, abstract 3.2%, popcorn 3.2%, misprint 3.2%, raised_fist 3.0%, blue_joker 2.9%, half 2.9%, banner 2.8%, odd_todd 2.8%, swashbuckler 2.7%, jolly 2.6%
v3.1: 2842 buys, 130 distinct; top 12: abstract 4.0%, misprint 3.6%, banner 3.5%, gros_michel 3.2%, popcorn 3.2%, mad 3.2%, green_joker 3.1%, swashbuckler 3.1%, even_steven 3.1%, raised_fist 2.9%, jolly 2.6%, blue_joker 2.6%
L: 3042 buys, 136 distinct; top 12: misprint 3.5%, abstract 3.3%, gros_michel 3.3%, banner 3.0%, even_steven 2.9%, raised_fist 2.8%, sly 2.7%, hanging_chad 2.7%, clever 2.7%, swashbuckler 2.7%, jolly 2.6%, mad 2.6%
S: 2897 buys, 129 distinct; top 12: abstract 3.5%, gros_michel 3.3%, banner 3.2%, raised_fist 3.1%, green_joker 3.0%, jolly 3.0%, misprint 2.9%, mystic_summit 2.9%, sly 2.8%, mad 2.8%, swashbuckler 2.7%, even_steven 2.7%
Overlap of top-20 sets with A2's:
  A2: 20 of 20
  v3.1: 17 of 20
  L: 17 of 20
  S: 17 of 20
  total-variation distance of A2's joker-buy mix from A2's: 0.000
  total-variation distance of v3.1's joker-buy mix from A2's: 0.158
  total-variation distance of L's joker-buy mix from A2's: 0.144
  total-variation distance of S's joker-buy mix from A2's: 0.153
  s1 TV(v3.1, A2 s1) = 0.269
  s1 TV(S, A2 s1) = 0.255
  s2 TV(v3.1, A2 s2) = 0.229
  s2 TV(S, A2 s2) = 0.186
  s3 TV(v3.1, A2 s3) = 0.230
  s3 TV(S, A2 s3) = 0.225

## Boss loss rate per Boss played, by ante (pooled copies)
| Recipe | Ante 3 | Ante 4 | Ante 5 | Ante 6 |
|---|---|---|---|---|
| A2 | 0.042 (23/547) | 0.154 (77/501) | 0.393 (137/349) | 0.589 (93/158) |
| v3.1 | 0.047 (26/551) | 0.219 (107/489) | 0.503 (148/294) | 0.535 (53/99) |
| L | 0.036 (20/555) | 0.154 (80/519) | 0.416 (146/351) | 0.480 (71/148) |
| S | 0.042 (23/552) | 0.251 (126/502) | 0.473 (130/275) | 0.621 (59/95) |

## Bosses that end the most runs at Ante 4-6 (pooled copies): losses / played
A2: wall 38/47, manacle 24/54, house 18/50, needle 18/39, serpent 18/29, mouth 17/54
v3.1: wall 32/43, mouth 24/54, needle 20/36, mark 17/38, fish 16/31, head 16/55
L: wall 30/46, mouth 26/51, eye 21/55, fish 19/43, needle 18/37, window 14/75
S: mouth 28/48, wall 27/38, needle 26/38, window 17/71, wheel 17/43, psychic 17/31

## The Needle (one hand): every encounter, pooled copies
| Recipe | played | lost | mean discards used | share with 0 discards used | discards left at loss (mean) |
|---|---|---|---|---|---|
| A2 | 95 | 28 | 0.51 | 0.73 | 3.21 |
| v3.1 | 92 | 31 | 0.50 | 0.70 | 3.26 |
| L | 94 | 27 | 0.38 | 0.77 | 3.56 |
| S | 98 | 38 | 0.66 | 0.64 | 2.97 |
