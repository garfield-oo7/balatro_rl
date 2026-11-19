DISAGREE

Claude Fable 5.2 seat of the round-2 council on `notes/decisions/rust_port/shop26_plan.md` (v2, commit 1bde6939e), 19 Nov
2026. Fresh read: project rules, owner decisions 0a-0g, facts F1-F7, round-1 outputs, both owner-play audits, the plan
and the code it names. Read-only; no builds, training or games; I did not read the Sol seat's round-2 file.

**Short answer.** The staged shape is right and I would keep it: measure first with a fixed agent (B), then teach the
sale and the buy with the reorder in training (C1), then confirm on blinds (C2). It answers the owner's priority and
uses the audits' top proposals without a reward term. Six items block approval. Two are defects in how AO2 and rule K
are specified (both would bias the Stage B number that gates everything, and K's defect would also go into the teacher
labels). Two are about how Stage B is read; the second also shows that C2's blinds endpoint is too coarse for an
effect that acts in 5-8% of games. One is a gap between the C1 gate and the loophole review. One round-1 must-fix is
only half handled. Five are changes to plan text; the C2 point needs a choice by the council.

Line numbers `plan:N` are `notes/decisions/rust_port/shop26_plan.md`. "Estimator" is rule R's board scorer
(`scripts/replacement_rule.py:257-314`).

## MUST-FIX

### 1. AO2 as written moves a copier off targets the estimator cannot score, and cannot run the same way in training
**Evidence.**
- AO2 picks "the candidate with the highest mean score" from the engine on 32 hands (`plan:59-62`). The estimator
  scores a board at the start of a round: `hands_left` = all hands, discards full, nothing played
  (`scripts/rust_score.py:986-988, 997-998`).
- On that board two jokers in AO's value table never fire, and a third fires on stale data. Acrobat needs
  `hands_left == 0` (`~/.cache/jdrust/src/crates/jackdaw-core/src/joker/batch_b.rs:173-176`). Mystic Summit needs
  `discards_left == 0` (`batch_b.rs:104-108`). Card Sharp needs the hand type already played this round
  (`batch_b.rs:146-149`); the scorer passes the snapshot's hand table through (`rust_score.py:1019`), and the engine
  clears `played_this_round` only when the next round starts (`jackdaw-core/src/flow.rs:101-103`), so in a shop Card
  Sharp fires or not according to what was played in the blind just finished.
- AO v1 values all three as if they trigger (`scripts/joker_order_rule.py:30, 130, 147-148`). Rule R already knows
  the estimator cannot value them: its class R, "round position or hands and discards, never sold, never bought"
  (`replacement_rule.py:130-132`).
- Worked case: Blueprint, Acrobat x3, Joker +4. AO puts Blueprint on Acrobat (x9 on the last hand of a round). AO2
  scores Acrobat as nothing and puts Blueprint on the +4 Joker. This is not a tie, so "ties keep AO's choice"
  (`plan:62`) does not protect it. Card Sharp gets the same treatment whenever the sampled best hand was not played
  in the last blind; it is the owner's key joker in two of his five wins (`shop26/owner_play/audit_sol_r1.md:15-16`).
- The gate adopts AO2 when O2's interval "is not below zero" (`plan:96-97`), so a null result adopts it, hidden
  regressions included.
- In training the same rule cannot be computed as specified. The estimator seeds from `int(deal) * 100 + visit`
  (`replacement_rule.py:270`); training deals are `TRAIN...` strings (`plan:163`) and the layer has no visit counter.
  `Estimator.scores` always puts the board in AO's order itself (`replacement_rule.py:304`), so it cannot score a
  candidate order without a new method. `plan:132` says section 5 is "unchanged from v1" and `plan:142` says "No
  sidecar"; with AO2 in the layer neither holds unless the seed comes from the game state.

**Change to the plan.**
1. Section 3, AO2 step 3: "AO2 leaves AO's order when (a) the engine-best candidate beats AO's own order on the same 32
   hands by a positive paired lower bound (`mean(d) - 2.33 sd(d)/sqrt(32) > 0`, R's test), and (b) the copier's target
   in AO's order is not a joker of `replacement_rule` class R (Card Sharp, Acrobat, Loyalty Card, Mystic Summit, Dusk
   and the rest of that list). Otherwise AO's order stands."
