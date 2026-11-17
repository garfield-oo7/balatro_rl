# shop11 loophole review (the clean review that Round 10 Q1's HELPS requires)

Computed with awk on Linux from the recorded CSVs in `data/jackdaw_0.2.3/shop_baseline/shop10v_sK+ov2+shop{LH2,LH2AO}/`
and `.../shop10v_sK+ov2+{ownshop,shopAO}/` (commit a8c49b45), and from `results/readout.txt` and `validity.txt`. 14 Nov 2026.

| Check | Finding | Clean? |
|---|---|---|
| Scope: LH acts only from Ante 5, and only on PlayHand / Discard | `lh_decisions.csv`: minimum ante 5 in all six cells; `net_type` and `lh_type` take only 0 (PlayHand) and 1 (Discard). Antes 1-4 equal the recorded A / AO games on 300 of 300 deals per cell (`validity.txt`) | yes |
| Hidden cards | `n_face_down` is 0 on every recorded LH decision (max 0 in all six cells) and `lh_face_down` is 0 in the readout. This is by construction: face-down hand cards come from The Wheel, The House, The Mark and The Fish, which are gate F (`public_view.GATED_BOSSES`, `gate_f`), and LH v2 steps aside under gate F before it reads anything (`lookahead_hand_rule.step_aside_reason`, `LookaheadHandV2.choose`). Face-down jokers are gate J, likewise. Step-asides: 343-412 per cell | yes |
| Draw-pile order, deal-seeded RNG | LH v2 orders its deck copy by the public key with private fields scrubbed and seeds its draws and previews from the constant 909509 and the call index k only (shop09 preregistration section 3; H5 tests `tests/test_shop09_lh.py` passed on the Mac at the run code). The isolation assert (live game, generators and counters unchanged around every LH call) never fired: a firing aborts the panel, and both arms exited 0 | yes |
| Masked actions, dead ends, truncation, idle shop actions | 0 in every cell (readout loophole counts; LH's choice is also asserted inside the agent's mask) | yes |
| Stalling | Mean steps rise with LH (copy 1: A 106.5 -> LH2 110.4; AO 109.1 -> LH2AO 113.9). Steps per blind reached stay flat: 7.07-7.26 in all twelve cells (copy 1: A 7.073, LH2 7.142, AO 7.128, LH2AO 7.220). The extra steps are the extra blinds played, plus AO's recorded rule swaps | yes |
| Who decides | LH replaces 4269-4775 decisions per cell and changes 60-65% of them (2585/4279 to 2918/4511); it discards more often than the network (copy 1 LH2AO: Discard 1019 LH vs 810 network). The gain is a test-time scripted hand player's, not the trained policy's | stated, not a loophole |

Conclusion: no loophole found. The HELPS verdict on P (LH2AO minus AO) stands on this review, pending the Sol result review.
