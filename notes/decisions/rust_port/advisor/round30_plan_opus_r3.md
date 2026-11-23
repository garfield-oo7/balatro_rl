AGREE

# Round 30 DC plan council, round 3 (last): Opus seat

Freeze v3 as written. The should-fix items in section 3 are for the thread to apply at the freeze.

Seat: Opus (claude-opus-5-5, high), 23 Nov 2026. I am a fresh reviewer for this round. Brief:
`round30/plan_council_brief_r3.md`, sha256 `4cf92c2d04b7e3e6c5cab6c6dae752db67e03426035212b971769c7bfc5d5468`
(checked). Plan: `round30_plan.md` v3, sha256 `f28e6a50e69e059ef46bd61a9388b16943b011e4eca59bb3bba194e22cb72e91`
(checked). I worked read-only: no games, no training, no commits, and no edits except this file. I ran one diagnostic
on one core, a Python read of the pinned Round 29 archive (section 1). I also ran `git fetch` in the worktree,
which updated the shared remote-tracking refs (no branch or file changed). I did not read a Sol r3 file.

**Version note.** This review covers v3 at sha256 `f28e6a50...` exactly. While I was writing it, the uncommitted working
copy of `round30_plan.md` changed (now sha256 `10f554f6...`; edits in 7.6 (ii), 8.2, 8.3 and section 10, labelled as
Sol r3 items). I did not write those edits, and I have not reviewed them. They also cover my should-fix 1.

## 1. Round-2 blocking items, checked against the v3 text

| Item | Status | Evidence |
|---|---|---|
| Sol r2 B1 = Opus r2 N1 (the RR step invariant) | **Resolved** | 3.5 (lines 125-129) quotes Sol's replacement word for word. It has `rr_steps` in the sum, no `aov_steps`, `dc_steps = 0` in control, `rr_steps == rr_rerolls + 2 * rr_swaps`, the AO counter checks, `dc_steps == bought + rerolled`, a per-step reconciliation, and the RR and RR+DC fixtures. I checked every clause that applies to the control against the pinned archive (`round29_record.load`, so the readout hashes were verified on read). The control arm (LH2RR78AOa4, 3,000 rows) and the LHF arm (LHF2RR78AOa4, 1,282 rows) each have **0 failures** on `steps == engine_steps == agent_steps + rule_swaps + rr_steps`, 0 on `rr_steps == rr_rerolls + 2*rr_swaps` and 0 on `rule_swaps == ao_swaps`. In 2,356 and 1,169 of those rows `rr_steps` is above 0, so the RR term is exercised. The formula matches the existing gate, `shop25_check.py:557-562`. `rule_swaps` counts AO swaps only (`rust_scripted_shop.py:1586, 1823, 1837`), so a separate `dc_steps` counter cannot be counted twice. 7.3, 8.4 and 11 refer to 3.5 and pick up the fix. |
| Sol r2 B4 (pin the whole two-block schedule first) | **Resolved** | 7.6 (ii) (lines 300-304) quotes Sol's text word for word: the check runs before sizing approval or any Stage B game, and covers the offer share, at least N_off − 1,220 offered deals, the committed lists and chunk schedule, M and T recomputed at the original N_off, and an S3 stop on any failure or when T > 30 h. The section 10 row for 953000-955999 (line 402) requires the amendment's hash for every Stage B job on a two-block schedule, in either block. The estimated M before the amendment (lines 305-306) does not conflict, because the amendment's exact M replaces it before approval. |
| Sol r2 B5 (no claim that play against the listed bosses is unchanged) | **Resolved** | 8.8 (lines 375-378) quotes Sol's text word for word and names the hidden bit. A search of the plan finds no remaining "play ... unchanged" claim. Line 71's "unchanged" refers to the code components, and line 494 is the change log. |

## 2. New blocking items (convergence rule)

None. I looked for v3-introduced defects that would make a smoke, Stage A or Stage B result wrong:
- **Invariant.** It holds on all valid archived rows (section 1). It needs a counter that the build has not written
  yet (`dc_steps`), and the required fixtures test that counter.
