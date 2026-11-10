# Owner questions, round by round

Per the owner's global rule (6 Nov 2026): before a new phase, every open question goes here in one numbered round,
marked blocking or refining; answers and the rule taken from each are recorded before building.

## Round 1: after shop01b (asked 6-7 Nov 2026, answered 7 Nov 2026)

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1 | What comes after shop01b? | blocking | A. shop01c: a decision rule on the trained heads (sum the probability on the SellJoker rows), panels only, about 1 h. B. shop02: PPO from shop01b, needs a steps/s smoke and a design round. C. More of C's games: a 10-min learning-curve check, then about 1 h for 3,000 games if it pays. | A, with the shop02 steps/s smoke run alongside (advisor/shop01b_result.md section 3, order line 211) | "Ok go please go ahead with your recommissions sounds good to me" (7 Nov 2026, 10:51 SGT) | Next experiment shop01c, with the shop02 steps/s smoke beside it; shop02's design round comes to the owner after both. The learning-curve diagnostic (option C's first step) runs as part of shop01c's facts if it fits the core budget. |
| 2 | Close shop01b and start the next experiment in a new thread? | blocking | Yes / no | Yes | Yes (same reply) | shop01b closed: heartbeat deleted, trail review, handoff rewritten, shop01c thread launched on Opus 5.5 medium after the trail review. |
| 3 | Pause the 2-hourly heartbeat until the owner replies? | refining | Yes / no | Yes | Yes (same reply) | Heartbeat deleted at close-out; the shop01c thread arms its own before its first unit. |

Side request in the same reply (7 Nov 2026): "explore the spectral cards yourself ... and get back to me with the findings".
Rule: a separate exploration thread ("Spectral cards: how they behave"), read-only, at most 1 core, output
notes/research/spectral_cards.md. shop01c's thread budgets 5 workers so the total stays at 6.

## Round 2: after shop01c, shop02's design (asked 7 Nov 2026, answered 7 Nov 2026)

Evidence: notebook entry 41; notes/decisions/advisor/shop01c_result.md section 6 (ranking); data/shop01c/.

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1 | Next experiment? | blocking | A. shop02: PPO trains the shop head on game outcomes. B. Class-weighted retrain of the clone (about 1.5 h). C. A stronger rule (ln 5), tuned on panel results. | A (B only as a fallback) | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | Next experiment shop02 (PPO on the shop); class-weighted BC only as a fallback; no ln 5. |
| 2 | shop02's start model | blocking | A. shop01b's weights, no rule. B. shop01c3's rule kept at evaluation | A; report a secondary row with the rule applied | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | shop02 starts from runs/shop01b_sK/final.zip, sell_rule off; a secondary evaluation row with the mass/ln3 rule applied. |
| 3 | Freeze the hand-play network (trunk) in shop02? | blocking | A. Frozen, only the shop head learns. B. Everything learns | A (hand play stays ft01's, so any gain is the shop's) | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | Trunk (hand play) frozen; the shop head and the value head (critic) train, as advisor/shop01c_result.md section 6 recommended (rule text corrected 8 Nov 2026 after round 3 Q5). |
| 4 | Anchor PPO to the clone (a KL or BC term)? | blocking | A. No anchor; drift readouts every 250k steps and a pre-registered stop rule. B. Add an anchor (new code) | A | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | No KL/BC anchor in the first run; drift readouts every 250k steps and a pre-registered stop rule. |
| 5 | Budget | blocking | A. 3 seeds x 1M steps, pre-registered extension to 2M (about 11 h at 75 steps/s, one seed after another). B. 1 seed first | A, after a 5-minute second smoke with more learner threads (may halve the time) | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | 3 seeds x 1M steps, pre-registered extension to 2M; a 5-minute second smoke with more learner threads first. |
| 6 | Learning rate and entropy | refining | lr 3e-4 or 1e-4; entropy 0.01 | lr 1e-4, entropy 0.01; run10's reward unchanged | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | lr 1e-4, entropy 0.01, run10's reward unchanged. |
| 7 | Cap torch threads in panels from now on? | refining | Yes, after a 20-seed replay shows rows unchanged / no | Yes (shop01c's panels ran several times slower than alone) | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | Cap torch threads in panel workers after a 20-seed replay shows rows unchanged (shop02 thread does the check). |
| 8 | AGENTS.md line 44 (own-shop wins) | refining | Reword to: own-shop wins only on panel seed 100281 (shop01_s2, shop01b_s2, shop01c_s2, shop01c3_s2) | Yes | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | AGENTS.md line 44 reworded (done at shop01c close-out). |
| 9 | Close shop01c and start shop02 in a new thread? | blocking | Yes / no | Yes | "go with the recommendations" (7 Nov 2026, comment on the round-2 reply) | shop01c closed; shop02 thread launched (Opus 5.5 medium) after the trail review (campaign log handoff row). |

## Held items folded into round 2 above (7 Nov 2026)

| # | Question | Kind | Note |
|---|---|---|---|
| 1 | shop02's design: trunk frozen or not, KL/BC anchor to the clone, entropy, 3 seeds, step budget | blocking for shop02 | Ask with the false-sell price (shop01c), the learning curve and the smoke's steps/s in hand. |
| 2 | AGENTS.md line 44 says one own-shop win, by shop01_s2 on seed 100281; shop01b_s2 also won seed 100281. Reword? | refining | Suggested: "two own-shop wins in the corrected simulator, both on panel seed 100281 (shop01_s2, shop01b_s2)". Owner's wording; trail_review_shop01b.md flag 7. |

## Round 3: after shop02, the next experiment (asked 8 Nov 2026, answered 8 Nov 2026)

Evidence: notebook entry 42; notes/decisions/advisor/shop02_result.md sections 4-8; data/shop02/.

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1 | Next experiment? | blocking | A. shop03: unfreeze hand play, starting from shop02's finals and critic, lr 1e-4, 3 seeds x 1M (hand play can adapt to the shop's boards; seed 2's board-selling can be trained out; + C rows played, not reused). B. A 2M continuation of the shop heads only, as a new pre-registration (seed 1 was still rising). C. Both, A first | A | "Yes to all recommendation" (8 Nov 2026) | Next experiment shop03: hand play unfrozen from runs/shop02_sK/final.zip with shop02's critic, lr 1e-4, 3 seeds x 1M; + C rows played, not reused. |
| 2 | Worker budget for shop03 now that the Spectral thread has finished | blocking | A. 6 workers (one run fills the box; panels 5). B. Keep 5 | A | "Yes to all recommendation" (8 Nov 2026) | Budget 6 workers for shop03. |
| 3 | Seed 2's hand player sells every joker at some boss blinds (The Manacle, The Window, Amber Acorn): what to do? | refining | A. A cheap check now: do ft01_s1 and ft01_s3 do it too (sampled, non-panel seeds), then make it shop03's hand-play drift readout. B. Its own investigation before shop03 | A | "Yes to all recommendation" (8 Nov 2026) | Cheap check of ft01_s1 / ft01_s3 board-selling under sampling on non-panel seeds in shop03's facts; then a shop03 hand-play drift readout. |
| 4 | The shop hoards money above the $25 interest cap from Ante 5 on. An "interest cap" input feature (a feature, not a reward term) could help | refining | A. Wait: first see whether shop03's hand play can use the money. B. Add the feature in shop03 (two changes at once) | A | "Yes to all recommendation" (8 Nov 2026) | No interest-cap feature in shop03; revisit after it. |
| 5 | Confirm: in shop02 the critic (value network) trained along with the shop head, as advisor/shop01c_result.md section 6 recommended | refining | Confirm / should have been frozen | Confirm | "Yes to all recommendation" (8 Nov 2026) | Confirmed: shop02's critic trained with the head (round 2 Q3 rule text corrected). |
| 6 | The results dashboard still lists no shop recipe (shop01-shop02); add them in a quiet hour? | refining | Yes / no | Yes | "Yes to all recommendation" (8 Nov 2026) | Add shop01-shop02 rows to the results dashboard in a quiet hour (shop03 thread). |
| 7 | Close shop02 and start shop03 in a new thread (Opus 5.5 medium, facts first, advisor plan, fresh Fable freeze)? | blocking | Yes / no | Yes | "Yes to all recommendation" (8 Nov 2026) | shop02 closed; shop03 thread launched on Opus 5.5 at HIGH reasoning effort (owner: 'spin up new threads with opus high reasoning'). |

## Lapsed question (7-8 Nov 2026)

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| L1 | Add economy fields (buys by set, Planets, consumables, cash at entry, interest, reroll spend, jokers at end) to shop02's readouts as a dated amendment before they ran? | refining | A. yes / B. no | A | No answer before the readouts ran at 00:23 SGT 8 Nov (asked in four heartbeat replies) | Closed: readouts ran as frozen; the economy numbers in entry 42 come from the result review, after the freeze (trail review flag 7) |

## Round 4: shop03's plan (asked 8 Nov 2026)

Evidence: `notes/decisions/shop03_facts.md`, `notes/decisions/shop03_plan.md` (planned by the advisor tool, Claude
Fable); Spectral items from `notes/research/spectral_cards.md` section 4 (steer from the shop02 thread, 8 Nov).

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1 | Add a control arm? shop03 minus shop02 mixes "hand play trains" with "the shop head trains 1M more". A control (shop02's head trained 1M more with hand play still frozen, after shop03's seeds, about 8 h more) separates them. This goes beyond round 3's option A | blocking | A. Yes, control after shop03. B. No, shop03 alone (attribution stays open) | A | | |
| 2 | Report the jackdaw Spectral mismatches M1-M5 upstream (repro scripts and an issue; no compute)? M1 (Ectoplasm) and M3 (Ankh) could become loopholes once hand play trains | refining | Yes / no | Yes | | |
| 3 | A scripted pack rule: always take The Soul or Black Hole when an open pack shows one? Effect too small to measure alone | refining | A. Only alongside another change, not in shop03. B. Now | A | | |
| 4 | A Spectral-pack teacher arm (C3-style, about a day of work; C3's Arcana version measured no gain)? | refining | Not now / now | Not now | | |
| 5 | A Spectral guard in shop03: panels also record selling and consumable use during blinds (today only shop-phase events are kept), with Ectoplasm-twice and Ankh-keeps-Negative as review triggers | refining | Yes / no | Yes | | |
| 6 | Drop the sell-rule rows (shop03c / shop03c3)? On shop02 they measured +0.05 and -0.01 | refining | Drop / keep | Drop | | |
| 7 | No pre-registered 2M extension for shop03 (a continuation would get its own pre-registration) | refining | Agree / extend rule as shop02 | Agree | | |
| 8 | Approve shop03's plan (`shop03_plan.md`) for build, fresh-Fable freeze and launch? | blocking | Yes / changes | Yes | | |

## Round 5: after shop03 pass 1 on the Rust engine (asked 10 Nov 2026, about 16:45 SGT)

Owner of the round: the questions-and-next-plan thread (mcp:2634a544). Evidence: lab notebook entry 43 (main
`site/lab_notebook.html`), `notes/decisions/rust_port/first_campaign/results/`, crash evidence in
`.../first_campaign/evidence/`, Sol reviews `notes/decisions/advisor/rust_port/shop03_{results,closeout}_sol_r*.md`,
strategy review `analysis/strategy-review-2026-11-09:notes/decisions/strategy_review_2026-11-09/report.md` (8c3e3cd),
open proposals `notes/decisions/advisor/strategy_review_open_proposals.md`, thread audit "Strategy questions to
preserve", port backlog `notes/decisions/rust_port/port_backlog.md`.

### Facts that frame the round

| Fact | Evidence |
|---|---|
| Compute is now cheap: one pass of 6 copies x 1M steps trained in about 1 h on the Mac (3 lanes, 707-723 steps/s per copy); a 900-game panel takes about 11 min at 10 workers. The limit on progress is the approval and review cycle, not compute | campaign log 05:49Z-06:47Z and 06:49Z-07:00Z on 10 Nov |
| shop03 beats shop02 by +0.54 blinds (HELPS); +0.22 over the control is unresolved; 8 wins in 900 games (6 deals) | `results/primary_*.txt`, `control_*.txt` |
| Money still sits unused: $69 at the Ante 5 shop, $103 at Ante 7 (shop02 $52, $83); interest stops at $25 | `results/dollars_by_ante.txt` |
| Ante 5 is a shared wall: about 51% of games that reach it end there, for every own-shop arm | `results/per_ante.txt` |
| The game records hold the shop's actions (buys, rerolls, sells) but not what each shop offered | `data/jackdaw_0.2.3/shop_baseline/*/events.csv` header |
| The owner's own idea: "the PPO critic must carry money at ante k ... needs money, interest cap, reroll cost, shop contents as features" | `notes/design_ideas.md:24` |
| shop02x_s2 crashed: the action mask offered a consumable use the engine refused (`IllegalActionError`, action.rs:554). Exact state unknown | `first_campaign/evidence/` |
| The Spectral loopholes (Ectoplasm M1, Ankh M2/M3, Hologram M5) are fixed in the Rust engine with upstream tests; agents used no Ectoplasm or Ankh in 900 games | `notes/upstream/jackdaw_spectral_fixes.md`; `results/ownshop_readouts.txt` |
| Mac `~/jru/wt_launch` is dirty, but every dirty file is byte-identical to this branch (3 CSVs, 9 folders) | campaign log row 2026-11-10T08:30:33Z |
| Win rates near 1% need many games: 3/300 has a 95% interval of 0.34-2.90% | strategy review section 4 |

### Already answered: not asked again

| Item | Earlier answer | Status now |
|---|---|---|
| Report the Spectral mismatches upstream | Round 4 Q2 = yes | Done in effect: all fixed upstream; one tests-only PR (#45) filed. Nothing more to file |
| A 2M continuation is its own pre-registration | Round 4 Q7 = agree; frozen pre-registration line 200-201 | Applied: Q2 below is that pre-registration's design |
| Control arm for shop03 | Round 4 Q1 = yes | Done (shop02x) |
| Interest-cap feature | Round 3 Q4 = "wait: first see whether shop03's hand play can use the money" | shop03 has run and the money is still unused, so this is the revisit that answer asked for (Q1, Q2) |
| Strategy review #3 (Mac speed test), #5 (shop03 with control) | Covered by the first Rust campaign | Closed |
| Strategy review #2 (port priority) | Overtaken by A9-A12 | Re-asked as Q9 for the parked port work |

### Correction found while planning (10 Nov 2026, about 17:30 SGT)

Round 5 Q1 and Q2 (and round 3 Q4, the shop03 plan and entry 43 proposal (a)) assumed the shop head cannot see how far its
money is above the $25 interest cap. **That premise is false.** The jackdaw 0.2.3 global row carries [229] the interest
bracket (interest / max interest) and [233] log(1 + dollars - 5 x interest), which at the cap is log of money above $25
(`jackdaw-wt/score-api-023/crates/jackdaw-env/src/observation.rs:807-810,845-847`). Neither column is rebuilt or zeroed
(`scripts/obs_compat.py:75` REBUILT_COLS; no override in obscompat.rs), and the shop head reads the whole global row
(`scripts/shop_head.py:83,123`). The interest-cap arm is withdrawn; Q1/Q2 go back to the owner as Q1r/Q2r. Q4-Q10 and
the Q8 sub-answers stand.

### Questions

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1 | Direction of the next pass | blocking | A. One more step on shop03's line: test the money-hoarding fix (interest-cap feature, Q2). B. Change in kind now: a "scored shop" (the shop head also reads shop C's value for each offered joker). C. Late-game training starts (episodes start from saved Ante 4-7 states with a fresh random stream) | A now, B as the planned pass after it | "Yes I grew with all the recommendations for everything except the spectral guard" (10 Nov 2026) | Next pass tests the money-hoarding fix (interest-cap feature) on shop03's line; the scored shop is the planned pass after it |
| 2 | Design of the pass, if Q1 = A | blocking | A. Two arms from shop03_sK finals, 3 seeds x 1M each: plain continuation (control) and continuation + the feature; primary = feature arm minus continuation, secondary = continuation minus shop03. B. Feature arm only, against shop03. C. Continuation only | A | "Yes I grew with all the recommendations for everything except the spectral guard" (10 Nov 2026) | Two arms from shop03_sK finals, 3 seeds x 1M each: plain continuation (control) and continuation + interest-cap feature; primary = feature minus continuation, secondary = continuation minus shop03; one pre-registration |
| 3 | Shop-offers check before the pass | blocking | A. Yes, first, with a branch rule fixed now: replay shop03 finals on the panel recording every shop's offers at Antes 4-7; if surplus money usually met an affordable joker shop C rates as an upgrade, run Q2; if not, stop and bring the result back. B. Skip it. C. Run it after the pass | A | "Yes I grew with all the recommendations for everything except the spectral guard" (10 Nov 2026) | Shop-offers check runs first (replay shop03 finals on the panel recording offers at Antes 4-7, incl. seeds 100079/100279); branch rule fixed in the plan: Q2 runs only if surplus money usually met an affordable joker C rates as an upgrade, otherwise stop and report |
| 4 | The refused-consumable crash | blocking | A. Capture hook: on the error, save state, mask and action to a file, then crash as today (no behaviour change), plus up to 1 h of random play on non-panel deals to try to trigger it. B. Capture and end the game as a dead end (changes training). C. Nothing. Upstream issue once a state is captured: (i) show the owner the draft first, (ii) file after a Sol review | A, and (i) | "Yes I grew with all the recommendations for everything except the spectral guard" (10 Nov 2026) | Capture hook (save state, mask, action on IllegalActionError, then crash as today) plus <=1 h random play on non-panel deals; the upstream issue draft goes to the owner before anything is posted |
| 5 | 3,000-deal win panel | blocking | A. Build it now; play shop03 finals and the next pass's finals on it as a secondary win readout, never used to choose. B. Only for final candidates, later. C. No | A | "Yes I grew with all the recommendations for everything except the spectral guard" (10 Nov 2026) | Build a 3,000-deal win panel now; play shop03 finals and the next pass finals on it as a secondary win readout, never used to choose |
| 6 | Interim win target | refining | A. 5% wins on the 3,000-deal panel as a milestone; the 50% Blue Deck bar stays. B. No interim target | A | "Yes I grew with all the recommendations for everything except the spectral guard" (10 Nov 2026) | Interim milestone: 5% wins on the 3,000-deal panel; the 50% Blue Deck bar is unchanged |
| 7 | Review cadence (strategy review #6) | refining | A. Keep the advisor round after every run and evaluation, and allow branch rules fixed in a pre-registration (like Q3). B. Advisor only when something unexpected happens. C. Keep exactly as now, no branch rules | A | "Yes I grew with all the recommendations for everything except the spectral guard" (10 Nov 2026) | Advisor round after every run and evaluation stays; branch rules fixed in a pre-registration are allowed |
| 8 | Spectral guard | refining | A. Keep it as a passive recorder, no extra work. B. Add a 1 h scripted rule check on the official wheel (Ectoplasm twice, Ankh on a Negative joker). C. Build an arm that forces Spectral use | A | C: "we need to start using the spectral cards as well, I know they don't show up often, but it needs to see what happens with spectral cards in this game" (10 Nov 2026). Supersedes round 4 Q4 ("Spectral teacher: not now") | Follow-ups (owner, 10 Nov): 8a = A (training-only nudge: in a share of training games an affordable Spectral pack is opened for the agent; it chooses the card and its use; test games untouched). 8b = A (third arm in the next pass, continuation + nudge, judged against the plain continuation; runs even if the offers check stops the money arm). 8c: "yes for soul": always take The Soul when an opened pack shows it; Black Hole and Immolate stay the agent's choice ("toss of a coin ... depends on the hand"). 8d = A (Soul rule in training and test games, disclosed as part of the arm's recipe). 8e = A (Ghost Deck later, its own arm, only if the nudge gives too little Spectral exposure). Black Hole clarified (owner, 10 Nov): not always taken; the Kings case was only an example; "we don't always take Black hole except when in a celestial pack or when there is immoluate or soul in the spectral pack". 8f (owner, 10 Nov): "if there is a black hole in spectral with no immoluatee and soul let the agent decide by exploring"; "there are other good spectral cards as well, such as the blue seal one and the purple seal" (Trance, Medium: agent's choice). Final pack rules for the Spectral arm: (1) Black Hole in a Celestial pack: always taken; (2) The Soul in any pack: always taken; every other pack choice (Black Hole in a Spectral pack, Immolate, Trance, Medium, ...) is the agent's learned choice |
| 9 | Parked Rust-port work | refining | A. Stay parked until the owner asks. B. Stage 5 scripted baselines on the Rust panel in idle Mac time between passes. C. G6, so Linux can train on the native route. D. Stage 6, switch `main` to Rust | A | "Yes I grew with all the recommendations for everything except the spectral guard" (10 Nov 2026) | Rust-port backlog stays parked until the owner asks |
| 10 | Housekeeping, one approval | refining | (a) Mac `~/jru/wt_launch`: restore the 3 CSVs, move the 9 untracked folders to `~/jru/attic/wt_launch_20261110/`; (b) AGENTS.md: "project is at L1" and "own-shop wins only on 100281" are stale; (c) port backlog item 11b: Ankh M3 is fixed upstream. Yes to all / pick | Yes to all | "Yes I grew with all the recommendations for everything except the spectral guard" (10 Nov 2026) | (a) Mac wt_launch: restore 3 CSVs, move 9 untracked folders to ~/jru/attic/wt_launch_20261110/; (b) fix the two stale AGENTS.md lines; (c) correct port backlog 11b |

### Re-asked after the correction (answered 10 Nov 2026)

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1r | Next pass, after the interest-cap arm was withdrawn | blocking | A. Plain continuation (control) + Spectral arm. B. Scored shop now (multi-day native build). C. Redundant money copy arm | A | "Q1r go with A" | Pass 2 = two arms from shop03_sK finals, 3 seeds x 1M: plain continuation (control) and continuation + Spectral nudge + pack rules (Soul always; Black Hole from Celestial packs always), judged against the continuation |
| 3r | Role of the shop-offers check | blocking | A. Runs first; diagnoses hoarding; decides the pass after this one (scored shop if good affordable jokers were left unbought). B. Skip | A | "Q3r A" | Offers check first; its result decides the following pass, not this one |
