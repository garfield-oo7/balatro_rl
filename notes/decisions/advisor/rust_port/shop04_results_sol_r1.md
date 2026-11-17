# shop04 results review — Sol round 1

Reviewer: fresh GPT-6.1-Sol results reviewer, 10 November 2026. Verdict: **OBJECT**, with one blocking reporting issue below. The primary and secondary numerical verdicts pass review. This objection does not request retraining, another panel, dropping a copy, or changing the frozen verdict rule.

Scope: read-only inspection and single-process, standard-library Python diagnostics on local committed CSVs; no training, panels, simulator replay, SSH, or inspection of the running win panel. Only this output file was written. Read AGENTS.md, the frozen pre-registration and hash, campaign rows from 13:08Z onward, results scripts/text, CSVs and identities, exposure checker, crash capture/replay evidence, relevant evaluator/layer/lane code, and campaign protocol. The pre-registration SHA256 is exactly `547dfbddfef08fad04388a57e917b0d7917d681bd7533844763c22bd7f5c9712`. The primary tool, layer and lane script have no diff from frozen commit `b1fe1a43b8f497dbfac5beb8d61fbc1ef3f0de20`.

## Blocking finding: the whole-training agent-open count is not established

`notes/decisions/rust_port/shop04/exposure_check.py:8` has all three increments on the same Python `if e["nudged"]:` suite. Consequently `tot["agent"] += e["agent_opened_spectral"]` counts **only nudged games**, not all training games. The layer records `agent_opened_spectral` for unnudged games too (`scripts/spectral_layer.py`, `_script`, pack-entry branch), so this omission matters directly to the learning mechanism being tested.

Thus `results/spectral_use.txt` and the 14:54:43Z campaign row cannot support “in training the agent opened 0 Spectral packs itself in every copy” from this checker. Zero may ultimately be true, but the provided calculation does not establish it. Raw production `spectral_layer.jsonl` files are not in the supplied committed evidence, so I could not independently recompute the missing contribution.

Required resolution before AGREE: count `agent_opened_spectral` across **all** episode-end records, preferably also report nudged and unnudged subtotals, and supersede the reported training totals and campaign claim. Alternatively explicitly withdraw the all-training claim as unverified. Any new computation must disclose that completed episodes omit an in-flight tail. This is a reporting correction; it does not change either frozen statistical verdict or the test-time mechanism conclusion. Training picks by card name, required by secondary 3, also remain absent from the supplied training summary and should be supplied or explicitly marked outstanding rather than treating that readout as complete.

## 1. Primary: verified

Independently parsed `per_seed.csv`, required exactly one greedy row for each relevant agent/deal and exactly deals 100000–100299, then computed paired differences within training copy and the mean across copies for each deal. Used sample SD and `1.96 * SD / sqrt(300)`, matching the frozen tool.

- Copy differences (training seeds 1, 2, 3): +0.736667, −0.120000, −0.303333 blinds per game.
- Copies-mean: +0.104444; half-width 0.276159; interval −0.171714 to +0.380603.
- Correct frozen verdict: **NO MEASURED READING**.

All three copies are present. This is uncertainty across the shared panel deals for these trained copies, not uncertainty over a population of future training copies. One copy improved, two declined. The interval neither establishes a benefit nor proves no effect. The reported rounded numbers in `verdicts.txt` are correct.

## 2. Secondary 1: verified numerically; qualify the causal wording

Paired shop04c minus matching shop03 copy gives +0.373333 / +0.573333 / +0.150000. Copies-mean +0.365556, half-width 0.316375, interval +0.049181 to +0.681930. **HELPS** is correct under the frozen rule. `eval_summary.csv` means, game counts and rounded win rates agree with the underlying deal rows.