2. Section 3: "AO2's draws are seeded from the snapshot itself (the game seed string and the count of blinds beaten),
   the same on the evaluation route and in the training layer; no visit counter." Section 5: delete "unchanged from
   v1"; add the estimator call, its seed rule and "the layer stays stateless".
3. Section 9, Stage B tests: add the Blueprint + Acrobat + Joker board (Blueprint stays on Acrobat). Stage C
   tests: the parity fixture includes one copier board where AO2 differs from AO, scored from the native snapshot.
4. Section 3, facts step (`plan:65-66`): also count, from records, copier boards holding a class R joker.

### 2. Rule K chooses the sale with a scorer that is blind to whole classes of jokers
**Evidence.**
- K sells "the held joker whose removal leaves the highest estimated score" with no other filter (`plan:71-72`).
- The estimator gives zero or near-zero worth to: round-position jokers (class R, above); Four Fingers, Shortcut and
  Smeared, "combo enablers structural_combos does not model" (`replacement_rule.py:121-122`); utility jokers such as
  Space Joker, DNA, Mr. Bones (class U, `:133-137`); growing jokers at a low stored value such as a new Constellation
  or Hologram (class G, `:116-120`); money jokers (class E, `:125-129`). Removing a joker the scorer values at zero
  costs nothing, so K sells one of these first whenever the board holds one. Which of several zero-cost sales wins
  is not specified.
- R avoids this by selling only classes S and D (`replacement_rule.py:139`). K drops the filter because of the owner's
  0g ("never a hand-written ranking"). The filter is not a ranking of jokers. It is a list of what the scorer can see.
- Two things inherit the error. V, the number that gates all training, is biased down by sales such as Acrobat, Four
  Fingers or Space Joker (Space Joker is one of the owner's own copy targets, `audit_fable_r1.md:43-44`). Every K
  firing becomes a teacher label (`plan:101-102`), so the teacher would train "sell Space Joker to fit Blueprint".
- Unspecified cases: both copiers on offer at one exit ("at most one trade", `plan:73`); a Negative copier at a full
  board, which needs no sale (R skips Negative offers, `replacement_rule.py:430`); whether K may sell a held copier;
  a face-down joker or the Stone suppression, where R does not fire (`:420-423`) and the estimator's view is not valid.

**Change to the plan.** Section 3, rule K:
- "Sale candidates: held jokers of `replacement_rule` classes S and D (the jokers the scorer can value). Never a
  copier, never an eternal or Negative joker. Among candidates the estimator chooses; ties: the lower held index (R's
  tie rule). No candidate: no trade, counted `no_sale`."
- "K does not fire at a full board under R's `hidden` and `stone` gates. A Negative copier is bought without a sale.
  With both copiers on offer K takes the trade with the higher estimated score."
- State in one plain sentence for the owner that this filter is about what the scorer can see, so 0g holds, and log
  the sold joker's class for every firing. Tests (section 9): a full board holding Acrobat and a plain Joker sells
  the Joker; a board with no candidate makes no trade.
- A council option, not my recommendation: also allow money jokers (class E) when cash stays at $25 or more. The
  owner's recorded answer is to sell Golden Joker for Blueprint at a full board with $42 (`audit_fable_r1.md:30-34`,
  `audit_sol_r1.md:48-49`). The conflict: class E holds Mail-In Rebate (`replacement_rule.py:125-129`), which 0g
  names as a Blueprint target, and the scorer would sell it first. If the council widens the list, it must leave
  Mail-In Rebate out, and that is a hand-written exception.

### 3. Stage B's exposure, prefix identity and unit are defined for the AO arm only
**Evidence.**
- "A deal is exposed when a copier is affordable at some shop exit in the AO game" and "games are identical to the AO
  game until the first firing" (`plan:79-81`). That holds for `KkAO` and `KfAO`. It does not hold for `AO2`, `KkAO2`
  and `KfAO2` on a deal where the agent already held a copier before the exposed exit: AO2 can order that board
  differently from AO (also in Antes 1-2, where AO does nothing), the game then differs, and the exposed exit of the AO
  game may not exist in the AO2 game. Brainstorm is bought by the agent mostly in Antes 1-3 (facts F4 item 2); how
  many exposed deals this touches is not known and the scan should count it.
