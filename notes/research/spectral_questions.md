# Spectral cards in the RL project: questions for the owner (round 1)

Drafted 8 Nov 2026 from `notes/research/spectral_cards.md` and the spectral-fixes thread's
`notes/upstream/jackdaw_spectral_fixes.md`. Sent to the owner once the upstream PR work is finished (owner's order,
8 Nov). Answers and the rule taken from each are recorded below each question.

Facts the questions rest on:
- Spectral packs are offered about 0.83 times per game (51% of games see at least one), about one ante in five.
- Shop C never opens one. The pre-shop01 own-shop networks (run07-run10) open some blind. shop01/shop01b open only Buffoon packs.
- C3 (shop C plus Tarot packs valued by the before/after deck test) measured no difference from C: +0.18 ± 0.27 blinds.
- The jackdaw we train on (Python, 42404f6) has the Spectral bugs M1-M5. Upstream deleted the Python engine in 0.2.0
  (Rust since 23 Oct), and the Rust version already behaves like the real game. No upstream fix will ever reach
  42404f6.

## Questions (most decision-relevant first)

1. **[blocking] Which simulator would Spectral work run on?** Our pinned Python jackdaw has the bugs, and upstream
   will never fix it.
   - (a) Patch the five behaviours in our own copy of 42404f6, e.g. a small patch module applied by our wrapper,
     with a test per bug against the vanilla Lua.
   - (b) Move the whole project to the Rust jackdaw first. That is a large job: rewrite the wrappers, replay every
     baseline. The speed gain was measured on 31 Oct (`notes/decisions/rust_speed_measurement.md`).
   - (c) Keep Spectrals out of play until we move anyway.

   Recommendation: (a). It is small, keeps every earlier result comparable, and the Rust move stays its own decision.
2. **[blocking] How should Spectrals enter the agent?**
   - (a) A teacher first: shop C learns to open Spectral packs and pick with the before/after deck test (a "C4" arm,
     the same route as C3), measured on the panel. Only if it helps, clone it into the shop head.
   - (b) Let the network learn Spectrals in its own shop (shop_actions already shows what is in a pack).
   - (c) Both at once.

   Recommendation: (a). Every shop skill so far has come from cloning a teacher.
3. **[blocking] Which Spectrals are in scope for the first version?**
   - (a) The safe deck-builders and the jackpots: the four seals, Cryptid, Aura, Familiar, Grim, Incantation, Sigil,
     Immolate, Black Hole, The Soul. Skip Hex, Ankh, Wraith, Ectoplasm and Ouija.
   - (b) All 18.
   - (c) Only the jackpots (The Soul, Black Hole).

   Recommendation: (a). The skipped five destroy jokers, zero your money or cost hand size, which needs a longer
   view than the one-hand test values.
4. **[blocking] What counts as success, given the likely small effect?**
   - (a) Pre-register one panel of the C4 teacher against C3 (or C) with the usual rule, and accept "no measured
     difference" as an answer. About 19 core-minutes per training seed.
   - (b) Skip the measurement and go straight to cloning.

   Recommendation: (a).
5. **[refining] Your play: when do you open a Spectral pack?**
   - (a) Always, when you can afford it.
   - (b) Only with money to spare above a reserve (how much?).
   - (c) Only early (Ante 1-3), or only late.

   Recommendation: tell me your rule; the default would be (b) at shop C's reserve.
6. **[refining] Your play: which card gets a seal?** For example, Red Seal (scores twice) on the card you play most
   (an Ace, or a face card for pairs), Gold Seal ($3 when scored) on any scoring card, Blue Seal on a card you keep
   in hand. Recommendation: describe your rule; the default would be the card that raises the deck test's score
   most.
7. **[refining] Would you ever take Ectoplasm?** It gives one joker an extra slot but costs hand cards, more each
   time (1, then 2, then 3).
   - (a) Never.
   - (b) Once, late, when slots are the bottleneck.
   - (c) Yes, whenever offered.

   Recommendation: (a) for version 1.
8. **[refining] The two jokers that make Spectrals (Seance: a Straight Flush makes one; Sixth Sense: a lone 6 as the
   first hand makes one).** Neither was bought in 300 games.
   - (a) Leave them to the existing valuation.
   - (b) Value them in the teacher.

   Recommendation: (a).
