# v3.1 council record (owner, 15 Dec 2026: "use the council of astra 6.3 + neon over here as well")

Seats: GPT-6.3 Astra (codex `gpt-6.3-astra`, reasoningEffort high) and Gemini 4 Neon (antigravity `gemini-4-neon`,
thought_level high), read-only, one delegate each per step. Answers in `notes/decisions/advisor/v3_31_<step>_<model>.md`.
Each finding is checked against the code or data before it is acted on.

## Step 1: the build plan (brief `council_step1_brief.md`, plan 3b928da6)

| Seat | Score | Blockers |
|---|---|---|
| Astra | 7/10 (9 after fixes) | 1 |
| Neon | 7/10 (9-9.5 after fixes) | 4 |

Astra:
- **Blocker, confirmed and fixed (amendment 1):** a fresh Turtle Bean gives 13 cards (jackdaw `generated.rs`
  j_turtle_bean `h_size` 5, applied in `cards.rs` `change_size`; 16 blind entries in A2's games). Cap 12 -> 16, and a
  selected card above 16 is written as 17 (counted, never dropped). Sent to both builders.
- F1 (refs vs the table entry for 9-16 cards, second table seed; face-down and Stone above position 8 in H4): adopted
  into H1, H2, H4.
- F2 (consumable slot position): adopted; in-hand UseConsumable stays scored by index. Latent-only shop context kept,
  as Astra recommends.
- F3 (final-logit checks across forward / evaluate_actions / get_distribution on a mixed batch): adopted into P1.
- F4 (launch flags apart from the recipe; freeze the comparison and record digests, restarts, deal counts): the
  launch strips `--stop-at` and sets thread counts outside the recipe test (`env.sh`, `prelaunch_check.sh`); the
  comparison is frozen in `hypothesis.md`.
- F5 (Tarot numbers): correct; the plan's "0.07 in hand" was wrong (it was the UseConsumable count). Fact row fixed.

Neon:
- **B1 (cap 12 overflows):** the same finding as Astra's blocker, reached independently (The Serpent 8 -> 16 by
  1-card plays; P0's 14-card hand at seed 789079). Fixed by amendment 1. Also adopted: `hand/ref_overflow` into
  `GATE_TOTAL_KEYS` and `v3_eval.py`.
- **B2 (P1 gaps):** adopted as amendment 2: finite outputs and gradients with empty / partial / full sets, exact
  masked max with negative SiLU values, menu bias bit-identical at init and `menu_weights` trained, actor/critic
  gradient isolation, cards 9-16 change the hand logits and the value.
- **B3 (hand head memory and FLOPs):** adopted: project per-card encoder outputs before the gather, no (P, 5, 64)
  tensor, one hidden layer (as `slot_head.py`). The S1 smoke still decides.
- **B4 (no end-to-end evaluator check):** adopted as check E1 (a tiny v31 checkpoint through `v3_eval.py` on the
  official wheel; identity, A7, `ao_check`).
- F1 LayerNorm(64) on entity outputs: adopted. F2 `pack_card` shares the `hand_card` encoder: adopted (same schema;
  shop rows already carry pack contents). F3 native `scrub_card_rows` slice length: sent to Track N to verify. F4
  launch flags: already handled (`env.sh`, `prelaunch_check.sh`). F5 attribution fields (max hand length, decisions
  above 8 and above 16): adopted in `v3_eval.py`; consumable slot position: adopted (also Astra F2).

## Step 2: the code (brief `council_step2_brief.md`, diff 3b928da6..9bbb7132 / 5bb8bc29)

| Seat | Score | Blockers |
|---|---|---|
| Astra | 8/10 (9.5 after fixes) | 1 |
| Neon | 9/10 (9.5 after fixes) | 0 |

Both passed correctness, policy and provenance. Astra swept 24,496 play/discard references (hand sizes 1-34, two table
seeds): both routes byte-identical. Neon ran 145 tests and empty-set backward passes under anomaly detection.
- **Astra B1 (prelaunch check always FAIL: two comments named A2's script files):** confirmed by running the grep;
  comments reworded.
- Both: prelaunch pytest missed `test_v31_recipe_is_a2...`: selection widened.
- Both: a 2-lane winner needs a lane cap in the supervisor: only if S1 picks 2 lanes (decided by the smoke).
- Both: `hand_ref_overflow_total` in `gate_a6.sh` and `hb.sh`: added (reported only, never a guard rule: a counted
  sentinel past 32 is accepted by the contract).
- Astra F4: the full `ao_check` on the 3,000-game evaluation: the supervisor now runs it before the curves and logs
  `AO_CHECK FAIL` loudly (the result is not read until resolved).
- Astra F5: the speed gate's verdict now fails on RSS above 4 GB.
- Astra F2: final-build N4, E1 and golden at the 32 cap: rerun after the smoke (launch log).
- Neon F4 (hand_card encoded twice in the actor): correct, harmless; kept unless the speed gate is tight. Neon F5
  nits: the guard comment fixed; `hand_cap` per env in `check_effective_v3` and `device=` on `arange` left (CPU only;
  the observation space check already pins the cap).
