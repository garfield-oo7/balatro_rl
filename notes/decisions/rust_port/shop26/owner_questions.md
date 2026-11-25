# shop26 (Round 26): questions for the owner and the answers

Planning thread. Times in SGT. One row per question; the answer and the rule taken from it.

## Before Round 26's question round (19 Nov 2026)

| # | Question | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|
| 0a | What form joker order takes in training (asked by the training review, 19 Nov) | (a) AO as a free automatic reorder at each shop exit in training; (b) learned swaps with a cap, no step cost, no undo of the last swap | (a), with (b) as the follow-up | (a) (19 Nov; `notes/research/training_review_2026-11-19/owner_decision_joker_order.md`) | AO runs inside training as a scripted step; never a reward term |
| 0b | The owner, after the copy-joker facts (about 14:05 SGT): "how can we prioritize buying good jokers like a blueprint which are very necessary sometimes to win games ... re-ordering jokers was so important to begin from because that is a fundamental part of the game". Then: ask the advisor what it would do and to review everything; "I think this has been a big mistake" | - | - | - | Built-in advisor consulted (`rust_port/advisor/shop26_builtin_advisor_2026-11-19.md`); post-mortem goes into the plan |
| 0c | Should shop26's goal widen from "reorder jokers in training" to "get the agent to learn what copy jokers are worth, buying included"? | A. Yes: the reorder in training stays as one part; the plan is redesigned around buying and comes back after the buy-probability measurement. B. No: keep shop26 as the reorder alone | A | **A: "yes do this, this is the main priority now"** (19 Nov, about 14:20 SGT) | shop26's goal is that the agent learns the value of copy jokers (buying, keeping and order). AO in training is one component. No reward terms. This is the project's main priority |
| 0d | Owner instruction (19 Nov, about 14:22 SGT): the BalatroLLM repository and luna-notes hold games the owner played himself and what that project learned from them. Ask for a detailed audit there, "use 5.2 on a high setting", in a council with GPT-6.2-Sol at high, and bring how the owner plays into the training here | - | - | Instruction | Council of two independent audits, read-only in `~/personal_projects/balatrollm` and `luna-notes`: Claude Fable 5.2 (high) and GPT-6.2-Sol (high, priority). Reports `rust_port/shop26/owner_play/audit_{fable,sol}_r1.md`. The Fable 5.2 child is an exception to the standing no-Fable-sub-agent rule, made on the owner's explicit instruction for this audit only. Proposals enter the plan as features, teachers or scripted steps, never reward terms |
| 0e | Owner, unprompted (19 Nov, about 14:30 SGT), on Sol's note that his five recorded games show Brainstorm but no Blueprint buy | - | - | "Because I didn't get Blueprint in the game. If I get a Blueprint, I always buy it." With an xMult joker held, copying it "effectively squares your multiplier". For copying a multiplier joker he prefers Blueprint to Brainstorm (the dictated sentence was garbled; this is the planning thread's reading, to be confirmed in the question round): Brainstorm copies the leftmost joker, so the xMult joker must sit on the left and multiplies before the flat +Mult jokers are added; with Blueprint both can sit at the right end, after every +Mult | The absence of a Blueprint buy in the footage is no evidence about his preference: Blueprint was not offered. Owner rule for teachers and baselines (never a reward term): Blueprint offered and affordable is a buy, most of all with an xMult joker held, placed immediately left of that joker with both at the right end. AO's score S already ranks these orders exactly (`joker_order_rule.py` `copy_target`, `surrogate`). Open details for the question round: what he sells at a full board, and whether "always" holds with no +Mult or xMult joker to copy |
| 0f | Owner, follow-up (19 Nov, about 14:32 SGT) | - | - | "If I don't have any multiplying jokers or my xMult jokers are just x1.2, x1.3, then I would put my Blueprint copy on a flat multiply joker" | Blueprint's target is whichever copy scores more: a weak xMult (x1.2-x1.3) or none means copy the best flat +Mult joker. Partly answers "does always-buy hold with no xMult joker": yes when a +Mult joker is held. AO's S makes the same choice (checked: with Ramen x1.3, Jolly +8 and Joker +4, AO puts Blueprint on Jolly; with Cavendish x3 it puts Blueprint on Cavendish at the right end). Both boards go into the build's tests |
| 0g | Owner (19 Nov, about 14:38 SGT), on the two held questions (which joker he sells for Blueprint at a full board; whether he buys it with only chips or money jokers held) | - | - | "Those questions are not very simple questions to answer. They depend on the context of the game ... even if you have something like Mail-In Rebate, you can just copy that. Basically it is a very powerful joker to have" | Both questions are closed, not asked again. (1) No fixed rule for which joker is sold: the sale depends on the board, so teacher labels take the sale from a board comparison (the score-checked estimator), never from a hand-written ranking. (2) Blueprint is a buy with money jokers too: it can copy Mail-In Rebate for cash. AO's score S sees only Mult, so it gives such a copy no value and leaves that Blueprint where it is (facts F3): a known limit of AO to state in the plan, and a reason the value feature must count money and chips, not Mult alone |

## Round 1: approval of plan v4 (asked 19 Nov 2026, about 15:35 SGT)

Council round 3 (the last): Sol DISAGREE with six must-fixes, Fable 5.2 DISAGREE with one. All seven are applied in
substance in v4 (`shop26_plan.md` at 8df1d2caf and the commit after it). Neither seat has read v4.

