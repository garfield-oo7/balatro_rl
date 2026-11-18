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
| 8 | Approve shop03's plan (`shop03_plan.md`) for build, fresh Opus 5.5 freeze review and launch? | blocking | Yes / changes | Yes | | |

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

## Round 6: after shop04 (asked 11 Nov 2026, about 01:45 SGT)

Owner of the round: the round-6 questions thread (mcp:b29a43f5). Evidence: lab-notebook entry 44 (main
`site/lab_notebook.html`, id `shop04-spectral-nudge`), `notes/decisions/rust_port/shop04/results/`,
`.../shop04/offers_check/`, `.../shop04/crash/`, Sol reviews `notes/decisions/advisor/rust_port/shop04_{results,closeout}_sol_r*.md`,
handoff 0811b2b.

### Facts that frame the round

| Fact | Evidence |
|---|---|
| Primary: the Spectral recipe minus the plain continuation = +0.10 +/- 0.28 blinds per game: NO MEASURED READING. Secondary: the plain continuation minus shop03 = +0.37 +/- 0.32: HELPS (these copies, this panel; wins did not move) | `results/verdicts.txt` |
| Panel wins 8 of 900 for shop03, shop04c and shop04s alike. 3,000-deal win panel per copy: shop04c 0.97 / 1.20 / 0.87%, shop04s 1.20 / 0.67 / 1.53%, shop03 0.53 / 0.60 / 1.10%. Copies of one recipe differ more than recipes do; the win panel never chooses a model (round 5 Q5) | `results/win_panel.txt` |
| Checkpoint rows: 5 of 6 copies end above where they started; shop04c_s2 peaked at 750k (14.45, final 14.17); shop04s_s3 ends slightly below its start (14.22 -> 14.06) | `results/checkpoint_rows.txt` |
| About 60% of games end at Antes 5-6 (shop03 58.6%, shop04c 60.4%, shop04s 61.2%). shop04c's gain over shop03 is mostly at Antes 4-5 | `results/failure_readouts.txt` |
| Money still sits: mean money at shop entry, Ante 5: $62.8 (shop04c), $65.9 (shop04s); Ante 7: $98.4, $100.1. Interest stops growing at $25. shop04c already rerolls more per visit than shop03 at Antes 5-7 (0.72 / 0.83 / 0.92 vs 0.57 / 0.67 / 0.74) | `results/failure_readouts.txt` |
| Shop-offers check (on shop03 finals, panel deals, Antes 4-7, visits with more than $25): shop C, judging the offers on display, would buy an affordable upgrade in 25-27% of those visits; when it would, the agent bought it 86-92% of the time (it missed one in 2.1-3.7% of rich visits). Share of all Ante 4-7 visits with any reroll: agent 27 / 57 / 65%, shop C 96%; but C arrives with about $18, the agent with $62-67 (not like for like). **Limitation: the check sees only the offers the agent's own choices displayed; what extra rerolls would have shown was never measured** | `offers_check/report.txt`, `c_vs_own.txt`; percentages reproduced in `advisor/rust_port/shop04_closeout_sol_r2.md` B1 |
| Spectral: exposure worked (about 1 nudged pack per nudged game; bar 0.1). In training the agent picked Spectral cards inside opened packs thousands of times (e.g. copy 2: Incantation 400, Ectoplasm 351, Sigil 335). It did not learn to buy Spectral packs itself: 63 / 177 / 7 own opens in about 10,000 training games per copy, 1 / 6 / 0 in 300 test games. Pack rules fired 0 times in 1,800 test games; in training The Soul was taken 22 / 26 / 11 times | `results/spectral_use.txt`, `training_spectral.txt` |
| Crash: shop04c_s2 stopped at about 2.6M steps: the action mask offered a card target for a consumable that the engine refuses under the boss The Cerulean Bell (it forces one card to stay selected). Proven by replay; resumed from 2,552,432 under the frozen rule (about 46k steps lost; copy 2's training history differs). shop02x_s2 crashed last pass with the same error and code line (state not captured then, so the same bug is likely, not proven) | `shop04/crash/`, round 5 facts |
| Open: the one Ankh pick (shop04s_s2, deal 100153, Ante 5): whether the joker slots were full and whether a Negative edition was kept cannot be read from saved files. Not done: board dumps; entropy and critic curves for shop04 | entry 44 "Status of every pre-registered readout" |
| Tools exist to replay a saved game state (`Game.from_snapshot`) and to play a scripted rule on top of the agent's shop (the shopAS layer, `scripts/spectral_layer.py`) | `shop04/crash/upstream_issue_draft.md`, `scripts/` |

### Already answered: not asked again

| Item | Earlier answer | Status now |
|---|---|---|
| Scored shop as the pass after the offers check | Round 5 Q1 (planned next) and Q3r: "the offers check decides the following pass: scored shop **if** good affordable jokers were left unbought" | **Not triggered by that rule**: the agent bought 86-92% of the upgrades C would buy among the offers it saw. Listed in Q1 only as option D, with this said |
| Ghost Deck arm | Round 5 Q8e: only if the nudge gave too little exposure | Condition not met (exposure about 1 pack per nudged game) |
| A continuation is its own pre-registration | Round 4 Q7 | Applies to Q3 |
| Win panel never chooses; 5% interim milestone; advisor round after every run, branch rules allowed; port backlog parked | Round 5 Q5, Q6, Q7, Q9 | In force |
| Bug-report policy: the owner sees the draft first; Sol reviews before filing | Round 5 Q4 (i) | The draft now exists; Q6 asks only whether and who posts |
| Sol close-out wording refinements (drift comparator, shop04s_s3 wording) | n/a | Already applied in entry 44 (main e91213e) |

### Questions

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1 | Direction of the next pass | blocking | A. Shop search: test whether spending spare money (above the $25 interest cap) on rerolls in Ante 4-7 shops finds upgrades that help, measured first (Q2), then, if it passes, a pre-registered money-aware shop-search arm against an equally trained plain continuation. B. Plain continuation only (more training of shop04c). C. Late-game training starts (episodes begin from saved Ante 4-7 states). D. Scored shop anyway, though the round-5 branch rule did not trigger it | A (Sol's hypothesis, results r1; it targets the Antes 5-6 wall and the idle money) | "Go with all your recommendations" (11 Nov 2026, about 03:30 SGT) | Next pass tests money-aware shop search (rerolls with money above the $25 interest cap at Antes 4-7); no scored shop, no late-game starts this pass |
| 2 | How to measure the search idea before any training (and the branch rule fixed now) | blocking | A. Test-time rule, no training: play shop04c finals on the 300-deal panel with a scripted rule "in Ante 4-7 shops, while money stays above $25 + the reroll price, reroll before leaving (capped per visit); the agent still chooses every buy", paired against the same finals without the rule; record every offer shown. Branch: HELPS under the usual paired rule -> pre-register the search arm; NO MEASURED READING or HURTS -> stop and bring it back. B. Observation only: at rich late shops, copy the game state, reroll in the copy, count affordable upgrades shop C would rate; branch on a share fixed in the plan. C. Skip the measurement, go straight to a trained arm | A (measures the outcome, blinds, not a proxy; about 11 min of panel time per row on the Mac) | "Go with all your recommendations" (11 Nov 2026, about 03:30 SGT) | Step 1 is a test-time rule panel, no training: shop04c finals on the 300-deal panel with the reroll rule (Antes 4-7, reroll while money stays above $25 + reroll price, capped per visit; agent chooses every buy) vs the same finals without it, paired, offers recorded. Mechanism refined 11 Nov (see correction below): the branch row is the mask form. Branch rule (frozen in the pre-registration): HELPS -> pre-registered trained search arm vs plain continuation; NO MEASURED READING or HURTS -> stop and report to the owner |
| 3 | Starting models and the control for the next pass | blocking | A. Start from shop04c finals; the control arm is their plain continuation for 1M more steps (this is the "continue shop04c" candidate, own pre-registration). B. Start from shop04s finals. C. Back to shop03 finals | A (shop04c is the clean line; shop04s was not measurably different, and the win panel may not choose) | "Go with all your recommendations" (11 Nov 2026, about 03:30 SGT) | Start models = shop04c_sK finals; control arm = their plain continuation +1M steps (own pre-registration) |
| 4 | The Spectral arm's future | blocking | A. Drop it as an arm (this also drops its training pack rules: Soul always, Black Hole from Celestial packs always); the passive Spectral recorder stays in every panel. B. Keep it as a side arm continuing shop04s with the nudge. C. Something else the owner names | A (the agent saw and used Spectral cards thousands of times in training but did not learn to buy the packs; another 1M of the same is unlikely to change that) | "Go with all your recommendations" (11 Nov 2026, about 03:30 SGT) | Spectral arm dropped, with its training pack rules (Soul, Black Hole from Celestial); passive Spectral recorder stays in every panel |
| 5 | Guard against the Cerulean Bell crash in the next pass | blocking | A. A small fix in our wrapper, identical in every arm: under a forced-selection boss, remove consumable targets that leave out the forced card (the engine refuses them anyway); blast-radius check and a regression test first. B. Keep only the recovery rule (resume from the last 50k save) | A (two passes, two crashes of this kind; recovery changes a copy's training history) | "Go with all your recommendations" (11 Nov 2026, about 03:30 SGT) | Wrapper-side mask guard in every arm: under a forced-selection boss, drop a UseConsumable entry when the forced card is not among its targets and targets + 1 > the consumable's maximum (Aura: maximum 1); blast-radius check and regression test first (corrected 11 Nov, see below) |
| 6 | The jackdaw bug report (draft: `notes/decisions/rust_port/shop04/crash/upstream_issue_draft.md`) | refining | A. Sol reviews the draft, then the owner posts it. A2. Sol reviews, then the agent posts it with the owner's go. B. Keep it as a draft. C. Never post | A or A2, owner's choice of who posts (round 5 Q4 (i)) | "Go with all your recommendations" (11 Nov 2026, about 03:30 SGT) | Sol reviews the draft before anything is filed; who posts (owner = A, agent with the owner's go = A2) confirmed in a follow-up; default A |
| 7 | The open Ankh case and board dumps | refining | A. The build thread decides it in its facts step by replaying one game (shop04s_s2, deal 100153) with full board snapshots around the Ankh pick; board dumps in every panel only if a Spectral arm continues. B. Board dumps in every panel from now on. C. Leave it open | A | "Go with all your recommendations" (11 Nov 2026, about 03:30 SGT) | Build thread replays shop04s_s2 deal 100153 with board snapshots around the Ankh pick in its facts step; no board dumps in every panel while no Spectral arm runs |
| 8 | Housekeeping, one approval | refining | (a) Review shop04's entropy and critic curves in the next pass's facts step. (b) Standing rule: after every pass, once its files are on this branch, restore the Mac `~/jru/wt_launch` checkout (CSVs back, panel folders to `~/jru/attic/`), as round 5 Q10 (a) did once. Yes to both / pick | Yes to both | "Go with all your recommendations" (11 Nov 2026, about 03:30 SGT) | (a) shop04 entropy and critic curves reviewed in the next facts step; (b) standing rule: after every pass, once its files are on this branch, restore Mac ~/jru/wt_launch (CSVs back, panel folders to ~/jru/attic/) |

Follow-up (owner, 11 Nov 2026, about 03:40 SGT): "Don't need my approval, go through a sol review and build out the
plan". Rule: the next-pass plan is approved by a fresh GPT-6.1-Sol council (AGREE with no open objection, at most 3
rounds; if no AGREE by round 3, back to the owner) instead of the owner; then the build thread launches. Q6 stays at
the default A (Sol reviews the draft; the owner posts it); the agent posts nothing.

### Correction found while planning (11 Nov 2026, about 04:10 SGT)

Evidence: `notes/decisions/shop05_facts.md` H1, H2.
1. **Q5 (crash guard), text corrected, intent unchanged.** The question said "remove consumable targets that leave out
   the forced card (the engine refuses them anyway)". The engine refuses only part of those: it puts the forced card
   first and refuses when the total exceeds the consumable's maximum. Removing every set without the forced card would
   also block legal uses of Strength, The Hanged Man, The Moon and other 2+-card consumables. Rule now: drop a
   UseConsumable entry when the forced card is not among its targets **and** targets + 1 > the consumable's maximum
   (Aura handled separately, maximum 1). The bug-report draft's suggested fix and test have the same error; the build
   thread corrects both before Sol reviews the draft.
2. **Q2 (reroll rule), mechanism refined, intent unchanged.** A rule that swaps the agent's "leave shop" for a reroll
   cannot be trained by PPO (it would learn from an action that never ran). The branch therefore tests the trainable
   form: while the rule binds, "leave shop" is not offered, and the agent picks any other legal action (reroll, buy,
   sell, ...). The swap form is played as a secondary row. Details in `notes/decisions/shop05_plan.md`.

## shop05 step-1 close-out answers (owner, 11 Nov 2026, in the shop05 build thread)
1. What next after step 1 (AM no measured reading)? **Owner: the recommendation**: close AM as no measured reading
   (a), and the next pass studies how the shop head chooses what to buy in Antes 4-7 (c). AR is not pursued now (b not
   taken). -> rule: the next pass is planned facts -> advisor -> plan, and comes back to the owner for approval.
2. Override the frozen branch rule and train AM (step 2)? **Owner: no** (the recommendation). -> no step 2.
3. The jackdaw bug report: **owner: post it** (overrides the earlier "the owner posts"; the agent posted on the owner's
   instruction): https://github.com/TylerFlar/jackdaw-balatro/issues/49, snapshot (paths stripped, repro rechecked on
   the 0.2.3 wheel) at https://gist.github.com/garfield-oo7/2331a205c81d6aea8b78d4a220a862e7. **Also: a new thread works on
   the upstream fix.**

## Round 7: shop06, the shop head's late buying (asked 11 Nov 2026, about 21:30 SGT)

Owner of the round: the shop06 planning thread (mcp:d4977a47). Evidence: `notes/decisions/shop06_facts.md` (readouts
`rust_port/shop06/facts/board_facts.{py,txt}`), Sol facts reviews `advisor/rust_port/shop06_facts_sol_r1.md` (OBJECT,
fixed) and `shop06_facts_sol_r2.md` (AGREE). Nothing is built or run until the owner approves the plan
(`notes/decisions/shop06_plan.md`, written after this round).

### Facts that frame the round
| Fact | Evidence |
|---|---|
| In Antes 4-7 the agent buys a short list of strong jokers almost whenever it can afford them: Card Sharp 54/55, Duo 32/34, Ramen 61/66, Cavendish 20/20, Stuntman 20/21 | facts 1a (F9) |
| It rarely buys jokers that grow or need a particular hand or board: Hologram 0/65, Constellation 0/45, Campfire 0/29, The Tribe 1/54, Baseball Card 2/33, Blueprint 4/40. Some need things it never does (deck building, joker reordering, which our wrapper masks); Constellation and Campfire grow from things it already does (Planets, sales). Their value to this player is unmeasured | facts 1c |
| Its top late buys are fading jokers: Ice Cream 148/161 affordable offers (92%), Popcorn 132/160 (83%), Gros Michel 66/97 (68%) | facts 1d |
| Shop C (its teacher) buys the same list and cannot judge growing jokers, so it cannot referee this question | facts 1b |
| Forcing spending (shop05 AM) doubled joker buys but left the coarse board counts unchanged (about 0.5 xMult jokers before the Ante 5 Boss in every arm) | facts 2 |
| At a full board with a strong affordable offer, it left without selling in 64% of visits | facts 3 |
| Wins: 39 wins fall on 14 deals; winning boards hold about 1.5 xMult jokers vs 0.5 in games ending at Antes 5-6 | facts 4 |
| No file records how far short the agent falls at its last blind, or its exact board mid-game | facts 6 |
| "Buying judgement limits the late game" is still untested: neither supported nor refuted | facts 7, Sol r2 |

### Questions
| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1 | What the next pass measures (no training in any option) | blocking | A. Two steps: G1, one recorded panel run of shop04c_s1 on its own shop (300 deals) logging each blind's target, chips scored, hands/discards used, boss, and the exact board in order with editions and grown values; then G2, a play-time rule: in Antes 4-7 the agent may not acquire Popcorn, Ice Cream or Gros Michel, everything else its own choice, all three shop04c copies, paired against their normal play on the same 300 deals. B. G1, then instead a rule that, at a full board, sells the weakest flat or fading joker and buys an affordable immediate xMult joker. C. G1, then saved-game continuations: replay from saved Ante 5 states with a stronger board, to measure what a better board is worth to this hand player (larger build). D. G1 only, then come back | A (Sol r1/r2: narrowest rule with a clear yes/no; B forces sales that can destroy a grown joker and recreate shop05's churn; C is stronger evidence but a bigger build, kept for later) | "yes I agree with all your other recommendations" (11 Nov 2026, about 22:30 SGT) | Next pass = G1 (recorded arm-A row, shop04c_s1, 300 panel deals, per-blind target/chips/hands/discards/boss and ordered board with editions and grown values) then G2 (play-time ban on acquiring Popcorn, Ice Cream, Gros Michel in Antes 4-7, all three shop04c finals, paired vs arm A); no training |
| 2 | Verdict rules for G2, fixed before any result | blocking | A. shop05's rule: deal-paired copies-mean difference with a 95% interval; a positive verdict needs all three copies; an exposure gate first: at least 30 games per copy where the ban actually changed the agent's choice, else "inadequate exposure", no verdict. Interval above zero + clean loophole review -> HELPS: propose training or teacher work, back to you. Below zero -> HURTS: reject the ban. Includes zero -> NO MEASURED READING: stop this arm, report. G1 gate: G1's games must match the recorded arm-A games deal for deal (identity) and log every blind reached; a failure means fixing the recorder, no strategy reading. B. Same, with a different exposure gate (name it) | A | "yes I agree with all your other recommendations" (11 Nov 2026, about 22:30 SGT) | G2 verdict: shop05 deal-paired copies-mean 95% CI; exposure gate >= 30 games per copy where the ban changed the greedy choice; HELPS needs CI above zero, all three copies, clean loophole review -> training proposal back to the owner; HURTS -> reject; includes zero -> NO MEASURED READING, stop and report. G1 identity/completeness gate: failure -> fix recorder, no strategy reading |
| 3 | Scope of the ban in G2 | refining | A. Antes 4-7; both shop buys and picks from Buffoon packs; if the ban would leave the agent no legal action, the rule steps aside. B. Shop buys only. C. Start at Ante 3 (your 1 Nov note: "not useful past Ante 2-3"). D. Add or remove a joker from the list (Popcorn, Ice Cream, Gros Michel) | A (Ante 4-7 is the pass's question; a pack pick is the same acquisition) | "yes I agree with all your other recommendations" (11 Nov 2026, about 22:30 SGT) | Ban scope: Antes 4-7; shop buys and Buffoon-pack picks; rule steps aside when it would leave no legal action |
| 4 | Budget and machine | refining | A. Mac, one G1 row then three G2 rows: about 44 minutes of panel time at shop05's speed plus the recorder's build and tests (the build thread measures the real cost first); the existing arm-A rows are reused only if identity holds. B. Linux box, at most 2 cores (much slower). | A | "yes I agree with all your other recommendations" (11 Nov 2026, about 22:30 SGT) | Mac; one G1 row then three G2 rows (about 44 min panel time at shop05 speed plus recorder build/tests; build thread measures real cost first); existing arm-A rows reused only if identity holds |
| 5 | Your own play, for later passes (no effect on this pass) | refining | In Antes 4-7, holding a typical Pair/Two Pair board of flat jokers, would you buy: Constellation? Campfire? Baseball Card (with 1-2 uncommon jokers)? Blueprint, if it cannot be moved left? Would you sell Ice Cream or Popcorn for them? Free answer | Your answers go to `notes/design_ideas.md` as candidate features, teachers or test-time rules (never reward terms) | Partial (11 Nov, about 22:00 SGT): Constellation yes. Campfire yes, if the economy can pay for buying and selling cards (a joker when a slot is free, or consumables) to grow it, and since it resets after each Boss, buy/sell more aggressively early in each ante. Baseball Card yes ("a source of xMult"). Sell Ice Cream and Popcorn to make room for these: yes. Blueprint: yes, "one of the most powerful cards in the game", but to use it the agent must be able to move jokers (see Q6) | Recorded in `notes/design_ideas.md` "Owner's late-game buys (round 7 Q5)" as candidate features/teachers/test-time rules; no effect on this pass |
| 6 | Joker reordering | refining | A. Leave it masked this pass; record "unmask joker swaps in the shop" as a candidate for a later pass (it changes the action space, so its own pre-registration and blast-radius check). B. Unmask it in this pass | A (one change at a time; this pass trains nothing) | "yes I agree with all your other recommendations" (11 Nov 2026, about 22:30 SGT) | Joker reordering stays masked this pass; unmasking joker swaps in the shop is planned for the next pass (own pre-registration and blast-radius check). Owner believed reordering was already allowed; it has been masked since the run01 stall fix |

Defaults stated in the plan, not asked: greedy play; the existing shop04c finals; the original panel deals 100000-100299;
passive recording; no reward changes; no rule tuning on the panel; the saved-state study and a board x hand-player
design deferred; any training proposal comes back to the owner.


Round 7 closed (11 Nov 2026, about 22:30 SGT): all recommendations taken; Q5 answered in full. Next: `notes/decisions/shop06_plan.md`, Sol plan review, then the owner's approval before any build.

### Round 7 follow-up: the G2 mechanic (owner, 11 Nov 2026, after the plan's Sol r2 AGREE)
Owner: "I am [not] sure if ban is the right mechanic ... if you don't already have an x mult then taking gros michel is a
decent idea since after it expires it unlocks cavendish. But do discourage purchase of popcorn and ice cream."
Plan approval is on hold until these are answered; any change is a plan amendment with one more Sol round (r3).

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 7a | How G2 treats Popcorn and Ice Cream in Antes 4-7 (test time only, no training) | blocking | A. Ban (they cannot be taken), as a measurement: "would the agent do better without these buys?" If HELPS, a later training pass teaches the shop head to avoid them (teacher or feature, never a reward term). B. Discourage: lower the agent's preference for taking them by a fixed amount (a logit penalty, e.g. ln 10, frozen before results; the shop01c3 sell rule used ln 3 the same way); it still takes them when it prefers them strongly. Smaller effect, so the 30-game exposure gate may fail. C. Both, as two arms, A primary and B descriptive (about 11 more Mac minutes per copy) | A (clearest yes/no on whether these buys cost blinds; "discourage" is what training would do afterwards) | "go with both your recommendations" (11 Nov 2026) | G2 bans acquiring Popcorn and Ice Cream in Antes 4-7 (shop buys and pack picks) as a measurement; a HELPS leads to a training proposal that discourages them through a teacher or feature, never a reward term |
| 7b | Gros Michel | blocking | A. Drop it from G2 (the owner endorses it when no xMult joker is held, and it unlocks Cavendish when it dies); record the conditional rule for a later pass. B. Conditional: block Gros Michel only while an xMult joker is held | A (keeps G2 one clean question; the conditional rule needs the xMult list frozen and tested) | "go with both your recommendations" (11 Nov 2026) | Gros Michel removed from G2 (it may unlock Cavendish); conditional rule kept in design_ideas.md for later |

Round 7 follow-up closed. Owner: no runs yet; the Mac is back in about 40 min and runs go there, on the owner's go-ahead.

### shop06 plan approval (owner, 11 Nov 2026)
"1 a 2 b": the plan (`notes/decisions/shop06_plan.md` at 142e065; Sol plan r1 OBJECT fixed, r2 AGREE, amendment r3 AGREE)
is **approved** as written. **All work runs on the Mac, code and tests included**; the Linux dev box is busy with other
work and is not used. Nothing runs before the owner says the Mac is up (about 40 min after the approval).

## Round 8: shop07, joker order (asked 11 Nov 2026, about 17:00 SGT)

Owner of the round: the shop07 questions thread (mcp:c3624158). Evidence: `notes/decisions/shop07_facts.md` (Sol facts
r1 OBJECT, fixed; r2 AGREE: `advisor/rust_port/shop07_facts_sol_r{1,2}.md`). Nothing is built or run until the owner
approves the plan (`notes/decisions/shop07_plan.md`, written after this round, then a Sol council).

### Correction found while planning
Round 7 Q6 chose "unmask joker swaps in the shop" as if it were a mask change. It is not enough on its own: the shop
head describes every swap with the same blank row, so all swaps get the same score (facts section 6.1). With the mask
removed the agent could learn *when* to swap, but not *which* joker to move or which way. Learned reordering needs swap
descriptions in the shop rows, a migration of the shop04c models (checked with the old mask: same actions), a Rust +
Python build, a shop-only option and a cap on swaps per visit. Its effort is not measured; it is larger than a scripted
rule.

### Facts that frame the round
| Fact | Evidence |
|---|---|
| shop06 closed: the Popcorn / Ice Cream ban HURTS (-0.29 +/- 0.10) | facts section 0 |
| Late losses: 56% of losing blinds keep a discard; those are the close ones (median 0.85 of target). The same hand types score far less per hand in lost blinds (Pair 0.42 vs 0.19 of target): the board is weak for the target, not only the hand choice | facts section 2 |
| Joker order (key-only proxy): on late boards holding both kinds, an xMult joker sits left of a +Mult joker 50% of the time; a random order would give 66%. Score effect of a better order: not measured | facts section 3 |
| Copy jokers are rare: Blueprint / Brainstorm on 2% of late boards; bought 4 of 40 / 5 of 27 affordable offers | facts section 3 |
| Money: about $68 left at the end of a typical losing late blind | facts section 4 |
| Cost on the Mac: a two-arm training pass (3 + 3 copies x 1M steps) about 1 hour; a 3-copy panel with the recorder about 7 minutes | facts section 7 |
| Recorder files: 81 MB on disk, 4.5 MB inside git's packs; about 7-11 MB packed per pass | facts section 8 |

### Defaults (not asked)
shop06 closed as HURTS; all compute on the Mac (Linux: git and edits only); start models = the shop04c finals; no reward
terms; greedy play on the 300 panel deals; the plan goes to a Sol council and then to the owner.

### Questions
| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1 | What form of joker reordering this pass | blocking | A. Scripted order rule first, no training: when the agent leaves a shop in Antes 3-8, a fixed rule puts its jokers in a good order (Q3); shop04c finals with and without the rule on the same 300 deals, paired. Then come back with the result before building learned reordering. B. Learned reordering now: swap descriptions, model migration, shop-only swaps with a cap, +1M training vs a plain +1M continuation, 3 copies each. C. Both: A first, then B is built whatever A shows (A is the reference). D. Remove the mask only (the agent learns when, not which) | A (small build, answers in an evening whether order matters on these boards; B is a larger build whose payoff is unknown, and Blueprint is rarely bought) | "I am ok with the rest of the recommendations" (11 Nov 2026, about 17:20 SGT): A | Step 1 = a scripted order rule at shop exit, Antes 3-8, shop04c finals paired against arm A on the 300 deals, no training; come back with the result before any learned-reordering build |
| 2 | Verdict rule for the scripted rule, fixed before any result | blocking | A. The usual: deal-paired copies-mean difference with a 95% interval over 3 copies x 300 deals; first an exposure gate, at least 30 games per copy where the rule changed the order. HELPS -> plan learned reordering and/or keep the rule in every arm, back to you; NO MEASURED READING -> report; learned reordering only if you still want it for Blueprint; HURTS -> drop the rule. B. Same, but HELPS adds the rule to every later arm at once without asking | A | "I am ok with the rest of the recommendations" (11 Nov 2026, about 17:20 SGT): A | Usual paired copies-mean 95% CI, 3 copies x 300 deals; exposure gate >= 30 games per copy where the rule changed the order; HELPS / NO MEASURED READING / HURTS as in option A; every outcome comes back to the owner |
| 3 | The order rule (your Balatro knowledge) | refining | Proposed default, left to right: chip and +Mult jokers first, then xMult jokers (editions count: a polychrome joker acts as xMult); Blueprint directly left of the strongest joker it can copy; with Brainstorm, the strongest copyable joker leftmost; Ceremonial Dagger rightmost unless the joker to its right is meant to be eaten; economy jokers anywhere. Accept, or change it (free answer); and do you reorder in your own play at other times (e.g. before a boss)? | Accept the default, add your changes | Accepted with two changes (owner quote on the default): "if you have multiple xmult jokers then the polychrome should come first before the other xmult jokers"; "might need to loosen this rule when it is on brainstorm or blueprint, to allow it to copy the best joker". Own play: "when discarding I copy different jokers with blueprint and brainstorm and then change it before playing my scoring hand (e.g. Mail-In Rebate or other money-on-discard jokers copied while discarding, the scoring joker copied while playing)" | Rule = default + (i) among xMult jokers a Polychrome one goes first (leftmost of the xMult group); (ii) Blueprint / Brainstorm placement takes priority over the +Mult-before-xMult order so they copy the best copyable joker. In-blind copy switching (discard vs play) needs swaps during hand play: outside this pass's shop-only scope, recorded in design_ideas.md for a later pass |
| 4 | Side measurements this pass (no training) | refining | A. None; record both for later. B. Late hand play: the scripted lookahead plays the hands from Ante 5 on while the agent keeps its own shop, to see whether better hand play rescues the close losses; the build thread times one row first and runs it only if it fits a Mac evening. C. Branching test: from the same saved shop state, a full sell-and-buy swap vs keeping the old joker (needs a clone-replay proof and a randomness design first). D. B and C | B (it answers "is hand play or the board the limit?" directly, for the pass after; C needs more design) | "I am ok with the rest of the recommendations" (11 Nov 2026, about 17:20 SGT): B | Side measurement: lookahead hand play from Ante 5 with the agent's own shop; build thread times one row first; run only if it fits a Mac evening; descriptive, no training |
| 5 | Recorder CSVs in git | refining | A. Keep them in git as now (4.5 MB packed for shop06; about 7-11 MB per pass); revisit before any push. B. Compress the large board columns. C. Move recorder folders out of git (runs/, synced between machines); commit summaries only | A | "I am ok with the rest of the recommendations" (11 Nov 2026, about 17:20 SGT): A | Recorder CSVs stay in git as now; revisit before any push |

### shop07 plan approval (owner, 11 Nov 2026)
"yes approved proceed with the build": `notes/decisions/shop07_plan.md` at 40ffae1 is **approved** as written (Sol plan
r1 OBJECT, r2 OBJECT, r3 OBJECT at the round limit; r3's two blocking findings concerned the offered alternatives, which
were withdrawn). Follow-ups taken at the recommendations: Q1 both readings of "loosen"; Q2 B (the higher-scoring
Brainstorm layout); Q3 A (score first); Dagger and Baseball boards are no-ops this pass. Everything runs on the Mac.

## Round 9: shop08, after shop07 (asked 11 Nov 2026, about 20:50 SGT)

Owner of the round: the shop08 questions thread (mcp:6420cdba). Evidence: `notes/decisions/rust_port/shop07/results/`
(ao_primary, ao_readout, ao_exposure), lab-notebook entry 47 (`shop07-joker-order`), Sol results review
`advisor/rust_port/shop07_results_sol_r1.md` (AGREE), the LH timing pilot (campaign log 2026-11-11T12:18:46Z) and the
frozen pre-registration `rust_port/shop07/preregistration.md` (timing gate, lines 134-139 and 273-277; pass 7, line 296).
Nothing for shop08 is built or run until the owner approves the plan (`notes/decisions/shop08_plan.md`, written after
this round, then a Sol council). Q1 needs no plan: the build thread "shop07 build" (mcp:f0d3f959) acts on it.

### Facts that frame the round
| Fact | Evidence |
|---|---|
| AO (joker-order rule at shop exit, Antes 3-8, shop04c finals, no training) minus A = +0.311 +/- 0.106 blinds/game (CI +0.205 to +0.417): HELPS; every copy positive (+0.337, +0.277, +0.320); wins 10 vs 8 (too few for a win-rate claim) | `results/ao_primary.txt`; Sol results r1 AGREE |
| The gain is the rule plus the policy's reaction to the reordered board, not pure scoring | Sol results r1 |
| LH (lookahead hand play from Ante 5, honest view) is built, tested and frozen but not run. Pilot: T = 340.42 s for 20 games at W=10 (CPU 2,066.6 s); projection 45 x T = 4.26 h > the 4 h gate. The frozen text says LH then "does not run" and the projection goes to the owner | campaign log 12:18:46Z; prereg lines 134-139, 273-277 |
| LH run time estimate: 2.6 h if all 10 workers stay busy (CPU time / 10), 4.3 h by the frozen projection; the Mac is busy for that whole time | pilot numbers above |
| Recorder CSVs: `data/jackdaw_0.2.3/shop_baseline` holds 251 files, 251 MB raw at HEAD (largest file 17 MB); the whole repository packs to 75 MB. shop07 added 114 MB raw but only about 5 MB packed (2.5 MB G0, 2.8 MB AO). The branch is already on GitHub (pushed 11 Nov at the owner's request; repository private), so round 8 Q5's "revisit before any push" is overtaken | `git ls-tree -l`, `git cat-file --batch-check`, `git count-objects` (11 Nov) |
| main (lab notebook, results page) is 46 commits ahead of `origin/main` (a65a965, 8 Nov): entries 43-47 and their page changes are local only. The site is served on the tailnet from disk, so pushing is a backup, not publishing | `git rev-list --count origin/main..main`; `git ls-remote origin main` |
| The owner's "no training" (11 Nov, 11:15Z) covered shop07 only. A two-arm training pass (3 + 3 copies x 1M steps) costs about 1 h on the Mac | campaign log 11:15:55Z; `shop07_facts.md` section 7 |

### Defaults (not asked)
- Verdict rule as in rounds 7-8: deal-paired copies-mean difference, 95% CI, 3 copies x 300 panel deals, exposure gate
  first; HELPS / HURTS / NO MEASURED READING; every outcome back to the owner. No reward terms ever.
- Compute on the Mac; the Linux box gets git and file edits only. Facts that need the Mac wait until LH (if run) ends.
- Mac `~/jru/wt_launch` (dirty at c65f1ac with the shop07 records, already copied to git byte-identical): the build
  thread restores it (attic copy, then a clean checkout) after LH is run or dropped, as after shop06.
- The plan goes to a fresh GPT-6.1-Sol council (at most 3 rounds), then to the owner for approval.

### Questions
| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1 | Run LH (lookahead hand play from Ante 5) although its projection is 4.26 h, over the frozen 4 h gate? | blocking, now | A. Run it as frozen: code, configuration, W=10 and the 900 panel games unchanged; your yes is recorded as a disclosed deviation from the gate ("does not run"). Mac busy about 2.6-4.3 h from launch (start about 21:00 SGT -> done between about 23:40 and 01:20 SGT). B. Skip LH this pass; report AO only. C. Change the setup (fewer games or a different W): amendment, new pilot, Sol review | A (6% over; the projection counts startup 45 times; LH answers "is hand play or the board the limit?", which Q3 needs) | "go with all your recommendations" (11 Nov 2026, about 21:00 SGT): A | LH runs as frozen at c65f1ac (code, config, W=10, 900 games unchanged); owner yes recorded as a disclosed deviation from the 4 h gate; steered to the build thread mcp:f0d3f959 (13:0x UTC, 11 Nov), which owns the run, readout, write-up and the Mac restore |
| 2 | Is training allowed in the next pass? | blocking | A. Yes: pre-registered continuation training of the shop04c finals (+1M steps per copy, 3 copies per arm, about 1 h on the Mac for two arms), no reward terms. B. No: test-time rules only again | A (AO shows order is worth about +0.3 blinds at test time; the next gains need the agent itself to change) | "go with all your recommendations" (11 Nov 2026, about 21:00 SGT): A | Training allowed next pass: pre-registered continuation of the shop04c finals, +1M steps per copy, 3 copies per arm, no reward terms |
| 3 | What the next pass does, and when to choose | blocking | A. Learned reordering: describe each swap in the shop rows, migrate the shop04c models (same actions under the old mask, checked), shop-only swaps with a cap per visit, +1M training vs a plain +1M continuation, both evaluated with AO on; AO is the bar to beat; opens Blueprint/Brainstorm. Larger build. B. Train with AO in the loop (no action-space change): +1M continuation with AO firing at every shop exit vs a plain +1M continuation, both evaluated with AO on; tests whether the shop learns to buy for ordered boards. Small build. C. Late hand play: only if LH shows a large rescue; teach the hand head from the lookahead (teacher, not reward). D. A test-time rule from your own buys (Constellation, Campfire, Baseball Card; sell Popcorn / Ice Cream for them), no training. Timing: (i) choose now; (ii) choose after LH reads out tonight | (ii), then A if LH's gain is smaller than AO's, C if LH clearly beats it. A is what you asked for in round 7 Q6, and AO gives it a fair bar | "go with all your recommendations" (11 Nov 2026, about 21:00 SGT): (ii) | Direction chosen after LH reads out: learned reordering (A) if LH copies-mean gain < AO +0.311; hand play taught from the lookahead (C) if LH clearly beats AO. "Clearly", fixed here before any LH result: the lower end of the LH-minus-A copies-mean 95% CI is above +0.311; otherwise A. Facts for both branches gathered meanwhile |
| 4 | AO in later arms | blocking | A. AO on in every later arm at evaluation (treatment and control); the control becomes the recorded `shop04c_sK+shopAO` rows; whether AO also runs inside training follows Q3. B. AO only as its own arm; later controls stay plain arm A | A (it is a measured, free gain; later results then build on it) | "go with all your recommendations" (11 Nov 2026, about 21:00 SGT): A | AO on in every later arm at evaluation; control = recorded shop04c_sK+shopAO rows; AO inside training follows Q3 |
| 5 | Recorder CSVs in git (the 1.7M-line diffs) | refining | A. Keep them in git; add a `.gitattributes` line marking `data/*/shop_baseline/**/*.csv` as `-diff linguist-generated`, so diffs and GitHub show "binary file changed" instead of millions of lines. B. From now on commit recorder files gzip-compressed (readers changed and tested). C. Move recorder folders out of git (runs/, synced between machines), commit summaries and sha256 manifests only. D. Git LFS. Existing files stay as they are in every option: removing them means rewriting a pushed branch, a separate decision | A (packed growth is about 5 MB per pass; the problem is the diff noise, which A removes with one line) | "go with all your recommendations" (11 Nov 2026, about 21:00 SGT): A | Recorder CSVs stay in git; .gitattributes marks data/*/shop_baseline/**/*.csv -diff linguist-generated; existing history untouched |
| 6 | Push main (entries 43-47, 46 commits, private repo) to GitHub | refining | A. Push now (fast-forward; a backup of the write-ups), and push main after each write-up from now on. B. Keep main local | A | "go with all your recommendations" (11 Nov 2026, about 21:00 SGT): A | main pushed now (fast-forward) and after each write-up from now on |

Round 9 closed (11 Nov 2026, about 21:00 SGT): all recommendations taken. Q1 steered to the build thread (mcp:f0d3f959),
which runs LH and steers the LH readout back to this thread. main pushed (a65a965..08c41ab). Next: facts for both Q3
branches (git and file reads only; nothing on the Mac while LH runs), then the branch choice by the Q3 rule once LH
reads out, then `notes/decisions/shop08_plan.md`, a Sol council and the owner's approval.

### Round 9 follow-up: LH landed between the two branches (asked 12 Nov 2026)
LH minus A = +0.346 (CI +0.233 to +0.458), descriptive; LH minus AO (not pre-registered) = +0.034 (CI -0.119 to +0.188)
(`rust_port/shop07/results/lh_readout.txt`, `lh_minus_ao_descriptive.txt`; Sol `shop07_results_lh_sol_r1.md` finding 6).
The owner accepted "A if LH's gain is smaller than AO's, C if LH clearly beats it". LH's gain is not smaller (+0.346 vs
+0.311) and does not clearly beat it (lower end +0.233 < +0.311). The recorded rule above adds "otherwise A": that clause
was the questions thread's wording, written before any LH result, not the owner's. So the owner confirms.

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 3a | Next pass when LH falls between the two thresholds | blocking (build launch only; the plan draft and its Sol rounds go ahead for A) | A. Learned reordering, by the "otherwise A" clause fixed before the LH result. C. Teach hand play from the lookahead (facts cover it; plan C written instead) | A (follows the rule fixed before the result; choosing on the result now would be the post-hoc choice the rule prevents) | "I agree with the recommended approach for question 1 you proposed" (12 Nov 2026) | Branch A: learned joker reordering (shop08 plan); plan C not written |

### shop08 plan approval (asked 12 Nov 2026)
Plan `notes/decisions/shop08_plan.md` (Sol plan r1 OBJECT fixed, r2 AGREE). Asked together with 3a; the plan's
"Decisions for the owner" (S2 without agent swaps, cap 10, exposure 30, AO-off cells, AO out of training) are part
of the approval. The owner asked why the cap is 10 (answered: 10 adjacent swaps reach every order of five jokers;
jackdaw's own free-move limit; 15 would leave 549 of 600 steps in the worst case). Owner's answer (12 Nov 2026): "ok let's
start with 10, increase it later on if required and I agree with the recommended approach for question 1 you proposed".
Rule taken: plan approved with cap 10 (a raise is a later-pass change, read from the cap-hit and undo logs, never
mid-pass). The other four decisions were not named in the answer and stand as recommended (S2 without agent swaps,
exposure 30, AO-off cells, AO out of training); the owner can change any of them before the pre-registration freeze,
after which they are frozen.

## shop08 A3 escalation (asked 12 Nov 2026, build thread "shop08 build"; blocking)
The pre-registered A3 check fired on all three migrated treatment start models: untrained, they pick a joker swap
greedily on 85% / 66% / 70% of shop states that offer one (limit 25%) and swap back and forth about 9 times per visit
(`rust_port/shop08/build/a3_escalation.md`). Plan 4 A3: the owner decides; B and C need a prospective amendment.
1. How should the treatment start? A run as planned; **B (recommended by the build thread and by Sol escalation r1):
   one learnable swap-only logit offset per treatment copy, its starting value set by a frozen rule to 2.00% mean swap
   probability on that copy's non-panel acceptance states (deals 797500-797519), then A2-A4 rerun**; C negative SWAP-column
   init; D stop and replan. Sub-choice for B: the 2.00% target (Sol's proposal) or another value fixed now.
Answer (owner, 12 Nov 2026): "go with the recommended approach" = B with the 2.00% target, as specified by Sol escalation r1 (`advisor/rust_port/shop08_a3_escalation_sol_r1.md` findings 2-9). Rule taken: amendment AM1 in the campaign log and the pre-registration.

## Round 10: after shop08, the next pass (asked 12 Nov 2026, about 17:50 SGT)

Owner of the round: the questions thread for the pass after shop08 (launched by "shop08 build", mcp:3abfd0a1). Evidence:
`notes/decisions/shop09_facts.md` (section numbers below), entry 48 (`shop08-learned-order`), `rust_port/shop08/results/eval/`.
Advisor for the questions: the built-in advisor tool (Fable). Nothing is built or run until the owner approves a plan
(`notes/decisions/shop09_plan.md`, written after this round, then a fresh Sol council).

### Facts that frame the round
| Fact | Evidence |
|---|---|
| shop08 closed: learned reordering minus plain continuation, both with AO, -0.04 [-0.35, +0.27], NO MEASURED READING. AO added +0.30 to the treatment and +0.31 to the control; their difference is unresolved (-0.01 [-0.13, +0.11]) | facts 0 |
| The swap loops: every undo (470 / 163 / 60) sits in a visit that hit the cap of 10. There the agent makes 2-3 moves, then swaps the same pair back and forth until the cap. The swap row shows no swap count and no last move, and greedy play has no memory, so only the cap ends a loop. A higher cap would only lengthen it | facts 1a-1b |
| By AO's yardstick (its score S) the agent's kept moves never raised S. In visits without buys, 8% / 12% / 0% of them left a lower S than AO's best, which AO then repaired (about 1% without agent swaps). With AO on, learned order had almost nothing left to add in Antes 3-8 | facts 1c |
| Runs end the same way in every arm: one blind lost on score with no hands left at about 0.7 of the target, mostly with 5 jokers, about 60% on a Boss, holding $60-80 on average (interest stops at $25) | facts 2 |
| Already tried against that: spend idle money (shop05, no reading), better joker buys (offers check: it already buys 86-92% of what shop C would), Popcorn/Ice Cream ban (HURTS), Spectral nudge (no reading), +1M training (+0.17, no reading) | facts 3 |
| Two test-time gains exist, each about +0.3 blinds: AO (joker order) and LH (lookahead hand play from Ante 5). They were never run together | facts 3 |
| Win ceiling: every policy we have (learned, AO, LH, scripted shop C) wins 1-2% of panel games; agents average 14-15 of 24 blinds | facts 4 |
| Resolution: a test-time rule on the same models reads to about +/-0.11 blinds; two trained arms only to about +/-0.31, so training gains under about 0.3 come back unreadable | facts 5 |
| The network's hand previews see hidden cards and future rolls (legacy observation). You have not been asked about it before | facts 6 |
| Mac cost: two-arm training about 1 h; 12-cell panel about 22 min; LH on 900 games 2.6-4.3 h. An LH+AO arm does not exist yet: a small build (an arm entry, interference tests, pre-registration, Sol review). On the shop04c finals the A, AO and LH games are already recorded, so one new LH+AO cell completes a 2x2 | facts 7 |
| Copies 1-3 each continue one lineage back to ft01; copies 4-5 would need new lineages (old, unported tooling) or extra seeds branched from the same parents (not independent). Not costed | facts 5 |

### Defaults (not asked)
Verdict rule as in rounds 7-9 (deal-paired copies-mean difference, 95% CI, 3 copies x 300 panel deals, exposure gate
first; HELPS / HURTS / NO MEASURED READING; every outcome back to you). AO on in every arm at evaluation (round 9 Q4). No
reward terms. Compute on the Mac; the Linux box gets git and file edits only. The plan goes to a fresh GPT-6.1-Sol council
(at most 3 rounds), then to you.

### Questions
| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1 | What the next pass does | blocking | A. **Measure LH + AO together, no training**: a new arm with both the lookahead hand play (Ante 5 on) and the joker-order rule, on the base models of Q3, paired with their recorded AO games on the same 300 deals. Small build (arm entry, interference tests, pre-registration, Sol review), then about 2.6-4.3 h of Mac time. Outcome rule, fixed now: primary LH+AO minus AO, usual paired 95% CI, exposure gate first. HELPS (lower end above 0) -> the plan for the pass after teaches hand play from LH (teacher, not reward) and comes back to you; NO MEASURED READING or HURTS -> hand play from LH is not the next training pass, and the next round chooses between C and the others with C costed. The plan also costs C (late-game starts) and Q6 C. B. **Learned reordering v2**: mask the immediate undo, add a feature on each swap row scoring the board after the move (AO's S), +1M vs a plain +1M. C. **Late-game training starts**: training games begin from saved Ante 4-7 states, where runs end; build cost not yet estimated. D. **Teach hand play from LH now** (labels about 6-9.5 h; earlier lookahead clones did worse than PPO + C). E. **Longer plain training** (+3M per copy) to test the plateau | A (small build, reads to about +/-0.11, and decides whether D is worth its 6-9.5 h of labels; B's possible gain sits below what a training pass can read; C goes most directly at where runs end, but needs a cost estimate first, which A's plan includes) | "I agree with all recommendations except q6 which should be fixed first" (13 Nov 2026) | Next pass = LH+AO measurement (no training), with the outcome rule as written; it runs only after the Q6 fix (Q6 rule) |
| 2 | Learned joker reordering and the cap ("start with 10, increase it later on if required") | blocking | A. Park learned reordering; AO stays on at evaluation; no cap raise (the cap visits are two-state loops, which a higher cap would lengthen); undo mask + S feature kept as a later candidate. B. Keep working on it in the next training pass (Q1 B). C. Raise the cap | A | "I agree with all recommendations except q6 which should be fixed first" (13 Nov 2026) | Learned reordering parked; AO stays on at evaluation; no cap raise; undo mask + S feature a later candidate |
| 3 | Base models for Q1 A | refining | A. shop04c finals: A, AO and LH games are already recorded there, so one new LH+AO cell gives the full 2x2 (LH+AO vs AO, vs LH, and whether the two gains add up) for one run. B. shop08c finals (newest plain continuation, +0.17 over shop04c with AO, not a measured gain): only A and AO are recorded, so the same 2x2 needs a second LH run (another 2.6-4.3 h) | A | "I agree with all recommendations except q6 which should be fixed first" (13 Nov 2026) | LH+AO on the shop04c finals (2x2 with recorded A, AO, LH); revisited if the Q6 fix changes the models |
| 4 | Training in the pass after the measurement (round 9's permission covered shop08 only) | refining now, blocking if Q1 is B, C, D or E | A. Allowed: pre-registered continuation training, 3 copies per arm (or Q5's count), no reward terms. B. Ask again each time | A | "I agree with all recommendations except q6 which should be fixed first" (13 Nov 2026) | Training allowed in the pass after the measurement: pre-registered continuation, no reward terms |
| 5 | How precise future training comparisons must be (two trained arms read only to about +/-0.31) | refining | A. Keep 3 copies x 300 deals; accept that gains under about 0.3 stay unreadable. B. More copies (5 per arm, about +/-0.24 estimated): the extra copies would be new lineages (old tooling, cost unknown) or seeds branched from the same parents (not independent). C. A 600-deal panel (about +/-0.22; changes the fixed panel, earlier agents not paired on the new deals). D. Decide when a training pass is planned, with B and C costed in that plan | D | "I agree with all recommendations except q6 which should be fixed first" (13 Nov 2026) | Copies and panel size decided and costed when a training pass is planned |
| 6 | The network sees hidden cards (hand previews use the real face-down cards and future rolls) | refining | A. Fix it as its own build pass soon, before any win-rate claim (honest view in the features on both routes, then a continuation). B. Fix it only before real-game validation or the Blue Deck bar. C. Measure first how much the current agents rely on it: an evaluation with honest previews swapped in, no training; its build is costed in the next plan and the result comes back to you to choose A or B | C (a win through peeking would not count, AGENTS.md goal 2; the measurement tells us how big the fix is) | "except q6 which should be fixed first" (13 Nov 2026): A | A, first: hidden-information leaks in what the network observes are fixed before any other pass proceeds. Owner: "The whole reason of having [face-down cards] is we have incomplete information. If we have access to [cards] that should have been faced down, then we have complete information. So we should fix this before we proceed." First step: an independent audit of what the network actually observes (follow-up 6a) |
| 7 | Your own play in the typical losing spot: Ante 5-6, Boss Blind next, five jokers (Pair / Two Pair board), about $60 in the shop, your hands scoring about 0.7 of the target. What do you do in the shops before it (level one hand type with Planets, reroll for xMult, sell an economy joker, change the hand you build around, something else)? | refining | Free answer. Used as features, baselines or teacher rules, never reward | Your answer | "I agree with all recommendations except q6 which should be fixed first" (13 Nov 2026) (no own-play answer given) | Open, refining; may be answered any time |

### Round 10 answered (13 Nov 2026, about 10:20 SGT)
"I agree with all recommendations except q6 which should be fixed first", with the reason quoted in Q6's row. Rules
taken are in the table. Q7 got no own-play answer; it stays open as refining and blocks nothing.

### Round 10 follow-up 6a: is there a leak in what these models observe? (13 Nov 2026, about 10:30 SGT)
While recording Q6, the questions thread found evidence against the premise stated in the facts and the question. The
shop04c lineage (and every run since run07) is trained and evaluated with `honest_menu` (run07's honest observation:
`scripts/honest_view.py:1-24`, `native/crates/balatro_native/src/py_vec.rs:99-100`, `scripts/native_env.py:71-72`,
`scripts/reevaluate.py:55-86`). That observation removes face-down cards from the hand and from the previews, and scores
random effects as a low and a high bound without reading the game's RNG. The "legacy" previews that do see face-down
cards and the real future rolls (`scripts/hand_features.py:100-114`, `rust_score.py` copy mode) belong to the run05r /
run06 observation, which these models do not use. Sol code r1 finding 1 (shop07) and the facts note cited the legacy
path. Not yet checked: the rest of the observation (jackdaw's base encoder, the shop rows, pack contents, deck order,
the discard menu's draws). An independent GPT-6.1-Sol audit of the whole observation on both routes was started at
02:3xZ (output `advisor/rust_port/shop09_honesty_audit_sol_r1.md`). Rule (applies the owner's Q6 answer): every leak the
audit confirms is fixed before any other pass; if it confirms none, the record is corrected (facts note, entry 48's
caveat, Sol r1 finding) and Q1 A proceeds. The result goes to the owner either way.
Answer 6a (owner, 13 Nov 2026, about 10:40 SGT): "Ok perfect yes proceed with this. If there is no fix required then
just proceed with your recommended approach for q6". Rule taken: option A. If the audit confirms no leak, the record is
corrected and Q1 A is planned (facts -> advisor -> shop09 plan -> Sol council -> owner approval). If it confirms a
leak, the fix is planned first as its own pass. The audit result is reported to the owner either way.

### Round 10 follow-up 6b: what the fix covers for the models (asked 13 Nov 2026, about 11:10 SGT; blocking the plan)
Audit verdict (`advisor/rust_port/shop09_honesty_audit_sol_r1.md`, facts section 8): LEAKS FOUND, 5 confirmed, 1
suspected, all on both routes; the legacy-preview claim was wrong. Checked by this thread against the code: findings
1-5 (finding 2 in `bounds.rs:86-116` and `rust_score.py:540-570`; findings 3-5 also against the installed game's Lua:
`cardarea.lua:38-42`, `functions/UI_definitions.lua:509-527, 3264`, `card.lua:4113-4121, 4418-4425`). Extra: Stone cards
also skew the candidate hands and gap features (`hand_combos.py:28-33` groups by the hidden rank and suit); scores come
from the engine and stay correct. Every copy since run10 trained with these channels; no option erases that history.

| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 6b | After the observation is fixed on both routes, what happens to the models? | blocking | A. The shop04c finals stay the base: re-evaluate them under the fixed observation (A and AO cells, about 15 min of Mac time) and continue; they are retrained under fixed inputs at the next training pass (Q4). Rule fixed now: if the fixed AO games score clearly worse than the recorded ones (lower end of the 95% interval below -0.3 blinds per game), the thread comes back to you with B before any measurement. B. As A, plus a +1M continuation of the three copies under the fixed observation before any measurement (about 40 min of Mac time; needs training permission now, Q4 covered only the pass after the measurement). C. Rebuild the lineage from scratch (not costed; the early tooling is not ported) | A | "A" (owner, 13 Nov 2026, about 11:20 SGT) | shop04c finals stay the base; re-evaluated under the fixed observation (A and AO); if the lower end of the fixed-minus-recorded AO CI is below -0.3, back to the owner with B before any measurement; retraining under the fixed observation at the next training pass |

### shop09 plan approval (asked 13 Nov 2026)
Plan `notes/decisions/shop09_plan.md` (Sol plan r1 OBJECT, r2 OBJECT, r3 AGREE). Asked with the plan's section 10
decisions: 1 gates instead of per-card memory (withholds the deck view's tallies and known discards in the four
face-down bosses' blinds, about 4.4% of blinds, 10-13% of lost blinds); 2 Stone fully hidden; 3 LH v2 repaired in this
pass; 4 `obs v2` / `+ov2`; 5 upstream jackdaw issue drafted, posted only after the owner's yes; 6 exposure counters.
Recommendation: approve with all six as recommended.
Answer (owner, 13 Nov 2026): "sure do this". Rule taken: `notes/decisions/shop09_plan.md` at fc65ff9 is **approved** as
written, with the six section-10 decisions as recommended (gates; Stone fully hidden; LH v2 in this pass; `obs v2` /
`+ov2`; upstream issue drafted, posted only after the owner's yes; exposure counters). The build thread follows plan
section 7; nothing trains.

## Round 11: shop09 escalation (asked 13 Nov 2026)

Owner of the round: the questions thread "shop09 escalation questions", opened by the build thread "shop09 build"
(mcp:e0016466). Asked about 17:05 SGT (09:05Z). Advisor for the questions: the built-in advisor tool (Fable). Nothing
is built, trained or run until the owner approves the plan `notes/decisions/rust_port/shop09_next_plan.md`, which is
written after this round (facts, then the advisor, then a fresh GPT-6.1-Sol review). The options are named by content.
In 6b, "B" meant the continuation; here the continuation is called **Train first**.

### Facts that frame the round
| Fact | Evidence |
|---|---|
| shop09 re-evaluated the shop04c finals (trained on obs v1) under obs v2. Result D = (v2 + AO) minus recorded v1 `+shopAO` = -0.107 +/- 0.263 blinds (CI -0.369 to +0.156). The lower end is below -0.3, so the frozen 6b rule says ESCALATE_TO_OWNER. Validity PASS; Sol post-evaluation r1 AGREE | `rust_port/shop09/results/README.md`; `advisor/shop09_eval_sol_r1.md` |
| The escalation comes from the estimate and the interval width together. At half-width 0.263, any estimate below -0.037 escalates. The CI spans zero, so a drop is not resolved, and it also allows a loss worse than 0.3. Per copy: s1 -0.293, s2 +0.107, s3 -0.133. Arm A (descriptive): -0.114. Wins: AO 9 v 10 of 900 | same |
| 6b's wording obliges the thread to return to the owner with the continuation option. It does not oblige training. Retraining under v2 was already due at the next training pass | Round 10 follow-up 6b, rule taken |
| More training alone moves the number. The plain +1M of shop03 gave +0.37 +/- 0.32. The plain +1M of shop04c, `shop08c`, gave +0.166 (CI -0.159 to +0.490) with AO, both on v1. A trained arm against its base reads only to about +/-0.3, so a v2 continuation against the finals will probably not resolve either way | Round 6 facts; `rust_port/shop08/results/eval/RESULTS.md:44`; Round 10 facts |
| `shop08c_sK` is a ready-made v1 control: the plain +1M continuation of the same shop04c finals, with the same budget, hyperparameters, deal-stream convention and masked swaps. A v2 continuation would differ only in the obs version, including the S9 table-RNG contract, and in the module build. H4 shows the module build is v1-identical. Evaluating `shop08c` on v2 needs 6 cells and no training | `rust_port/shop08/preregistration.md:47-50,60`; campaign 05:52Z (H4) |
| The trainer already supports the continuation: `--init-from` (new run folder) and `--obs-version v2` with `--native`, with v2 provenance in the manifest | `scripts/train_ppo_baseline.py:294,332,357-358,463-468,571-586` |
| Still to build. (1) `TRAINED_OBS_VERSION` entries (v2 for the new finals, v1 for `shop08c`) and `reevaluate.ROWS` `+ov2` rows. (2) Lane script names. (3) A readout exception: `obs_version.check_pair` always refuses pairs with different trained versions, so comparing v2-trained against v1-trained copies, both played on v2, needs a reviewed code change. (4) A pre-registration, a Sol code review, a Sol freeze review and a clean-clone regression | `scripts/reevaluate.py:154-171`; `scripts/obs_version.py:13-15,108-109`; `shop08/preregistration.md:219` |
| Mac cost. Measured: 3 v1 copies x 1M in parallel lanes took 22 min (shop08c, 790 steps/s), and 6 v2 panel cells took 26 min (shop09). Not measured: native v2 training speed, so "about 40 min" is an estimate. From earlier passes: module build and suites take about 1.5-2 h. Total about 3-4 h of Mac time over about a day of thread time (estimate) | campaign 07:43Z 12 Nov; shop09 results; `shop09_plan.md` section 8 |
| The Mac is paused (owner, 16:50 SGT). The shop04c finals are not on the Linux box (`runs/` holds only `drift_states`). On Linux, one training run fills the cores | `ls runs/jackdaw_0.2.3/`; AGENTS.md |

### Questions
| # | Question | Kind | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| 1 | After the escalation: retrain under obs v2 before the LH+AO measurement, or after it? | blocking | **Train first** (6b's "B", as its own pre-registered pass): +1M steps per shop04c copy under obs v2 (`--init-from` the finals, new names), then panel A and AO on v2. This answer also grants training permission now, because Round 10 Q4 covered only the pass after the measurement. About 3-4 h of Mac time in total. **Keep the finals**: measure LH+AO on the shop04c finals under v2 now and retrain at the next training pass as planned. The rule allows this, but the measurement then runs on copies that never trained on honest inputs. **Rebuild**: a new lineage from scratch (not costed; the early tooling is not ported) | Train first | "Mac is back up a running again. go with all your reomcmned approach over here for now" (13 Nov 2026, in the build thread; relayed): Train first | Train first: a pre-registered +1M continuation of the three shop04c finals under obs v2 (`--init-from`, `--native --obs-version v2`, new names), then panel A and AO on v2. Training is permitted for this pass (no reward terms). Nothing is built, trained or run before the owner approves `rust_port/shop09_next_plan.md` |
| 2 | If Train first: what the continuation is judged against, and which copies become the base for the measurement (fixed now, before any data) | blocking if Q1 = Train first | **Base = v2 copies, two readouts**: the v2-trained copies are the base whatever the readouts say. Both readouts are descriptive and deal-paired on v2: (i) against the shop04c finals (the cells just recorded); (ii) against `shop08c` on v2 (6 more cells, about 26 min, no training), which separates "trained on honest inputs" from "trained more". **One readout**: only (i), which saves about 26 min but cannot separate the two. **A gate**: the base switches only if a threshold passes; at about +/-0.3 any gate fires on noise. **New v1 arm**: redundant, because `shop08c` already is that arm | Base = v2 copies, two readouts | "Mac is back up a running again. go with all your reomcmned approach over here for now" (13 Nov 2026, in the build thread; relayed): Base = v2 copies, two readouts | The v2-trained copies become the base for the measurement pass whatever the readouts show (fixed before data). Readouts, descriptive and deal-paired on v2: (i) v2 continuation minus the shop04c finals on v2 (the recorded shop09 cells); (ii) v2 continuation minus `shop08c` re-evaluated on v2 (6 new cells, no training). No gate, no new v1 arm |
| 3 | When can the Mac run again? | blocking for Mac work | Free answer. Meanwhile the following can proceed on Linux (git and file edits only): the plan, its advisor and Sol review, the pre-registration draft and untested code edits. Waiting for the Mac: tests, the module, training, panels, the results-page rebuild and publishing, and removing `~/jru/shop09_run` | Proceed with the Linux-only steps; tell us when the Mac is back | "Mac is back up a running again. go with all your reomcmned approach over here for now" (13 Nov 2026, in the build thread; relayed): the Mac is back and running | The Mac pause (16:50 SGT) is lifted: Mac compute is allowed again under the usual rules, but only after the plan is approved. The deferred removal of `~/jru/shop09_run` and the results-page rebuild go back to the build thread |
| 4 | Copies, panel size and escalation rules (Round 10 Q5 is due now, because this is a training pass) | refining | **Keep**: 3 copies x 300 deals and the current rule shape; every readout states the half-width and the estimate at which the rule fires. **Point condition**: future escalation rules also need the point estimate below a value. **Bigger**: a 600-deal panel (about +/-0.22; earlier agents are not paired on the new deals) or 5 copies (about +/-0.24; new lineages not costed) | Keep (future rules only; shop09's result stands) | "Mac is back up a running again. go with all your reomcmned approach over here for now" (13 Nov 2026, in the build thread; relayed): Keep | Keep 3 copies x 300 panel deals and the current rule shape; every readout states the half-width and the point estimate at which a rule fires. Future rules only; shop09's result stands. Settles Round 10 Q5 for this pass |
| 5 | The measurement pass after this one | refining | **2x2**: LH v2 + AO on the Q2 base, all four cells on v2. A and AO come from this pass; LH and LH+AO are new, 2 runs of about 2.6-4.3 h each (a v1 estimate). Outcome rule as Round 10 Q1: LH+AO minus AO. **One cell**: only LH+AO against AO, which saves one LH run but loses the 2x2 (whether the two gains add up) | 2x2 | "Mac is back up a running again. go with all your reomcmned approach over here for now" (13 Nov 2026, in the build thread; relayed): 2x2 | The measurement pass after this one runs LH v2 + AO on the v2 base, all four cells on v2 (A and AO from this pass; LH and LH+AO new). Outcome rule as Round 10 Q1 (LH+AO minus AO). Its own plan and pre-registration, after this pass |
| 6 | (Round 10 Q7, still open) Your own play in the typical losing spot: Ante 5-6, Boss Blind next, five jokers (Pair / Two Pair board), about $60 in the shop, your hands scoring about 0.7 of the target. What do you do in the shops before it? | refining | Free answer, used as features, baselines or teacher rules, never reward | Your answer | not answered | Still open, refining; blocks nothing; not asked again this round |

### Round 11 answered (13 Nov 2026, about 20:08 SGT; build-thread campaign row 12:08:44Z. The campaign row at 12:08:54Z says "about 17:20 SGT" in error)
The owner answered in the build thread: "Mac is back up a running again. go with all your reomcmned approach over here
for now". The answer approves the recommendations for Q1-Q5. It does not approve the plan: the plan
`notes/decisions/rust_port/shop09_next_plan.md` (facts, built-in advisor, fresh GPT-6.1-Sol review) still needs the
owner's explicit approval before anything is built, trained or run. Q6 (Round 10 Q7) stays open as refining.

### shop10 plan approval (asked 13 Nov 2026)
Plan `notes/decisions/rust_port/shop09_next_plan.md` (pass shop10). Reviews: built-in advisor (Fable), then Sol plan r1
DISAGREE, r2 DISAGREE, r3 AGREE. Asked: approve the plan as written, so that the build thread "shop09 build" opens a new
shop10 build thread from it? Recommendation: approve.
Answer (owner, 14 Nov 2026, about 00:29 SGT, in this questions thread): "I agree with all your recommendations and I think
you can build it out and run the training or evaluations on the MacBook to MacBook will be available through till
tomorrow. Midnight for you Singapore time." Rule taken: `notes/decisions/rust_port/shop09_next_plan.md` at ef9b775 is
**approved** as written (r3, Sol r3 AGREE, with should-fix 6 carried into the build). The build, the training and the
panel may run on the MacBook. **Mac window: until 15 Nov 2026 00:00 SGT (14 Nov 16:00Z)**, read as midnight at the end of
14 Nov SGT, the earlier of the two readings. No Mac job may start if its projection ends past the window. Anything left
when the window closes is stopped at a durable point (a milestone checkpoint or a finished panel cell), and the owner is
told. The build thread "shop09 build" opens a new shop10 build thread from the plan.

### Standing instruction: decide on the recommendation, keep the owner updated (14 Nov 2026, about 02:35 SGT, in the shop10 build thread)

Owner: "once this training is done for your next evaluation set of questions you don't need to ask me for blockers. You
can just go with your recommended approach and just keep me updated and just keep building on it." Together with the
same session's instruction to cut testing to the minimum (AGENTS.md "Tests: the minimum, then run").

Rule taken: from the shop10 close on, the next pass's questions are not sent to the owner as a blocking round. The
build thread (or its questions thread) writes the questions with their recommendations, takes each recommendation,
records it here as decided-by-recommendation, and builds and runs on it, reporting each step to the owner. The owner can
overrule at any time. Still brought to the owner before acting: anything that needs a machine beyond an agreed window
(the Mac window ends 15 Nov 2026 00:00 SGT), posting anything outside the repo (for example the upstream jackdaw issue),
the move to Blue Deck (AGENTS.md), and a result that looks like a loophole. Never: reward terms.

Mac window (14 Nov 2026, about 02:40 SGT): "Use it until I say no." The 15 Nov 00:00 SGT end no longer applies; the Mac
is available until the owner withdraws it.

### Round 12 (shop11: LH v2 + AO 2x2 on the shop10v finals), decided by recommendation (14 Nov 2026, about 03:15 SGT)

Not sent to the owner as a blocking round (standing instruction of 14 Nov 2026, about 02:35 SGT). Each question below
took its recommendation; the owner may overrule at any time. Plan: `notes/decisions/rust_port/shop11_plan.md`.

| # | Question | Options | Recommendation = rule taken |
|---|---|---|---|
| 1 | How LH and AO play together | **One new arm `LH2AO`** (`lh=2, ao=True`; the two rules act at different decisions); a separate driver path | One new arm `LH2AO`; arm-name keyed lines in the panel driver keyed on flags instead (A/AO unchanged) |
| 2 | The rule for the 2x2 | **The owner's Round 10 Q1 rule as primary** (LH2AO minus AO, exposure gate first, HELPS / NO MEASURED READING / HURTS), the rest descriptive; all descriptive | Primary LH2AO minus AO under Round 10 Q1 (carried by Round 11 Q5); LH2 minus A, LH2AO minus LH2 and the per-deal interaction descriptive |
| 3 | The exposure gate's number (Round 10 Q1 named a gate but no number) | **>= 30 games per copy where LH changed the network's choice** (the rounds 7-9 convention); another count | >= 30 of 300 LH2AO games per copy with `lh_changed > 0`; below it in any copy: INADEQUATE EXPOSURE, no verdict |
| 4 | Extra validity for the pairing with shop10's recorded A/AO cells | **Ante 1-4 identity** (LH routes only from Ante 5: every LH2 game equals its A game, every LH2AO game its AO game, blind by blind through Ante 4); identities only | Ante 1-4 identity on all 900 deals per arm, plus the minimum-list checks; a mismatch is an INVALID RUN |
| 5 | Run order and cost | **LH2AO first, then LH2, `--chunks` to fill the workers**; both together | LH2AO first (the primary reads first); about 7-8 h projected (shop07 LH v1: 3 cells about 3.5 h), the smoke gives the projection; no time gate (the Mac is available until the owner withdraws it) |

Round 12 outcome (14 Nov 2026, about 07:40 SGT): P = LH2AO minus AO +0.420 +/- 0.122 blinds (CI +0.298 to +0.542),
exposure gate met (229 / 225 / 227 games), loophole review clean (`rust_port/shop11/results/loophole_review.md`), Sol
result r1 AGREE: **HELPS** under the Round 10 Q1 rule. Consequence fixed by that rule: the plan for the pass after
teaches hand play from LH (a teacher, never a reward term); it is written as its own plan, decided by recommendation,
and reported to the owner. Not started in the shop11 thread.

### Round 13 (shop12: LH v2 as a hand-play teacher on the shop10v finals), decided by recommendation (14 Nov 2026, about 10:15 SGT)

Not sent to the owner as a blocking round (standing instruction of 14 Nov 2026, about 02:35 SGT; the owner, about 08:10
SGT: "I had asked you to proceed once the previous round had finished"). Each question took its recommendation; the owner
may overrule at any time. Plan: `notes/decisions/rust_port/shop12_plan.md`. Facts: the shop11 result, entries 33-35, and a
36-game pilot (`rust_port/shop12/build/pilot_summary.json`).

| # | Question | Options | Recommendation = rule taken |
|---|---|---|---|
| 1 | Where the labels come from | **Copy K's own network plays fresh deals with the LH2AO controller (shop11's code unchanged), LH labels every routed decision**; the network plays alone and LH only labels (states the network visits, fewer late antes); one shared pool for all copies | Copy K's own LH2AO games on deals 31K000-31K599, never the panel; 10% of deals held out |
| 2 | How many labels | 300 games per copy (about 1.7 h, about 2,300 labels); **600 per copy (about 3.3 h, about 5,000 labels)**; 1,200 per copy (about 6.6 h) | 600 per copy (1,800 games, shop11's measured rate) |
| 3 | What the loss copies | Exact slot for every label (teacher01/slot01 style); **exact slot for plays, play-or-discard only for discards** (pilot: 75% of LH's plays but 6% of its discards have a menu score, and slot01 never learned unscored slots); play-or-discard only | Plays exact, discards by kind; ties, hopeless and stepped-aside decisions dropped (rates reported); forced and searched labels kept |
| 4 | How the teacher acts in training | **An imitation step after every PPO update, PPO keeps training, the reward unchanged**; pure cloning (entries 33-35: worse than PPO + C); labels mixed into the reward (never: reward term) | Auxiliary imitation step after each PPO update; never a reward term |
| 5 | How strong | **Weight 1.0, 1 step of 256 labels per update (about 22 passes), one calibration at the smoke: weight 0.5 if the step's KL on rollout states exceeds 0.005**; tune on the panel (never) | As recommended; fixed before production | Smoke calibration (14 Nov, 02:1xZ): median imitation KL 3.9e-5 <= 0.005, so the weight stays 1.0 |
| 6 | What it is compared with | **A plain +1M continuation from the same finals, same seed, flags and deal streams (shop12c)**; the recorded shop10v cells only (confounds training with teaching) | shop12t vs shop12c, 3 copies each |
| 7 | The rule | **P = shop12t+AO minus shop12c+AO (deal-paired, 95% CI; HELPS / HURTS / NO MEASURED READING), behind a manipulation gate (held-out agreement +0.05 over the control in every copy)**; agreement as the result | As recommended; expected half-width about 0.30, so NO MEASURED READING is the likely outcome, stated before data |
| 8 | Copies and panel size (Round 10 Q5: decided when a training pass is planned) | **Keep 3 copies x 300 deals**; 5 copies; a 600-deal panel | Keep (as Round 11 Q4) |

### Round 10 Q7 answered (owner, 14 Nov 2026, about 14:05 SGT, in the shop12 thread)
"I try to level up either pair/two pair depending on the hand types I am playing the most and then after that what I try
to do is at the same time try to find x mult jokers, even if they are scaling since that is probably what is missing from
the run." Asked for example lost runs; given from shop10's recorded panel (shop10v_sK + AO), `rust_port/shop12/owner_play/`:
of 900 games, 517 end lost in Ante 5-6; of those, 191 (37%) hold any joker from a hand-written list of about 35 xMult
jokers at the end (a lower bound: the list misses at least Baseball Card, an xMult joker), and 184 (36%) ever bought or used a Planet for their most-played hand type. Rule taken (refining, not
a reward term): the owner's two shop habits, "level the hand you play most" and "find an xMult joker, scaling ones too",
are candidate features, teacher rules or scripted baselines for a later pass; they go to the next questions round as
options (for example a scripted shop rule measured at test time like AO, before any training).
Follow-up (owner, 14 Nov 2026, about 14:25 SGT), on the three example games (situational, "not standing rules"): game 1
(deal 100001, s1): keep the money, because Bootstraps (+Mult per $5 held) is that board's only flat Mult; games 2 and 3:
sell Popcorn once an xMult joker is found; game 3: sell Golden Joker for an xMult joker. Asked whether the agents favour
Two Pair generally: over all 900 shop10v+AO games, hands played are Pair 26%, High Card 25%, Two Pair 23%, Straight 9%;
the most-played hand per game is Two Pair 37%, Pair 33%, High Card 27%; in games reaching 18+ blinds it is High Card 38%,
Pair 37%, Two Pair 25% (`rust_port/shop12/owner_play/handtypes_out.txt`). Rule taken: recorded as situational examples
of "sell a weak or decaying joker to make room for xMult, unless it feeds the board's only Mult source", for the same
later options as the answer above.

### Round 14 (shop13: late-game training starts on the shop12c finals), decided by recommendation (14 Nov 2026, about 15:10 SGT)

Not sent to the owner as a blocking round (standing instruction of 14 Nov 2026, about 02:35 SGT). Each question took its
recommendation; the owner may overrule at any time. Plan: `notes/decisions/rust_port/shop13_plan.md`. Facts: shop12's
close (NO MEASURED READING +0.097 +/- 0.310), Sol's next-pass note (`advisor/shop12_eval_sol_r1.md` note 9), and a
restore spike on the Mac (`rust_port/shop13/build/restore_spike.py`, `spike_out.json`): on 11 deals the engine state
restored from a saved Ante 4 snapshot replayed the original game exactly (0 state-hash mismatches over 32-73 steps each,
through the next blinds and shops), but the wrapper's carried state (blind and step counters, the observation's
round record) was not restored by the existing API, so the reward and observation differed from step 0. A full restore
therefore needs one small native setter, no engine work. Advisor for the round: the built-in advisor tool (Fable).

| # | Question | Options | Recommendation = rule taken |
|---|---|---|---|
| 1 | What the next pass does | **A. Late-game training starts**: half the training games start from a saved Ante 4+ state of a training deal, full-state restore, evaluated from Ante 1 on the unchanged panel against a plain continuation of equal budget (build about 4-5 h incl. the native setter and the clean-clone regression; training 2 x 21 min; panel 26 min; reads to about +/-0.31). B. The owner's shop habits as a test-time scripted rule (Planets for the most-played hand, xMult jokers, sell a weak or decaying joker for room), measured like AO (no training; reads to about +/-0.11; build about 3-4 h, panel about 15 min). C. A second teacher pass (DAgger labels on the student's own states and a discard target the network can express; labels about 3.5 h, two changes at once after a +0.10 +/- 0.31 first pass) | A now (it goes most directly at where runs end, Ante 5-6; the spike makes it cheap; Sol's note 9); **B is fixed now as the pass after shop13 (shop14)**, so the shop13 close launches it without another round; C parked |
| 2 | Base models | shop10v finals; **shop12c finals** (newest plain continuation, no teacher); shop12t finals (teacher; Sol: do not auto-promote) | shop12c_s1-s3 for both arms: no measured difference separates the three (every interval spans 0), so take the newest plain lineage; what matters is that both arms start from the same models |
| 3 | Which states go in the bank | **Each copy's own start model plays fresh training-only deals (numeric 13,000,000 + K x 100,000 + j; never the panel), greedy; every blind-select boundary from Ante 4 on is saved; one boundary per game is drawn uniformly; unfiltered by outcome**; only Ante 5-6; states from a scripted player | As recommended; 10,000 source games per copy (entries = games reaching Ante 4; about 6,700 needed), never reused |
| 4 | How many training games start late | 25%; **50%**; 100% | 50% (Ante 1-3 practice kept; Antes 1-4 blinds reported to catch an early-game loss) |
| 5 | The restore | Engine snapshot only (spike: reward and observation wrong); a native setter for the wrapper state; **deterministic replay of the recorded deal and actions on the same env (existing reset_one/step_one; no native change), state hash checked on every restore** | Replay (amended about 15:30 SGT, before any review, when the existing per-env reset/step was found); exact-replay test a hard gate; no native change, so no clean-clone regression |
| 6 | What it is compared with | **shop13c: a plain +1M continuation of the same shop12c finals, same seeds, flags, deal streams and module (flag-absent path unchanged)**; the recorded shop12c cells only | shop13l (late starts) vs shop13c (plain), 3 copies each |
| 7 | The rule | **P = shop13l+AO minus shop13c+AO, deal-paired 95% CI, HELPS / HURTS / NO MEASURED READING, behind an exposure gate (in every shop13l copy at least 25% of training steps are taken in late-started games; the control has none by construction)** [AM1, 14 Nov 15:28 SGT, from smoke episode lengths only: threshold 0.15, see shop13_plan.md section 8]; arm A and Antes 1-4 descriptive | As recommended; expected half-width about 0.31, so NO MEASURED READING is the likely outcome, stated before data |
| 8 | Copies and panel size (Round 10 Q5) | **Keep 3 copies x 300 deals**; 5 copies; a 600-deal panel | Keep (as Rounds 11 Q4 and 13 Q8) |
| 9 | shop14's shape (fixed now so it can launch at once) | **The owner's habits as one test-time shop rule `OH` on top of the agent's own shop and AO**: (a) buy and use a Planet for the most-played hand type when offered and affordable; (b) buy an xMult joker (scaling ones too) when offered and affordable; (c) to make room for (b) on a full board, sell the weakest or a decaying joker (Popcorn, Ice Cream and the like) unless it feeds the board's only Mult source (Bootstraps example); rule fires only when (b) has an xMult joker on offer; primary OH+AO minus AO on the base of shop13's verdict, exposure gate on firings; the Popcorn/Ice Cream ban (HURTS) is not repeated | As recommended; its plan is written and Sol-reviewed in the shop14 thread |

### Round 15 (shop14: the owner's shop habits as test-time rule OH on the shop13c finals), decided by recommendation (14 Nov 2026, about 17:00 SGT; commit 43dee366 09:01Z)

Not sent to the owner as a blocking round (standing instruction of 14 Nov 2026, about 02:35 SGT). Each question took its
recommendation; the owner may overrule at any time. Shape fixed by Round 14 Q9; base fixed by Sol shop13 eval r1 note 7.
Plan: `notes/decisions/rust_port/shop14_plan.md`. Facts: Round 10 Q7 and its follow-up, `rust_port/shop12/owner_play/`,
the engine joker data (`native/third_party/jackdaw/jackdaw/engine/data/centers.json`), shop06's AF post-mortem (the
Popcorn / Ice Cream ban HURT -0.29, mostly by breaking the agent's sell-then-buy swaps), AO's executor
(`scripts/joker_order_rule.py`). Advisor for the round: the built-in advisor tool (Fable).

| # | Question | Options | Recommendation = rule taken |
|---|---|---|---|
| 1 | When OH acts | At any shop decision (overrides the agent mid-visit: shop06's failure mode); **only when the agent itself chooses NextRound in a shop, before AO, then NextRound with no new policy call**; also in packs | At the agent's own NextRound in a `shop` phase, every ante; scripted steps under `RunWrapper.scripted` (AO's executor pattern: not agent steps, the step cap raised per step); then AO; then NextRound. OH never blocks, replaces or interrupts an agent action and never opens packs or rerolls |
| 2 | The xMult list (part b) | AO's main-stage table (28 keys); the shop12 hand list (has bad keys); **every joker that multiplies Mult above x1 at purchase on a plain deck, or scales from x1 through the agent's ordinary play; out: jokers that need enhanced or added cards to leave x1, that destroy jokers, that sit at x1 on a full board, and Legendaries (never in the shop)** | In (19 + 4): Cavendish, Card Sharp, Duo, Trio, Family, Order, Tribe, Seeing Double, Flower Pot, Blackboard, Acrobat, Loyalty Card, Ramen, Photograph, Baron, Ancient Joker, The Idol, Bloodstone, Baseball Card; scaling by ordinary play: Constellation (Planets used), Obelisk (hands other than the most played), Campfire (cards sold), Hit the Road (Jacks discarded). Out: Steel Joker, Glass Joker, Lucky Cat, Vampire, Driver's License, Hologram (need enhanced or added cards), Madness (destroys jokers), Joker Stencil (x1 on a full board), Throwback (needs skipped blinds), Caino, Yorick, Triboulet (Legendary). Keys and starting values from `centers.json`, frozen in the rule's config hash |
| 3 | Which xMult joker when several are offered | Most expensive; **leftmost affordable in the shop row**; by a value model | Leftmost affordable; at most one xMult buy per shop exit |
| 4 | What "weakest" means (part c) | Lowest sell value; AO's score surrogate (ignores chips and money); **first a decaying joker (Popcorn, Ice Cream, Turtle Bean, Seltzer; lowest current value first), else shop C's `Valuation.remove` (the joker whose removal costs least on 32 sampled hands; deterministic per deal, own seeded generator, works on copies, never the live engine)** | As recommended. Never sold: a listed xMult joker (so Ramen, xMult and decaying, is kept), an eternal joker (engine mask), and the joker guarded by Q5 |
| 5 | The "only Mult source" guard, as two testable clauses | **J: never sell the board's only joker that adds or multiplies Mult (AO's +Mult / xMult classes, Bootstraps counted as +Mult). M: if Bootstraps is on the board and is its only Mult source, OH does nothing in that shop (the owner's game 1: the money is that board's Mult)**; one clause; none | J and M as written |
| 6 | Money reserve | Keep $25 for full interest; **no reserve beyond the engine's spendable money ("when affordable", the owner's words); a sell is made only if the buy is then affordable (dollars + sell value >= cost)** | No extra reserve; the sell-then-buy is checked for money and legality before the sale, the buy is re-read from the table and the base mask after it, and a refused buy raises (no half swaps: shop06) |
| 7 | Planets (part a) | **Buy every Planet in the shop row for the most-played hand type (`HandLevels.most_played()`, the run's played counts; shop C's reading) that is affordable after the xMult step, and use it at once (BuyCard then UseConsumable); skip and count when the consumable slots are full**; also from Celestial packs; BuyAndUse (type 22) | As recommended; type 22 only if the smoke shows it legal in the base mask (otherwise the two-step route) |
| 8 | Order inside one firing | Planet first; **xMult first (sell if needed, buy), then Planets with what money is left, then AO** | As recommended |
| 9 | The rule and its gate | **P = OH+AO minus AO on shop13c_s1-s3, deal-paired copies-mean, 95% CI, HELPS / HURTS / NO MEASURED READING, behind a firing-exposure gate: in every copy at least 30 of 300 OH+AO games where OH bought, sold or used anything** | As recommended (Round 12 Q3 convention); firings by component (Planet, xMult buy, sell-then-buy) reported beside it, descriptive. Half-width forecast stated from the smoke's firing rate before the panel (OH can act from the first shop, so games diverge earlier than under AO or LH: wider than shop11's 0.12 is possible) |
| 10 | Controls and pairing | Pair with shop13's recorded AO only; **rerun A and AO in the same panel job and require all 1,800 rows equal to shop13's recorded cells (results.json sha b3a281f4), then pair with the recorded cells; every OH+AO game equal to its AO game up to the first OH change, and games with no change equal throughout**; rerun only | As recommended; a rerun that differs from the record is an INVALID RUN until explained (then pair with the rerun). Arm OH (OH without AO) on arm A is descriptive: OH minus A |

### Round 16 (shop15: OH component ablation on the shop13c finals), decided by recommendation (14 Nov 2026, about 18:15 SGT)

Not sent to the owner as a blocking round (standing instruction of 14 Nov 2026, about 02:35 SGT). Each question took its
recommendation; the owner may overrule at any time. Shape fixed by the shop14 close (Sol eval r1 note 8). Plan:
`notes/decisions/rust_port/shop15_plan.md`. Facts: shop14's readout (OH NO MEASURED READING -0.169 +/- 0.169, upper end
+0.000294, negative in every copy), `scripts/owner_habits_rule.py`, the engine's shared joker rule
(`native/third_party/jackdaw/crates/jackdaw-core/src/joker/mod.rs` `joker_main_shared`: an `x_mult` joker with a `type`
fires when the played hand *contains* that poker hand). Advisor for the round: the built-in advisor tool (Fable).
**Selection after data:** shop14's per-key panel counts have been seen; no list, class or threshold below is taken from
them. Everything is fixed from the rule text, the engine and non-panel deals (900000+).

| # | Question | Options | Recommendation = rule taken |
|---|---|---|---|
| 1 | Which parts of OH to measure | **Four arms, each one part of OH plus AO: PAO (Planets only), XAO (xMult buys from the 23-key list, no sale), FAO (xMult buys that fit the copy's hands, no sale), FSAO (fit xMult with shop14's sale step)**; three arms (no FSAO); the full 2x2x2 | Four arms. FSAO - FAO is the sale step's increment, FAO - XAO the fit condition's, both descriptive |
| 2 | What "fits the hand" means | **The literal reading: a hand-type joker (Duo Pair, Trio Three of a Kind, Family Four of a Kind, Order Straight, Tribe Flush; their `config.type`) fits when the game's `most_played()` hand type contains its trigger hand (containment from the engine's evaluator, checked in a unit test on example hands); every other listed key (suit, rank, face, held-card, unconditional or scaling triggers, which played counts cannot judge) fits by one class rule: all in**; per-key judgment (selection risk); `Valuation.add > 0` (shop C's value test, a different rule) | As recommended. `most_played()` is High Card when nothing was played, so no hand-type joker fits then. The F-vs-X difference is counted on non-panel deals before the panel; if it is small, F - X is stated as uninformative and the rule is not re-engineered |
| 3 | The sale step in FSAO | **shop14's frozen step unchanged (filter, decaying first, else min Valuation.remove, guards J and M, money check, no half swaps), applied to fitting offers only**; a new sale rule | Unchanged (OH config sale block), so FSAO - FAO isolates the sale step |
| 4 | The primary comparisons and multiplicity | **Four primaries, each arm minus AO (recorded shop13 AO after the rerun matches), deal-paired copies-mean; Bonferroni over k = 4: interval 1 - 0.05/4 (z = 2.4977, two-sided); per arm HELPS (gate met, lower end above 0, loophole review clean) / HURTS (upper end below 0) / NO MEASURED READING; unadjusted 95% intervals beside them, descriptive**; one primary arm; Holm | As recommended. An arm that fails its gate still counts in k |
| 5 | Exposure gate | **Each arm, every copy: at least 30 of 300 games in which the arm bought, sold or used anything (Round 12 Q3 convention)**; a gate set from shop14's counts (never) | As recommended; below it in any copy: INADEQUATE EXPOSURE for that arm |
| 6 | Half-width forecasts | AM-style from the 10-deal smoke; **a non-panel calibration run: deals 900000-900099, all three copies, arms AO, PAO, XAO, FAO, FSAO (1,500 games), giving each arm's changed-game count, the F-vs-X count and a forecast half-width, written before the panel** | As recommended; the calibration only sets the forecasts, nothing in the rule |
| 7 | Controls | **Rerun AO (3 cells) and require all its game and blind rows equal to shop13's recorded AO (results.json sha b3a281f4...); prefix identity of each arm against AO; OH and OHAO identities and outputs unchanged by the refactor (smoke check against shop14's smoke)**; rerun A too | As recommended; A is not needed (every arm carries AO) |
| 8 | Descriptive readouts | **FSAO - FAO (sale step), FAO - XAO (fit), each arm minus recorded OHAO, Antes 1-4, wins, components, Baseball Card holding (games and blinds held), candidate-level guard-J exclusions in FSAO**; fewer | As recommended. The arms need not add up to OH's -0.169 (Planets spend what xMult leaves; Constellation scales with Planets) |

### Round 16 follow-up: which xMult jokers the owner picks up (owner, 14 Nov 2026, about 18:48 SGT, in the shop15 thread; recorded 40cddd75 18:49 SGT)
"I actually never take flowerpot, I take baron, if I have a good deck fixing going (either shorter deck) or more king
available in my deck, and a mime with. Baron is a very good run. Lastly, if we are just playing pair/two pair, then take
trio, family and tribe are good mult jokers since trio -> 3 of a kind to trigger, family -> 4 of a kind, tribe -> need to
play flush."
Arrived after the shop15 panel had started (10:47Z) with the design frozen (plan sections 2, 8, 9). Rule taken: the
running pass is not changed (a mid-panel change would break the frozen comparison). The owner's points go to Round 17 as
a candidate "owner-fit" filter for the next pass, fixed from the rule text and non-panel deals:
- Flower Pot: never bought (owner). shop15's fit rule passes it.
- Baron: bought only with deck fixing (a thinner deck or extra Kings) and Mime on the board or likely; the exact test
  (deck size, King count, Mime required or a plus) to be asked.
- Trio / Family / Tribe on a Pair / Two Pair game: read as "they need Three of a Kind / Four of a Kind / a Flush, so they
  do not fire on Pair / Two Pair play". shop15's fit rule already rejects exactly these three when the most-played hand
  is Pair or Two Pair (Duo fits). Reading to be confirmed with the owner.
Answers (owner, 14 Nov 2026, about 18:50 SGT; recorded e6deade0): Q1 (Trio / Family / Tribe on Pair / Two Pair play) and Q2 (Baron's deck
fixing) take the recommendations; Q3: "no mime is not required, before buying baron".
Rules taken for the Round 17 owner-fit filter: (1) on a game whose most-played hand is Pair or Two Pair, Trio, Family and
Tribe do not fit and Duo does (already shop15's rule); (2) Baron fits when the deck is smaller than 52 cards or holds 5
or more Kings; (3) Mime is not required for Baron (at most a plus, not a condition); Flower Pot never fits.

### Round 17 (shop16: the owner-fit xMult buy filter on the shop13c finals), decided by recommendation (14 Nov 2026, about 20:05 SGT)

Not sent to the owner as a blocking round (standing instruction of 14 Nov 2026, about 02:35 SGT). Each question took its
recommendation; the owner may overrule at any time. Shape fixed by the shop15 close (Sol eval r1 note 6) and the owner's
Round 16 follow-up answers. Plan: `notes/decisions/rust_port/shop16_plan.md`. Facts: `scripts/owner_habits_rule.py`
(variants, `fits`, `CONTAINS`), the engine's Baron (`native/third_party/jackdaw/crates/jackdaw-core/src/joker/batch_c.rs`
`baron`: X per held card with `get_id() == 13`) and `Card::get_id` (`card.rs`: None for a Stone card), shop15's
non-panel calibration (`shop15/build/calibration.txt`). Advisor for the round: the built-in advisor tool (Fable).
**Selection after data:** shop14's and shop15's panel results (per arm and per key, Obelisk included) have been seen.
No key, threshold or arm choice below rests on them: the filter is the owner's words; the arm choice rests on the
non-panel calibration and on what this pass tests.

| # | Question | Options | Recommendation = rule taken |
|---|---|---|---|
| 1 | The owner-fit filter (variant "O") | **shop15's fit rule (Duo/Trio/Family/Order/Tribe fit only if `most_played()` contains their trigger: on Pair / Two Pair games Duo fits, Trio/Family/Tribe do not) plus: Flower Pot never fits; Baron fits only when the run holds fewer than 52 playing cards or at least 5 Kings; Mime not required; every other listed key fits** | As recommended (owner, Round 16 follow-up). Obelisk stays on the list: the owner said track it for a few passes, fix later |
| 2 | How the deck is counted for Baron | Cards in the draw pile only; **every playing card the run holds at the shop snapshot (all card areas that hold playing cards; pinned: 52 cards and 4 Kings at a fresh Red Deck game's first shop exit); a King = a card whose engine `get_id()` is 13 (a Stone card is not a King, as for Baron itself)**; nominal rank only | As recommended. If the snapshot cannot give the full count (the test fails), the build stops and the rule is re-asked, not guessed |
| 3 | Which arms | **One new arm OSAO = owner-fit xMult buys with shop14's sale step unchanged, no Planets, then AO**; plus a no-sale arm OAO; plus a Planets arm | OSAO only. Reasons from non-panel data and the question: without the sale step the xMult arms changed 11-18 of 100 calibration games (FS 53-63; shop15 AM1), and a no-sale owner-fit arm is nearly shop15's FAO; Planets are unchanged from shop14 and are not what this pass tests |
| 4 | The sale step | **shop14's frozen step unchanged (filter, decaying first, else min Valuation.remove, guards J and M, money check, no half swaps), on owner-fit offers only; Flower Pot stays on the protected xMult list (a Flower Pot already held is not sold by the rule)** | As recommended, so OSAO - FSAO is a pure buy-filter difference |
| 5 | Primary and multiplicity | **One primary P = OSAO minus AO (shop13's recorded AO after the rerun matches), deal-paired copies-mean over 300 deals, 95% interval (z 1.96, k = 1); HELPS (gate met, lower end above 0, loophole review clean) / HURTS (upper end below 0) / NO MEASURED READING**; two primaries with Bonferroni | As recommended |
| 6 | Exposure gate | **Every copy: at least 30 of 300 games in which OSAO bought, sold or used anything** | As recommended (Round 12 Q3 convention); below: INADEQUATE EXPOSURE |
| 7 | Forecast and calibration | **Non-panel calibration on deals 900000-900099, 3 copies, arms AO, FSAO, OSAO (900 games): changed games, the games whose rule traces differ between OSAO and FSAO, OSAO's paired sd and the 95% forecast half-width, written as AM1 before the panel**; forecast from shop15's panel sd (seen data) | As recommended. Stated before any data: O differs from FS only on Flower Pot and Baron, Baron's condition is rare on Red Deck, so OSAO is expected near shop15's FSAO and NO MEASURED READING is the likely outcome; if the O-vs-FS trace count is small, OSAO - FSAO is stated as uninformative before the panel and the rule is not changed |
| 8 | Controls | **AO rerun (3 cells) equal to shop13's recorded AO row for row (sha b3a281f4...); prefix identity of OSAO against AO; OSAO equal to shop15's recorded FSAO (results sha 74c7510a...) on every game with no owner-only rejection, and up to the first one otherwise; refactor smoke: OH/OHAO equal shop14's smoke, PAO/XAO/FAO/FSAO equal shop15's smoke** | As recommended. A new counter (owner-only rejections) belongs to variant O alone, so the shop15 variants' configs and row fields stay byte-identical |
| 9 | Descriptive readouts | **OSAO - FSAO (recorded), OSAO - OHAO (recorded), Antes 1-4, wins, components (buys by key, sales by how), owner-only rejections by key (Flower Pot, Baron), Baron's deck test (fit / not fit counts), the Obelisk tracking line built into the readout (games holding per copy, top-hand rate vs same antes without, lead >= 6 / >= 10 by Antes 1-5 / 6+, board xMult), reproducing shop15's `obelisk_tracking.txt` on the recorded AO and FSAO folders before it is trusted** | As recommended |
| 10 | What a result means | **Exploratory on a reused panel: a HELPS needs fresh deals or copies before it counts as confirmed; HURTS gets a post-mortem; NO MEASURED READING goes to Round 18 with the component counts** | As recommended |

### Round 18 (shop17: LH v2 hand-play headroom on the shop13c finals), decided by recommendation (14 Nov 2026, about 21:40 SGT)

Not sent to the owner as a blocking round (standing instruction of 14 Nov 2026, about 02:35 SGT). Each question took its
recommendation; the owner may overrule at any time. Facts: `rust_port/shop17/facts/diagnosis.md` and `diagnosis.txt`
(non-panel deals 900000-900399, arms AO and OSAO, 3 copies, 1,200 games per arm; `scripts/shop17_diagnose.py`).
Advisor for the round: the built-in advisor tool (Fable). **Selection after data:** panel deals 100000-100299 have been
seen by shop11 (LH2AO) and shop14-16; nothing below is tuned on them. Deals 900000-900399 are now spent as exploratory;
deals 910000+ are unseen and reserved for confirmation.

Facts that frame the round (non-panel, descriptive):
- 76% of AO games end at Ante 5 or later or are won (908 of 1,200); 807 of 1,177 losses are at a Boss (Ante 5 Boss 22%,
  Ante 6 Boss 15%, Ante 4 Boss 12%); the lost blind reaches a median 0.76 of its target; 51% of losses end with a discard
  unused; The Needle and The Wall lose 2.5x and 2.0x as often as the ante's base rate.
- OSAO minus AO on these 400 deals: -0.177 +/- 0.125 (CI -0.302 to -0.052; unplanned, exploratory; compatible with the
  panel's -0.046 +/- 0.140). A rule buy into a free slot leaves next-blind score equal to AO's (median log ratio 0.000 at
  +1/+2/+3 blinds) and still ends -0.30 blinds; the agent sells 30% of rule-bought jokers within one blind against 4% of
  its own buys; OSAO carries $5 less at the next three shops.
- Money: the agent's median dollars at shop entry climb $48 (Ante 4), $70, $91, $108, $134 (Ante 8), far above the $25
  interest cap; net spend about $5 per visit, mostly one reroll.
- The only HELPS in the line is shop11's LH2AO - AO +0.420 +/- 0.122 on the older shop10v copies (panel); shop13c + AO
  (14.62 / 14.82 / 14.66) already sits at shop10v's LH2AO level (14.77 / 14.57 / 14.79), so whether lookahead hand play
  still adds on the current finals is open.

| # | Question | Options | Recommendation = rule taken |
|---|---|---|---|
| 1 | What shop17 tests | Another shop rule (sale valuation, money spend-down); a training-side teacher now; **the headroom of hand play on the current finals: LH v2 + AO (frozen as shop11 ran it) on shop13c_s1-s3, no training**; Obelisk work | Hand-play headroom. The sale valuation is out (the deal outcome is about -0.3 blinds whatever the first rule action was, including a free-slot buy with no sale); training with the shop rule in the loop is out (free-slot buys add no next-blind score; the training lane takes `--shop none\|C` only); a teacher pass is only worth building if the scripted player still has headroom above the minimum a trained pass can read (Q4) |
| 2 | Deals | Panel only; fresh deals only; **the panel as usual (labelled exploratory: LH's gain was first read on these deals), plus a pre-registered confirmation on 300 fresh deals 910000-910299 (arms LH2AO and AO, same rule), run only if the panel reads HELPS** | As recommended. 300 fresh deals rather than 1,000: an effect near +0.4 reads at about +/-0.12, and an LH game costs about 45-54 s (shop11: 1,800 LH games in 3.3 h at W=12) |
| 3 | Primary and gate | **P = LH2AO minus AO (shop13's recorded AO after the rerun matches), deal-paired copies-mean over 300 deals, 95% (k = 1); HELPS (gate met, lower end above 0, loophole review clean) / HURTS (upper end below 0) / NO MEASURED READING; exposure gate: every copy at least 30 of 300 games in which LH changed a choice** | As recommended (Round 10 Q1 and Round 12 Q3 conventions). Forecast half-width from a non-panel calibration on 900400-900499 (100 deals x 3 copies, arms LH2AO and AO), written before the panel; shop11's 0.122 is seen-panel context only |
| 4 | What the result decides (fixed before data) | **If the panel reads HELPS with a lower end at or above 0.17 and the fresh-deal confirmation's lower end is above 0, the next pass is a stronger hand-play teacher evaluated on a large fresh block (about 1,000 unseen deals, where a trained comparison reads to about +/-0.17); otherwise hand-play teaching is set aside and Round 19 turns to the late-game money (Q7)** | As recommended. 0.17 = the half-width a trained 3-copy comparison is expected to read on 1,000 deals (shop12/13 read +/-0.31-0.33 on 300) |
| 5 | Controls | **AO rerun equal to shop13's record row for row (results sha b3a281f4...); LH2AO equal to AO through Ante 4 on every deal; LH config identical to shop11's (pinned hash); start models' sha256 pinned; minimum tests and one smoke** | As recommended. No `native/` or observation change, so no clean-clone regression |
| 6 | Obelisk fix (standing owner item, unchanged since shop15) | An Obelisk lead input (observation change, retraining); teacher scenarios of Obelisk games; an Obelisk buy filter; **no Obelisk-specific build now, tracking line kept** | No build now: on 1,200 non-panel AO games 3 hold Obelisk (36 under OSAO), so no Obelisk-specific change can move the headline; the tracking line stays in every readout; reopened if a pass raises Obelisk holding (for example a shop rule that keeps it) |
| 7 | OSAO and the late money | Promote OSAO; confirm OSAO on fresh deals; **OSAO not promoted, no confirmation (no gain to confirm); the money climb recorded as a finding for the owner and the leading candidate for Round 19** | As recommended |
| 8 | Recorded, not run now | **shop13l vs shop13c (late-game training starts) is an unread trained comparison (wins 21 vs 8 of 900, descriptive); if its finals remain, it can be read later on a large fresh block** | Recorded as a candidate |

### Round 19 (shop18: a hand-play teacher with targets the network can see, on the shop13c finals), decided by recommendation (15 Nov 2026, about 07:15 SGT)

Not sent to the owner as a blocking round (standing instruction of 14 Nov 2026, about 02:35 SGT). Each question took its
recommendation; the owner may overrule at any time. Facts: `rust_port/shop18/facts/facts.md` (sections 1-5; non-panel
deals 930000-930149 and 931000-931049; shop12's training-only labels). Plan: `notes/decisions/rust_port/shop18_plan.md`.
Advisor for the round: the built-in advisor tool (Fable). **Selection after data:** panel deals 100000-100299,
900000-900499, 910000-910299 and the facts deals have been seen; nothing below is tuned on them. The evaluation block
920000-921999 has never been played.

Facts that frame the round:
- On fresh deals LH2AO - AO +0.402 +/- 0.167; LHK (LH's play slot and play-or-discard choice, the network's own discard)
  - AO +0.233 +/- 0.167 (per copy 24-95% of the gain); LH's discard targets +0.169 +/- 0.110 on top.
- shop12's teacher raised agreement where its loss asked (forced play slots 0.447 -> 0.620; play-or-discard on discard
  labels 0.408 -> 0.672), not on plays the menu does not score (23% of LH's plays; about 1% copied) nor on searched plays;
  it chose a discard more often also where LH plays (play-or-discard agreement there 0.881 -> 0.737). Held-out
  agreement levelled at 0.60-0.63 by update ~80 of 391, train and held-out close: strength was not the limit.
- LH's exact discard slot is one of the about 3.5 legal discard slots (of about 200) with a nonzero ratio input in 92% of
  its labels, the highest one half the time; students pick it 14-24% of the time. shop12's loss never asked for it.
- 16-19% of LH's discard labels have another discard at the same best value (an arbitrary pick among them).
- Student-visited and LH-visited states look alike (own-state agreement 0.607 vs 0.626 held out; 50 deals per model).

| # | Question | Options | Recommendation = rule taken |
|---|---|---|---|
| 1 | What shop18 tests | A stronger shop12 teacher (more labels or weight: no, agreement plateaued); an observation change for discard targets (no: the target is already visible); the late-game money (fallback); **teacher v2: shop12's auxiliary imitation step with targets the network can see: a play label asks for LH's exact slot when that slot is menu-scored, else play-or-discard only; a discard label asks for LH's exact slot when the slot has a nonzero ratio and no other discard ties LH's best value, else play-or-discard only** | Teacher v2. Never a reward term; PPO keeps training; the reward is unchanged |
| 2 | Before the labels are recorded | **An imitation-only probe (no games, minutes): copies of shop13c_sK fine-tuned with the v2 loss alone on shop12's existing labels; held-out exact-discard agreement and play-or-discard agreement on LH's plays. If exact-discard agreement rises less than +0.05 in any copy, the pass stops before labels and Round 20 turns to the money; the probe also sets the gate's numbers (Q7) before any training** | As recommended |
| 3 | Labels | LH2AO games (shop12's route); **shadow LH on each copy's own AO games (arm AOS, built in the facts stage), deals 94K000-94K599 (K = copy; 600 per copy, about 1.3 h per copy at W=9), deal % 10 == 9 held out**; both | Shadow labels, chosen at equal cost (not for a state mismatch, which the facts did not find). The result belongs to the package "v2 targets on the student's own states" |
| 4 | Strength | **shop12's: weight 1.0, one step of 256 labels after every PPO update, PPO optimizer and clip; the smoke's KL check kept** | As recommended (plateau by update ~80) |
| 5 | Comparison and copies | **shop18t_sK (teacher) vs shop18c_sK (plain +1M continuation) from the shop13c_sK finals, same seed, flags, deal streams and module; 3 copies; plus a second plain continuation shop18d_sK (continuation seed changed) as a descriptive no-teacher reference for between-run spread** | As recommended; shop18d costs one training wave and its evaluation cells |
| 6 | Evaluation | **Primary block: fresh deals 920000-921999 (2,000 deals; extended from 920000-920999 before any game, logged), arm AO, 3 copies; the panel 100000-100299 with arms A and AO for the record (descriptive)** | As recommended. AO cost about 4 s per game at W=9: 18,000 fresh games about 2.3 h |
| 7 | Rule | **P = shop18t+AO minus shop18c+AO on 920000-921999, deal-paired copies-mean, 95% (k = 1). HELPS: gate met, lower end above 0, all three per-copy differences above 0, loophole review clean; HURTS: upper end below 0; else NO MEASURED READING. Forecast half-width about 0.12 (shop12's 0.31 at 300 deals scaled); across-copy spread and shop18d - shop18c printed beside it. Gate (components, every copy, held-out shadow labels): exact-discard agreement up at least the probe-set threshold over shop18c, play-or-discard agreement on LH-play labels down no more than 0.05** | As recommended. The interval is deal uncertainty for these three trained pairs; copy-to-copy spread is not in it, hence the per-copy condition |
| 8 | What the result decides (fixed before data) | **Meaningful effect +0.15 (40% of LH's +0.38 headroom). HELPS: shop18t becomes the base and the next pass extends the teacher (DAgger round 2 or more labels). Upper end below +0.15 (whatever the verdict): hand-play teaching of this form is set aside and Round 20 turns to the late-game money. Otherwise (NO MEASURED READING with upper end at or above +0.15): one more teacher round is allowed only with a new reason** | As recommended |
| 9 | Late-start banks | In the teacher arm only (confounded); in both arms; **neither (shop13's late starts read +0.084 +/- 0.333)** | Neither |
| 10 | Obelisk (standing owner item) | **No build; the tracking line in every readout (shop16_check's code)**; a build | As recommended (no pass has raised Obelisk holding: 0 of 900 confirmation games) |

Round 19 amendment AM1 (15 Nov 2026, 07:24:55 SGT, commit 438294a1, corrected from "about 07:40" (Sol result r1); after the imitation-only probe, before labels or training;
`rust_port/shop18_plan.md` section 9): Q7's gate is the exact-discard component only (every copy shop18t - shop18c >=
G = 0.05 from the probe); play-or-discard agreement on LH-play labels becomes a predeclared descriptive readout
(forecast -0.03 to -0.10; shop12 measured -0.049 pooled), since the probe showed it falls whenever discards are taught
and its cost is what the blinds measure. Probe: v2 exact-discard gain +0.22 in every copy (stop rule PASS).

### Round 20 (shop19: noise or training-deal stream, then the late money), decided by recommendation (15 Nov 2026, 15:04 SGT, commit d9adac71)

Not sent to the owner as a blocking round (standing instruction of 14 Nov 2026, about 02:35 SGT). Each question took its
recommendation; the owner may overrule at any time. Facts: `rust_port/shop19/facts/stream.md` (a); `money.md` (b, on
unseen non-panel deals 932000-932299; Q7 is decided only after its counts are checked). Plan:
`notes/decisions/rust_port/shop19_plan.md`. Advisor for the round: the built-in advisor tool (Fable). **Selection after
data:** every block played so far is seen (plan section 8); 950000-950999 has never been played.

Facts that frame the round:
- `--seed` sets both the PPO randomness and the training-deal prefix `TRAIN{seed}x`, with the deal counter from 0 in every
  continuation; lineage K used seed K from shop02 to shop13c, so seed-K continuations replay deals trained on in at least
  five earlier continuations. shop18d (seed K+10) changed both. [Corrected 15 Nov 2026 after Sol plan r1: on a warm
  start the PPO seed stays the parent's saved one, so shop18d changed the training deals only; shop19 added `--reseed`.]
- shop18d - shop18c per copy +0.312 / +0.544 / -0.101 (sd 0.327) and shop18t - shop18c -0.314 / +0.385 / +0.120 (sd 0.353),
  against about 0.105 from deal noise alone: one continuation's mean moves about 0.22 around its recipe's mean. At the copy
  level shop18d - shop18c is t = 1.33 on 2 df.

| # | Question | Options | Recommendation = rule taken |
|---|---|---|---|
| 1 | What shop19 tests first | The late-money rule first; another teacher round (no new mechanism); **the noise-vs-stream study: plain +1M continuations from the shop13c finals crossing the training-deal stream (replayed `TRAIN{K}x` vs fresh) with new PPO seeds** | The study (shop18's recommendation). One trainer flag `--deal-seed` (absent = unchanged) separates the stream from the PPO seed |
| 2 | Copies and the unit | 3 copies per stream reusing shop18c/d; **3 new copies per (lineage, stream) = 18 new lanes, the training copy as the unit, lineage as a fixed block; shop18c/d descriptive only (they selected the question)**; 5 per cell | As recommended (built-in advisor: reusing shop18c/d would pull the estimate toward FRESH HELPS). Six waves, about 2.1 h |
| 3 | Power / budget statement | **Written before data: forecast half-width about 0.25 on the stream effect, NO MEASURED READING likely; the training-copy sd (12 df) is what reads, with the copies-per-arm budget for +0.15 at 80% power** | As recommended |
| 4 | Evaluation block | Panel only; **never-played 950000-950999 (1,000 deals), arm AO, 24 agents (18 new + shop18c/d); panel A/AO for the 18 new copies, descriptive** | As recommended. At copy level 1,000 deals is enough: the deal part (about 0.10) is small beside training spread (about 0.22) |
| 5 | Rule | **S = mean(F) - mean(R), lineage-blocked, pooled within-cell SE, t(12) 95%: FRESH HELPS / REPLAY HELPS / NO MEASURED READING; N = training-copy sd with chi-square CI, R and F separately; stopped copies never replaced, recovered F copies flagged** | As recommended (plan sections 3, 6) |
| 6 | What it decides | **FRESH HELPS: fresh deals become the default for continuations; NO MEASURED READING: fresh deals as a convention, no claim; and whatever S reads, sigma_train's CI lower end >= 0.10 sends the next passes to fixed-checkpoint or large-effect tests with the budget line's copy counts** | As recommended (plan section 4) |
| 7 | The late money | **Decided after facts (b): a fixed-checkpoint test-time rule on the shop13c finals only if the facts show a spend that stays useful; else recorded as a finding** | **Decided 15 Nov 2026 15:47 SGT, commit 1802554d (facts (b) `money.md`, counts checked against `out/money.txt`; built-in advisor): gate met for vouchers only.** The agent redeemed 0 vouchers at about 6,000 Ante 4+ visits though one was affordable from money above the $25 cap at 88-92% per copy and legal 100%; RedeemVoucher is selectable in training (shop18c_s1 log: about 0.01% of actions), so this is the learned policy, not a mask gap. A voucher needs no joker slot and stays. shop19 adds one fixed-checkpoint arm AOV (AO + redeem a whitelisted voucher when money - price >= $25) vs AO on shop13c_s1-3, on a never-played block (970000-970999), played after the stream pipeline; whitelist fixed from code (ante-changing and input-changing vouchers excluded) before any game; rule, forecast and exposure gate frozen as plan amendment AM1, named for Sol at the result review. Celestial packs and Planets: not bundled (one spend per arm); the most-played Planet changes only about 75 of 900 games. Late jokers: the agent keeps 79% of its own late buys; no joker rule |
| 8 | Obelisk (standing owner item) | **No build; the tracking line in every readout**; a build | As recommended (no exposure change: 38-43 of 6,000 fresh AO games hold it in shop18) |

### Round 21 (shop20: LH v2 from Ante 4 against LH2AO on the shop13c finals), decided by recommendation (16 Nov 2026, about 02:20 SGT)

Not sent to the owner as a blocking round (standing instruction of 14 Nov 2026, about 02:35 SGT). Each question took its
recommendation; the owner may overrule at any time. Facts: `rust_port/shop20/facts/facts.md` (A1-A4, B1-B3, C; new
games on unseen deals 933000-933149, now spent). Plan: `notes/decisions/rust_port/shop20_plan.md`. Advisor for the
round: the built-in advisor tool (Fable). **Selection after data:** 933000-933149 chose the question; the primary block
951000-951799 has never been played.

Facts that frame the round:
- Search budget at Ante 5+ adds little: draws 4 vs 8 +0.067 +/- 0.161; a player peeking at the real draws adds
  +0.167 +/- 0.141 (depth 2) and +0.244 +/- 0.152 (depth 3) over LH2AO; in 43-55% of the peek arms' lost blinds no
  winning line existed within the search. LH's preview of a clearing play falls short in 2-4% of cases.
- LH does not lower the share of losses that end with a discard unused (0.53-0.60 vs AO 0.55-0.58); under peek, most
  of them are blinds with no winning line, where LH's rule plays.
- LH at Ante 4 only: Ante 4 Boss 20 saved, 7 reverse (paired); forecast for LH from Ante 4 through 8 against LH2AO about
  +0.23, range +0.13 to +0.33 (facts C).
- The training route is affordable but has no mechanism: 15 copies per arm (shop19's s = 0.144) is about 10 waves
  (3.5 h) plus about 3.6 h of AO games; the teacher did not transfer LH's play twice (shop12, shop18).

| # | Question | Options | Recommendation = rule taken |
|---|---|---|---|
| 1 | What shop20 tests | A larger LH search budget at Ante 5+ (no: under +0.25 even with peeking); a trained board change (no mechanism yet); a cheaper LH (draws 4; a cost change, not a gain); **LH v2 from Ante 4 (arm `LH2AOa4`) against LH2AO, fixed checkpoints** | LH from Ante 4: the largest change the facts support at fixed checkpoints. Its point forecast (+0.23) is under the +0.3 bar, and the plan says so |
| 2 | Copies and unit | **The three shop13c finals, fixed; the unit is the deal (copies-mean per deal)**; new training copies | As recommended: a test-time change has no training-copy spread |
| 3 | Block | **Never-played 951000-951799 (800 deals), both arms, all copies: 4,800 games, about 8.7 h at W=12**; 500 deals (5.4 h); 1,000 deals (10.8 h) | 800 deals: about 79% power at the forecast's low end (+0.13) (first written 75%; corrected after Sol plan r1), forecast half-width 0.092 (a variance proxy) |
| 4 | Rule (fixed before data) | **P = LH2AOa4 - LH2AO, deal-paired copies-mean, 95%; HELPS (lower end > 0, validity, exposure, loophole review) / HURTS (upper end < 0) / NO MEASURED READING; exposure gate: LH changes an Ante 4 choice in at least 100 of 800 games per copy** | As recommended |
| 5 | What it decides | **HELPS: LH2AOa4 becomes the reference hand player for the fixed agents. Upper end below +0.15: earlier-ante LH set aside, and hand play at fixed checkpoints is treated as exhausted as a large-effect lever. Either way shop21 is chosen with the board-strength facts** | As recommended, **narrowed after Sol plan r1 (plan section 9.1)**: an upper end below +0.15 bounds this Ante 4 extension on these three finals only; further earlier-ante work is deprioritized and shop21 moves to board strength as a resource decision, with no claim that other hand-play mechanisms are exhausted. Failed validity / identity / pins / loophole gates issue no verdict or route |
| 6 | Board strength (the larger limiter) | **Facts beside the run from existing AO records (what separates boards that reach Ante 7+ from those that die at Ante 5-6), read-only, no games; for shop21**; a trained change now | As recommended |
| 7 | Controls | **Prefix identity (equal to LH2AO before the first Ante 4 decision); LH2AO config hash as shop17's; models pinned; minimum tests; one smoke on 976000-976009**; clean-clone regression | As recommended: no `native/` or observation change, so no clean-clone regression |
| 8 | Obelisk (standing owner item) | **No build; the tracking line in every readout**; a build | As recommended (no exposure change) |

## Owner instructions, 16 Nov 2026 (about 17:30 SGT, Mac thread, after the Linux box became unreachable)

- The MacBook is now the only machine; shop21 restarts on it.
- Code moves only through GitHub (pull and push); no git bundles between machines. Supersedes owner rule 9 (port
  branch not pushed) and "push only when asked" for `jackdaw-rust-upgrade`.
- No cleanup of `~/jru` for now: scratch copies and bundles stay.

### Round 22 (shop21: score-checked full-board replacement at shop exit, fixed checkpoints), decided by recommendation (16 Nov 2026, about 17:45 SGT, Mac thread)

Not sent to the owner as a blocking round (standing instruction of 14 Nov 2026, about 02:35 SGT). Each question took its
recommendation; the owner may overrule at any time. Inputs: shop20 result (LH2AOa4 - LH2AO +0.160 +/- 0.077, HELPS;
LH2AOa4 is the reference hand player), `rust_port/shop20/board_facts.md`, Sol's next-pass view in
`rust_port/advisor/shop20_eval_sol_r1.md`. Note: the recorded games keep shop actions only, not the offers seen
(`events.csv`, `visits.csv`), so replacement opportunities cannot be counted from records; the diagnostic counts them.

| # | Question | Options | Recommendation = rule taken |
|---|---|---|---|
| 1 | What shop21 tests | **A score-checked full-board sell-then-buy replacement at the agent's NextRound in Antes 4-6 (at most one pair per visit, whole-board chips and Mult with cash after the trade, frozen margin), fixed shop13c finals**; another reroll / xMult / Planet rule (poorly motivated: board facts, seven arms at or below zero); training (15 copies per arm for +0.15, no mechanism yet) | Sol's candidate: the one change the board facts motivate that no earlier arm tested |
| 2 | Order | **Spec frozen first (estimator, margin, tie-break, exclusions); then a capped AO diagnostic on 150 fresh deals, three copies, both arms (opportunities, completed swaps, retention, runtime; no verdict); stop if exposure is negligible, the evaluator cannot score the boards, or upgrades are undone; else a confirmation with LH2AOa4 in both arms on new deals, sized from the diagnostic's variance** | As recommended |
| 3 | Diagnostic block | **933150-933299 (unseen), reserved now** | As recommended |
| 4 | Training | **None in shop21** | As recommended |
| 5 | Obelisk (standing owner item) | **No build; the tracking line in every readout** | As recommended |

Round 22 spec questions (shop21 plan draft section 10), decided by recommendation (16 Nov 2026, about 18:30 SGT; owner
may overrule before the freeze):

| # | Question | Rule taken |
|---|---|---|
| 6 | Margin | Relative whole-board gain >= 0.15 and a one-sided 99% paired lower bound > 0, with the $25 cash floor |
| 7 | Samples | 32 public-hand samples; changed only by re-freezing, never after blinds are seen |
| 8 | Estimator | One best hand per sample at round start, with key classes; a richer estimator only as a new spec |
| 9 | Board order | Scored in AO's order (AO runs right after) |
| 10 | Never-sell set | Growing jokers, Bull and Bootstraps are never sold in the first test; Stage A counts the trades this blocks |
| 11 | Cash floor | $25 after the trade |
| 12 | Free slot | No buy into a free slot (not a replacement) |
| 13 | Stage A stop rule 4 | Added: the bought board's next-blind best hand beats the control's in >= 55% of >= 30 untied games |

Round 22 clarifications after Sol plan review r1 (16 Nov 2026, about 19:30 SGT; spec details within the rules above,
by recommendation; owner may overrule before the freeze; plan section 12):
- Q6: the 99% bound is a fixed sampling guard (normal approximation), not family-wide protection across pairs.
- Q8: the estimator reads public card fields only (scrubbed pool, public-key order) and scores each replacement from
  the engine's state after a throwaway sale and buy (sale side effects such as Campfire's growth, hand size, odds,
  cash), never from passive arithmetic.
- Q10: Blueprint and Brainstorm are also never sold (their sale forwards to the copied joker: Diet Cola, Luchador);
  Stage A counts the candidates the classes reject, not how many would have passed.
- New fail-closed exclusions, logged and not counted as failures: a held Negative joker (its sale frees no slot), Stone
  preview suppression (a Stone owned with Vampire or Midas Mask), a face-down joker.
- Q13: rule 4 compares only next blinds with the same blind_index in both arms (skips can differ after a swap), at
  least 30 matched untied pairs, under 55% (strict) stops; it is a resource gate, not proof R is no better than a coin.
- Gate order: invalid evidence first (no reading, no Stage B), then stop rules / exposure, then the CI.

## Round 23 (shop22, 18 Nov 2026): ANSWERED (owner, about 02:45 SGT 18 Nov, shop22 Linux thread)

Inputs: `rust_port/shop22/facts/facts.md` (F1-F5), plan draft `rust_port/shop22_plan.md`. Answers recorded here with
the rule taken from each.

| # | Question | Options | Recommendation |
|---|---|---|---|
| 1 | What "boss-aware" means | **(a) R's one-hand score with the coming boss's first-play rules, R's neutral hands, discards and joker state unchanged (not a full boss-round simulation; corrected after Sol r1: 13 bosses can change it, e.g. Flint, Psychic, suit and face debuffs, Pillar, Manacle, Arm, Hook, Ox, Tooth; about a third of Ante 5-6 boss losses)**; (b) a clear-the-target objective that also sees Water, Needle, Wall (new estimator, its own design step, about a day more) | (a): one change to R, cheap, Stage A stops it early if exposure is low |
| 2 | Is the upcoming boss public in the shop (Run Info)? | yes / no | Yes; the engine rolls it at cash-out, as the game does |
| 3 | Which blind each exit scores | **(a) the ante's boss at every exit**; (b) only at the exit right before the boss, neutral elsewhere; (c) a pair must pass on both | (a): equals R exactly for the 10 bosses with no round-start one-hand effect |
| 4 | Effect bar and exposure gate | **+0.15 blinds; 10% of games with a divergent decision** | Keep shop21's |
| 5 | Linux job copy (ext4, no clones) | **`git worktree add --detach jobs/shop22/run <sha>`**; a full file copy | Worktree: shares .git, removed at close-out |
| 6 | Stage B split | **Mac s1+s2 (W=12), Linux s3 (W=8); rebalanced before launch from the identity check's timings** | As the owner proposed |

Owner answers (18 Nov 2026, about 02:45 SGT): "I approve all the other designs." Q1-Q5 and Q7 as recommended
(Q1 a, Q2 yes, Q3 a, Q4 keep, Q5 worktree, Q7 plan approved for freeze). **Q6 replaced:** the owner takes the MacBook
away; no training and no evaluation on the Mac, even on AC power; everything runs on the Linux box for now (plan
section 6). Also: no training now (shop22 has none).

## shop22 close-out decisions (18 Nov 2026, about 12:25 SGT): ANSWERED "yes to all recommendations"

| # | Question | Rule taken |
|---|---|---|
| 1 | Close shop22 as STOPPED (Stage A exposure stop, 24 of 450 games diverged) | Closed STOPPED, no verdict, as the frozen plan says; no post-hoc rule change, no Stage B |
| 2 | Next experiment (Round 24) | A no-games facts stage on shop21's saved records for a clear-the-target scorer (chance to beat the boss target with the round's hands and discards; sees Water, Needle, Wall); its own questions round and plan |
| 3 | Close-out storage | Approved: compress the raw results (stageA_games_A_961100, smoke_games_A/B_961000) and move them to archive/shop22/ with the logs; second copy on the Mac's ~/balatro_backup/from_linux/shop22/; remove the job copies jobs/shop22/{build,run,writeup} and the merged branches shop22-build, shop22-writeup |

Owner also (18 Nov, about 12:20 SGT): the MacBook is available for training and evaluation until 18:00 SGT today.
