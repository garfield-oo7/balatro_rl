BLOCKERS

1. The old evaluator cannot start from the proposed archive. `notes/decisions/v3/ao_cut/design.md:96-101` exports only `scripts/` from `50f606de`. The old evaluator calls `check_engine` in `scripts/v3_eval.py:368-369`, which calls `public_view.digest()` at line 321. That function resolves the Rust sources relative to its own file and raises `FileNotFoundError` if it finds none (`scripts/public_view.py:623-639`). Sharing the installed native module cannot supply those files. The worker also calls the digest for each job's identity (`scripts/rust_shop_panel.py:372-379`). I reproduced the exception in memory by restricting the source lookup to the proposed archive's file list.

   Export both paths together with `git archive 50f606de scripts/ native/crates/balatro_native/src/`. Keep their relative paths and use the same native build on both sides. This preserves the digest check and lets the comparison run.