9. **[refining] Skipping blinds for the Ethereal Tag (a free Spectral pack).** Our hand-play networks never skip.
   - (a) Out of scope.
   - (b) In scope.

   Recommendation: (a).
10. **[refining] A better observation for a Spectral you hold outside the shop** (today it is one number). Version 1
    would use pack Spectrals on the spot, so it is not needed yet.
    - (a) Not now.
    - (b) Add it with version 1.

    Recommendation: (a).

## Answers (owner, 8 Nov 2026, through pop-ups)

1. **Move to the Rust jackdaw** (not the recommended patch). Rule: Spectral work runs on Rust jackdaw; the move
   comes first. Follow-up asked: confirm the scale (wrappers rewritten, baselines replayed).
2. **Both at once**: a teacher and the network exploring by itself.
3. **All 18 cards.** Conflicts with answer 7; follow-up asked.
4. **Pre-registered panel**, "no measured difference" accepted.
5. **No fixed rule**: "let the teacher and the network also explore by itself rather than me having to constrain its
   behaviour; Balatro is a contextual game; I want to see how it explores and learns on its own."
6. **It depends on the situation, and scoring alone cannot value seals.** Owner: a scoring test would never pick
   Blue or Purple. Purple gives a Tarot on discard (can be powerful). Blue gives a Planet (can be game-winning). Red
   retriggers, very strong on Steel or Lucky cards. Gold is economy. "Depends on what is offered and what is right
   for the game." Rule: no one-hand scoring valuation for seals; they need a longer-horizon value or learning.
7. **Never take Ectoplasm in v1.**
8. **Ignore Seance and Sixth Sense** (a Straight Flush is too hard to play): no special valuation.
9. **No blind skipping**: not a mechanic to learn now.
10. **Add a proper held-Spectral description in v1.**


### Follow-ups (same round)
- A. **The Rust move is its own piece of work, done first.** A separate thread gathers facts, gets an advisor plan,
  and brings it to the owner for approval; Spectral work starts after the move and the baseline replays.
- B. **17 cards: all but Ectoplasm** in v1.
- C. **The teacher only opens Spectral packs; the network learns which card and which target by RL.** No scripted
  pick rule, no one-hand scoring valuation for seals.

### What the round settles
1. Order: Rust jackdaw move (with baselines replayed) -> Spectral v1.
2. Spectral v1: shop C opens Spectral packs (when and how much money still to be set by the plan, since the owner wants
   no fixed rule from their play); the network picks the card and its target and learns from its own outcomes; 17
   cards (Ectoplasm masked); a proper observation for held Spectrals; no blind skipping; Seance and Sixth Sense not
   special.
3. Judged by one pre-registered panel; "no measured difference" is an acceptable answer.

### Owner decision after the round (8 Nov 2026, ~23:10 SGT)
"Move to the Rust development of jackdaw-balatro rather than sticking to the Python implementation ... port all of our
work from Python to Rust." The go/no-go is settled: GO. Relayed to the running Rust-upgrade thread
(mcp:f39c3c4d-34db-4f61-bfed-001b214b9cfd), whose plan comes back to the owner before anything is built.
Owner, same evening: every stage of the port reviewed by GPT-6.1-Sol and Claude Opus in parallel, both must agree;
port one-to-one (only Rust's game-rule fixes differ, each listed); the council's joint agreement stands in for the
owner's plan approval; then the project continues on Rust. Relayed to the upgrade thread.

### Review rule change (owner, 9 Nov 2026, about 18:20 SGT, relayed by the Rust port coordinator)
Every council or independent review is now one reviewer: GPT-6.1-Sol (T3 `delegate_task`, `codex`, `gpt-6.1-sol`,
reasoningEffort high, serviceTier priority), read-only, a new task per round with the earlier findings. No Opus 5.5
reviewer (finished Opus reviews stay on the record). Pass: Sol says AGREE with no open objection; at most 3 rounds, then
the owner. Still: check every Sol claim against the code; the built-in advisor tool is allowed; no Fable sub-agents.
Covers any further review of the Spectral work and PR #45.