- The unit is "the deal, mean over the three copies" (`plan:83`), but exposure belongs to one copy's game. A deal can
  be exposed for copy 1 and not for copies 2 and 3, and then two of the three differences are not played. The sizing
  line gives "250-400 exposed deals" (`plan:92`) and the cost table "1,000-1,200 exposed games" (`plan:194`): two
  different units.
- Arm AO records no exit offers with dollars. `events.csv` rows carry dollars but no offers
  (`scripts/rust_scripted_shop.py:1125-1141`); the offer log carries keys and costs but no dollars or ante
  (`:1103-1122`); facts F4 item 1 says the same. The Stage B build list (`plan:174-175`) names a label recorder but
  no exposure recorder for the scan. Sol r1 item 4 asked for this; section 12 says it is done.
- If AO2 fails its gate "the campaign continues with AO" (`plan:97`), but V is defined only as `KkAO2 - AO2`.

**Change to the plan.** Section 3, Design and Readouts:
- "The scan arm is AO with K's firing test run in shadow at every exit (no estimator, no step): one row per exit with a
  copier on offer (key, cost, dollars, free slots, legal sale candidates, would-fire). The same function decides K's
  firing in the K arms. Test: the scan equals plain AO on 3 deals."
- "For the AO2 arms, exposure and prefix identity are read from the AO2 game on deals where the AO game held a copier
  (AO2 is replayed there anyway); elsewhere the AO2 game equals the AO game and the scan's exposure applies. Prefix
  identity is checked inside each family: `KkAO2` and `KfAO2` against `AO2`; `KkAO` against `AO`."
- "Unit: the exposed game (copy x deal). The 95% interval clusters games by deal. K firings per exposed game are
  reported; an exposed game where K did not fire stays in the contrast."
- "If AO2 does not pass its gate, V is `KkAO - AO`."
- Sizing: give exposed games, per copy and in total, in both places.

### 4. The Stage B gate reads "not shown to help" as "shown not to help", and C2's endpoint cannot see the effect Stage B implies
**Evidence.**
- C2's one confirmatory endpoint is mean blinds over all games of a fresh block, half-width about 0.11, +0.15 seen
  four times in five (`plan:147-149`). A copier habit acts only in exposed games. The all-games effect is about
  exposure x V. With the plan's 5-8% exposure (`plan:91`) and V as large as shop21's score-checked trade, about 1.2
  blinds per trade game (+0.340 over all games with a trade in 28% of them, `notes/decisions/handoff.md:168-171`),
  that is 0.06-0.10 blinds. At V = +0.5 it is 0.03-0.04. So C2, the campaign's largest cost (30 lanes, 48,000
  games, `plan:197-198`), would read NO MEASURED READING even if everything before it worked. The plan does not say
  this, and "Why it matters for the win rate" (`plan:34-36`) does not give the owner the size.
- "Stage C runs if V's lower end is above 0 ... If V's interval spans zero or is negative, the campaign stops" and the
  next candidate is then "not more buying" (`plan:98-100`). The plan also says the spread of the paired difference "is
  not known for this design" (`plan:92-93`). So the owner's main priority (0c) can be stopped by a result whose power
  nobody has stated.
- My rough size, to be replaced by the scan's own number: shop21's paired contrast had a per-deal sd of about 0.93 on
  450 deals with a trade in 28% of games (`notes/decisions/handoff.md:168-171`), which is about 3 blinds per changed
  game. With 750-1,200 exposed games the 95% half-width is about 0.18-0.22. V has to be about +0.3 to clear zero four
  times in five.
