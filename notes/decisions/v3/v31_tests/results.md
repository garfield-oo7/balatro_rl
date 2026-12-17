# v3.1 tests L and S: results (17 Dec 2026)

Neither arm changed anything except the one fix it tested. Both were trained to 5M steps on A2's settings and judged by the gate fixed before launch: a training mean ante of at least 3.65 in two of three copies, and at least 30% of 600 evaluation games beating the Ante 5 Boss.

**Arm L**, which adds a LayerNorm to keep the network's internal signal (its "latent") bounded, passed both bars. Its training antes were 3.82, 3.95 and 3.81, and it beat the Ante 5 Boss in 34.0% of games, level with A2 (35.3%) and well ahead of plain v3.1 (24.3%).

**Arm S**, which gives the shop decisions A2's direct view of the game state, failed both. Its training antes were 3.46, 3.54 and 3.54, and its 24.2% Ante 5 Boss share was no different from plain v3.1's.

So v3.1's main flaw was its growing latent: arm L fixed it, and the shop inputs arm S added mattered little.

Arm L still has weaknesses:
- The pass on the boss bar was narrow; the three copies scored 23.5%, 34.5% and 44%.
- approx_kl, a measure of how far each update moves the policy, fell but stayed above A2's.
- Two of its three copies almost never sell jokers.
- It holds more cash than A2 at Ante 4-6 shops, a median of $30 against $15.

Four independent reviewers, two Opus 5.5 and two Gemini Neon, reproduced every gate number and found no bug. The finding to carry forward is to keep the LayerNorm on the latent in any future entity network. The owner decided not to continue arm L to 15M.

Details: `review/v3_1L/SYNTHESIS.md`, `review/v3_1S/SYNTHESIS.md`, `review/REVIEWERS.md`; launch log rows T7-T13 in
`launch_log.tsv`; the gate output in `jobs/v31t/run/logs/gate_5m_v3_1{L,S}.txt`. Pre-registration: `hypothesis.md`.
