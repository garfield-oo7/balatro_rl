# shop08 A3 escalation (12 Nov 2026, build thread "shop08 build")

**What fired.** Plan section 4 A3: escalate if, per copy, greedy picks a swap on more than 25% of A3a's second set
(shop states with at least one represented eligible Left entry). It fired on all three copies. Escalation stops the build
and goes to the owner and Sol; running anyway, or changing the initialisation, needs a prospective plan amendment before
production; the build thread does not choose one (plan 4 A3).

Source: `notes/decisions/rust_port/shop08/build/a2_a4_20261112T0257Z.json` (sha256 94ae2eff...), report
`migration_acceptance.md`; non-panel deals 797500-797519; migrated zips as in that report (zero-initialised SWAP column,
plan 3.5). Numbers checked against the JSON by the build thread.

| | s1 | s2 | s3 |
|---|---|---|---|
| A2 (old mask): states / action mismatches / max legal-logit diff | 2,285 / 0 / 0.0 | 2,192 / 0 / 0.0 | 2,261 / 0 / 0.0 |
| A3a set 2 (shop states with a represented Left) | 701 | 706 | 709 |
| mean legal swap mass (median) | 86.2% (99.99%) | 65.5% (97.1%) | 72.0% (95.8%) |
| greedy picks a swap | **85.45%** | **65.86%** | **70.24%** |
| exact / near ties | 0 / 0 | 0 / 0 | 0 / 0 |
| A4 Left at index >= 32 | 0% | 0% | 0% |
| A3b untrained greedy: swaps / immediate undos | 2,793 / 2,050 (73%) | 2,237 / 1,635 (73%) | 2,087 / 1,509 (72%) |
| A3b visits at cap / visits | 279 / 305 | 221 / 302 | 205 / 283 |
| A3b mean agent steps per game (max) | 252 (346) | 221 (316) | 210 (297) |
| A3b invariant failures / truncations / dead ends | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| A3b mean blinds (20 deals; shop04c arm A on the same deals s1: 15.15) | 15.25 | 15.10 | 14.15 |

**Reading.** The zero-initialised SWAP column does not control the starting swap logit (plan 3.5 said so): a swap row is
a SellJoker row of the same joker without its type bit, and the shop head scores it far above the other shop actions. The
untrained policy swaps a pair back and forth until the cap, then continues with the inherited weights (no truncations
were observed in these rollouts; neither the cap nor the absence of AO guarantees that for a continued policy, and the
20-deal blinds are not evidence of strength: no matched shop04c comparison). Swaps per visit: 9.16 / 7.41 / 7.37 over all
visits, 9.90 / 9.60 / 9.19 over visits with swaps. Superseded wording corrected after Sol escalation r1 finding 10. The rule itself held: no forbidden swap, no swap at index >= 32,
no visit above 10.

**Options (each needs the owner; B and C need a prospective amendment and a re-run of A2-A4 before production).**
- **A. Run as planned (zero init).** Training starts with about 9 agent swaps per shop visit (73% undos), about 2.2x the
  agent steps per game, -0.02 per swap. PPO should push the swap logits down, but the first updates fight a large wrong
  prior through the shared shop-head layers (buys and sells can shift), the update-health gate (approx_kl > 0.02 or clip
  > 0.15 in the first 500k) may stop copies, and an overshoot to never swapping fails exposure (E).
- **B. A learnable swap-logit offset, initialised from these non-panel states (recommended by the build thread).** One new
  scalar parameter `swap_bias`, added to the shop-head logit of rows whose SWAP column is 1 (no other row changes), trained
  with the head. Its initial value is fixed before production on the A3a states (non-panel 797500-797519) so that each
  copy's mean legal swap mass sits well inside the A3 band, e.g. near 2% (A3 band: 0.5% to 25% greedy). The treatment
  then starts from shop04c's behaviour (greedy almost unchanged) and PPO can raise swaps where they pay. Costs: about 1-2 h
  (unmeasured projection: code, tests, optimizer remapping, untrunk compatibility, migration and A2-A4 re-run, A6, review), one more trainable scalar in the treatment only.
- **C. Initialise the SWAP column weight negative** (instead of zero). Acts through tanh and two layers, so the starting
  mass is harder to set and differs by state; same re-run costs as B.
- **D. Stop shop08 and replan** (for example a different reorder design). Not recommended: the rule and plumbing work.