Fair wording: “Continuing the control recipe for about another 1M counted steps improved mean blinds on this fixed panel for these three copies, under the frozen rule.” Avoid an unqualified general claim that 1M more training steps always helps, that extra unique training deals caused the gain, or that winning improved. The 300-deal win counts are 8/900 for each of shop03, control and Spectral; these repeated panel deals are not 900 independent deals.

The shared panel and matching training-copy labels are deliberate pairing, not a confound by themselves. They do not expand the number of independent future training copies. These are continuations of particular shop03 checkpoints, with the prescribed resume settings and restarted training deal counters, not a new randomized study of budget alone.

The recovered control copy is an additional qualification: the log reports resuming from 2,552,432, discarding approximately 46,480 steps after the save, resetting native episode counters and replaying early TRAIN2x deals. This changes training history relative to uninterrupted continuation and relative to its Spectral counterpart; the effect cannot be separated from extra training in these data. Final 3,002,992 versus 3,003,392 is a 400-step difference, not the whole 46k rollback. Retained added counters are 1,000,560 versus 1,000,960. Do not quietly remove this copy or substitute an uninterrupted counterfactual. Both claims retain their frozen verdicts with the recovery disclosed.

## 3. Four cells: verified

All 1,800 plain/AS paired **blinds** outcomes agree exactly. All three control A/AS pairs also have identical parsed event, hand-event and visit traces and matching model hashes. All six AS `runs.csv` files have zero Soul/Black Hole rule fires and zero recorded illegal-rule cases; event rule fields are empty. Runs match the corresponding per-deal CSV rows on all 300 deals per row, with zero dead ends and masked actions in the inspected own-shop rows.

Therefore C_on−C_off and S_on−S_off are zero on every deal; S_on−C_on and S_off−C_off equal the primary; interaction is zero. `attribution.py` applies the same copies-mean CI as the frozen tool. Its final interaction line is hard-coded rather than calculated: true for these checked inputs, but a future-use robustness improvement would compute/assert it. No change is needed to this round's numerical result.

Zero test-time rule effect here means the rules never acted on this panel, not that Soul/Black Hole rules have no value generally. Any treatment difference here is consistent with training-history differences in the approved bundle; this experiment still cannot isolate nudge training from training pack rules.

## 4. Spectral mechanism: test-time claim verified; training claim limited as above

Filtering parsed `events.csv` records for `action == "OpenBooster"` and `key.startswith("p_spectral")` reproduces test counts per 300 games: shop04s 1/6/0, shop04c 1/2/0, shop03 1/1/0. Counts equal unique games here: no counted row has two Spectral opens in the same game. A literal `,OpenBooster,p_spectral` substring finds the same records in this schema, though parsed fields express the intended rule more safely. AS does not script pack purchases; its scripts only pick cards inside packs. These are consequently agent-initiated opens.

The frozen text explicitly says near-zero self-initiated test openings mean the Spectral hypothesis failed whatever the primary says. Seven opens in 900 copy-games, concentrated in one copy, satisfy the ordinary reading of near zero; there is no pre-specified numeric cutoff or formal frequency test. Report this as the frozen mechanism interpretation, not a newly invented statistical threshold. It does not establish that Spectral cards are bad, that the agent cannot use them, or that forcing more opens would work.

Training nudged-game/exposure/Soul totals are reported in the campaign log and summary but cannot be independently verified without the episode JSONL evidence. The checker correctly restricts the nudge-exposure numerator/denominator to nudged games; its agent-open restriction is the separate defect described above. Its 250k snapshot includes the episode that first crosses 250,000 completed-episode policy steps, so “up to 250,000” is imprecise and it is not an exact checkpoint snapshot.

## 5. Guard: partial verification, not a clean bill of health

Verified one Ankh PickPackCard event: shop04s_s2, deal 100153, Ante 5, dollars 36, no rule. There are no Ectoplasm events in the relevant own-shop event/hand-event logs. Thus no recorded Ectoplasm-twice case in these test games. A Spectral pack pick can apply its effect directly: do not require a separate UseConsumable event to count this Ankh occurrence.

