# Round 34 lever decision (council passed, round 2, 27 Nov 2026)

Council: Sol (codex gpt-6.2-sol, high, normal speed) and Opus (claude-opus-5-5, high) vote (AGENTS.md "Autonomy").
Round 1 also had two independent, non-voting seats at the owner's request: GLM 5.3 (OpenCode Go, high) and Gemini 4
Neon (high).
- r1 (`lever_brief.md`), no vote by design. Sol: the P copies inside the baseline stack. Opus: RR78K, a keep lock
  (likely close-out). GLM: a scripted deck-construction rule. Gemini: `shop_score` features and training.
- r2 (`lever_brief_r2.md`, statements S1-S5): **Sol AGREE, Opus AGREE** on all five, no blocking objection. Both
  `ORDER: A, B`. Seat notes: `advisor/round34_lever_{sol,opus,glm,gemini}_r1.md`, `advisor/round34_lever_{sol,opus}_r2.md`.

## The lever (S3 choice A)

**Deploy the three existing Stage C P slot-1 copies (`shop26c2p1_s{1,2,3}+ov2`) in the unchanged LHF2RR78AOa4 stack,
against the shop13c parents (`shop13c_s{1,2,3}+ov2`).** No training. The claim is about deploying three fixed copies,
so the deal is the unit (both seats). A HELPS verdict swaps the baseline network: the learned shop's first entry into
the headline stack.

Basis (Opus r2, coordinator-checked against `data/jackdaw_0.2.3/per_seed.csv`): the shop19 copies, trained by the same
+1M recipe from the same shop13c parents, beat their parents on the 300 panel deals in the AO arm by **+0.280 blinds**
(15 of 18 copies above their parent; wins 134 of 5,400 vs 8 of 900, descriptive). Opus r2 also reports that the
shop10v to shop13c gain carried into an LH stack (difference -0.040, SE 0.068). Sol's slot-1 copies rank 2nd, 2nd and
1st of five in their lineages (Opus r2).

## Agreed statements

- **S1.** RRL and the R/RR teacher stay closed. (b2) stays unresolved; its 7,342 played games are descriptive
  (+0.650 blinds, SE 0.038). Brief r2 items 1-9 are the council's facts, with Opus r2's two additions: item 3 is
  superseded by the shop19 same-parent comparison above; item 7's "2.5-5 times" is the evaluation ratio, and in training
  Opus estimates a shop_score lane at 10-25 times a plain lane.
- **S2.** No RR78K build and no (b2) completion run. Candidate 2 and the keep part of RRL close on the measured keep
  channel (about +0.02 blinds per game).
- **S3.** Choice A (above). Opus blocks C (GLM's deck rule) as stated; neither seat blocks B (`shop_score`), which is
  second in both orders.
- **S4.** Round 34 does not train. What makes the next round train (Opus r2 section 4): a HELPS verdict for A opens
  more +1M continuations as the training route; Sol r2 would put a cheaper public score feature first once a priced
  scorer and same-state evidence exist.
- **S5.** Review weight: full review (at most 3 rounds) for code that changes play or admits evidence (route
  admission, model and deal pins, archived-control identity, validity and completeness, gate and interval arithmetic);
  one round for logging, formatting and input validation of files the code writes; one real-job smoke per changed
  launch path; one blind Gemini code review of the evidence-admitting code; one GLM recompute of the verdict numbers.

## First step (both seats)

1. Admit one new named LHF route: pinned code, official Rust wheel, obs v2, greedy, the six model hashes, explicit
   copy-deal lists for the smoke, pilot, fresh and panel stages. LHF, RR78 and AO scopes unchanged.
2. A 24-game smoke on the run host: 12 parent replays against Round 29's archived `world_*` outcomes
   (`data/round29_lhf_980000/`), 12 candidate games.
3. Pilot: the three P copies on the first 300 deals of 980000-980999 sorted by ascending SHA-256 of
   `round34-fixed-p1-v1:<deal>` (900 games), paired with Round 29's stored LHF2RR78AOa4 controls (31 parent wins, Sol
   r2 reproduced). About 2.5-3 active Mac hours, 0.5 GB.

## Left to the pre-registration and its plan council (non-blocking in r2)

- **The pilot kill.** Sol r2: stop below 8 net wins (39 P wins vs 31; about 11% pass at zero lift, 60% at +1.00 point).
  Opus r2: stop unless paired blinds >= +0.10 and net wins >= 0 (18% null pass, 46% for a blinds-only +0.25 gain); or
  Sol's gate plus "paired blinds >= 0". Both seats accept either; the freeze picks one, with Opus r2 section 3.2's
  table as evidence.
- **The fresh verdict's primary.** Sol: wins (paired 95% interval wholly above zero). Opus: blinds (paired 95% interval
  above zero) with the win point estimate at least zero, as in Rounds 27 and 29.
- **Further stops (both):** the fresh stage prices above 30 active Mac hours; the pilot's spread implies a fresh
  80%-power detectable effect above 1.00 win point (or 0.25 blinds); any smoke parent replay differs from Round 29;
  any missing or invalid game.
- **After a pass:** fresh 1,500 deals 927000-928499, both arms, about 24-28 active Mac hours; then the panel
  100000-100299 (stored parent rows exist; candidate arm about 2.5-2.9 h). Recheck the ledger at freeze.

## Owner directions in force (27 Nov)

- GLM 5.3 and Gemini sparsely: one blind Gemini code review at the build, one GLM recompute at the result.
- Price from measured Mac runs; review effort on code quality.
- Once preparation and testing are done, launch on the MacBook without asking again (power rule and sizing apply).