- **Two-block arithmetic.** N_off is a multiple of 50, so under (ii) N_off ≥ 1,250 > 1,220, and the "all 1,220,
  then N_off − 1,220" split is always well formed. In the launch region N_off ≤ 1,200, which always fits in one block.
- **Permissions.** 953000-955999 stays refused until the amendment is committed (line 402). "Held from the freeze"
  (lines 306-307) only keeps other threads off the block. The current shop26 Stage C draft
  (`origin/jackdaw-rust-upgrade`, commit b0f956b86, `shop26/stageC_prereg.md` section 8) names its own blocks
  (971000-971999, 973000-973999, 934000-938999, 939000-939999, with a new block "for example 944000-949999" still open).
  It says that Round 30 holds 983000-985999, 953000-955999 and 988006 and that Stage C avoids them. shop26's block
  choice stays open until its freeze. A collision would be caught by the freeze rescan and the amendment rescan, and
  would stop the round under S3. It would not produce a wrong result.
- **Screen check across blocks.** 8.3 (lines 330-334) is now per block and never spans the gap. A pinned schedule
  fixes M exactly, so T is consistent with whichever floor reading the amendment uses (should-fix 1).

## 3. Should-fix items (apply at the freeze; none blocks)

1. **Screen floor wording (8.3, line 331).** Write "at least 20 deals **per block**". Add: "if a block's in-range
   screened-out deals number fewer than 20, all of them are played". A short second-block range under (ii) could
   otherwise make "added until 20" impossible.
2. **Council brief in case (ii) (7.6, line 296).** Add: "in case (ii) the brief holds the dated amendment's exact M and
   T, not the estimate". Sol's text already puts the amendment before approval, so this sentence makes the order
   explicit.
3. **Where `dc_steps` lives (3.5).** Add one clause: "`dc_steps` is its own row counter, never added to `rule_swaps`
   (which stays equal to `ao_swaps`). If the native RerollBoss route does not go through `env.step`, it must
   advance the loop's `steps` and the inner step count exactly as a tabled scripted step does, with the same
   `_max_steps += 1`". D5 and
   the RR+DC fixture would catch a wrong build either way. The sentence saves a fix round.
4. **Stale header (lines 1-4).** The title says v3, but line 3 still says "v2 applies ... the change list is
   section 15". Add "v3 applies council r2; changes in section 16".
5. **shop26 notice.** The shop26 draft already holds both Round 30 blocks out (b0f956b86). The freeze message should
   still confirm both, 983000-985999 reserved and 953000-955999 held, because shop26 has not frozen yet.

## 4. Answers to section 14

1. **Sol r2 B1 (= Opus r2 N1), B4 and B5:** all three are resolved by the v3 text, which quotes Sol's replacements word for word. The table in section 1 gives
   the evidence. Sol r2's should-fix items and Opus r2's should-fix items 1-5 also appear in the text where
   section 16 says (8.3 skip gate and screen extension, 5.3 schema normalization, 8.8 runner summary, 8.5 "Monte
   Carlo", 1 the engine draw, 0 the honesty-5 reminder, 7.6 M estimate, 8.3 per-block range, 12 v1-δ label).
2. **Defects introduced by v3:** none that would make a result wrong (section 2). The four wording points are in
   section 3.

## 5. Checked and not checked

Checked: both sha256 values; the v3 text against each round-2 blocking item; the full v2-to-v3 diff
(`git diff 001d89edf 9c4f16113`), in which every hunk maps to a section 16 bullet and no unlisted change touches a gate,
sizing, permission, list or identity rule; the full row invariant on all 4,282
archived Round 29 rows of both arms (one core, scratch script outside the repository); how `rule_swaps` and the AOV
scripted step are counted in `rust_scripted_shop.py`; the existing RR gate in `shop25_check.py`; shop26 Stage C's
deal blocks on `origin/jackdaw-rust-upgrade`.

Not checked: F4, the 533 / 51 counts and the 13 / 13 / 25 predictions, which earlier seats recomputed and agreed on;
sections that did not change since v2; any engine behaviour.
