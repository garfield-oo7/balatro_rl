# Round 32 amendment A1 v2 (24 Nov 2026): target-count priority for Suit Tarots and The Hanged Man

Written before any Phase 1 game or rule count exists. Source: the fresh Sol code review r1
(`advisor/round32_code_review_sol_r1.md`, "Amendments needed before exposure is read", A1 and A2), which ruled that
the frozen plan v4 (sha256 3945a7c15515f20f...) section 4.2 leaves the tuple size and preference order open for these
two cards, so a builder's choice could change a rule's first actionable decision (build report open points 3 and 17).
v1 used Sol's texts verbatim; the Opus seat (`advisor/round32_A1_opus.md`) DISAGREED on one point (whether a
Stone Card may be selected, and base suit and rank for Wild Cards) and gave the replacement texts below, which keep
Sol's sentences and add those definitions. The texts below are Opus's, verbatim. They replace the matching clauses of section 4.2's **Targeting (U_T)** bullet;
everything else in the plan stands.

1. **Suit Tarots (Star, Moon, Sun, World).** Replaces "Suit Tarots (Star, Moon, Sun, World): the preferred output suit,
   targets outside it.":

   > A Suit Tarot is available only when its output suit equals the preferred suit. Every selected card must be a
   > ranked (non-Stone) card whose base suit is not the preferred suit; a Wild Card counts as its base suit only. Among
   > engine-legal tuples meeting this requirement, select the one with the most cards. Break ties by the
   > lexicographically smallest tuple of displayed hand positions.

2. **The Hanged Man.** Replaces "Hanged Man: eligible cards outside the preferred rank, lowest ranks first.":

   > For The Hanged Man, every selected card must be a ranked (non-Stone) card whose base rank is not the preferred
   > rank. Among engine-legal tuples meeting this requirement, maximize the number selected. Then minimize the list of
   > their base ranks, Ace high, sorted ascending and compared element by element. Break remaining ties by the
   > lexicographically smallest tuple of displayed hand positions.

Effect: K4, K5, K6 (L_T) choices for these five cards. Stone Cards are never selected by either card; suit and rank
are the base suit and rank, as in the preferred rank and suit. This matches the resolver at eabbfa947
(`round32_rules.py:245-252`). No other rule, gate or cap changes. Review: Opus r1 DISAGREE with this replacement (`advisor/round32_A1_opus.md`); Sol r2 check of v2
(`advisor/round32_A1_sol.md`).
