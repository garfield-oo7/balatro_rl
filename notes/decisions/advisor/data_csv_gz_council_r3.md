# data CSV gzip plan, council round 3 (final, 24 Nov 2026), on plan v4

Opus (claude-opus-5-5, high): **AGREE** (approval to build plan.md section 10). Non-blocking: R3O1 existence-guarded
reads (`shop06_check.py:138`, `shop_offers_check.py:125`, `shop20_board_facts.py:182`, `shop20_facts.py:132`): add
`raw_files.exists`, withdraw the raw_files exemption on lines that also call exists/is_file/isfile/glob/open/stat, put
those sites on the 6.2 before/after list; R3O2 a failure while writing the temp file leaves the old file readable:
unlink both forms before writing; R3O3 define the stream list (tracked names + every `_write_csv` name), do not flag
`.csv.gz` literals; R3O4 resume semantics per path state; R3O5 a non-ASCII row in the pin test.

Sol (gpt-6.2-sol, high): **DISAGREE**. Blocking: R3S1 a failed gz-over-gz rename left the old `.csv.gz` readable
beside new streams (reproduced); R3S2 rollback could overwrite a plain file edited after preflight. R2S1, R2S4 and
R2O1 resolved.

Outcome (AGENTS.md "Autonomy": still split after 3 rounds -> the more conservative option, logged): both of Sol's
blocking points are adopted as fixes, which is the conservative side: `write_csv_gz` removes the earlier file in either
form (tested with a failed rename on both forms, and per R3O2 before the temp file is written), and
`gzip_data_csv.py rollback` checks every surviving plain file and every gzip against the inventory and refuses on any
mismatch before touching anything (tested with an edit made before recovery). Opus's five non-blocking points are
adopted too. No fourth round; the build follows plan v4 section 10 plus these.
