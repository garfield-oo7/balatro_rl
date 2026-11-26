# Round 34 plan council, Sol seat, round 3

Reviewed DRAFT v3 at `8ed9e9e9d` against the v2-to-v3 diff. The two round 2 fixes are in place. Two additions in v3 need correction before freeze.

1. **Non-blocking (round 2 finding 3).** Section 10 resolves the separate-OUT budget problem. The first Linux smoke has a reference rate, the Linux pilot uses its smoke rate, and both Linux caps leave 900 Mac seconds for the required Mac smoke. The launch and certification checks can take cumulative seconds from the last audited exit and disk bytes from the maximum over all audited rows. For clarity, say explicitly that every completed Mac stage in this allocation, including a Mac pilot, is charged at face value. Bind every preceding receipt that contributes to the balance, including the Linux pilot receipt before the later Mac smoke. [Section 10](../round34/prereg.md#10-stop-rules-caps-and-launch-rules) [Watchdog audit](../../../../scripts/round33_watchdog.py#L201) [Round 33 certification](../../../../scripts/round33_run.py#L1087)

2. **Non-blocking (round 2 finding 10).** Section 13 item 3 resolves both issues. A one-game chunk gives the smoke 24 chunks. The registered OUT and manifest bind resume to the original caps. Requiring the producing segment's successful exit and the audited game count follows the existing Round 33 certifier. The receipt bindings carry through to export. [Section 13](../round34/prereg.md#13-build-list-small-facts-12-and-7) [Chunk construction](../../../../scripts/round33_run.py#L760) [Round 33 certification](../../../../scripts/round33_run.py#L1030)

3. **Blocking (v3 panel wording, section 13 item 1).** “No code edit after the freeze” reads as a ban on the build that section 12 calls for. The pre-registration freezes before the build. The panel can use the reviewed build without a code change to insert a receipt hash. Round 29 checks a supplied verdict hash and verifies the HELPS receipt against the build. [Campaign protocol](../../../campaign_protocol.md#2-pre-register-before-anything-trains) [Round 29 panel admission](../../../../scripts/rust_shop_panel.py#L1649)

   Replace the clause starting “and the panel stage admitted” through the end of item 1 with:

   > and the panel admission check. The panel uses the reviewed build and committed panel list. At launch, verify the committed, certified fresh HELPS receipt against its logged SHA-256 and the pinned fresh evidence. Supply the receipt and its logged hash as launch inputs, following the Round 29 `verdict_sha256` pattern.

4. **Blocking (v3 peak RSS wording, section 13 item 3).** The new measurement needs to cover resumed smokes. `run_job` reads completed games from checkpoint and skips their gameplay loop. A successful resume after the last game checkpoint can therefore measure a pool that loads the models and replays zero games. The joined-child reading belongs to the current driver and does not recover the previous driver's worker peak. Using that reading alone could authorize a higher worker count on the Mac with Firefox open. [Checkpoint replay](../../../../scripts/rust_shop_panel.py#L512) [Apple XNU resource accounting](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/kern_resource.c#L1704)

   Append to the peak worker RSS paragraph:

   > For a resumed smoke, use the largest peak across its pool segments. A smoke can pass its game checks with incomplete RSS coverage, but its RSS can authorize a worker override only if the recorded readings cover every pool segment through worker exit. If coverage is incomplete, use the `machine.py` recommendation and apply the existing price rule at that worker count. Use the unrounded values in the worker formula in section 10.

5. **Non-blocking (section 0 wording).** Change “the route promotes about 21% of the time” to “the route reaches fresh HELPS about 21% of the time.” The table estimates fresh HELPS. Deployment also requires a valid, recorded, and published panel. Sections 8 and 14 specify the panel reporting correctly. [Section 0](../round34/prereg.md#0-why-k-o-with-v-b) [Section 14](../round34/prereg.md#14-routing)

VERDICT: DISAGREE