- V is a floor, not the value of a copier to a taught agent. The fixed agent was trained with useless copiers; it can
  sell the copy target next shop, and it has no in-blind re-pointing (the plan's own forecast, `plan:38-40`).

**Change to the plan.** Section 3, Gates, V:
- "After the first 1,000 scan deals the smallest V the block can see (80% power) is logged, before any readout is
  opened."
- "GO: V's lower end is above 0. STOP and return to the owner: V's point estimate is at or below 0 after the one
  extension, or V's upper end is below a bound per exposed game that the council fixes before the scan. OTHERWISE
  (point estimate above 0, interval spans zero): the council decides between the extension and C1; default C1,
  reported to the owner as 'value not confirmed', because C1 is the cheap test of the owner's question."
- "Stage B also reports the implied all-games effect, exposure x V, beside C2's half-width." Section 1 gives the owner
  the same arithmetic in one plain sentence.
- Section 6: C2 must be able to see that implied effect, or it is not run as a blinds confirmation. Two ways, the
  council picks one before the freeze. (a) My proposal: C2's primary block is fresh deals that a scan with the parent
  copies marked as exposed. The selection uses the parents only, so it is the same for both arms and the comparison
  stays fair; the share of games where the habit can act rises from about 6% to a large part of the block. The
  all-games block becomes the no-harm check. (b) Keep the all-games endpoint and say plainly that C2 is a no-harm
  check plus the behaviour readouts, with no HELPS expected; then 15 vs 15 copies is more than it needs.

### 5. The C1 gate does not contain the keep check the loophole review relies on, and "stayed" can pass by inertia
**Evidence.**
- Section 8: "'Buys copiers then sells them' would pass a buy count: the gate also reads resale and live-target
  holds" (`plan:170`). The gate in section 4 has four parts: took, stayed, games (acquisitions), no collapse
  (`plan:124-126`). None reads resale or holds. Keeping is the one behaviour the teacher does not label, and the
  agent sold 19 of 28 placed Blueprints (`advisor/shop26_builtin_advisor_2026-11-19.md:20-22`).
- "Stayed" compares each OT copy with "the P arm's mean" (`plan:125`). Lineages differ by 1.3 log10 at the parent and
  plain lineage-1 copies rose +1.0 to +2.4 by themselves (facts F4c, `facts.md:192-194`), so a lineage-1 OT copy can
  pass on its lineage alone.
- "Whatever remains at +1M was kept by blinds beaten" (`plan:166-167`) overstates it. With the teacher off, a buy
  probability near 1 falls by 2 log10 only if PPO pushes it down hard. My expectation, not a measurement: with a
  neutral reward it mostly stays for 500k steps (about 195 updates at lr 1e-4). "Stayed" then shows the purchase was
  not punished, not that it was rewarded.
- The route "took but did not stay: the reward does not back the purchase" (`plan:128-129`) cannot be told apart from
  "the agent sampled too few copier games to learn it" without sampled exposure by training window. Sol r1 item 5
  asked for that count; v2 has no such readout.

**Change to the plan.** Section 4:
- Gate, add "(kept) in the +1M games, pooled over the three OT copies and read only when they hold at least 30
  acquisitions, the share of acquired copiers the agent sells within one blind is at most 25% (reference: 50% for
  rule-bought Blueprints, 10% for R's other buys); and blind entries with a live-target copier per 1,000 games exceed
  the same lineage's P copy." The 25% and the 30 are my proposals; the council sets them, but the gate needs a keep
  line with a number.
- "(stayed)" compares each OT copy with the P copy of its own lineage.
- Readouts, add "sampled copier acquisitions, sales and games holding a copier per 100k training steps, from the
  layer's per-episode `info`, for all three arms."
- Section 8 and Routes: replace "was kept by blinds beaten" with "was not unlearned in 500k steps without the
  teacher; C2's blinds decide whether it pays". For "took but did not stay", read the exposure count first: under a
  stated floor of sampled copier games the reading is "too little experience", and the next step is copier-board
  training starts (should-fix 4), not the feature.

### 6. Sol r1 must-fix 3 is half handled: lane gates under checkpoint retention, and stop rules for the teacher arm
**Evidence.**
- Section 12 says item 3 went to "section 6, `--keep-ckpt-at`" (`plan:210-211`). The plan keeps +500k and +1M
  (`plan:115-116`). The lane script the recipe comes from requires a checkpoint and its JSON at START + 250k, + 500k
  and + 750k and exits 1 when one is missing (`scripts/shop19_mac_lanes.sh:346-357`). The pruner keeps the newest two
  saves, the `keep_at` steps and one per million (`scripts/train_ppo_baseline.py:311-331`), so under `--keep-ckpt 2`
  the +250k and +750k saves are removed two saves later. Whether a gate or a later re-check then finds them missing
  is not measured; Sol r1 raised it and v2 does not answer it. A stopped lane costs C2 its confirmatory reading
  (`plan:150-151`).
- Sol r1 item 3 also said that shop19's lane checks read training blinds, episode length and truncation, which a
  reorder in training changes. v2 names no lane script, no stop rules and no monitoring for training (campaign
  protocol steps 2 and 4 ask for them). The OT arm adds a loss at coefficient 1.0 on rows the network rates at
  1/3,000; update health (KL, clip) matters most there.

**Change to the plan.** Section 4: name the lane checks that run in C1 and C2. For each, say whether it is a stop or a
readout: update health stays a stop; the checks that read training blinds, episode length or truncation become
readouts for arms O and OT, because the reorder and the teacher change them. Make `--keep-ckpt-at` name every step a
check or a readout needs, as absolute steps per parent. For OT, log the teacher's `kl_rollout` and loss per update. A
fired stop ends that copy only and is reported, never replaced.

## SHOULD-FIX

1. **Label counts and the teacher's batch.** State the expected labels per lineage (my estimate: 200-320 firings in
   4,000 deals, 350-600 rows with the sale and the buy). shop12 and shop18 had 5,300 or more
   (`README.md:74`, shop12 row); here each row is reused about 100 times in 195 imitation steps. `attach` exits when a
   lineage has fewer rows than one batch (`scripts/lh_teacher.py:516-517`): set a floor and what happens under it.
   Say which arm's firings give labels (one arm, `KkAO2`; the first firing is the same state in all four K arms, so
   pooling arms would count it four times). Reconcile the loader's own hold-out, deal % 10 == 9
   (`lh_teacher.py:254-260`), with the block split.
