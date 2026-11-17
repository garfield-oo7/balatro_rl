AGREE

Fresh independent GPT-6.1-Sol plan review at aeaab9fa, 14 Nov 2026 (SGT).
Read-only inspection except this file; no Python, pytest, pip, cargo, build or experiment ran.
This accepts the design before data, not an implementation or result. No further plan-review round requested.
References are repository-relative; P = notes/decisions/rust_port/shop17_plan.md; Q = notes/decisions/owner_questions.md.

## Must-fix

None. No demonstrated defect in the proposed pairing, interval, gate, controls or decision rule makes a number wrong.

## Design assessment

- **Primary:** P:26-34 and Q:736-737 correctly freeze LH2AO minus the pinned shop13 AO on all 300 deals and all three
  fixed shop13c copies. The intended statistic is d_s = sum_k(blinds_LH2AO[k,s] - blinds_AO[k,s])/3, then
  mean(d_s) +/- 1.96 * sample_sd(d_s)/sqrt(300). The inherited arithmetic implements this aggregation
  (scripts/shop11_check.py:464-475; scripts/shop15_check.py:296-310). Reproducing AO permits using the recorded
  comparator; its full pin exists (notes/decisions/rust_port/shop13/results/out/results.sha256:1).
- **Exposure/verdict:** P:32-34,71-72 matches shop11's gate-first convention: every copy needs 30 distinct games with
  lh_changed > 0, not 30 decisions or games merely reaching Ante 5. All deals stay in the primary, including unchanged
  games (scripts/shop11_check.py:446-461,518-519). The counter measures replacement of the contemporaneous network
  choice on the LH trajectory (scripts/lookahead_hand_rule.py:195-205), not disagreement with AO's later trajectory.
- **Confirmation/selection:** P:38-42 and Q:715-717,736-738 fix a single fresh block and the routing rule before data.
  Running confirmation only after exploratory HELPS is coherent; its standalone fresh-deal interval tests a positive
  gain on these fixed copies. The >= 0.17 panel lower-bound condition is a decision threshold, not a guarantee that
  the fresh effect exceeds 0.17, that a teacher transfers the gain, or that win rate improves. Failure to qualify
  sets teaching aside under this rule; it does not establish zero hand-play headroom.
- **Controls/honesty:** P:49-55 is sound. LH2AO already combines independent lh=2 and ao flags
  (scripts/rust_scripted_shop.py:69-75,495-502). Routing is Ante 5+ PlayHand/Discard, with live-state isolation and mask
  assertions (scripts/lookahead_hand_rule.py:156-158; scripts/rust_scripted_shop.py:1132-1146). V2 steps aside at hidden
  gates and uses its constant RNG seed plus call index (scripts/lookahead_hand_rule.py:268-278,352-390).
  Shop11's recorded identity pins this configuration (notes/decisions/rust_port/shop11/results/E11.json:101-119);
  its early-control and loophole findings support reuse (shop11/results/validity.txt:1-7 and
  shop11/results/loophole_review.md:8-15, under notes/decisions/rust_port/). No reward term or new rule is proposed.

## Should-fix (implementation clarifications within the planned build)

1. **Make confirmation a separate validated dataset, with fresh AO as its comparator.** P:26-27,38-39 says this already,
   but the reused checkers hard-code the old panel and recorded AO (scripts/shop11_check.py:73,385-393;
   scripts/shop16_check.py:578-592). Parameterise the block/comparator: 910000-910299 once per cell, the same identities,
   early equality, exposure gate and clean loophole review; calculate its own interval without pooling with the panel.
   Keep confirmation files/exports separate. rust_shop_panel.record uses the same agent/arm folder and replaces summary,
   histogram and per_seed rows by agent, regardless of deal block (scripts/rust_shop_panel.py:433-439,486-494).
   Record the panel's new LH2AO cells without re-exporting existing AO; never overwrite panel evidence to store confirmation.

2. **Extend the reused equality helpers to the streams this plan promises.** P:50-51 adds hand/event checks, whereas
   shop14_check.control_failures compares only game/blind rows (scripts/shop14_check.py:288-299), and shop11's early
   helper only blind rows and early-ending game fields (scripts/shop11_check.py:286-315). Include hands and events through
   Ante 4 and throughout early-ending games; compare AO's recorded hand rows too. For early-ending LH game rows compare
   all AO fields and require added LH counters to be zero, rather than demand identical dict schemas. Require LH2AO
   identity minus lh to equal recorded shop13 AO, and its lh block to equal recorded shop11 LH2AO; a comparison only to
   today's config function is weaker than the historical pin (P:21-22,52; scripts/shop11_check.py:191-199).

3. **State uncertainty and forecast semantics in the standalone readout.** P:31-37,65-66 and Q:737 intend blinds beaten,
   a nominal exploratory interval on a reused panel, conditional on these three trained copies. Say all three explicitly;
   k=1 is not campaign-wide or post-selection coverage. Use the observed panel SD for its interval; calibration supplies
   only AM1's forecast, 1.96 * SD(copies-mean paired differences)/sqrt(300), not sqrt(100) or sqrt(900)
   (scripts/shop16_check.py:779-805; notes/decisions/rust_port/shop16_plan.md:110-113,125-127).
   Leave the arm, threshold, gate and confirmation trigger frozen after calibration; report confirmation separately.

4. **Encode the two decisions separately, using unrounded endpoints.** P:38-42 triggers confirmation on any valid HELPS,
   even if its lower bound is below 0.17. Teacher eligibility requires valid/gated/clean panel HELPS, panel lower >= 0.17,
   and valid/gated/clean confirmation with lower > 0. Do not collapse these to one trigger or decide from rounded display
   values. Add these boundary cases to the already planned new-check tests (P:59-60); do not add another test layer.
   The one final-code smoke and minimum list fit the standing testing rule (P:63-64; notes/minimum_tests.md:6-15).
