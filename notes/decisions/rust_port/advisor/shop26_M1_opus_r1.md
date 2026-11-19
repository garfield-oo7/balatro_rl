DISAGREE

# shop26 amendment M1 (draft r1): Opus council seat, round 1

Opus 5.5 (high), 20 Nov 2026, read-only. I read M1 r1, prereg sections 5, 7, 8, 9 and 11, shop22_plan section 6,
the smoke report, `smoke.sh` and the smoke outs, the four scripts, both expected-identity files and the last 20
campaign rows. I ran `ssh mac` for the Mac copy's head and file sha256 and for `pmset`. I did not open any file
under `jobs/shop26/run/`.

Adopt M1 with the changes below. As written, rule 1 cannot pass and is under-specified. It also misses
the AO2-family K arms and the Blueprint stratum. The direction is sound: the scan stays on Linux, and AO2 replays are
safe to move.

## Answers to the five questions

1. **The scan cannot move or split. Correct, and keeping it on Linux is right.** A restart into the same out with
   another deal list or other chunks is refused (`rust_shop_panel.py:858`). Chunks with different engines inside
   one out are refused (`rust_shop_panel.py:430`). A Mac out that holds deals the Linux out also plays is refused at
   readout (`shop26_readout.py:265`, "twice"). shop22 section 6 moves only unstarted copies (`shop22_plan.md:175`).
   M1's arithmetic holds: 15,000 x 10.5 / 2.7 / 12 = 4,861 s, about 1.35 h. A Mac start at 05:45 SGT plus the
   identity check ends after 07:15 SGT. Linux should finish at about 06:40 SGT (4,434 games in about 2 h, so about
   36 games/min).
2. **The identity check as written is not sufficient** (must-fixes 1-3).
3. **The checkers and readouts accept Mac outs without complaint. None of them checks the engine.** `validity`
   checks only the model sha256 (`shop26_check.py:211`). `gather`, `role_digests` and `k_cells`
   (`shop26_readout.py:243, 712, 487`) never compare identities, engines or manifests, and the digests just record
   whatever was read. Mixing works mechanically. Cross-machine equality in production rests on two things:
   - `control`: 300 AO2 games (Mac) against their AO26 games (Linux), compared whole (`shop26_check.py:407`,
     `shop26_readout.py:318-339`). This is strong evidence for the AO2 replays.
   - `pairs` / `k_cells`: each K game's prefix up to its first eligible exit (`shop26_check.py:28, 360`;
     `shop26_readout.py:509`), and the Kk = Kf trade. That trade check is a same-machine check only if both K arms
     of a family run on one machine, and M1's 09:30 rule (M1:44) does not ensure that. Require it.

   **No production check compares a Mac K game's play after the trade with Linux.** Kf - base is therefore the one
   contrast whose paired difference crosses machines with no production-scale guard.

   The probe rebuild replays Mac labels through the Linux engine (`shop26_readout.py:613`). A divergence there fails
   loudly but costs coverage.
4. **Time.** The AO2 figure (40 min vs 10 min) and the K figure (1.4 h vs 20 min) are right as arithmetic. The 2.7x
   factor comes from shop25 chunk timings on LH arms (M1:9-10). shop25's identity row gives 2.8-2.95x (campaign row
   2026-11-18T23:20:20Z: Mac 80/102 vs Linux 236/286 worker-s). AO26 games are not measured on the Mac. Net gain is about 1-1.5 h on the critical path, minus about
   15-30 min of check and rsync. The gain is worth it for AO2. For the K arms it is worth it only with the coverage
   in must-fix 3. M1 moves the extension (M1:29) but does not price it (M1:55-60), and it is the largest gain: the
   extension scan is 9,000 games, about 3.3 h on Linux vs about 50 min on the Mac.
5. **Sealed outcomes.** The identity check is safe because it uses spent smoke deals. The gaps are the failure
   paths (must-fix 4) and monitoring (should-fix 4).

## Must-fixes

1. **Rule 1's pass criterion fails on known, legitimate fields, and it cannot be applied to the expected files.**
   - M1:37-40 removes only timing keys and allows only the wheel to differ. But each smoke cell carries `identity`
     and `model`, and `identity.s26.deps` holds `python` 3.13.16 and `torch` 2.14.1+cpu on Linux
       (`expected_identity.json:47,50`; smoke `out/scan/results.json` cell identity). The Mac has 3.13.14 and 2.14.1
     (`expected_identity_mac.json:47,50`; campaign row 2026-11-19T13:45:55Z).
   - shop22 section 6 says "the only allowed difference is the wheel name and hash" (`shop22_plan.md:194`). M1 must
     amend that explicitly.
   - The `identities` map (`expected_identity.json:84`) holds sha256 digests only, so all 21 entries necessarily
     differ. "Every identity equal except ..." (M1:39-40) cannot be checked on it.

   **Fix:** compare each smoke cell's unhashed `identity` dict. The allowed differences are exactly `engine.wheel`,
   `engine.wheel_sha256`, `s26.deps.python` and `s26.deps.torch`. Every other field must be equal, every
   `s26.code` pin included. Compare the expected files' top-level `code`, `flags`, `deps` and `engine` the same way.
   Compare `model` (path) and `manifest.json` (git, identities) as provenance, not as gameplay. Name the streams:
   every list-valued cell key, which means `CONTROL_STREAMS` (`shop26_check.py:39`) plus `offers`, `lh_log` and
   `offer_log`, with the `ao2_*`, `k_*` and `kk_*` fields kept in (unlike `control`). Compare `ckpt` lines per game
   and side `snapshots` and `labels`. Name the comparison
   script and its sha256 in the amendment row. Say why the python and torch differences are acceptable: both are
   single-thread CPU builds (`rust_shop_panel.py:764`), and the arm64 vs x86 float risk is the same whatever the
   version string, which is what the game comparison tests.
