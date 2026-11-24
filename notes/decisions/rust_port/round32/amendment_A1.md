# Round 32 amendment A1 (24 Nov 2026): target-count priority for Suit Tarots and The Hanged Man

Written before any Phase 1 game or rule count exists. Source: the fresh Sol code review r1
(`advisor/round32_code_review_sol_r1.md`, "Amendments needed before exposure is read", A1 and A2), which ruled that
the frozen plan v4 (sha256 3945a7c15515f20f...) section 4.2 leaves the tuple size and preference order open for these
two cards, so a builder's choice could change a rule's first actionable decision (build report open points 3 and 17).
The texts below are Sol's, verbatim. They replace the matching clauses of section 4.2's **Targeting (U_T)** bullet;
everything else in the plan stands.

1. **Suit Tarots (Star, Moon, Sun, World).** Replaces "Suit Tarots (Star, Moon, Sun, World): the preferred output suit,
   targets outside it.":

   > A Suit Tarot is available only when its output suit equals the preferred suit. Select the engine-legal tuple with
   > the most ranked cards outside that suit, and require every selected card to be outside that suit. Break ties by the
   > lexicographically smallest tuple of displayed hand positions.

2. **The Hanged Man.** Replaces "Hanged Man: eligible cards outside the preferred rank, lowest ranks first.":

   > For The Hanged Man, require every selected card to have a rank outside the preferred rank. Among engine-legal
   > tuples maximize the number selected. Then minimize the sorted list of their ranks, with Ace high. Break remaining
   > ties by the lexicographically smallest tuple of displayed hand positions.

Effect: K4, K5, K6 (L_T) choices for these five cards. No other rule, gate or cap changes. Review: the Opus council seat
(`advisor/round32_A1_opus.md`); Sol proposed the text.
