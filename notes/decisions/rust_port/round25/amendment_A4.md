# shop25 amendment A4 (IN EFFECT on the owner's direct instruction, 20 Nov 2026): non-binding interim looks

Status: **IN EFFECT** from the campaign-log row `amendment` naming this file's sha256, on the owner's direct
instruction. Written before any interim number was computed. Sent to the council (Sol + Fable 5.2, the owner's
council for this verdict) for review alongside the first interim look; if the council objects, the looks stop and its
findings are logged.

## Why
Owner, 20 Nov 2026 about 02:00 SGT, after the thread explained that the plan is fixed-N with no interim analysis:
"So just keep a running analysis ... You can run a fable 5.2 analysis to go through." Which analysis the owner
sees is the owner's decision; this amendment fixes the guard rails so the pre-registered Stage B verdict keeps its
meaning.

## Change
1. **Interim looks are descriptive and non-binding.** The thread may compute, on the finished and spot-checked chunks
   only, the deal-paired P = LH2RRAOa4 - LH2RAOa4 (mean blinds; per deal the mean over the three copies), its sd and a
   naive 95% interval, per-copy differences, and the exposure counts (games with any RR reroll, games with an RR-only
   swap), with `scripts/shop25_interim.py`. Each look is saved as `round25/interim/interim_<UTC stamp>.txt` and
   committed, with the chunk list it used.
2. **Nothing may act on an interim look.** Stage B runs to N = 1,250 whatever an interim shows: no early stop, no
   change to N, block, arms, dispatch, the exposure gate or any amendment may cite an interim number. Dispatch keeps
   using only availability, power and completion.
3. **The verdict is unchanged.** It comes only from the pre-registered final analysis (`shop25_check.py validity` then
   `stage-b`) on all 1,250 deals, in the plan's order. Interim intervals are labelled "interim, not a test": they are
   not corrected for repeated looks and are never quoted as a result.
4. **Disclosure.** The Stage B readout and the write-up list every interim look (time, deals covered) and state that
   the owner saw them and that none was acted on.

## Questions for the council
- Q1: Do items 1-4 keep the final Stage B verdict valid (fixed N, no action on interim numbers)?
- Q2: Is anything in the interim script's computation different from the plan's primary P?
