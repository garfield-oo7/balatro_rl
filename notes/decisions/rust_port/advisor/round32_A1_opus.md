DISAGREE

# Round 32 amendment A1: Opus council seat, round 1 (24 Nov 2026)

Reviewer: Opus 5.5 (high), read-only. Inputs: `round32/amendment_A1.md`; `round32_plan.md` v4 sections 2, 4.1, 4.2 and
4.3 (K4-K6); `advisor/round32_code_review_sol_r1.md` (open points 3 and 17, "Amendments needed");
`round32/facts/phase0_code.md`; jackdaw v0.2.3 source (`/tmp/round31_f3ab/jd023/crates/jackdaw-core/src`); the
build resolver `scripts/round32_rules.py` at eabbfa947 (the build-report head, identical in the three `t3-*` worktree
copies and in Sol's review tree `/tmp/round32_cr_sol1/tree`). That resolver predates the fixes; `fix_brief_B.md:18`
tells the fix child to implement A1 "exactly as amended", so the amendment text governs, not the code.

## One blocking point: the text does not say whether a Stone Card may be selected

**Engine fact.** For both cards, engine legality allows any hand card in a tuple of `min_highlighted`..`max_highlighted`
cards (`consumables.rs:278-286`, `mod_num = min(5, max_highlighted)`). The Star, The Moon, The Sun and The World
allow 1-3 cards and The Hanged Man allows 1-2. The engine does not stop a Stone Card from being selected. The text
must therefore settle it, and it does not:

- **Suit Tarot.** The objective counts "ranked cards outside that suit", but the requirement covers "every selected
  card". Plan 4.2 treats Stone Cards as unranked ("the non-Stone public pool", "no ranked card"). The text does not
  say whether a Stone Card is "outside that suit", that is, whether it may join a tuple without being counted.
  Example: the preferred suit is Hearts, The Sun is in the pack, and the dealt hand is `[0] Stone (base Clubs),
  [1] 5 Spades, [2] 9 Hearts, [3] K Diamonds`. If a Stone Card may join, the tuples (0,1,3) and (1,3) tie at 2
  ranked cards, and the smallest tuple is (0,1,3). If it may not, the only candidate is (1,3). A different tuple
  changes the target-card identities, and plan 4.1 compares K6 picks by those identities.
- **The Hanged Man.** The text does not say whether a Stone Card "has a rank outside the preferred rank". If it does,
  "maximize the number selected" makes the rule destroy it. Its place in "the sorted list of their ranks" is then
  undefined. Example: the preferred rank is 7, and the dealt hand is `[0] Stone, [1] 7 Hearts, [2] 3 Clubs,
  [3] 7 Spades`. One reading gives (0,2), destroying the Stone Card. The other gives (2).

Two builders can therefore pick different tuples from the same public state. Settling that is the purpose of A1
(review open points 3 and 17). The resolver at eabbfa947 already excludes Stone Cards from both selections
(`round32_rules.py:245-252`, `_rank_of_brief` and `_suit_of_brief` return None for `m_stone`). The replacement
below therefore writes down what the reviewed code does and needs no change in behaviour.

A second, smaller gap is closed in the same text. "Suit" and "rank" are not defined for a Wild Card, whose base suit
differs from Balatro's "counts as every suit". The plan's preferred-suit count and the resolver both use the base
suit, so the replacement says so.

## Verbatim replacement text

Replace item 1's quoted text with:

> A Suit Tarot is available only when its output suit equals the preferred suit. Every selected card must be a ranked
> (non-Stone) card whose base suit is not the preferred suit; a Wild Card counts as its base suit only. Among
> engine-legal tuples meeting this requirement, select the one with the most cards. Break ties by the
> lexicographically smallest tuple of displayed hand positions.

Replace item 2's quoted text with:

> For The Hanged Man, every selected card must be a ranked (non-Stone) card whose base rank is not the preferred rank.
> Among engine-legal tuples meeting this requirement, maximize the number selected. Then minimize the list of their
> base ranks, Ace high, sorted ascending and compared element by element. Break remaining ties by the
> lexicographically smallest tuple of displayed hand positions.

Add under "Effect": "Stone Cards are never selected by either card; suit and rank are the base suit and rank, as in the
preferred rank and suit. This matches the resolver at eabbfa947 (`round32_rules.py:245-252`)."

With Stone Cards excluded and the count maximized, every tied tuple has the same length, min(max, number of eligible
cards). The lexicographic tie-break never compares tuples of different lengths.

## Checks that pass (no change needed)

- **Public inputs only.** The inputs are the preferred rank and suit, taken from the public pool (plan 2, 4.2), and
  the opened pack's ordered dealt hand, which is public state (plan 2). The consumable's key is on the shelf or in
  the pack. Face-down cards matter only when K4 is used later in a blind, and plan 6.3 (line 415, "K4 tries only
  visible targets") already covers them.
- **Engine-checkable.** Legal tuples come from the captured card mask and `min`/`max` (`round32_rules.py`
  `legal_tuples`, which enumerates `itertools.combinations` over sizes min..max). Base rank and suit are in every card
  brief. The suit mapping is Star to Diamonds, Moon to Clubs, Sun to Hearts and World to Spades
  (`round32_rules.py:48`, the game's mapping).
- **Not zero by construction.** In any state, exactly one of the four Suit Tarots matches the preferred suit. Almost
  every hand holds a ranked card of another suit and a ranked card of another rank. If there is no preferred rank,
  the hand has no ranked card (the hand is part of the pool), so The Hanged Man is unavailable. That agrees with 4.2's
  "no preferred target".
- **No clash with other clauses.** The "unavailable / unknown" sentence of 4.2 still applies. K4's trigger does not
  depend on a legal tuple, so K4 buys a Suit Tarot that does not match the preferred suit and keeps it unused, as
  K4 already says. K5 and K6 need "a legal preferred tuple", which these clauses now define completely. Maximizing
  the count refines the original wording ("targets outside it"; "lowest ranks first") and does not contradict it.
  The tie-break matches the reading accepted in review open point 2. No gate, cap or other rule is touched.

## Non-blocking note

The amendment's opening reference to "A1 and A2" in Sol's review is right: Sol's two items A1 and A2 became this
document's items 1 and 2. The amendment's name, A1, refers to the whole document, not to Sol's item A1 alone.
