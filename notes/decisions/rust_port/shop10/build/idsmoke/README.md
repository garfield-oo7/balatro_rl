# shop10 plan 4.3a: identity and readout smoke on 10 non-panel deals

Run 2026-11-13 17:18-17:20Z (01:18-01:20 SGT 14 Nov) on the Mac by `../idsmoke.sh` at 921e91d, in a fresh bundle clone
(dirty 0 before and after, untracked `runs/` links aside). Models: A's lane-smoke shop10v_s1-s3 finals
(`~/jru/shop10_work/smoke/wt`, +102,400 on v2) and the shop08c finals (read-only from `~/jru/wt_launch`). Deals
909600-909609 (non-panel), arms A and AO, 4 workers, `~/jru/venvs/py-rust023` (official wheel).

| Check (plan 4.3a) | Result | Evidence |
|---|---|---|
| Stage-one pins verify | OK, pins.sha256 3bf6a1cc | `verify_pins.txt` |
| shop10v smoke identities read trained v2 from the manifest; each equals its template but the model hash | yes | `expect_smoke.txt` |
| shop08c+ov2 identities read trained v1 | yes (`obs ('v2', 'v1')`) | `expect_smoke.txt` |
| Smoke validity (deal range as a parameter): 12 cells x 10 games, masked_taken 0, dead ends 0, truncated 0 | PASS | `validity.txt`, `validity.json` |
| `record` from the validated bytes; results.json unchanged afterwards | yes, ff3d4445...; `shasum -c` OK | `record.txt`, `bytes_kept.txt` |
| Production readout refuses non-panel deals | REFUSED before any contrast (expected) | `readout.txt` |
| R4 diagnostics run on real rows | yes | `r4.txt` |
| Negative: a shop10v manifest without obs_version is refused | first run NOT refused because the script popped a top-level key the manifest does not have (`obs_version` lives under `args` and `engine`); `neg_expect_smoke.txt` is that invalid run. Rerun by hand at 17:2xZ in the same clone: obs_version removed from args and engine -> refused ("registry says trained on obs v2 but the training manifest says v1", `neg2_both.txt`); removed from args only -> refused (args v1 vs engine v2, `neg2_args.txt`). The script is fixed for the record | `neg2_*.txt` |

This is a smoke on 10 deals with smoke models; its blinds numbers mean nothing about the panel result.