| # | Question | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|
| 1 | Approve plan v4? | A. Approve all stages; the council reads each gate and reports. B. Approve Stage B only (test-time measurement, no training) and come back before any training. C. Not yet: say what to change. | A | A (19 Nov, 17:30 SGT: "Yes I agree with all of these recommendations") | Plan v4 approved, all stages; the council reads each gate and reports to the owner. |
| 2 | Both reviewers disagreed with v3 and neither has read v4. Who checks v4? | A. The build thread's freeze council checks v4 against both round-3 reviews before anything is frozen. B. One extra review round now, before the build thread starts. | A | A (19 Nov, 17:30 SGT: "Yes I agree with all of these recommendations") | The build thread's freeze council (Sol + Opus) checks v4 against both round-3 reviews before any freeze. |
| 3 | This pass does not serve two things the owner does: Blueprint copying Mail-In Rebate (the scorer cannot value money), and re-pointing a copier during a blind. Accept that for this pass? | A. Accept; both are named follow-ups. B. Add one of them now (a bigger build; name which). | A | A (19 Nov, 17:30 SGT: "Yes I agree with all of these recommendations") | Mail-In Rebate copies and in-blind re-pointing stay out of this pass; both are named follow-ups (stage D). |

Stated defaults, not questions (the owner may overrule): rule K sells only score jokers (classes S and D), never a
money, utility, growth or round-position joker (closed by 0g). C1 may end as "too few Blueprints seen". C2 may not run.

The owner added: "start the [build] right up on the linux box and see what you can do for this" (dictated; my reading: start
the build now, on the Linux box). Rule taken: the build-and-run thread starts at once on Linux; shop25 keeps priority
on both machines, so games and training wait until its jobs leave room.

## Owner decision, 22 Nov 2026, 00:00 SGT (relayed by Lab to the Stage C planning thread)

Verbatim: "2. Approved: reorder-in-training is a REQUIRED arm in Stage C: AO runs at each shop exit from Ante 1, as a
free scripted move (no step penalty, not counted toward the step cap, not in PPO's rollout), with no reward term.
Judge it first on whether the agent buys and keeps Blueprint (mechanism readout), then on blinds. Also plan a dedicated
AO2-vs-AO test on the current baseline (AO2 is NOT going into the baseline until that test passes). This thread stays
planning-only: no runs until the plan is frozen and reviewed." Context: the read-only joker reordering audit thread
found no training code on any branch that reorders jokers. Item 1 of the decision was not relayed to this thread.

Rules taken (draft `shop26/stageC_prereg.md`, sections 0, 2, 3, 5.1, 5.4, 10): arm O is required and gets its own
mechanism verdict against P; the owner's three properties become launch-blocking acceptance tests T1-T3 (plus T4 no
reward term); O's blinds design is fixed by the council before any C1 readout; the AO2-vs-AO baseline test gets its
own pre-registration and freeze; AO2 enters no baseline before that test passes.

## Round 2: Stage C questions (asked 22 Nov 2026, about 00:45 SGT)

| # | Question | Options | Recommendation | Blocking? | Owner's answer | Rule taken |
|---|---|---|---|---|---|---|
| R2-1 | Which reorder runs inside training (and in C1's evaluation of every arm)? AO v1 works only at Antes 3-8 today; AO2 works at Antes 1-8 and was Stage B's chosen reorder | A. AO v1's rule extended to Antes 1-8 ("AO1"; new, about 1 ms a call, leaves more copiers idle: 158 vs 41 of 3,236). B. AO2 (Stage B's choice; about 0.6 s per copier board, lanes perhaps 40-150% slower; puts AO2 in training before its baseline test). C. Both, as two arms (+3 lanes, about +0.5-1 Mac h) | A: it is the decision's literal reading and keeps AO2 out of everything until its own test | yes (council round 1 waits) | **A** (24 Nov 2026, about 20:45 SGT) | `REORDER_TRAIN = AO1`: AO v1's rule at Antes 1-8 in training (arm O, OT) and in C1's evaluation of every arm, P included. Stage B's O2 record is superseded for Stage C by this answer (owner amendment). AO2 stays out of training and baselines until its own test passes |
| R2-2 | When you hold a Blueprint that copies a strong joker, do you ever sell it? | A. Almost never. B. Only when it copies nothing useful. C. Sometimes, to make room for a better joker (say when) | none: it is about your play; it sets how hard Stage C teaches keeping | no (refines council question K) | **A. Almost never** (24 Nov 2026, about 20:45 SGT) | Keeping a Blueprint that copies a strong joker is the owner's play; question K's options are judged on whether they teach that keeping. (Corrected 24 Nov after council r1: the (kept) gate stays the approved all-sales line; the share of sales whose Blueprint was live under AO1 is reported beside it, descriptive only.) The council still picks K0, K1 or K2; no reward term in any case |

Correction (24 Nov, after council r1): R2-1's "158 vs 41 of 3,236" was AO v1 at Antes 3-8 against AO2, not AO1. Measured
for AO1 on Stage B's Kk trades: 50 of 405 Blueprint trades leave the bought Blueprint idle under AO1, against 5 under
AO2 (`stageC/facts/out/ao1_carry.txt`). The owner's answer A stands unless he says otherwise.
