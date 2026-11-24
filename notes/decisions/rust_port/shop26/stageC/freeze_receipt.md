# shop26 Stage C freeze receipt (24 Nov 2026)

This file holds the items that the frozen pre-registration says are fixed "at the freeze".
`shop26/stageC_prereg.md` stays frozen at sha256 `d2e8fd03a7d064c3cdc21b71217fa9e784704ec45a0bda12ff03c565c02bcb82`
(commit 8f59a793c). Nothing here changes the plan. The receipt records what the plan's own text calls for, so the
build thread can check against fixed files.

## 1. The teacher bank (prereg 4.1)
- Listing: `facts/out/ao1_k_rerank_list.json`, sha256 `27c9887a97fa7bea5a414aef35632fe011afe3f1c76a9bc533407e6f699afc80`
  (from `facts/scripts/ao1_k_rerank.py`, output `facts/out/ao1_k_rerank.txt`).
- Its hard checks passed on all 982 K firings: the candidate count equals `k_log.n_trades`, and the recorded trade is
  in the rebuilt set. The AO2 ranking reproduced the recorded trade on 99 of 99 sampled firings (every 10th file; 82
  of them sales, 79 with more than one candidate). There were 0 scoring failures and 0 preflight refusals.
- Manifests, from `facts/scripts/bank_manifest.py` (output `facts/out/bank_manifest.txt`). The script asserts the
  frozen counts and prints "FROZEN COUNTS REPRODUCED".

| Manifest | Firings | sha256 |
|---|---|---|
| `facts/out/bank_fit_manifest.json` | 478 (Blueprint 266, Brainstorm 212) | `1e30f81ce729f756cf684e16ba49a799e64392e44664e5c5f97fb01ec6dfe4c4` |
| `facts/out/bank_probe_manifest.json` | 153 (Blueprint 98, Brainstorm 55) | `9d7c85f185bc87b3f33a9be17cc4a4123e788d00cf01f378a2f55de66970da19` |

- Blueprint per lineage (s1 / s2 / s3), reproduced:
  - fitting trades 77 / 95 / 94;
  - full-board pairs 58 / 79 / 83;
  - full-board probe paths 21 / 24 / 28.
  All are above the floors of 40 / 20 / 10.
- The teacher fits every label of a kept firing, with sale and buy together. The OT loader recomputes these
  manifests on the Mac and refuses to start on any mismatch (prereg 4.1).

## 2. Fallback B is closed
Council round 3 converged on the AO1-consistent bank, so fallback B (an AO1 re-scan) does not run. Section 4.1 still
says "if round 3 does not converge"; that condition did not happen. 927000-929999 stays unspent and unreserved.

## 3. Seed slots for C2-O and conditional C2 (prereg section 2)
`seed_slots.tsv`, sha256 `b8f21f116712633b959bc9ae6ade45a9abd891119b3eef61b1bc6950605f2cf7`.
- **Layout.** There are 90 rows: arm P, O, OT, then lineage s1-s3, then slot 1-10.
- **Seeds.** The 0-based row index i gives PPO seed 100 + 5i (100 to 545) and prefix `TRAIN{seed}x`. Its first-reset
  numeric deals are seed to seed + 4, and no two slots overlap.
- **Use.** C2-O takes slots 1-5 of the P and O cells. The conditional C2 takes slots 1 to n of its two cells.
- **Collision check.** No seed in 100-549 or prefix in `TRAIN100x`-`TRAIN545x` appears in the used ledger
  (`facts/code_facts.md` section 2: seeds up to 73, numeric deals up to 77). On Linux, a search of the 156
  `manifest.json` files under `runs/`, `archive/` and `jobs/` found no seed in 78-549 apart from `shop02_smoke2a/2b`
  (seed 91), which is outside every Stage C range. The Mac search is still a build gate (prereg section 2).
- C1 keeps PPO seed K+80 and prefix `TRAIN{K+80}x`, as frozen.

## 4. Disk peak and cap (prereg section 9)
Estimated at 175 KB per game before finalizing (`process_facts.md` 3.3) and 60 MB per lane. Nothing is removed without
the owner's path list, so the estimates assume raw outputs stay.

| Step | Games / lanes | About |
|---|---|---|
| AO1 probe-block parent scan | 4,500 | 0.8 GB |
| C1 | 9 lanes; 18,000 games | 3.7 GB |
| C2-O | 30 lanes; 60,000 games | 12.3 GB |
| Conditional C2 (n up to 10) | 15,000 parent games; up to 45 new lanes; about 11,400 list games + up to 45,000 ordinary-block games | 15 GB |
| **Peak on the Mac (all of the above, nothing finalized)** | | **about 32 GB** |

- Free space measured on 24 Nov: Mac 602 GiB, Linux 219 GB.
- **Cap: 50 GB on the Mac and 25 GB on Linux** for Stage C's raw outputs and lanes. A launch that would pass the cap
  stops for the owner.
- Linux is fallback only, so its planned peak is 0.
