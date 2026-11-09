# Amendments to the frozen plan (`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md`, sha256 3ea36fa8…1d1be)

The frozen plan file stays unchanged. Each amendment below names its source and the plan text it changes.

## A2 (owner, 9 Nov 2026): Stage 5 on the Mac without waiting for shop03; the Mac for any stage

- **The owner's answer:** "yeap you can do that, if required, you can start work on the Mac evens before stage 4 if
  required if the linux dev box is busy with another Balatro project and the threads are all full".
- **What changes:** the stage table says Stage 5 runs "after shop03 closes" (plan:162), and "Stage 5 waits for shop03's
  close" (plan:168).
  - Stage 5 now runs on the MacBook as soon as Stage 4 passes, even if shop03 is still running on the Linux box.
  - Any stage may use the Mac when the Linux box is busy. Stages 0-4 already do.
- **What does not change:**
  - Stage 5 still needs Stage 4 passed. It uses Stage 4's candidate install and provenance checks.
  - The council still reviews every stage.
  - The usual rules for panel replays and `data/` still hold. The Stage 5 rows go to `data/jackdaw_0.2.3/` on the
    branch.
  - No CSV-writing script (`scripted_shop.py --record`, `reevaluate.py`) runs while shop03's main checkout is writing
    its own CSVs, unless the two write different files. This is checked before Stage 5 launches.
  - shop03 and `main` are not touched.

## A3 (owner, 9 Nov 2026, about 17:50 SGT): score API on the Mac now; scope extended to shop boards

- **The owner's answer:** "Yes to both". The two questions:
  1. install Rust on the Mac now and move the score API's heavy checks there;
  2. extend the score API to the shop's what-if boards, as a second step once the first part is proven.
- **What changes:**
  - The Mac install no longer waits for the fold-in. The score API build thread gets at most 4 Mac processes, in its
    own mirror `~/jru/wt_sapi`.
  - The score API scope grows from the Stage 2 menus to the Stage 3 shop boards (Valuation, `BoardSequence`,
    lookahead) as a second step. That step needs its own facts, advisor and plan, and the owner's approval before it is
    built.
- **What does not change:**
  - The shop-board step is additive: the `from_dict` pad route stays, and a capability check selects the new route.
  - Its oracle is Stage 3's recorded outputs.
  - The first part stays one upstream PR, as authorised. Whether the shop step joins that PR or becomes a follow-up PR
    is a question for the owner in the new plan.
- **Relayed to:** the score API build thread (`mcp:9edc5e71…`), with steer `jru-owner-scoreapi-mac-shop-1`.

## A4 (owner, 9 Nov 2026, about 18:10 SGT): the what-if computation entirely in Rust

- **The owner's words:** "build this same mechanic onto rust so that, we don't have to call the python engine even our
  own wrapper at all".
- **What changes:** after the first part's proof and council, the score API grows a batch call. Given a game and a list
  of combos (play menus, shop boards, lookahead nodes), Rust computes every what-if board and returns the fields, so
  Python only passes the request and reads the answer.
- **What does not change:**
  - It is additive, with the old route kept behind a capability check.
  - It must be bit-equal to Stage 2's and Stage 3's recorded outputs.
  - It needs its own facts, advisor and plan, and the owner's approval before it is built.
- **Relayed to:** the score API build thread (`mcp:9edc5e71…`), with steer `jru-owner-scoreapi-allrust-1`.
