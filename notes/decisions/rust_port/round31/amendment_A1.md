# Round 31 amendment A1: the plan council r3 should-fix items (23 Nov 2026, written before the build)

Applies to `round31_plan.md` v3 (FROZEN, sha256 9999c71ab8af52829fcc78ed828a562522c58c79576bad49279582b5e6be4fc2).
Plan council r3 passed with both seats AGREE on v3 as written (`advisor/round31_plan_{sol,opus}_r3.md`). Each seat
listed non-blocking should-fix items. A1 takes exactly those items, in the seats' own wording, and nothing else. It
takes effect before any Round 31 code is written. Where A1 and v3 differ, A1 wins.

1. **Stop 6 scope (Sol r3).** Stop 6 reads: "U below the matching executed control total at any supported plain
   archived candidate through and including the cut, or at any such candidate in a replay with zero LD actions." The
   checker and its fixtures make this scope explicit.
2. **The smoke's dispatch (Sol r3, Opus r3 item 2).** F8's smoke runs on the Mac at W = 12 through the section 4
   dispatcher, with its per-game checker gate, as one block of the 36 smoke games in hash order with **no cell
   barriers**, so that 12 games run at once as in the pilot and r is measured under the pilot's load. The phrase
   "`--chunks 12`" is dropped: the old CLI chunk scheduler cannot enforce the per-game checker gate.
3. **Wording (Opus r3 items 1 and 3).** In section 4's cap paragraph, "four jobs" means the four groups (staging and
   storage units). In F7, "each cell launch" reads "each cell opening", since workers carry across cells.
4. **The build list (Opus r3 item 4).** Section 7's build includes the new dispatcher's parts by name: cell barriers
   for the pilot (none for the smoke, item 2), the per-game checker gate that releases a worker, the hard deadline,
   power-pause intervals logged on the same monotonic clock as the game timers, and the live pre-action step attached
   to replayed shop and pack events.

Expected effect on cost (Opus r3, simulated on the archived seconds of all 1,245 games at 12 workers): the cell
barriers add about 0.10 to the elapsed factor (1.002 to 1.106); with Round 30's measured 1.096 that gives about 1.2,
under the frozen f = 1.42 that prices the start rule.
