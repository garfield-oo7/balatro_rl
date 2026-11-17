DISAGREE

Fresh independent GPT-6.1-Sol plan review, council round 2, 18 Nov 2026 SGT. Reviewed the draft from `48d32f928`; the working HEAD was `13cddd350e269cf60271ca0cc9de1593a43e183f`, whose only change since that commit is the council-launch campaign-log row. I read AGENTS.md and the campaign protocol first, treated Round 23's recommendations as accepted, and performed only the permitted small fixtures on deal **961020**. No panels, training, commits, or existing-file edits. This report is the sole new file I wrote.

The corrected boss classification and public metadata approach are substantially better. The new Pillar rule, however, makes a previously unused history field score-relevant without adding it to the public pool ordering. I reproduced a dependence on private deck order. There are also two inconsistent acceptance-test boundaries to settle before freezing (MF1-MF3 below; P22:62-75,106-111,212-218; R:207-218; PV:116-125).

## Reference aliases

All references below are file:line; aliases expand to these absolute paths.

- **P22** = [shop22_plan.md](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/shop22_plan.md:1).
- **P21** = [shop21_plan.md](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/shop21_plan.md:1).
- **R1** = [round 1 review](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/advisor/shop22_plan_sol_r1.md:1).
- **F** = [facts.md](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/shop22/facts/facts.md:1).
- **Q** = [owner_questions.md](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/owner_questions.md:893).
- **R** = [replacement_rule.py](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/replacement_rule.py:1).
- **PV** = [public_view.py](/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/public_view.py:1).
- **S/** = `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/scripts/`.
- **E/** = `/home/lostcase/personal_projects/jackdaw-wt/score-api-023/crates/jackdaw-core/src/`, verified at commit `cb107f4d17a10c8e098233678f9c6dae4c020a44`.
- **API** = [engine Game facade](/home/lostcase/personal_projects/jackdaw-wt/score-api-023/jackdaw/core/game.py:368).
- **D/** = `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/data/shop21_rao_952000/shop_baseline/`.

## Disposition of every round 1 item

| Round 1 item | Status | Evidence and remaining issue |
|---|---|---|
| MF1: eight-boss premise and modeled scope | **PARTLY CLOSED** | Thirteen bosses, their history/joker dependence, the corrected groups, and the ten-boss equality set are now explicit; F3 is explicitly superseded and Q1/Q3 corrected (P22:18-26,62-75,243-246; F:73-82; Q:900,902). The new Pillar history input needs a deterministic public tie-break; otherwise the promised unchanged pool leaks private deck order (new MF1). |
| MF2: public per-board builder, own hand size, disabled boss | **PARTLY CLOSED** | Production no longer steps SelectBlind; each base retains its own size minus active Manacle, Chicot selects neutral scoring, and suit/face semantics are specified (P22:51-70). This resolves the original production round-start RNG/passive contamination. The no-peeking contract still fails on the Pillar tie case, and test 2's exact real-round comparison contradicts the disabled-boss neutral record (P22:55-59,212-219; new MF1/MF3). |
| MF3: shadow and first-divergence evidence | **PARTLY CLOSED** | Shadow-vs-control equality includes the first divergent decision, pairs use sort IDs, divergence has three types, and the blind-row boundary is now correct (P22:80-84,106-111,221-222). The event prefix is still stated to include the divergent firing's executed actions; those actions are precisely what may differ (new MF2). |
| MF4: disjoint failure accounting | **CLOSED at specification level**, with implementation clarification recommended | RB current/preflight/replacement and shadow current/replacement failures are separate; tainted firings cannot supply exposure; current failure closes without a swap; an outcome difference at a tainted first boundary invalidates evidence; forced failures are required (P22:86-96,112,117-118,223-224). The new denominator correctly counts two current scores, one shared preflight, and two replacement scores per successful preflight **if those attempts are actually made**. Make that scheduling assumption explicit and test it (SF1). |
| MF5: platform pins and timing/schema comparison | **CLOSED** | Both exact official wheel identities are pinned, common identities retained, provenance is not rewritten, nested visits and actual rule-stream names are specified, and the timing allowlist is finite (P22:163-180). Hashes match S/balatro_wrappers.py:434-439; the raw layouts and timing keys match S/rust_shop_panel.py:107-127,317-330; S/rust_scripted_shop.py:598-599,1483-1513; S/lookahead_hand_rule.py:202-209; R:146-153,685-686. Small stream-name clarification in SF2. |
| SF1: bound only this RB specification/margin | **CLOSED** | The bounded route now names this specification, this margin and three finals, and explicitly calls moving on a resource decision (P22:146-150). |
| SF2: sizing floor is a planning proxy | **CLOSED** | The floor and AO-to-LH transfer are explicitly proxies; sparse boss-dependent divergence may have different variance; N is fixed before confirmation and not extended (P22:136-142). |
| SF3: inherited stop rules and different-pair retention | **CLOSED** | Next-blind rule 4 is explicitly not inherited; the 30-followed-swap minimum is identified as a change; undone-upgrade gating includes both `rb_only` and `other_pair`; type and exit-position counts are printed (P22:119-122). |
| SF4: identity coverage and terminal handling | **CLOSED** | Identity-test coverage is reported without claiming universal equivalence; builder fixtures cover missing paths; FAILED, broken ssh and terminal Linux-unit state wake the owner thread; combined verdict binds input hashes, platform identities and sizing-record hash (P22:171-179,189-198). |

## Must-fix before freeze

1. **Make Pillar's history-dependent pool order independent of the private deck order.** P22 preserves R's pool and samples while adding debuffs from each card's `ability.played_this_ante` (P22:62-70). R sorts with `public_view.public_key`, which includes neither this flag nor any equivalent public play-history tie-break; Python's stable sort therefore preserves the input deck order among equal-key cards. R then renumbers sort IDs but leaves the history flags in that order, and samples those indices (R:207-218,265-278; PV:116-125). The scrub deliberately preserves this flag (S/lookahead_hand_rule.py:238-250). This is a new problem: P21's justification that other retained ability fields are not shown to reach a score no longer holds for Pillar (P21:124-133; E/blind.rs:233-235).

   **Observed counterexample, not an effect estimate:** on synthetic permitted deal 961020, two otherwise identical cards had opposite `played_this_ante` flags. Swapping only their live deck positions moved those flags between canonical pool positions 11 and 12. With the unchanged R draws, an active Pillar board's sample 17 best score changed **120 -> 135**, and its 32-sample mean changed **143.40625 -> 143.875**. No public card or play-history multiset, seed, joker, money, or scoring rule changed. The reproducible diagnostic is below; it uses R's actual pool, draws, candidate menu and ShopBoard plus the proposed Pillar flag assignment (R:207-218,257-305; S/rust_score.py:1001-1030).

   **Required:** freeze an RB-specific public ordering/tie policy that includes the newly score-relevant history, preserving frozen R and the declared shadow/sampling relationship. Add this exact duplicate-card/opposite-history deck-permutation regression to test 4, checking samples including their relevant history, scores and choice. Do not fix it by sorting on live sort IDs, by erasing Pillar's history, or by silently modifying the global observation/public-key identity; P22 freezes unchanged obs/R and explicitly models public history (P22:36-39,65-70,168-169,219-222).

2. **Separate the inclusive decision check from the exclusive action-prefix boundary.** The shadow decision must match control **at** the first divergent firing, but shop actions must match only **before executing** that firing's differing R/RB outcome. P22:106-111 currently requires events equal "through that firing". The existing executor appends the SellJoker and BuyCard events inside the firing, before it returns; a valid `rb_only`/`r_only` swap necessarily adds/removes those events, and `other_pair` may change their keys (S/rust_scripted_shop.py:1382-1398; R:590-592; S/rust_scripted_shop.py:1045-1061). That literal gate rejects the mechanism's intended first divergence.

   **Required:** freeze the event boundary immediately before the first differing swap outcome is executed, retaining all earlier agent and common R/RB actions. Log an event offset or equivalent unambiguous join, since today's event rows have no visit, step or sort IDs (S/rust_scripted_shop.py:1060-1061; S/rust_shop_panel.py:102). Keep the blind-row `blind_no <= blinds_done` boundary and shadow comparison inclusive of the decision. Test valid `rb_only`, `r_only` and `other_pair` boundaries, as well as a genuinely different earlier shop prefix (P22:82-84,106-111,225-228).

3. **Make the engine-oracle test agree with the intentionally normalized scorer.** The production choice "Chicot -> R's neutral Small Blind record" is a reasonable scoring-equivalent shortcut, but that record cannot simultaneously equal the real disabled boss record in **every field**, as tests 2 and 3 currently demand together (P22:55-59,212-218). The engine keeps B's key, `boss: true`, boss mult/dollars and `disabled: true` when disabling; it restores Manacle size and clears boss card debuffs (E/blind.rs:498-539). In the permitted fixture, real Chicot + Manacle retained `key='bl_manacle', boss=True, disabled=True, mult=2, dollars=5`; R's neutral record is `key='bl_small', boss=False, disabled=False, mult=1, dollars=3` (S/rust_score.py:965-970). An exact metadata comparison must fail even when the score shortcut is correct.

   **Required:** state which comparison is exact and which is scoring-equivalence. For active bosses, pin the full first-decision blind record, including `prepped`, Water's `discards_sub` and Needle's `hands_sub`, to the real engine. For disabled bosses, compare restored size, flags and totals against the real disabled round, and compare the chosen neutral record against the declared neutral-record contract. For preview-total comparisons, use the **same public NOPEEK RNG, sampled cards/order and joker state**, and normalize the resource counters to the frozen R counters before comparing. Real SelectBlind changes Water/Needle counters and runs unrelated joker effects/shuffles, which production explicitly omits; Hook otherwise uses a different RNG state (P22:53-61,69-75; E/flow.rs:87-123; E/blind.rs:124-134,360-374). This is a test-contract fix, not a request to add those excluded effects to RB.

## Should-fix

1. **Make the failure-share scheduling invariant explicit.** The denominator `2*C + P + 2*S` is a valid operation count if both current scorers are attempted for each C and both replacement scorers for every successful shared preflight S. Retain it only with that explicit contract, including what happens after either current scorer fails. Otherwise use separately logged actual RB/shadow current and replacement attempt counts plus shared preflight attempts. Inherited R exits immediately on a current failure and continues to later pairs after a replacement failure, so independently calling it twice does not automatically satisfy the new counts or the shared-preflight contract (R:439-469,484-487; P22:86-96). Add denominator/taint fixtures for current failure, shared preflight failure, replacement failure and shadow failure; verify each failure is counted once, never supplies exposure, and an actual arm difference at a tainted shared-state boundary is INVALID EVIDENCE rather than an ordinary nondivergence (P22:91-96,112,223-228). A failed shadow result must never be coerced to a successful "none" decision (P22:80-93).

2. **Name `game_end` explicitly in cross-machine gameplay comparison.** The recorder's streams are `blinds`, `hands`, `game_end`; `events` and `hand_events` are separate driver streams, not recorder event rows (S/blind_recorder.py:4-25,43-50; S/rust_shop_panel.py:102-116). P22:173-177 now uses the correct rule names and missing-stream policy, but still says the recorder's "blind / hand / event rows". Enumerate the expected stream set per arm and include `game_end`, `events` and `hand_events`. The five named timing keys themselves cover the timing values I found; no broader key stripping is needed (P22:175-177; S/rust_scripted_shop.py:598-599,1505-1513; S/lookahead_hand_rule.py:209; R:149,686).

3. **Qualify the owner's "for real" wording with the scorer's normalization.** Q1(a)'s thirteen-boss explanation is corrected, but "played against the coming boss for real" should say the actual first-play boss rules **with R's neutral resources and frozen joker state**, rather than suggesting a full boss-round simulation. Water and Needle do change real round-start resources; they do not change the chosen normalized score (Q:900; P22:69-75; E/blind.rs:124-134). This is already the technical design; align the owner-facing sentence with it.

## Engine and evidence audit: no additional objection

- **Boss record and source of effects.** `preview_play` clones the game, executes PlayHand, then reads that play's `last_score`; it is not a static chips/Mult evaluator (API:368-383). Active Flint/Psychic, Arm and Ox act in scoring; Hook and Tooth act before scoring. The revised thirteen-boss mechanism is consistent with those paths, including history-dependent Pillar and hand-size Manacle (E/blind.rs:124-134,233-235,283-287,315-353,360-386; E/flow.rs:425-440; E/scoring.rs:277-305). The score's total is set before the post-play continuation; later draws do not recompute it (E/scoring.rs:660-678; API:380-383).
- **Suit/face flags.** The plan's bypass-debuff/non-flush suit semantics match the engine: Stone returns false, Wild returns true, Smeared joins colors. Plant's boss face predicate includes Pareidolia even for Stone. Determine these from each candidate board's active, nondebuffed jokers, matching the engine's membership predicate (P22:62-66; E/blind.rs:217-231; E/card.rs:937-958,978-983; E/cards.rs:30-37). No need to step SelectBlind in production to obtain these predicates (P22:53-66).
- **Chicot and size.** Disabling boss effects is supported by the engine's SettingBlind event and Manacle restoration. Taking size from each post-trade base preserves Juggler/Stuntman/Turtle Bean passive changes instead of overwriting them with the current board's size. Excluding unrelated SettingBlind effects is now explicit (P22:53-70; E/joker/batch_d.rs:267-287; E/blind.rs:529-539; R:274-305; P21:156-165). See MF3 for the oracle distinction.
- **The ten-boss set.** I found no counterexample to equality under the plan's neutral round counters and reset Mouth/Eye history. Water/Needle effects originate in SelectBlind resource changes, which RB excludes; Wall changes target, not this hand total. House/Wheel/Mark flip on draw; Fish prepares a later draw. Empty Mouth/Eye history accepts the first hand; Serpent changes a later draw count (P22:69-75; E/blind.rs:124-132,295-313,350,441-468; E/flow.rs:166-170; E/scoring.rs:660-678). In the permitted fixture with **Bull, Bootstraps, Raised Fist and Baron together**, I compared all **218 subsets per boss** on the same normalized cards, counters and NOPEEK RNG against a neutral Small Blind: **zero total differences for each of Water, Needle, Wall, House, Fish, Wheel, Mark, Mouth, Eye, Serpent**. This is fixture evidence supporting the inspected paths, not proof for every possible board or a forecast of exposure. It does not imply equality to an unnormalized real Water/Needle round (P22:69-75).
- **Shadow and exposure.** Distinguishing RB-only, R-only and different-pair decisions by held/offer sort IDs is correct. Checking shadow against actual control only on their shared prefix is correct; after divergence it is a counterfactual at RB's state, not control's actual state. Tainted firings must not earn exposure. No-divergence games retain full gameplay/step equality (P22:80-96,106-118,131-135). MF2 fixes the remaining action-boundary wording.
- **Pins and timing.** The two wheel hashes exactly match `OFFICIAL_WHEELS`; the installed Linux wheel also reported the expected identity with `official: True`. Historical baseline identity contains the macOS wheel and the frozen R/AO/LH/obs blocks, so retaining both real platform identities is the right replacement for wholesale historical identity equality (P22:163-170; S/balatro_wrappers.py:434-480; D/shop13c_s1+ov2+shopLH2RAOa4/identity.json:1-14; S/rust_shop_panel.py:190-245). Game rows contain nested visits; rule logs are lifted into raw streams and the checkpoint stores `row`, `events`, `hand_events` plus those streams. The plan's timing allowlist covers nested LH/R logs, R summary seconds and visit valuation/decision seconds while retaining scores, hashes, seeds and targets (P22:171-179; S/rust_shop_panel.py:317-330; S/rust_scripted_shop.py:1483-1513; S/lookahead_hand_rule.py:202-209; R:146-153,685-686). No Mac job or remote diagnostic was launched by this review.
- **Inference and routes.** The fixed-copy, deal-paired comparison, exposure-first gate, descriptive wins, proxy sizing and specification-specific bounded route remain coherent; the fixes above do not require new confirmation deals or changing the +0.15 effect bar (P22:127-150). This review does not re-estimate shop21's historical effect; it checks shop22's proposed mechanism and evidence contract.

## Reproduction of the new Pillar counterexample

Run read-only with the requested Python, `-B`, `PYTHONDONTWRITEBYTECODE=1`, and `OPENBLAS_NUM_THREADS=OMP_NUM_THREADS=MKL_NUM_THREADS=1`. This creates a synthetic duplicate card using only deal 961020. It does not play a policy game. `scores` uses the proposed Pillar debuff flag and otherwise the existing R estimator/ShopBoard (R:207-218,257-305; S/rust_score.py:1001-1030; E/blind.rs:233-235).

```python
import copy, sys
sys.path.insert(0, 'scripts')
from jackdaw.core import Game
import replacement_rule as r
import rust_score as rs

d = Game.new(seed='961020').to_dict()
cards = d['areas']['deck']
a = copy.deepcopy(cards[0])
b = copy.deepcopy(a)
b['sort_id'] = cards[1]['sort_id']
a['ability']['played_this_ante'] = True
b['ability']['played_this_ante'] = False
cards[0], cards[1] = a, b
e = copy.deepcopy(d)
e['areas']['deck'][0], e['areas']['deck'][1] = (
    e['areas']['deck'][1], e['areas']['deck'][0])
x, y = r.Estimator(d, 961020, 1), r.Estimator(e, 961020, 1)

def scores(est, base):
    sb, size = est.shop_board(base), est.size(base)
    jokers, _ = r.ao_order(base)
    def pillar(board, context):
        board['blind'] = dict(rs.small_blind_dict(100), key='bl_pillar',
                              boss=True, mult=2, dollars=5, prepped=True)
        for area in ('hand', 'deck'):
            board['areas'][area] = [
                dict(c, debuff=bool(c['ability'].get('played_this_ante')))
                for c in board['areas'][area]]
    return [sb.best(draw[:size], est.combos(k, size), jokers, base['hands'],
                    size, base['game']['probabilities_normal'],
                    f'NOPEEK{est.seed_base + k}', control=pillar)
            for k, draw in enumerate(est.draws)]

sx, sy = scores(x, d), scores(y, e)
print([(i, a, b) for i, (a, b) in enumerate(zip(sx, sy)) if a != b])
print(sum(sx) / len(sx), sum(sy) / len(sy))
```

Observed stdout:

```text
[(17, 120, 135)]
143.40625 143.875
```

The only scored change between the two fixture inputs is the private ordering of equal-public-key cards with different public play histories; the required fix is to make that history part of deterministic RB construction (MF1), not to interpret these fixture totals as a result for shop22.
