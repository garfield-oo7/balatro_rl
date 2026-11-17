AGREE

Independent GPT-6.1-Sol plan review at f83a2e079762d1e04c3af7f44f041eaa61866a98, 14 Nov 2026 (SGT).
The design is sound enough to build and run under its stated gates. No blocking finding.
Inspection only: git and file reads; no Python, pytest, cargo, builds, SSH or experiments.

## Blocking findings

None. I found no demonstrated wrong pairing, arithmetic error, leak or loophole in the proposed comparison.
The items below are small implementation clarifications, not grounds for another plan-review round.

## Should-fix

1. **Carry the existing accounting checks into the combined arm explicitly.**
   `scripts/shop07_check.py:193-202` checks AO accounting only for the literal arm `AO`, and LH accounting only
   for `LH`. `scripts/shop10_check.py:912-924` delegates to that helper and also has shop10-specific naming and
   provenance assumptions (`scripts/shop10_check.py:229-230,886-899`). Do not reuse those complete validators
   unchanged for shop11. In the new validity code, apply AO's existing step/firing/scope checks to LH2AO;
   LH2 should have agent_steps == steps, while LH2AO should have steps == agent_steps + rule_swaps.
   Keep this within the already planned validity implementation and unit-test run. The current executor does
   account for both flags separately (`scripts/rust_scripted_shop.py:1142-1149,1227-1231`), and AO already asserts
   base-mask legality and one cap extension per swap (`scripts/joker_order_rule.py:398-403`); no executor defect found.

2. **Extend flag keying to CSV export, not only summarize/refusal.**
   `scripts/rust_shop_panel.py:432-437` still writes ao_firings.csv only for AO and lh_decisions.csv only for
   LH/LH2. Key both branches on the corresponding flags so LH2AO exports both logs. The raw results/checkpoints
   already retain both streams through flag-based `arm_streams()` (`scripts/rust_shop_panel.py:114-120,287-300`),
   so this omission would lose exported diagnostic evidence, not the planned primary statistic.

3. **Correct the CI wording and name the measured quantity.**
   `notes/decisions/rust_port/shop11_plan.md:33-35` says "t interval" but also says to follow shop01c.
   `logs/shop01c_primary.py:28-29` actually uses 1.96 * sample SD / sqrt(n), not a Student-t quantile.
   Retain that established formula and call it the usual paired normal-approximation 95% interval on
   **blinds beaten**. Form the interaction vector per deal before calculating its interval; do not subtract
   interval endpoints. The plan already specifies that interaction arithmetic correctly at lines 46-48.

4. **Define early-game equality on comparable fields.**
   The blind streams can be compared exactly: their entry ante is latched, including the Ante 4 Boss
   (`scripts/blind_recorder.py:126-146`). But whole game-row dicts cannot equal the historical rows literally:
   LH arms add lh_* fields and LH2 adds agent_steps (`scripts/rust_scripted_shop.py:1227-1231`).
   For the early-ending game-row check in `shop11_plan.md:63-65`, compare the baseline game fields explicitly,
   retain all blind-row fields, and require the added LH counters to be zero. Iterate over the full expected
   deal range, not only keys present in the new blind stream; missing/extra rows must fail too.

5. **Make the historical identity comparison explicit in the build.**
   As a cheap check beside the existing model/digest pins, require each new identity with its `lh` block removed
   to equal its pinned historical A or AO identity, respectively. `identity()` includes engine, flags, recorder,
   guard and obs fields (`scripts/rust_shop_panel.py:176-220`); model hash plus v2 digest alone does not cover
   all those fields. This implements the intended "same system plus LH" comparison without another panel.
   Bind record/readout to the validated input hashes as shop10 already does
   (`scripts/shop10_check.py:983-1009,1053-1058`); `--record-from` alone checks structure, not validity/hash binding
   (`scripts/rust_shop_panel.py:558-577`).

## Notes

- **Authorization and primary:** `notes/decisions/owner_questions.md:424,505,550-554` establish the 2x2,
  primary LH2AO minus AO, per-copy exposure gate of at least 30 distinct games with lh_changed > 0,
  early-blind equality and primary-first run order. The plan follows these decisions. All three copies and
  the full panel are required; no exposure-filtered subset should replace the all-deal primary.
- **Combination and honesty:** the controller instantiates V2 for lh == 2 independently of ao
  (`scripts/rust_scripted_shop.py:480-484`); LH routing begins at Ante 5 and AO acts at shop exit
  (`scripts/lookahead_hand_rule.py:156-158`; `scripts/rust_scripted_shop.py:1113-1155`). V2 steps aside under
  the public gates/suppression and seeds active search from LH_SEED and k, not the deal
  (`scripts/lookahead_hand_rule.py:268-278,352-390`). This matches shop09 preregistration section 3;
  `tests/test_shop09_lh.py:45-69` covers gate step-aside, active invariance and deal independence.
- **Historical inputs:** shop10's recorded validity is PASS for every required A/AO cell
  (`notes/decisions/rust_port/shop10/results/validity.txt:1-6,13`). Its results.sha256 and validity.json
  name the same results hash, 1ff3d4cbc47d5e4ff9fba779bfca8d53a0da3b30d3a979d62ccde833d8e9f7ae
  (`notes/decisions/rust_port/shop10/results/validity.json:3789-3799`). The Mac's actual files still need
  the planned verify-pins; I did not inspect them remotely.
- **Digest and chunks:** the two proposed driver edits are outside V2_SOURCES
  (`scripts/public_view.py:438-459`), so they need not change obs v2's digest. Chunking splits contiguous
  ranges and merges all streams by agent/arm with an identity check (`scripts/rust_shop_panel.py:307-343`).
  Run the two arm invocations into separate output directories and pass both results files to the six-cell
  validator/readout; one directory's results.json is overwritten on each invocation (lines 535-538).
- **Interpretation and minimum checks:** deal-paired copies-mean uncertainty, with interaction descriptive,
  is appropriate conditional on these fixed three copies. HELPS concerns blinds beaten, not proven higher
  win rate or a guarantee that distilling LH will improve training. Keep wins/tail/per-copy diagnostics.
  The proposed one final unit-test run and one real-job smoke fit `notes/minimum_tests.md:6-17` and
  AGENTS.md's minimum-testing rule. No clean-clone regression or additional testing layer is requested.
