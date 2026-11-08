| | P1 | deep | tapes3 |
|---|---:|---:|---:|
| tapes / 42404f6 steps | 120 / 3222 | 120 / 3650 | 120 / 3233 |
| steps replayed / gated | 3342 / 3067 | 3710 / 3379 | 3175 / 2828 |
| tapes with a divergence / events | 40 / 46 | 44 / 53 | 32 / 44 |
| gated mismatches (mask, generator, reward, flags, run/*) | 0 | 0 | 0 |
| mismatches on ungated steps (reported) | 0 | rng_after:2 | flags:1, phase:1, reward:1, run_info:1 |
| obs: gated steps with an unexplained column | 0 | 0 | 0 |
| obs: gated steps with excused columns | 36 | 2 | 0 |
| obs: ungated steps differing (reported) | 28 | 9 | 24 |
| table differences (all on ungated steps) | 0 (0 gated) | 3 (0 gated) | 6 (0 gated) |
| Aura steps mapped / Aura stops | 1 / 0 | 0 / 0 | 1 / 0 |
| not_ported | 0 | 0 | 0 |
| strict problems | 0 | 0 | 0 |

Depth (42404f6 tape summaries; first divergence from the replay):

| | P1 | deep | tapes3 |
|---|---:|---:|---:|
| final ante (ante:tapes) | 1:79, 2:40, 3:1 | 1:65, 2:51, 3:1, 4:3 | 1:83, 2:10, 3:16, 4:6, 5:4, 6:1 |
| blinds beaten (value:tapes) | 0:14, 1:31, 2:46, 3:14, 4:13, 5:2 | 0:20, 1:27, 2:29, 3:28, 4:11, 5:1, 7:1, 8:2, 9:1 | 0:31, 1:34, 2:18, 3:2, 4:7, 5:1, 6:3, 7:3, 8:10, 11:6, 12:1, 13:3, 16:1 |
| blinds beaten median / max | 2.0 / 5 | 2.0 / 9 | 1.0 / 16 |
| tape length median / max | 26.0 / 67 | 29.5 / 103 | 13.5 / 127 |
| first divergence by ante (ante:tapes) | 1:28, 2:12 | 1:32, 2:11, 4:1 | 1:12, 2:10, 3:7, 4:2, 5:1 |
| first divergence step min / median / 90% / max | 5 / 18.0 / 32 / 54 | 1 / 20.0 / 27 / 99 | 6 / 20.0 / 50 / 89 |
| events by ante (ante:events) | 1:28, 2:18 | 1:34, 2:17, 3:1, 4:1 | 1:18, 2:11, 3:9, 4:3, 5:3 |
| tapes without a divergence | 80 | 76 | 88 |
