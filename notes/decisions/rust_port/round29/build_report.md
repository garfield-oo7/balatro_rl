# Round 29 build report (LHF and its run routes)

21 Nov 2026. Builder: Claude Opus 5.5 implementation sub-agent, branch `round29` (base 13d428923). Plan:
`round29_plan.md` (FROZEN, sha256 e7e6a836..., not edited). Work in progress; sections fill in as each unit lands.

## Commits

(filled at the end)

## Choices and ambiguities (closest reading to the text; no rule changed)

1. **Stand-in factory.** A stand-in for public key K is an engine-built card dict for (front, enhancement, edition,
   seal) from `apply_setup {"op": "add"}` on a fresh scratch game (seed string `LHF29_TEMPLATE`, no deal played),
   scrubbed, then `debuff` and the chip bonus (`perma_bonus` = key bonus - template bonus) from K, face up, with the
   synthetic id and the slot's forced flag. A pure function of K (`scripts/lhf_rule.py` `stand_in`, `_template`).
2. **Identity block.** The treatment's identity is the control's plus one top-level `lhf` block (3.7's reading); the
   `lh` block equals the control's (section 11 says "`lh_config` branch adding the `lhf` block"; read as the identity
   gaining the block, so the recorded `lh` block stays byte-equal).
3. **Node counters.** Hidden-path boards keep the root snapshot's `current_round` counters (as LH v2's nodes do);
   only the areas follow the node (3.6 speaks of areas).
4. **Projection base.** The public inputs carry the decision snapshot's non-playing sections with `rng` replaced by a
   constant fresh RNG and `run.seed` by a constant (the Scorer replaces both per board anyway); `sim.pending_deck_bottom`
   must be empty (the engine never fills it outside snapshot import).
