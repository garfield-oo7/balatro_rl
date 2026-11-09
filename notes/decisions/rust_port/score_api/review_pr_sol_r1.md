# Upstream PR review, round 1 (GPT-6.1-Sol, reasoningEffort high, serviceTier priority; 10 Nov 2026)

Reviewed `score-api/dev` 06b1ada..84ea6a9 (read-only). Its answer, verbatim:

> VERDICT: AGREE
>
> 1. **nit — `jackdaw/core/game.py:208`: deck-length guarantee needs a condition.** `debug_set_hand` accepts any number of distinct available cards, including an empty list; the Rust test explicitly replaces the hand with four cards. Deck length stays unchanged only when the replacement hand has the original hand's size. **Suggested fix:** add that qualification, matching the Rust documentation.
>
> 2. **nit — `docs/api.md:108` and `crates/jackdaw-core/src/rng.rs:489`: "least/most lucky" overstates the semantics.** `"high"` makes every possible chance check succeed, including Glass shattering, Gros Michel/Cavendish destruction and The Wheel dealing face-down cards. Those outcomes need not be beneficial. **Suggested fix:** describe the modes as suppressing optional chance effects versus triggering every possible chance effect, and distinguish immediate score bounds from future board quality.
>
> 3. **nit — `tests/test_core_analysis.py:100`: add face-down hand coverage.** The hand-equivalence test starts with an ordinary face-up hand. It does not exercise the distinction between retaining a face-down hand card and importing a deck card face up. The implementation appears to handle both correctly. **Suggested fix:** optionally compare against the snapshot-edit route under The House or The Wheel, retaining one face-down card and exchanging another.
>
> No required correctness changes found by inspection. Leaving `ACTION_VERSION` unchanged is appropriate: the action space is unchanged. Builds, tests and the supplied cross-machine equivalence evidence were not independently rerun.

## What was done (commit da65644, then squashed)

| Nit | Action |
|---|---|
| 1 | The qualification went into `docs/api.md` (the analysis-board table) and the PR description. The docstring in `jackdaw/core/game.py` was left as it is: the owner ruled no further edits to jackdaw's Python package (decision 16). |
| 2 | Fixed in `docs/api.md`, `CHANGELOG.md` and the `RollBound` docs in `rng.rs`: the modes are "every chance check fails unless certain" and "every chance check succeeds, harmful ones included"; they bound the play's score, not the board it leaves. |
| 3 | Not added (optional). The downstream oracle covered face-down hands (4.2: API route equal to the snapshot-edit route on every recorded call, including the face-down fixtures). |

After the fixes: cargo fmt, ruff check and format, and the version check clean on the Mac. The four commits were squashed into one (7293700; same tree as the unsquashed `score-api/dev-unsquashed`), pushed to `origin` (garfield-oo7) as `score-api/dev` only, and filed as https://github.com/TylerFlar/jackdaw-balatro/pull/46 against `dev`, linked to this thread.
