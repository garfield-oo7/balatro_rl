# shop06 build: review-diff r1 (11 Nov 2026; two read-only Opus sub-agents, nothing run)

Diff 7c4b05e...27418af. Standards axis and Spec axis, reported separately; dispositions below.

## Standards (no hard violation)
- "Possible bug: blind_on_deck may not be a plain string": **not real**. `snapshot.rs:876` writes
  `gs.blind_on_deck.map(BlindSlot::name)` ("Small" / "Big" / "Boss"); `balatro_wrappers`'s `str(...)` is a different
  object (the env state). The Mac oracle test checks the field directly.
- Duplicated key reader (`fading_ban_rule.card_key` vs `rust_scripted_shop.item`): kept (import direction); a test
  asserts they agree.
- `cmd_exposure` always exited 0: **fixed** (0 met, 1 INADEQUATE EXPOSURE, 2 incomplete copy); bar named
  `EXPOSURE_GAMES = 30`; the narrow cut named `NARROW = 1.25` (descriptive, chosen before any row).
- Kept as judgement calls: `job["blinds"]` (rows) beside `row["blinds"]` (count); bare outcome strings; `labels()` parsing
  board_facts.py (keeps the facts' labels identical); the identity change refusing old caches and the explicit
  `--overwrite` (both intended, in the blast-radius note).

## Spec
- `last_score` read with raw `json.loads(_g.view)`: a non-finite number would arrive as `{"$f": "inf"}`. **Fixed**: the
  recorder uses jackdaw's decoded `Game._view`; the oracle compares against a fresh decoded `to_dict()`.
- Model tests fell back to shop02_s1: **fixed** (shop04c_s1 only; the fixture asserts no sell rule).
- Tie handling (Sol r2.4) untested: **fixed** (`test_greedy_pair_breaks_ties_exactly_as_predict`).
- Exposure did not check three complete copies: **fixed** (exit 2) with tests.
- Readout partial: **extended** (narrow blinds' hands, discards, jokers, xMult; per-ante pass rates; money at shop entry;
  wins; AF replacements; s1 paired final-blind shortfall). The churn / round-trip review reuses shop05's
  `step1_sales_review.py` pattern at results time.
- Gate 4 on played games with an oracle instead of hand-built states; win branch exercised only if a test game wins;
  ante boundaries by editing `round_resets.ante` in a stored shop: **kept and disclosed** (the rule reads only that field;
  the G1 row's gate 2 checks every win's last row is blind 24 beaten).
- `gates` cannot tell truncated from lost for a game with no open blind (runs.csv has no truncation flag): kept,
  disclosed. per_seed rows are merged by agent on a re-record (folders refused): kept, as the plan words it.
