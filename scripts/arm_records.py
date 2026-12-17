"""Arm names that recorded results carry. Names only: no arm here is played by any code in this checkout.

The scripted-shop arms and their flag table (`rust_scripted_shop.ARMS`) left the tree in the AO cut of 18 Dec 2026
(notes/decisions/v3/ao_cut/); the code stays in git history. Their results stay in `data/` and the job folders, and
these sets keep them readable and checkable (`ao_check.py`, `finalize_panel.py`, `v3_eval.py --summary-only`).
`tests/test_ao_rule.py` pins every set.
"""
from __future__ import annotations

# The arms whose AO (`ao`) or AO2 (`ao2`) flag reordered the jokers at shop exits, frozen as of 16 Dec 2026 (owner:
# "There should be no scripts at all anywhere"). A results file of one of these arms must show that its reorder ran.
AO_ARMS = frozenset({
    "AO", "AO1C", "AO1SC", "AO2", "AO26", "AOS", "AOV", "FAO", "FSAO", "KfAO", "KfAO2", "KkAO", "KkAO2", "LH2AO",
    "LH2AOa1", "LH2AOa4", "LH2AOa4only", "LH2AOd16", "LH2AOd4", "LH2AOpk", "LH2AOpk3", "LH2RAOa4", "LH2RBAOa4",
    "LH2RR78AOa4", "LH2RR78B1AOa4", "LH2RRAOa4", "LHF2RR78AOa4", "LHF2RR78DCAOa4", "LHF2RR78LDAOa4", "LHF2RR78LDsAOa4",
    "LHK", "OHAO", "OSAO", "PAO", "RAO", "RAO1C", "RBAO", "RR78AO1C", "RRAO", "SHAO1C", "V3AO1", "XAO"})
# shop26 Stage C and Round 33 Step 1: AO arms whose AO1 reorder ran at the shop exits of Antes 1-8.
STAGE_C_ARMS = frozenset({"AO1C", "AO1SC", "SHAO1C", "RAO1C", "RR78AO1C"})
# Arms without a reorder that exist only to re-check old results: the arms from before AO (shop07), plus LH (shop07),
# LH2 (shop09) and OH (shop14), which tested a rule without AO. Adding an arm needs the owner's explicit sign-off
# (owner, 22 Nov 2026).
LEGACY_NO_REORDER_ARMS = frozenset({"A", "B", "C", "D", "C2", "D2", "E2", "C2s", "C3", "AS", "AM", "AR", "AF", "LH",
                                    "LH2", "OH"})
# The no-reorder arms (owner, 16 Dec 2026): the network plays every decision; an output must show no reorder.
NO_REORDER_ARMS = frozenset({"V3"})
# A training manifest's --joker-layer -> its evaluation arm. `ao1` (every v3 run before 16 Dec 2026: v3.0, A, A2,
# v3.1) is read, never played; the trainer refuses the flag and v3_eval refuses to score such a copy.
ARM_BY_JOKER_LAYER = {"ao1": "V3AO1", None: "V3"}
