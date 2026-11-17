AGREE

Fresh independent GPT-6.1-Sol plan review, council round 3 of 3, 18 Nov 2026 SGT. No open objection and no must-fix or should-fix items. Treating Round 23's recommendations as accepted, the revised specification is sound enough for owner approval and freeze; this is not approval of an implementation or permission to bypass the subsequent build gates (Q:900-905; P22:42-43,223-261; Protocol:17-22).

Review target: the plan at `dd07c7a76`. Working HEAD was `2325eb043946e8551b1b6d7a75b363d51da15a45`; `git diff dd07c7a76..HEAD` over the plan, Round 23 and the six requested reference scripts was empty. I read AGENTS.md and the campaign protocol first. Only this new report was written; no tracked file was edited, no commit made, and no panel or training launched. Small diagnostics used only synthetic fixtures from deal **961020**, with the requested Python and one numerical-library thread. The engine source HEAD was `cb107f4d17a10c8e098233678f9c6dae4c020a44`.

## References

All abbreviated references below are file:line, expanded against these paths. Multiple numbers after a colon identify separate cited lines or inclusive ranges.

- **P22** = [shop22_plan.md](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/shop22_plan.md:1).
- **P21** = [shop21_plan.md](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/shop21_plan.md:1).
- **R1** = [round 1 review](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/advisor/shop22_plan_sol_r1.md:1).
- **R2** = [round 2 review](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/advisor/shop22_plan_sol_r2.md:1).
- **F** = [facts.md](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/shop22/facts/facts.md:1).
- **Q** = [owner_questions.md](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/owner_questions.md:893).
- **Protocol** = [campaign_protocol.md](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/campaign_protocol.md:17).
- **R** = [replacement_rule.py](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/replacement_rule.py:1).
- **PV** = [public_view.py](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/public_view.py:116).
- **S/** = `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/`.
- **E/** = `/home/lostcase/personal_projects/jackdaw-wt/score-api-023/crates/jackdaw-core/src/`.
- **API** = [engine Game facade](/home/lostcase/personal_projects/jackdaw-wt/score-api-023/jackdaw/core/game.py:368).

## Round 2 disposition

| Item | Status | Evidence and resolution |
|---|---|---|
| MF1: Pillar history and private deck-order tie | **CLOSED** | The active-Pillar-only pool is now stably ordered by `(public_key, played_this_ante)`, then assigned the sorted pool sort IDs. Other bosses and disabled Pillar retain R's pool; the global public key and observation stay unchanged. Samples explicitly mean R's **index draws**, and test 4 requires the opposite-history duplicate-card regression, including sampled histories, scores and choice (P22:70-78,245-248). This addresses the exact missing tie-break in R2:39-43 without changing frozen R (R:207-218,257-288; PV:116-125). See the reproduced diagnostic below. |
| MF2: inclusive decision versus exclusive action prefix | **CLOSED** | The shadow comparison includes the first divergent decision; completed blind rows include `blind_no <= blinds_done`; shop actions are compared only at indices `< events_before`, where the offset is logged at firing start. The divergent sale/buy and all subsequent actions may differ. Tests cover `rb_only`, `r_only`, `other_pair` and a genuinely unequal earlier prefix (P22:118-128,255-259). This resolves R2:45-47 against the executor's actual append order (S/rust_scripted_shop.py:1382-1398; R:533-558). |
| MF3: exact oracle versus normalized scoring versus disabled boss | **CLOSED** | Test 2 now separately requires exact active blind metadata/flags/size, normalized active preview-total equivalence, and disabled-round score equivalence plus R's neutral-record contract. RNG, sampled cards/order, joker state and normalized counters are explicit; it no longer asks a neutral Small Blind record to equal a disabled boss record (P22:55-62,230-242; R2:49-51). These distinctions agree with E/blind.rs:95-134,434-435,498-539 and S/rust_score.py:965-970,995-1023. |
| SF1: failure schedule and denominator | **CLOSED** | Both current boards are attempted before deciding whether to stop; every eligible pair gets one shared preflight after successful current scores; every successful preflight leads to independent RB and shadow replacement attempts. Five actual attempt counters replace the implicit denominator. Taint, failed-shadow handling and forced fixtures are explicit (P22:94-108,251-259; R2:55). No unsupported assumption that two independent calls to R automatically share preflights remains (R:439-487). |
| SF2: recorder and driver streams | **CLOSED** | `game_end`, `events` and `hand_events` are named, alongside recorder, AF, AO, LH and appropriate R/RB streams; the arm-derived stream set must also be present. Missing streams fail (P22:188-198). This matches the current recorder/checkpoint schema (S/rust_shop_panel.py:102-127,317-330; S/blind_recorder.py:4-25,43-50; R2:57). |
| SF3: owner-facing normalization | **CLOSED** | Q1(a) now names first-play boss rules with neutral hands/discards and unchanged joker state, explicitly excluding a full boss-round simulation. The technical normalization is unchanged (Q:900; P22:57-62,77-83; R2:59). |

## Round 1 recheck

No round-1 item has reopened. MF1-MF3, previously partly closed in round 2, are now closed by the resolutions above; the other six items remain closed (R2:23-35).

| Round 1 item | Current status and evidence |
|---|---|
| MF1: modeled boss scope | **CLOSED.** Thirteen potentially score-changing bosses, the ten normalized-equality bosses and Pillar's public history are explicit; the facts correction supersedes the original no-joker inference. Arm/Hook/Ox/Tooth are no longer incorrectly excluded (P22:18-26,63-83; F:73-82; E/blind.rs:233-235,315-353,360-386; E/flow.rs:425-440). |
| MF2: public per-board builder | **CLOSED.** Production does not step SelectBlind; each candidate base retains its own passive hand size before active Manacle's subtraction; Chicot selects neutral scoring. Test 2 now distinguishes the neutral disabled contract from exact active metadata (P22:51-78,230-248). This avoids importing unrelated SettingBlind effects, shuffle or draws (E/flow.rs:87-123) and preserves R's post-trade bases (R:274-305,346-365). |
| MF3: executable divergence evidence | **CLOSED.** Shadow-vs-control includes the boundary decision, pair identity uses held/offer sort IDs, all three divergence types are logged, and the blind/event boundaries are now consistent (P22:88-92,118-128,249-259). |
| MF4: failure accounting | **CLOSED.** Five disjoint failure counters, five actual attempt counts, no fallback, taint exclusions and invalidation on arm differences at a tainted boundary remain explicit; the new schedule makes them more precise (P22:94-108,127-135,251-259). |
| MF5: platform pins and raw comparison | **CLOSED.** Exact Linux/Mac wheel pins remain separate, all other identities must agree, real provenance is retained, and only the five named timing keys are removed from gameplay comparisons (P22:180-198). Wheel hashes agree with S/balatro_wrappers.py:434-439; nested visits/rule logs agree with S/rust_shop_panel.py:317-330 and S/rust_scripted_shop.py:1483-1513. |
| SF1: bounded route scope | **CLOSED.** The route bounds only this RB specification/margin on these fixed finals; changing objectives is explicitly a resource decision, not a claim that boss-aware estimators are exhausted (P22:163-167). |
| SF2: variance planning proxy | **CLOSED.** AO-to-LH transfer and the historical floor are labeled proxies rather than power guarantees; N is recorded before confirmation and not extended (P22:153-159). |
| SF3: inherited stop rules/retention | **CLOSED.** Next-blind rule 4 is explicitly not inherited; the new minimum for undone-upgrade gating is identified as a change; `other_pair` swaps are included and divergence types/exit positions printed (P22:136-139; P21:276-287). |
| SF4: coverage, wake and combined evidence | **CLOSED.** Identity coverage is reported with its limits; terminal failures and broken SSH wake the owner thread; the combined verdict binds both input hashes, platform identities and the prelaunch sizing-record hash (P22:195-198,207-216). |

## Audit of the revised contracts

### 1. Pillar samples and the frozen shadow

The new ordering refines only a tie in the existing public key: equal-key cards with different Pillar histories become ordered by a public boolean. Remaining equal-key/equal-history ties cannot differ through Pillar's debuff predicate, which reads only `played_this_ante`. This removes the demonstrated new history leak without sorting on private live order or hidden original IDs (P22:63-76; PV:116-125; E/blind.rs:222-235).

The correct reading of “same samples” is now explicit: the same seeded **index permutations**, not a requirement that frozen R adopt RB's history order. R and its shadow retain R's original pool; active Pillar RB uses the refined pool. Each estimator's hand-relative candidate tuples must correspond to its own sampled cards; R caches them by `(sample, size)`, so a build must not reuse a cache built against the other pool. This follows from the frozen-R requirement and the specified sampled-hand semantics, rather than requiring an additional design change (P22:36-39,70-78,88-90; P21:124-149; R:265-288,299-305).

Current and replacement RB boards share that firing's refined pool and index draws, preserving their paired comparison; preflights still use the original shop snapshot and held/offer sort IDs. Resorting playing-card copies therefore need not change pair identity or execute any live action. Shadow verification against the actual control through the first divergence is the independent check that the frozen R outcome was preserved (P22:75-78,85-90,118-119; R:261-278,346-365,433-435).

On the permitted duplicate/opposite-history fixture I reproduced the original sample-17 difference, then applied exactly the proposed re-sort/reassignment to separate estimator instances. Sampled `(public_key, history)` hands and Pillar scores became equal under the deck permutation; index draws stayed equal. Neutral scores also stayed unchanged in this fixture, and fresh frozen-R estimators reproduced the original neutral scores. This supports the fix; it is not a test of the future production RB chooser or a proof for every possible card state (P22:245-248; R:207-218,257-305; diagnostic A below).

### 2. Event join and the three different boundaries

`events_before` at firing start is an executable offset: scoring/preflight is read-only, and the executor calls the event callback immediately before each live action. AO is executed after R. There are consequently no legitimate common shop actions between that offset and the first differing R/RB sale/buy that must be retained inside the exclusive prefix (P22:123-126; R:346-365,533-558,585-591; S/rust_scripted_shop.py:1379-1412).

- **Decision:** compare shadow and actual control at the same `(copy, deal, visit)`, including the divergent firing (P22:118-119).
- **Past blinds:** compare all completed rows through `blinds_done`, inclusive; that counter is the completed recorder-row count, and the next blind is outside the prefix (P22:120-122; S/owner_habits_rule.py:358-365; S/shop21_check.py:300-328).
- **Shop actions:** compare both per-game lists sliced at the RB firing's `events_before`, exclusive. This works when only RB swaps, only R swaps, or they pick different pairs; none requires an RB track row when RB executes nothing (P22:88-92,123-128,257-259).

The join belongs to the per-game event list, not a job-wide stream offset: checkpoints store each game's events separately before aggregation, and events themselves lack visit/step/sort IDs. The plan specifies the game's length and the firing log supplies the visit join, so the earlier ambiguity is resolved (P22:118-125; S/rust_shop_panel.py:102,311-328; S/rust_scripted_shop.py:1060-1061; R:146-149). An implementation must preserve comparable action labels for common R/RB swaps; this is already entailed by requiring equality of the whole earlier prefix, not a reason to relax the gate (P22:123-126; S/rust_scripted_shop.py:1382-1387).

### 3. Engine oracle: exact, normalized, disabled

The three test-2 comparisons are compatible. Active metadata comes from a real fixture's first-decision record: creation sets the prototype fields and ante-scaled chips; Water/Needle record resource subtraction amounts; the initial draw clears `prepped`. Exact metadata can be checked before normalizing counters for scoring. The record is not itself a command to subtract resources again in `preview_play` (P22:57-62,234-238; E/blind.rs:95-134,434-435; E/flow.rs:87-115; API:368-383).

For score equivalence, replacing the oracle's sampled cards/order, joker state and RNG with the same public construction and restoring R's full counters isolates the intended boss intervention. It does not require equality to a real round after all its unrelated SettingBlind effects. This matters especially for Hook's sort-ID-based random discard and Water/Needle's initial resources (P22:53-62,77-83,236-238; E/blind.rs:124-134,360-374; E/flow.rs:110-123; R:265-305; S/rust_score.py:995-1023).

The declared suit/face predicates match the engine, including Wild, Stone, Smeared and Pareidolia. Their board-specific membership must use active/nondebuffed jokers, as the engine does; fixtures cover the named interactions (P22:63-69,231-235; E/blind.rs:217-235; E/card.rs:937-958,978-983; E/cards.rs:30-37).

Disabled Chicot rounds retain boss metadata and `disabled: true`, while clearing debuffs and restoring Manacle size. Their score can equal a neutral board without their records being identical. Test 2 now asks for exactly that distinction, and test 3 remains consistent with it (P22:55-56,80-83,239-244; E/joker/batch_d.rs:267-287; E/blind.rs:498-539; S/rust_score.py:965-970). Diagnostic B independently confirmed the disabled equivalence and the ten-boss normalized-equality set on the permitted fixture. These results support test executability; the production per-boss builder still has to pass the frozen tests after implementation (P22:223-248).

### 4. Schedule, failures and five attempt counters

The schedule now fixes the denominator even on early failure. For one eligible pair the following counts are implied, in the order `(rb_current, shadow_current, preflight, rb_replacement, shadow_replacement)` (P22:102-108):

| Case | Attempt counts | Denominator | Failures for one injected fault |
|---|---|---|---|
| RB current fails | `(1, 1, 0, 0, 0)` | 2 | 1 |
| Shadow current fails | `(1, 1, 0, 0, 0)` | 2 | 1 |
| Shared preflight fails | `(1, 1, 1, 0, 0)` | 3 | 1 |
| RB replacement fails | `(1, 1, 1, 1, 1)` | 5 | 1 |
| Shadow replacement fails | `(1, 1, 1, 1, 1)` | 5 | 1 |

Thus the later “current failure stops the firing” test wording means **after both current attempts**, as section 3 explicitly requires. For successful current scores with P preflights and S successful preflights, the actual-attempt sum reduces to `2 + P + 2*S`. A builder exception belongs to its enclosing current/replacement attempt; it is not a sixth counted operation. Failed shadows are failed results, not ordinary “none”; tainted firings earn no exposure and an arm difference at such a boundary invalidates evidence (P22:94-108,127-135,251-259). This is implementable with the planned shared scorer path; the old R early-return/continue behavior is reference behavior, not sufficient implementation of RB's new scheduling contract (P22:224-227; R:439-487).

## Must-fix

None.

## Should-fix

None. The implementation interpretations above follow the existing specification; they do not leave an unresolved plan decision (P22:70-78,102-108,118-128,230-259).

## Small diagnostic record

Both diagnostics ran with `PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 ~/.cache/jdvenvs/py-rust023/bin/python -B`. Installed provenance was version 0.2.3, the pinned manylinux wheel, hash `07d093d1ec1669cf76fe2cc6966fb33e35671fc591f442737412ffd16f1025a8`, `official: True`, matching P22:180-184 and S/balatro_wrappers.py:434-480. No Mac access or policy game was used.

**A. Pillar regression.** Start from `Game.new(seed='961020').to_dict()`. Copy deck card 0 into deck position 1, retaining position 1's distinct sort ID; assign opposite `played_this_ante` flags. Make a second snapshot with just those two deck positions exchanged. Construct the existing `R.Estimator` on each with `(deal=961020, visit=1)`. Score each sample using `ShopBoard.best`, R's candidate menu/RNG, a Pillar record, and `debuff=played_this_ante` for hand/deck cards, as in R2:75-108 (R:207-218,257-305; S/rust_score.py:1001-1030; E/blind.rs:233-235).

After retaining original neutral scores, apply this proposed ordering to each estimator, independently:

```python
est.pool.sort(key=lambda c: (
    pv.public_key(c), bool(c['ability'].get('played_this_ante', False))))
for c, sid in zip(est.pool, sorted(c['sort_id'] for c in est.pool)):
    c['sort_id'] = sid
est.pad = r.pad_template(est.pool)
est._combos.clear()
```

Observed output (the first line is before that re-sort):

```text
old_pillar_differences [(17, 120, 135)]
resorted_pillar_differences 0
resorted_history_hands_equal True
index_draws_equal True
neutral_score_changes_from_resort 0 0
fresh_frozen_shadow_equal_original True True
```

**B. Disabled and normalized-equality contracts.** Use only `Game.new(seed='961020')`; debug-add Bull, Bootstraps, Raised Fist and Baron, plus Chicot for disabled cases, set dollars to 50 and ante/blind_ante to 5. Select each boss through the fixture's real SelectBlind setup, following F's probe (`notes/decisions/rust_port/shop22/facts/boss_probe.py:9-17`; API:152-173). For comparisons, copy the resulting hand/deck and joker state, set cards face up, set hands/discards counters to `round_resets.hands/discards` and played/used counters to zero, and give both copies `fresh_rng('NOPEEK102001000')` plus that run seed. Compare the real record to `small_blind_dict(100)` with cleared debuffs over all subsets of hand size 1-5 (S/rust_score.py:965-970,995-1023; API:368-383).

Observed: all **23** non-showdown bosses tested with Chicot retained their boss key and disabled flag, had no debuffed hand/deck cards, restored hand size 8 and gave equal normalized totals. For active Water, Needle, Wall, House, Fish, Wheel, Mark, Mouth, Eye and Serpent, each of the **218** subsets per boss also had equal normalized totals. These are synthetic-fixture checks, not measurements of shop22 exposure or effect (P22:80-83,230-244; E/blind.rs:124-134,295-313,434-468,498-539).

Selected observed first-decision fields illustrate the now-separate contracts:

| Fixture | Actual record/state |
|---|---|
| Active Water | `discards_sub=4`, `hands_sub=None`, `prepped=False`, hands/discards left `4/0` |
| Active Needle | `mult=1`, `hands_sub=3`, `discards_sub=None`, `prepped=False`, hands/discards left `1/4` |
| Active Manacle | `key=bl_manacle`, `disabled=False`, hand size `7` |
| Chicot + Manacle | `key=bl_manacle`, `boss=True`, `disabled=True`, `mult=2`, `dollars=5`, `prepped=False`, hand size `8` |

These agree with the inspected creation, initial-resource, draw and disable paths; none requires the disabled record to equal the neutral Small Blind record (E/blind.rs:95-134,434-435,498-539; S/rust_score.py:965-970; P22:234-242).