2. **The AO2-family K arms are not covered.** M1:28 moves "`Kk` and `Kf` of the recorded family". The smoke chose
   family AO and ran only KkAO and KfAO (`smoke.sh` `FAM` from `o2.json`; `smoke_report.md` table). M1:35-36 checks
   only those (`shop26_check.py:31` FAMILY; `smoke.sh:34` takes `FAM` from `o2.json`; `smoke_report.md:19`). There
   is no Linux KkAO2/KfAO2 smoke cell to compare with. If `o2` selects AO2 in production, the
   arms that move are unchecked. **Fix:** either limit M1 to the AO family's K arms, or add KkAO2 and KfAO2 to the
   check. To add them, play both arms on 972003 (three lineages) and 972018 on both machines (Linux at W=1 beside
   the scan, a few minutes) and compare them the same way. The deals must lie in 972000-972029
   (`shop26_stage_b.py:59`).
3. **The K check exercises no Blueprint trade. Blueprint-only is the primary stratum.** All four smoke K games are
   Brainstorm trades: 972003 on s1 (direct), s2 and s3 (sale), and 972018 on s1 (sale), from the smoke outs' `k_log`.
   The smoke had "no Blueprint-only game" (`smoke_report.md:25`). After the trade, a Mac K game is paired with a
   Linux base, and nothing in production compares it (answer 3). The runner accepts only deals in 922000-929999 or
   972000-972029 (`shop26_stage_b.py:59`; `stageB_prereg.md:371`). The only spent deals left are 972010-972029,
   about 60 games, and the smoke's 30 games gave no Blueprint game, so a Blueprint floor may be unreachable.
   **Fix (council's choice, my recommendation first):**
   - (a) Search 972010-972029 with AO26 and both K arms on both machines, on the Mac's spare cores and at Linux
     W=1. Move a family's K arms only if at least one executed Blueprint trade per family matches whole-game and
     side files, besides the Brainstorm games.
   - (b) Otherwise the K arms stay on Linux. Only AO2 and the extension move. This is the default if (a) finds no
     Blueprint trade before the K arms would start; it costs about 1 h.
4. **Failure paths are not declared in advance.** M1:52-53 covers only the Mac leaving.
   - If a Mac out fails `validity`, `control` or `pairs` for a reason traced to the machine, prereg 7.3 stops every
     contrast (`stageB_prereg.md:289`), and M1 does not say what happens next. **Fix:** state it now. The arm is
     rerun whole on Linux into a fresh out. The Mac out is kept, named as excluded in the amendment row and never
     passed to a readout. The rerun decision may cite only the check's PASS/FAIL lines, never outcome fields.
   - The same applies to a Mac out abandoned mid-arm (rule 4's Linux rerun): mark it excluded and never read it.
5. **Rule 2 contradicts prereg section 11.** "Or the spare cores while shop25 runs" (M1:43-44) conflicts with
   "on the Mac only ... with shop25's Mac queue idle" (`stageB_prereg.md:517`) and with M1's own "shop25's Mac
   queue idle" (M1:43). **Fix:** spare cores while shop25 runs may be used only for the identity check on spent
   deals, which plays no Stage B game. Every Stage B arm waits for the shop25 Mac queue to be idle.

## Should-fixes

1. **Check each Mac out on arrival, reading only non-outcome files.** Check that `manifest.json` identities equal
   the digests in `expected_identity_mac.json` (sha256 1711e0a4..., committed at 62fba6f6d). Check that the deal
   file sha256 equals the committed list, and that `chunks` and `arms` are as launched. Log both machines'
   provenance in the row. No readout checks the engine, so this is the only check that a Mac out came from the
   pinned Mac setup.
2. **Code head.** The Mac copy is at 0314a13b2 (ssh), not 97fa9d015, but it is code-equal (`git diff` on
   scripts, native and requirements is empty). Say that `--expect` binds the code, and name the branch the Mac pulls.
3. **Smoke lists are not in git** (`jobs/shop26/smoke/lists/`). Copy them to the Mac by explicit list with sha256.
4. **Monitor Mac arms by line counts and `DONE`/`FAILED` markers only**; all readouts on Linux (`stageB_prereg.md:312`).
5. **Re-price from the identity check's own timings** (AO26, AO2, KkAO and KfAO worker-s per game on the Mac)
   before applying the 09:30 cutoff, instead of the shop25 LH factor.
6. **Price the extension.** It holds most of the gain, but the decision arrives after AO2, `control`, `extension`
   and `o2` on Linux, so it is close to the window. If the extension scan runs on the Mac, its block's controls
   compare Mac with Mac. Say that the cross-machine evidence for that block then comes only from the identity check
   and the K prefixes.
7. **Disclose in the readout** which outs came from which machine, and that Kf - base crosses machines for the moved
   K arms.
