# Helper brief: Stage 1 step 1 — test data from non-panel walks, on the MacBook

Opus 5.5 helper, jackdaw Rust 0.2.3 port. Coordinator worktree (Linux)
`/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`; write there ONLY under
`notes/decisions/rust_port/stage1/testdata/` (scripts, small outputs, report) and `notes/decisions/rust_port/mac_jobs/02/`.
No commits, pushes, installs. No sub-agents. Never game seeds 100000-100299 or 200000-200029: Stage 1 seeds are 710001
upwards. If the harness refuses your report write, put it in your final reply.

## Read

`notes/decisions/rust_port/stage1/plan_draft.md` step 1 (1.1-1.3 and its acceptance), `stage1.md` decisions,
`stage1/facts.md`, the Stage 0 tools you will reuse (`stage0/walk_py.py`, `walk_rs.py`, `walk_batch.sh`, `convert.py`,
`vi/export_py.py`, `vi/native_py.py`), `notes/decisions/rust_port/mac_setup.md` and `mac_jobs/01/report.md` (how to run
on the Mac: `ssh mac`, venvs `~/.cache/jdvenvs/...` there, `taskset` shim, `nohup`, logs under `~/jru/<job>/`).

## Task

1.1 P1 tapes on 30 seeds 710001-710030, 4 configs (budget 218/200 x 500/640 slots), with the `vi/native_py.py` policy
    (seeded random over non-idle entries, frozen greedy play for PlayHand) on 42404f6 through the frozen checkout's
    `make_base_env` + `RunWrapper`. Per step export: observation keys, mask, table entries, reward, terminal and
    truncation flags, `run/*` info, chosen index, numpy generator state. Run on the Mac (up to 8 processes).
1.2 Transferred-state cases: `vi/export_py.py`'s builder on the 43 Stage 0 tapes and the 30 new runs, plus the injected
    coverage gaps the draft lists (real Spectral packs; Buffoon and Celestial packs with a targeted consumable held, and a
    targeted pack card where 42404f6 can reach it; Ante 8 blind select, each boss, round eval after the boss; Negative
    joker in the shop at full slots; Eternal / Perishable / Rental jokers; Aura variants incl. all-editioned hand, first
    card editioned, 9-12 cards).
1.3 Hand-built fixtures: Cerulean Bell 8/10/12 cards; Ante 8 boss win and loss (incl. the `stage0/viii` low-target
    variant); Sixth Sense with a debuffed six as the round's first hand (suit boss, The Pillar, Verdant Leaf); more than 10
    idle moves (cap tape); a refused action (Bell combo without the forced card on the unfiltered table).
Acceptance: every fixture loads with `Game.from_dict` (0 failures); the converter no-drift check on every transferred
state; a seed check against the panel and pilot ranges. Cross-check: 5 seeds' exports made on the Mac and on Linux
(1 core, `taskset -c 4`) byte-identical. Pin `stage0/convert.py` by sha256 in the report.

## Output

Data on the Mac under `~/jru/stage1_testdata/`, copied back to Linux at `/tmp/jru/stage1_testdata/` (large) with small
files and the manifest (file list, sha256, sizes) in `stage1/testdata/`. Report `stage1/testdata/report.md`: commands,
counts per case family, the acceptance results, cross-check result, which coverage gaps 42404f6 cannot reach (with the
reason). Final reply: a 10-line summary.