2. **Probe states are fewer than the risks section says.** `plan:222` expects "several hundred" Blueprint states; the
   held-out block is 1,000 deals per lineage, so about 30-50 Blueprint states per lineage, as today (13-14). Either
   say so or hold out 1,500 deals. Log teacher agreement on the training labels too: "nothing took" with high
   training agreement is a generalisation result, not "a build fault" (`plan:129-130`).
3. **Exposure estimate.** The 5-8% (`plan:91-92`) rests on leftover offers in LH2RAOa4 games
   (`shop26/facts/copy_jokers/copy_jokers.md:17-19`): the lookahead plays the hands from Ante 4 and R trades, so
   those games reach further than arm AO's. Say so. The scan measures the real figure before any replay, so this is
   wording, not a blocker.
4. **Stage D should name copier-board training starts.** Both audits rank them third (`audit_fable_r1.md:209`,
   `audit_sol_r1.md:149`) and v2 does not mention them, not even in stage D. I agree they stay out of C1: the bank
   replay would need K's trade as a native scripted step, and the plan's scripted step is swaps only (`plan:133-135`).
   Add them to stage D with the trigger from must-fix 5. Stage B's recorded Kk games are the bank at no extra cost.
   The offer-value feature in stage D is the right place for it (an observation change with its own audit).
5. **C2 cohort.** Do not count the C1 copies in C2 (`plan:145-146`). They passed a gate that reads blinds. Train 30
   new; the cost is two waves.
