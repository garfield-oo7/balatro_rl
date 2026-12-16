# Owner scope statements for the Tarot and card-order work (16 Dec 2026)

Recorded verbatim in substance, for the build plan. Times SGT.

1. Hand rearranging is a core mechanic and the agent should have it: "we should be able to rearrange our hands full
   stop". It must cover Death (choose which card is converted) and, the owner asked, "respecting parts" (unclear: read
   as Spectral packs, to be confirmed).
2. Moving a card many places in one go is expected (example: take a 2 from the end of the hand and convert it into a
   King with Death).
3. Played-card order matters beyond Death. Owner's examples: a straight A K Q J 10 with Photograph and Hanging Chad,
   where a face card goes first so Hanging Chad retriggers it and Photograph's X2 fires each time; a Lucky card moved
   to the front so Hanging Chad retriggers its roll.
4. Prefer not restricting the agent: "the main idea is not to restrict the agent and let it freely explore the game".
5. Joker order per hand during a blind (expert transcripts): keep in mind, not now (`notes/design_ideas.md`).

Agent's correction (16 Dec): the earlier reply said hand order matters only for Death and played-card scoring order.
Held-card order also matters when held-in-hand effects mix +Mult and xMult (for example Shoot the Moon's Queens and
Baron's Kings are scored left to right) (inferred from the game's left-to-right scoring; not checked in jackdaw).

## Joker order learned, not scripted (owner, 16 Dec, about 18:55 SGT)

The aim is for the network to learn, by itself, the expert habit seen in the Balatro University transcripts: reordering
jokers several times during a blind, depending on the hand or discard about to be made. The owner accepts a possible
drop in win rate from removing AO and making these changes: "this is something that needs to be done".