The Ankh game ends with two `j_blue_joker` keys. That does not tell us joker occupancy or capacity immediately before the Ankh, or the source/result edition. Shop logs lack editions and full boards, hand logs record only explicit sells/consumable uses, and automatic joker destruction/transformation is not comprehensively logged. Therefore **Ankh at full slots and Ankh retaining Negative are not decidable from these files**. Needed: pre/post Ankh snapshots including stable joker identities, editions and effective joker-slot limit, or a complete state/event trace including automatic changes. Do not infer occupancy by just adding purchases and subtracting explicit sells. Training guard conditions remain unverified without corresponding training state/use evidence. These are review triggers, not stop rules or reasons to alter the statistical verdict.

## 6. Process and crash evidence

- Late shop04s manifest checks are a real monitoring deviation from the intended start checks, acknowledged at 14:09Z. Logged hashes/configuration match the frozen requirements, so no mismatch requiring a retrospective stop is evidenced. I could not audit the Mac-only manifests/gate sidecars from local committed artifacts.
- The 250k exposure check was also reported late, after s1/s3 had finished. Its reported exposure is far above the 0.1 monitoring bar; no missed low-exposure trigger is evidenced, but an exact contemporaneous checkpoint reading is not established.
- Twelve panel workers were on the Mac, not the constrained Linux box. The frozen primary does not prescribe a worker count. Sequential CSV writers and the successful equality checks support this being an infrastructure choice, not a verdict-changing departure. I cannot verify the machine-sizing printout or actual process resource use from these artifacts.
- Recovery from the latest finished 50k save is consistent with the frozen lane implementation, which selects the highest finished checkpoint, the pre-registration's 50k checkpoint definition, and campaign protocol step 5. “Last milestone” does not require rolling back to a 250k gate. The dated amendment precedes recovery and names the rollback. No new engine fix, seed replacement, model selection, or arm change is evidenced.
- The capture directly supports env 4, TRAIN2x4_1220, 23 blinds beaten, action 131/table `[11,0,[1]]`, mask true, and forced hand card at index 2. Replay code and saved output support refusal of target [1] and acceptance of [2] on both engines. I did not execute that replay or verify external engine source line claims. The upstream draft is appropriately marked unposted. This is evidence of a mask/engine discrepancy, not evidence that a refused action was silently skipped in panels.
- Gates, final counters and training health are locally documented campaign claims; their raw production logs are not supplied here. No recorded gate failure or partial panel appears. Publishing/notebook/README close-out and the still-running win panel are outside this result review; this is not campaign completion approval.

None of the identified process issues changes a frozen numerical verdict on the supplied rows. The all-training-zero statement does require correction before the report passes.

## Plain-language meaning and proposed next hypothesis

The forced Spectral experience did not reliably improve progress, and the agents still almost never chose to buy Spectral packs themselves in testing. More control training produced a small improvement in blinds beaten on these deals; it has not established a win-rate improvement.

Across Spectral copies, 550/900 games end with 12–17 blinds beaten (Antes 5–6), and only 8 reach the 24-blind win. Control has the same 543/900 concentration in that band. At Antes 4–7 the Spectral copies enter shops with mean $55.08/$64.17/$71.51, yet reroll in only about 78%/47%/27% of visits respectively. These are descriptive visit-level comparisons, affected by which games survive; cash alone does not prove a missed profitable purchase. The committed shop03 offers check already cautions that agents generally buy the good offers they see, while searching less widely than C.

Next hypothesis to discuss and pre-register, not launch from this review: the bottleneck is generating and recognizing useful late-shop upgrades while holding ample cash, rather than exposure to rare Spectral card choices. Test a money-aware shop search/upgrade decision against an equally trained control, first measuring affordable opportunities and value after rerolls. This is a candidate explanation, not proof from these observational summaries, and should not become a strategy reward.

OBJECT
