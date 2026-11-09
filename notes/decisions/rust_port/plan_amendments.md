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
