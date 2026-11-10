# Independent build review — Sol, round 3

AGREE — round-2 findings 1–3 are resolved. No remaining blocking defect found for merging native-wire into jackdaw-rust-upgrade under the stated scope. Q11 remains pending with the owner; this verdict does not waive it or authorize campaign launches or Linux native use before G6.

Reviewed 10 Nov 2026 by GPT-6.1-Sol at native-wire `4fda69e24d7a82f95efa3bdf155414ea29be0b79`. Upstream inspected at `15f181620f919b0f523ccc1aa91283b4f666bb44`. `N/` means `notes/decisions/rust_port/native_obs/`. Read both preceding build reviews, the round-2 changes, committed artifacts and the upstream script diff. Evidence checks used `git ls-tree` and `git show HEAD:...`, with small standard-library Python aggregations and AST inspection. No builds, tests, training, Mac access or commits. This review file is the only write. This round checks the reported resolutions and merge implications; it does not repeat the entire round-1 implementation audit.

## Round-2 findings

1. **Evidence publication: resolved.** HEAD contains `N/build/results/round2/final/{build,cargo_test,pytest_native,pytest_all}.log`, all four `g5_*.log` / `g5b_*.log` files, `STATUS`, `wire2/check.txt`, W3's injection/natural logs and both final provenance-bearing summaries. The natural summary's exact filename is `w3/out/natural/natural_natural_shop03_ckpt_shop02_s1_final_789130_20.json`.

   From committed `w3/out/final/cases_all.json`: 33 results, 33 distinct names, all PASS, 297 compared records. Their name set exactly equals the 33 functions registered with `@case` in HEAD's harness; every case has nonzero compared records. The natural summary reports PASS, no differences, 20 games and 2,126 compared records. Both summaries name module SHA256 `85ddeed42a620530bb70de89073d05e611d19b2b48c5d6e54b8a033434234e3f` and port commit `e767d44ec6acf8a9355aecd3aca39acf8e6a3260`.

   The committed build log finishes successfully; STATUS records that same installed module digest. Cargo's success summaries total 54 passing tests with no failures; native pytest reports 64 passed without skips. `pytest_all.log` retains the initial 17 collection errors rather than hiding them. The later G5 logs retain the comparative full-suite runs and merged targeted checks described in round 2: the old candidate's two lookahead failures and baseline-only milestone failure are the differing full-run headings; merged targeted candidate/baseline FAILED/ERROR sets match exactly (five failures, three collection errors). This closes the publication objection without claiming the baseline suite is green.

   `wire2/check.txt` is committed and records the equal policy/optimizer comparison and populated clone provenance. HEAD, e767d44 and d1977ed have the same `native/` tree, `12dde6fceff3e87e9ed4f518320249df20646cf1`. No Rust binary change was introduced by the round-2 evidence/automation fix.

2. **Injection count: resolved.** `N/build.md:81` now reports 33 distinct passing cases and 297 records, explicitly explaining the duplicated stdout presentation. These figures match the committed JSON, not a count of printed PASS lines.

3. **W3 failure exit: resolved.** `N/build/inject_steps.py:1338-1347` saves diagnostics, then exits 1 for any result unequal to its expectation. Ordinary injection cases and natural comparisons require PASS; only explicitly registered NEGCTL cases expect DIFF in auto mode. ERROR fails either mode. `--expect pass` removes the negative-control exception. The scan/list early returns are inspection utilities, not comparison acceptance paths.

   Committed `w3/failclosed/rc.txt`, its three logs and three result JSONs establish the requested deliberate-difference check: negative control auto returns 0 with DIFF; the same control under `--expect pass` returns 1 and prints FAIL; `memo_zero` returns 0 with PASS. All three JSONs identify the accepted module digest. The historical final run preceded this harness fix, so its rc=0 is still not its acceptance proof; the now-committed final JSONs provide that proof, as `N/build.md:88-93` correctly explains.

## Upstream merge and remaining limits

`git diff 6ffe355 jackdaw-rust-upgrade -- scripts/` changes only `rust_shop_state.py` and `rust_scripted_shop.py`. The former's changes are confined to the `SeenJokers` class; the latter supplies the step context and calls its methods. `scripts/rust_shop_view.py:49` imports only `_centers`, `can_afford` and `snapshot_of`, whose implementations are unchanged. The supported trainer own-shop stack uses that wrapper (`scripts/train_ppo_baseline.py:30-55`); it does not construct `SeenJokers` or call the changed controller. `--native` rejects scripted-shop modes. The word “native” in the upstream scripted controller describes a separate execution path and does not make it part of NativeVecEnv.

Thus the upstream changes do not alter the reference observation route certified here. Native-wire's script changes relative to 6ffe355 are the two additive native adapters and trainer wiring, disjoint from those upstream script edits. No new reachable numerical or wiring defect emerged from this merge inspection. This conclusion is scoped to the supported recipes, not all scripted-shop users.

The coordinator's clone-at-frozen-commit launch rule is recorded upstream in `notes/decisions/rust_port/first_campaign/preregistration_draft.md:41-45` and addresses the null git provenance issue. Keep the module digest/source mapping: a checkout's native tree alone does not attest which binary was loaded. The coordinator also records a merged-tree rebuild before variant B; this review authorizes no execution of that step.

Q11 remains the disclosed dict-route face-down exception-contract decision (`N/build.md:147-149`); it is neither resolved nor re-raised as a new finding. Linux stays off the native route until G6. Vector errors retain the documented fail-stop semantics, and training throughput remains unmeasured. No new numbered objection or additional owner question is introduced by this round.
