# shop25 amendment A1, council r2: Opus review

Reviewer: Opus 5.5 (claude-opus-5-5), council member with Sol. Reviewed A1 r2 (`round25/amendment_A1.md` at 2baa34ca9,
code at 14aac3c80), 19 Nov 2026. Read-only: no code edits, no games, no commits, no sub-agents, no Fable model.

## Round-1 blocking items

**B1 (checker path for the 1,250-deal record): resolved.**
- `scripts/shop25_check.py:120` sets `STAGES["B"]["block"] = range(964_000, 965_250)`. `N_BLOCK` stays 1000 (line 140),
  so `sizing()` still classifies N = 1250 as `BLOCK_AMENDMENT` and the committed record stays reproducible.
- `block_of` (lines 208-219) accepts `BLOCK_AMENDMENT` only with a non-empty `--council-confirmed`, only with
  `deals` null, and only for 1000 < N <= 1250 with N a multiple of 50. It resolves to `range(964000, 964000 + N)`. The
  `SIZED` and `COUNCIL_CONFIRM` branches are unchanged. Both `validity` (line 834) and `stage-b` (line 1218) call it.
- I loaded the committed `round25/stageA/sizing.json` itself (sha256 a6a39127..., status `BLOCK_AMENDMENT`, N 1250,
  deals null) and called `block_of("B", None, COPIES, record, "A1 row")`: it returned `range(964000, 965250)`, 1,250
  deals, last 965249. With the reference `None` or `""` it was refused. A test block at 965200+20 is refused (overlaps
  the amended block); 965250+20 is accepted.
- No second gate on the verdict path. I read `cmd_validity` (lines 830-850), `_read_inputs` (1214-1243),
  `compute_b` (1162-1180) and `_readout` (1250-1296). I also grepped for `SIZED`, `COUNCIL`, `"status"`, `"deals"`,
  `["N"]` and `N_BLOCK`. Nothing else refuses `BLOCK_AMENDMENT`, reads `deals` from the record, or caps N at 1000.
  `_load_sizing` loads the committed file (sha256 a6a39127). `_read_inputs` matches the validity seeds against the
  `block_of` range. The exposure gate takes `need = ceil(0.10 x len(deals))`, which is 125 at N = 1250 (computed). The
  only other `N_BLOCK` use is the sizing writer (lines 1051 and 1283), which is not used in Stage B.
- Fixture `tests/test_shop25_check.py::test_sizing_rounding_and_flags`: accepts N 1250 with a reference; refuses it with
  no reference, with N 1300, with N 900, and with `deals` set. This matches item 3's text.

**B2 (game path differs from c816ced66 only in the block constant): resolved.**
`git diff c816ced66 2baa34ca9 -- scripts/rust_scripted_shop.py scripts/rust_shop_panel.py scripts/replacement_rule.py`
changes three lines: the `SHOP25_BLOCKS` comment line and the constant `"B": (964000, 965249)` in
`rust_scripted_shop.py`, and the `--shop25-production` help string in `rust_shop_panel.py`. `replacement_rule.py` is
unchanged. Across all of `scripts/`, the only other change is `shop25_check.py`, the verdict tool, which is off the game
path. The full `git diff --stat c816ced66 2baa34ca9` touches nothing outside `notes/`, `tests/` and these three
`scripts/` files. The panel's range check (`rust_shop_panel.py:650-654`) reads `rss.SHOP25_BLOCKS`, so the constant also sets the
B flag's limits. A1 item 3 requires the launch row to repeat this diff and the R / RR config digests (1a1ade4a /
c0a5989a) at the launch head, and requires the identity games to be rerun if anything else on the game path changes.

## Item 3 tested

`~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q tests/test_shop25_check.py tests/test_shop25.py -k "guard or flag
or check or identity_and_streams"`: **34 passed, 1 skipped, 10 deselected in 9.0 s.** The skipped test is
`test_shop25_check.py:745`, which needs real smoke games ("the build thread plays them"). That is expected.
Guard boundaries (`test_shop25_production_guard`, `test_panel_flag_limits`):
- 964999, 965000 and 965249 are refused without the flag.
- With `B`, 964000, 965000 and 965249 are accepted for LH2RAOa4, and 965249 for LH2RRAOa4.
- 965250 is free without the flag. `--shop25-production B` is refused at 965250, and for 965240+11 seeds, which runs
  past the block.
- 965249 is refused with no flag.

All of these match item 3.

## Round-1 should-fix items

- SF1 (recompute the Mac share at launch): item 4. SF2 (exact tiling, named remainder): item 4, where Linux's lowest
  chunk takes 50-99 deals. `manifest_failures` sets no fixed chunk size and checks for an exact, non-overlapping cover
  of `block_of`'s range.
- SF3 (cutoff rules): item 4. The running Mac job stops at 14:00 SGT even on AC. Later Mac work takes only whole,
  unstarted chunks, each committed before launch with the power-rule line. A chunk started on Linux never moves.
  Dispatch never uses game results.
- SF4 (order of records): partly followed, and I accept the difference. Round 1 asked for the adoption row, with
  A1's sha256, before the code commit. Item 5 commits the code first, at 14aac3c80, for review only, and puts the
  adoption row after the council passes. That is acceptable because no production game can use the code before the
  row, and the row comes before the minimum tests, the job copies, the manifest and the launch. The adoption row
  should record A1's sha256 at adoption and the code head (14aac3c80 or its successor), not just N, block and council
  files. SF5 (cost): item 6.

## Non-blocking notes (no change needed for adoption)

1. `--council-confirmed` accepts any non-empty string, the same as the existing `COUNCIL_CONFIRM` path. Pass the
   A1 adoption log row's id there. The validity JSON stores it (line 846) and so does the readout JSON (`R`, lines
   1267 and 1296). The readout's text lines do not print it. They print the sizing record's sha256 among the inputs.
   The launch row and the readout note should name the A1 row next to it.
2. One editorial point in Facts: "Projection from the recorded start (07:19 SGT ...): the Mac could play 430 deals ...
   (recomputed from the actual launch time)" says both things at once. The 430 is the recorded-start projection.
   Item 4 already requires recomputing the share at the actual launch time. This wording does not change the
   allocation.
3. The fixture builds the amendment record from a synthetic dict. I checked the committed `sizing.json` directly
   (above). A test that reads the committed file would add little before launch.

## Q1 / Q2

- Q1: accept N = 1,250 on 964000-965249, as in round 1.
- Q2: the machine arrangement (item 4) and the code change (item 3) are sound and do what the amendment says.

No blocking objection remains.

VERDICT: AGREE
