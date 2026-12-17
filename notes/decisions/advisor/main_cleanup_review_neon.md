# Independent review (blockers only): `main` clean-up proposal (17 Dec 2026)

Reviewer: Gemini 4 Neon (read-only, branch `main-cleanup` at `878af117`, checked against `main` `2bd9b28b`, `jackdaw-rust-upgrade` `b751e99e`, `a2-two-step-tarot` `680be479`, and built commits `11db0fa0` / `97f4f3f7`).

Verdict: **6 blockers before owner sign-off** (none in `remove-1a.txt` / `remove-1b.txt` themselves; all 6 are in the text patches, `handoff.md`, the branch-retirement scripts/sequence, and the stale proposal summary).

---

## Blockers

### 1. `AGENTS.patch` cites a file missing from `main`, omits A2's AO1 disclosure, and leaves a broken heading cross-reference (Q2)

- **Evidence:**
  - `notes/decisions/disk/main_cleanup/proposed_text/AGENTS.patch:13-15` adds:
    > `Since the v3 reset (12 Dec 2026) the agents play L3 with networks that make every in-game decision themselves, on the Rust engine. A2, the v3 recipe the next work builds on, won 408 of 3,000 V3_DEV games (13.6%; notes/decisions/v3/ablation_a2/readout.md).`
  - `notes/decisions/v3/ablation_a2/readout.md` **does not exist on `main`**, `main-cleanup`, or `jackdaw-rust-upgrade` (it exists only on `a2-two-step-tarot`, as does A2's row in `data/v3/v3_dev_eval.csv` and `README.md`).
  - Stating that agents "make every in-game decision themselves" and immediately quoting A2's 408/3,000 (13.6%) without stating that A2 trained and evaluated **with AO1** violates the 16 Dec owner decision (`a2-two-step-tarot:notes/decisions/v3/decisions.md`, rows "AO and arm J" / "No scripted play anywhere") and `a2-two-step-tarot:AGENTS.md:34-36` ("Results trained or evaluated with AO (every round before 16 Dec, v3.0, A, A2, v3.1, the L and S tests) stay as they are; their write-ups say AO was on").
  - `AGENTS.md:79-80` (untouched by `AGENTS.patch`) still points to `README.md "Python environment and the two machines"`, which `README.patch:31-32` renames to `## Python environment`.
- **Concrete fix:**
  - In `AGENTS.patch:13-15`, state explicitly that A2 ran with AO1 on jackdaw 0.2.3 (before AO was retired on 16 Dec 2026), and either qualify the path as living on `a2-two-step-tarot` or cite v3.0 / Ablation A (`data/v3/v3_dev_eval.csv`, already on `main`) until `a2-two-step-tarot` merges.
  - Update `AGENTS.md:79-80` in `AGENTS.patch` to `"Python environment"` (and drop `systemd launches` at `AGENTS.md:188` to match `campaign_protocol.patch`; neither line is touched by `a2-two-step-tarot`, so the 3-way merge stays clean).

### 2. `campaign_protocol.patch` leaves broken Linux/systemd commands and rules contradicting `AGENTS.patch` and the 13 Dec / 17 Dec owner decisions (Q2)

- **Evidence** (all lines left untouched by `notes/decisions/disk/main_cleanup/proposed_text/campaign_protocol.patch`):
  - `notes/campaign_protocol.md:11`: `systemctl --user list-units 'run*' 'balatro*' --no-pager` — does not exist on macOS (Linux box retired 13 Dec).
  - `notes/campaign_protocol.md:13`: `uptime -s` — fails on macOS (`uptime: illegal option -- s`).
  - `notes/campaign_protocol.md:60-61`: `one review round by Opus 5.5 or Gemini Neon that reports blockers only (AGENTS.md "No Sol reviews")` — contradicts `AGENTS.patch:60` and `a2-two-step-tarot:notes/decisions/v3/decisions.md` row "Checkpoint reviews by Neon and Astra 6.3" (17 Dec: one fresh review each from Gemini 4 Neon and GPT-6.3-Astra, effort high, read-only).
  - `notes/campaign_protocol.md:74-75`: `copy what git cannot carry to the other machine over ssh (explicit file list, sha256 checked);` — contradicts `AGENTS.patch:42-43` (which removes that step from `AGENTS.md:113`), `AGENTS.md:82-86` ("never `ssh devbox` for project work ... not even as a fallback or a backup target"), and `a2-two-step-tarot:notes/decisions/v3/decisions.md` row "Model backups after the Linux retirement" (13 Dec: "let it just be mac only for now").
  - `notes/campaign_protocol.md:97-99`: cites `campaign_launch.sh` (deleted by `remove-1a.txt:2`) and gives `systemd-run` / cgroup instructions.
- **Concrete fix:**
  - Extend `campaign_protocol.patch` (`a2-two-step-tarot` does not modify `notes/campaign_protocol.md`, so no merge conflict) to:
    1. Replace lines 11–13 with macOS equivalents (`launchctl list | grep balatro`, `sysctl -n kern.boottime` / `uptime`).
    2. Align lines 60–61 with `AGENTS.patch:60` (Gemini 4 Neon and GPT-6.3-Astra).
    3. Remove the ssh-to-other-machine copy step at lines 74–75 and note Mac-only model retention per 13 Dec.
    4. Replace lines 97–99's `campaign_launch.sh` / `systemd-run` pitfall with launchd / current scripts.

### 3. `README.patch` leaves the retired Linux tailnet server presented as live (Q2)

- **Evidence:**
  - `README.md:27-36` (untouched by `notes/decisions/disk/main_cleanup/proposed_text/README.patch`) still presents `http://lostcase.taile462c1.ts.net:8080/` as "Live copies on the tailnet, the published copies (the Linux box serves `site/` as it is on disk...)" with `systemctl --user disable --now balatro-site` instructions.
  - This contradicts `AGENTS.patch:26-32` (which removes the `balatro-site.service` / tailnet `:8080` text from `AGENTS.md:94-95`), the 13 Dec Linux retirement (`AGENTS.md:82-86`), and the 15 Dec owner decision (`a2-two-step-tarot:notes/decisions/v3/decisions.md` row "After A2": publish the lab notebook and results page as private claude.ai artifacts). On the Mac, `~/Library/LaunchAgents/local.balatro-rl.site.plist:24` serves git-ignored `archive/site-548855dd/site` on `127.0.0.1:8090`, not live `site/`.
  - `README.md:133` (untouched by `README.patch`) also still describes `train_ppo_baseline.py --subproc` as "twice the steps/s of the default on the Linux box" and "the learner runs on the CPU on both machines".
- **Concrete fix:**
  - Extend `README.patch` to retire lines 27–36 (mark the Linux tailnet service retired on 13 Dec 2026 and point to local `site/` files / claude.ai artifacts) and remove the "Linux box / both machines" clause on line 133. Neither block overlaps `a2-two-step-tarot`'s single-line edit at `README.md:60`.

### 4. `notes/decisions/handoff.md` is actively misleading as the live entry point for new threads (Q3)

- **Evidence:**
  - `AGENTS.md:190` ("the current state is in `notes/decisions/handoff.md`") and `notes/campaign_protocol.md:10,85` (`"Follow notes/campaign_protocol.md; start at notes/decisions/handoff.md."`) send every fresh agent thread straight to `notes/decisions/handoff.md`.
  - `notes/decisions/handoff.md:1-32` (identical on `main` and `a2-two-step-tarot`) is frozen at **27 Nov 2026** and instructs the next thread to:
    - keep `LHF2RR78AOa4` as the baseline (`:15`), and
    - run a **Round 34 lever council (Sol + Opus)** (`:1-3,30-31`).
  - Round 34 (D5), Sol reviews, and scripted baselines were all explicitly closed/banned by the owner on 12 Dec and 16 Dec (`a2-two-step-tarot:notes/decisions/v3/decisions.md`).
  - Secondary stale pointer in `site/`: `site/index.html:5` says "Served from the Linux box over Tailscale; rebuilt after every run", and `README.md:14` presents `site/project_overview.html` ("To see where things stand") which displays `Current phase: 0 -> 1` and `Best result so far: 2.06 blinds / run` (`site/project_overview.html:107-110`, 15 Oct 2026).
- **Concrete fix:**
  - Prepend a current top section to `notes/decisions/handoff.md` (keeping the 27 Nov and earlier sections beneath as historical archive) summarizing the v3 reset, pointing to `notes/decisions/v3/decisions.md` and `a2-two-step-tarot` (jackdaw 1.3.0 / No-AO baseline / card-order plan), and stating the 17 Dec clean-up order (`a2-two-step-tarot` does not touch `handoff.md`, so no merge conflict).
  - Update `site/index.html:5` to remove the retired Linux tailnet claim, and note in `README.md:14` that `site/project_overview.html` is a 15 Oct 2026 snapshot.

### 5. Retiring `origin/jackdaw-rust-upgrade` breaks kept `scripts/branch_inventory.py` and `scripts/branch_prune.py`, and needs an explicit home-checkout switch step (Q4)

- **Evidence:**
  - Both scripts are kept on `main` as reusable branch-maintenance tools (hardened in `2bd9b28b` for reuse; `11db0fa0` adds a `reader_audit.tsv` row for `scripts/branch_inventory.py`):
    - `scripts/branch_inventory.py:27-28,117-118` hardcodes `DURABLE = ("main", "jackdaw-rust-upgrade")` and calls `count(r["tip"], "--not", "origin/jackdaw-rust-upgrade")` unconditionally. Deleting and pruning `origin/jackdaw-rust-upgrade` makes `branch_inventory.py` crash immediately (`fatal: bad revision 'origin/jackdaw-rust-upgrade'`).
    - `scripts/branch_prune.py:30-31,149-151` hardcodes `DURABLE = ("refs/remotes/origin/main", "refs/remotes/origin/jackdaw-rust-upgrade")` and `PROTECTED = {"main", "jackdaw-rust-upgrade", "a2-two-step-tarot"}`. Once `origin/jackdaw-rust-upgrade` is gone, its `"durable branches unchanged"` post-check (`heads_before.get("refs/heads/jackdaw-rust-upgrade") is not None`) fails on every future batch.
  - Operationally, `/Users/garfield007/personal_projects/balatro_rl` currently has `jackdaw-rust-upgrade` (`b751e99e`) checked out, so `git branch -d jackdaw-rust-upgrade` will be refused until the home checkout is switched to `main`.
- **Concrete fix:**
  - Update `scripts/branch_inventory.py:27,117-118` (`DURABLE = ("main",)`, drop or guard `ahead_jru`) and `scripts/branch_prune.py:30-31` (`DURABLE = ("refs/remotes/origin/main",)`, remove `jackdaw-rust-upgrade` from `PROTECTED`) in the same commit that retires `jackdaw-rust-upgrade` (`a2-two-step-tarot` does not have either script, so no conflict).
  - Execute the retirement in this exact order: (1) plain-merge `jackdaw-rust-upgrade` (`b751e99e`) into `main` and push `main`; (2) create and push annotated tag `archive/jackdaw-rust-upgrade` at `b751e99e` and verify peeled SHA on origin; (3) verify `/Users/garfield007/personal_projects/balatro_rl` is clean and idle, then switch it to `main` (fast-forward); (4) delete `origin/jackdaw-rust-upgrade` with `--force-with-lease=refs/heads/jackdaw-rust-upgrade:b751e99ea2ea63a24b77003b09a80eb452d54275`; (5) `git branch -d jackdaw-rust-upgrade`.

### 6. `notes/decisions/disk/main_cleanup/README.md` quotes stale pre-split counts that disagree with the path lists and built commit

- **Evidence:**
  - `notes/decisions/disk/main_cleanup/README.md:19-21,29` still says `Batch 1: 235 files with remove-now (71 scripts, 164 tests)`, `Batch 1b: 11 files`, and `1,258` collected tests after removal — from before the 1a/1c split and commit `99b22ced` restoring `tests/test_pure_score.py` and `tests/test_rs_c2_inplay.py`.
  - The actual path lists and built commit `11db0fa0` are: `remove-1a.txt` = **172** files (71 scripts, 101 tests), `remove-1b.txt` = **12** files (4 scripts, 8 tests, plus 40 rows removed / 1 row added in `reader_audit.tsv`), `remove-1c.txt` = **60** files (deferred) — total proposed removal **184** files (1,237 collected on `main`, 1,926 on a2-merged).
  - Under `AGENTS.md:137` ("Clean-up approvals: anything that removes files goes to the owner first with its path list"), the summary presented to the owner must match the exact path lists and counts being approved.
- **Concrete fix:**
  - Update `notes/decisions/disk/main_cleanup/README.md:17-31` to state the exact 1a (172) + 1b (12) = 184 file counts, 1c (60, deferred), the `reader_audit.tsv` diff (40 removed, 1 added), and the `11db0fa0` / `97f4f3f7` numbers before sending the proposal to the owner.

---

## Checked and fine

- **Q1 (`remove-1a.txt` + `remove-1b.txt`, 184 files):** Full Python 3.13 AST import scan, dynamic-load (`importlib` / `__import__` / `spec_from_file_location`), subprocess, and path-string scan across `97f4f3f7` (post-1a+1b merged with `a2-two-step-tarot`) found zero live code references to any removed file (all 21 remaining path mentions in kept `scripts/` and `tests/` are comments or docstrings). All 12 `scripts/public_view.py` `V2_SOURCES` files, all `tests/test_ao_rule.py` route imports, `tests/closed_round_digest.py`, all `notes/decisions/v3/noao_baseline/*` and `two_step_tarot/build_plan.md` dependencies (including `test_pure_score.py` and `test_rs_c2_inplay.py`), and all `/Users/garfield007/personal_projects/balatro_rl/jobs/{v3a2,v31,v31t}/*` launch scripts are unaffected. `gzip_data_csv.py` audit and `frozen.tsv` pass with 0 missing frozen files, 0 unaudited lines, and 0 stale allowlist rows on both `11db0fa0` and `97f4f3f7`. Every `README.md` mention of a removed script (8 lines) is removed by `README.patch`; v3 entries in `site/lab_notebook.html` have 0 mentions of removed files.
- **Q2 (merge cleanliness with `a2-two-step-tarot`):** `a2-two-step-tarot` touches zero files in `remove-1a.txt`, `remove-1b.txt`, or `remove-1c.txt`. All three text patches apply cleanly to `HEAD` and three-way merge cleanly (`git merge-file` exit 0) against `a2-two-step-tarot` (`680be479`).
- **Q3 (`data/` and `logs/`):** Keeping `data/` preserves all recorded results and `scripts/build_results_page.py` reproducibility; keeping `logs/` preserves the two files pinned by `notes/decisions/data_csv_gz/frozen.tsv` (`logs/shop01_readouts.py`, `logs/shop01b/result_review/check_verdict.py`).
- **Q4 (`jackdaw-rust-upgrade` data safety):** `main...jackdaw-rust-upgrade` (`b751e99e`) contains only 12 files under `notes/decisions/disk/mac_cleanup/` (6 record commits + merge commit). `git merge-tree` with `main`, `11db0fa0`, and `97f4f3f7` is clean, and `notes/decisions/disk/mac_cleanup/coverage.py` does not trigger `gzip_data_csv.audit()`. The home checkout `/Users/garfield007/personal_projects/balatro_rl` is clean, has identical `native/` to `main`, has zero ignored-file collisions with files added on `main`, and none of the `.venvs/*/lib/.../balatro_native.pth` files point into the home checkout's `native/python` (and `local.balatro-rl.site.plist` serves git-ignored `archive/site-548855dd/site`).