6. **K's executor is partly new code.** R's `execute` does sale then buy and asserts cap + 2 and steps + 2
   (`replacement_rule.py:571-572`). The free-slot buy and the Negative buy are one step. `plan:74` ("executed with
   R's executor") should say "R's executor pattern, with a one-step path".
7. **AO2 candidates with two copiers** (Blueprint and Brainstorm together, or a chain) are not defined (`plan:58-59`).
   Say: the cross product, capped at AO's n <= 6 scope.
8. **Cut `KfAO`.** `KkAO` is needed when AO2 fails its gate (must-fix 3). `KfAO` decides nothing. `KfAO2` stays: it
   reads the resale habit.
9. **Facts ledger.** `facts.md:288` still proposes evaluation deals 966000-966999; the plan uses 971000-971999. One
   line in the facts file.
10. **Wording.** `plan:17-18` states as fact that "the agent learned that Blueprint is a weak card"; it is the
    hypothesis the campaign tests (Sol r1 should-fix 1). `plan:41` ("will read no measured reading") needs a plain
    sentence. For the owner's approval message, add five lines in plain language: what B measures, what stops the
    campaign, what C1 can and cannot show.
11. **Training cost on copier boards.** `plan:223` budgets about 0.1 s per estimator call. AO2 scores up to six
    candidates per copier exit, and in OT copier boards become common once the teacher takes. The smoke should
    report steps/s for an OT lane after the teacher has taken, not only at the start.

## Notes

**What I checked and found correct.**
- Deal blocks: 922000-929999 and 971000-974999 are unseen (`notes/decisions/handoff.md:120-123`); shop25 holds
  963000-963059, 963100-963249 and 964000-965249 (`handoff.md:5, 62`). No overlap.
- F4d: 121 copyable jokers, 51 in AO's table, 68 outside once the two copiers are left out
  (`shop26/facts/ao_targets/count_targets.out:1`). Idle copiers after AO: 48 of 48 and 243 of 246 on a board with
  an outside-table joker.
- F4 exits: 41 affordable leftover Blueprints (39 at a full board), 14 Brainstorms plus 7 the network bought
  (`shop26/facts/copy_jokers/exit_offers.out`, pooled row).
- The teacher puts gradient on both steps F4b says are blocked: the SellJoker row before the sale and the BuyCard
  row after it (`plan:101-103, 112-114`). The existing imitation step runs through `policy.get_distribution` with
  the mask (`lh_teacher.py:466-470`), so a shop-row target is a new loss function and recorder, not new machinery.
  Switching it off at 500k needs a new flag and a manifest entry; the plan's test covers it.
- Held-out probe states are held out by deal, from the same parent and the same kind of state as the labels. That is
  the right standard; all arms are read on the same states.
- `--keep-ckpt-at` exists (`scripts/train_ppo_baseline.py:412`). The native env has no scripted step today
  (`native/crates/balatro_native/src/obscompat.rs:470`), as section 5 assumes. The exit chain in
  `rust_scripted_shop.py:1458-1478` takes a rule before AO the way R sits there, so K fits.
- Costs: the scan, C1 and C2 times follow from shop19's measured rates (24,000 games in 2 h 52 min; three lanes in
  21 min). Disk figures follow Sol r1 item 7.
- No reward term anywhere. AO2 and K are scripted steps outside the agent's actions and cap; the teacher is a loss.

**Round-1 must-fixes (section 12).** 1 handled, but AO2 reopens part of it (must-fix 1). 2 handled by dropping
historical controls. 3 half handled (must-fix 6). 4 handled for acquisitions; the exit recorder is missing (must-fix
3). 5 handled for faults against exposure; sampled exposure by window is missing (must-fix 5). 6 handled as error
control (one confirmatory endpoint, B at C2), but that endpoint cannot see the expected effect (must-fix 4). 7
handled.

**Question 1, the owner's priority.** Yes in direction. The plan takes his rule 0e-0g as rule K and as labels, takes
the audits' proposals 1, 2 and 4, and keeps strategy out of the reward. Stated limits I agree with: copies of money
jokers (0g) and in-blind re-pointing are outside it. The unstated limits are must-fix 1 and 2 (boards with jokers the
scorer cannot value, his Card Sharp and Space Joker among them) and must-fix 4 (how small the all-games effect is).

**Tests.** The Stage B list is close to the minimum. The Stage C list is long because `native/` changes; that is what
`notes/minimum_tests.md` asks for. Nothing else to cut beyond `KfAO`.

**Not verified.** That `Game.from_dict` accepts the native env's `snapshot_of(i)` JSON unchanged (it is the engine's
full snapshot text, `native/crates/balatro_native/src/py_vec.rs:256-259`; the parity test in must-fix 1 covers it).
How fast the shop-row loss moves a 1/3,000 probability in 195 steps (shop12's agreement plateaued by update 80 on
ten times the labels). The half-width and the exposure x V sizes in must-fix 4 are my arithmetic from shop21 and the
plan's own exposure range, not measurements of this design. That a taught buy probability mostly stays for 500k
steps under a neutral reward (must-fix 5) is my expectation. Whether the lane script's gates finish before the pruner
removes an unlisted checkpoint (must-fix 6). Loyalty Card's behaviour on the estimator's board. I did not open
`luna-notes/answers.md`; the owner's S4 answer is cited through the two audits.
