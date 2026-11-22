# Round 30 Stage F facts plan: plan council brief (round 1, both seats)

Review `notes/decisions/rust_port/round30/facts_plan.md` (DRAFT v1) before it is frozen. Repository root
`/home/lostcase/.t3/worktrees/balatro_rl/round30-notes`. Background: the lever council notes
`notes/decisions/rust_port/advisor/round30_lever_{sol,opus}_r{1,2}.md` and the round 1 brief
`round30/lever_brief.md` (goal, constraints). The plan merges the two seats' round 2 go-forward rules; where they
differed it took the stricter (25% offer share from Opus, +0.3 points headroom and the 4 h / 16 h defaults from Sol,
the Ante 8-only list from Opus r2, a $35 buy rule keeping RR78's $25 floor).

Questions:
1. Is Stage F sound as written: F1 (no-play voucher list, two methods, validated exactly against the shop19 probe
   records at `~/personal_projects/balatro_rl/archive/jru/shop19_work/money/full2/games/` on the Mac, reachable as
   `ssh mac`), F2 (RerollBoss path), F3 (frozen list), F4 (headroom), Track S?
2. Is the go-forward rule (section 4) complete, unambiguous and checkable before any output is read? Name any
   threshold you would change, with evidence.
3. Anything missing that would make a later Stage A or fresh test invalid (screen validity, identity, Voucher Tag,
   skipped blinds, the boss-list readers, the $35 rule's effect on the economy)?
4. Verify at least two factual premises the plan relies on (for example that the shop19 probe records hold voucher
   offers for every visit; the engine voucher draw in `jackdaw-core/src/pools.rs`; `get_new_boss` in
   `/home/lostcase/personal_projects/jackdaw-wt/score-api-023/crates/jackdaw-core/src/select.rs`).

Limits: read-only; no code edits, no commits, no games; small diagnostics only (at most 2 cores; on the Mac, reads
only). Scratch under `/tmp/round30_plan_<seat>/`.

Output: `notes/decisions/rust_port/advisor/round30_factsplan_{sol,opus}_r1.md` (absolute path under the root above).
List blocking items (must change before freeze) separately from should-fix items. End with exactly
`VERDICT: AGREE` or `VERDICT: DISAGREE`.
