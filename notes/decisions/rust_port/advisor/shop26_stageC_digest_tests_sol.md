DISAGREE

GPT-6.2-Sol recommends a narrower version of B. Keep all four tests running and explicitly pin the one approved digest transition.

**Blocking objection.** A Boolean such as `native_changed_since(freeze)` tells you that a file changed. Even with the three-path allowlist in Round 30 D1, a later edit inside those files can pass the path check. Removing `obs.v2_digest` from both identities would accept an unreviewed digest in the archive or the live game. Require the exact digest on each side.

- The Round 29 plan freeze `e6de6fa0b` and Round 30 freeze `f6b0baa46` both hash to `7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357`.
- The Stage C native commit `7db4fe359` and the review working tree both hash to `c700a58e56d1d9420650a4a437edf54a75a7f05ab9ba25c00f47b800b051a342`. Git shows only `native.rs`, `obscompat.rs`, and `py_vec.rs` changed under `native/` or among the Python v2 sources since either freeze. The working tree matches the Stage C commit under those paths. `public_view.digest()` hashes every top-level Rust source in the native crate along with the Python v2 sources and constants.

Keep the Round 30 D1 diff for the Python v2 sources and baseline files against its freeze. Allow the Stage C change under `native/` only if that tree matches `7db4fe359`. Pin the full current digest in both static tests and retain the RR, RR78, LH, and LHF checks. If both source states need support, allow the exact freeze tree with the old digest as the other case. Log the two values and the Stage C commit in the campaign TSV.

For the archived control identity comparison in Round 29, assert the recorded digest is the freeze value. Copy the expected identity and replace just that field with the approved live value, then compare the full identity. Apply the same expected-value adjustment in test scope to the result of `want_identity()` used by each round's `pin_failures()`. Round 29's whole-game test calls that checker for the live treatment as well as comparing the live control with the archive. Round 30 checks both live arms. Keep both production checkers strict and run their model, engine wheel, thresholds, and gameplay identity checks. Keep the game and stream comparisons.

A plain skip loses the real-game coverage. The reported W1 golden supports the specific Stage C change. T8 covers the legacy arms and fixture games, and its identity projection already omits `obs.v2_digest` and the Stage B `s26.code` hashes. Its identity check therefore provides no backstop for dropping the digest in these tests.

The review recomputed the source digests and checked Git diffs. It used the campaign log for the W1 result and inspected the T8 fixture and test code. No games were replayed.
