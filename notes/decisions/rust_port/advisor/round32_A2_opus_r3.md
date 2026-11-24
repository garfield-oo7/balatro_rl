DISAGREE

# Round 32 amendment A2 v3: Opus council seat, round 3, the last (24 Nov 2026)

Reviewer: Opus 5.5, read-only. I played no games, made no code edits and no commits. I ruled only on the deltas from v2
(commit 428a169ca) to v3 (commit 7c805ec1d), against both round 2 notes (`advisor/round32_A2_sol_r2.md`,
`advisor/round32_A2_opus_r2.md`), plan v4 (sha256 3945a7c15515f20f, verified) and `round32_rules.py` at
`t3/round32-fixes` ad3b532b2.

Item 3 passes. The disclosure needs one paragraph replaced: the claim that no other Phase 1 game "has been played or
read" is stated as an absolute, and the record can support it only as a statement about what was recorded. Sol's round
2 paragraph says this, and it meets the four conditions I set in round 2 for accepting Sol's text. The other disclosure
paragraphs stand as in v3.

## Item 3. Blocked non-arrival games and the prefix: AGREE (I accept Sol's round 2 text over v2's)

v3's item 3 is Sol's round 2 replacement word for word. I checked this by a token comparison. It keeps my
archive-checked prefix and both scenarios, and it applies the same test to two more decisions that the plan makes on
Phase 1 numbers:
- **The failed status.** Plan 3.4 (early row) and plan 7 (item 9) fail a rule only "when adequate coverage establishes
  that its all-later-loss E_max is below the floor". In `status()` (`round32_rules.py:863-893`) that test reads
  `emax_all["upper"]` and runs before any gate. So a rule can move from failed to unresolved while its gate is false
  in both scenarios, which is Sol's synthetic case. v2's text tested only the gate's pass or fail, so it would not
  have caught this.
- **The scoring roster.** Plan 6.5: "A rule gets Phase 2 slots only when it passes the Phase 1 gate and the upper
  bound on its provisional E_max minus W_1 is at least 0.363." The gate can pass in every scenario while the roster
  test changes.

Why it is the more conservative text: each recomputation can only withhold a decision. It can never grant a pass, a
failure or Phase 2 slots ("The scenario that counts blocked games as exposed can only establish that a decision is
unresolved"). A withheld roster decision gives no Phase 2 slots, because of 6.5's "only when". The code already
treats `roster: None` as no slots. No frozen threshold, horizon or cap changes. W_1 is unaffected because it counts
census winners, and every blocked game is a non-arrival.

Non-blocking, for the coordinator to send to fix C with the frozen text (not amendment text):
- `status()` takes one `withheld` string and does not run the two-scenario test. Fix C must apply that test to the
  failed status and to the roster decision as well as to the gate.
- Early rows: when item 3 withholds a failed status, the reason is "incomplete coverage", not plan 3.4's default
  "unvalidated horizon". A failed status withheld for coverage does not meet 3.4's condition that "adequate coverage
  shows" the failure, and plan 7 asks for the specific reason.

## Disclosure: DISAGREE, on one paragraph only

v3 took my round 2 section with Sol's fix A bullet. Sol's round 2 ruling asked for three changes: the fix A bullet, a
replacement for the paragraph that begins "No other Phase 1 game", and a replacement for the paragraph that begins
"Item 6 was written". v3 applied only the first change. I rule on each paragraph so that the coordinator can apply the
result directly.

**Fix A bullet: AGREE.** The bullet matches Sol's round 2 text exactly. Its premise holds:
`build_report.md:450-451` (fix-A section) says "every rule and window's `walk` run on the three accepted smoke games".

**The coverage paragraph: replace it with Sol's round 2 text.** Sol's paragraph meets my round 2 conditions:
- (a) It has no elision.
- (b), (c) and (d) concern the item-6 paragraph, which stays.

Sol's paragraph is the more conservative text for three reasons:
- **The absolute claim.** v3 says "No other Phase 1 game has been played or read." Two of its parts rest on the record
  being complete: "read", and the Mac. This round I checked only the Linux host ledger and the fix C worktree. Neither
  can show that something was never read. Sol's sentence claims only what the record shows.
- **The ledger.** Sol adds that the Linux checkpoint inventory and the host ledger agree with the reports. I checked
  the ledger: 29 rows, last written 07:22Z (15:22 SGT), unchanged since round 1, and its run outputs are the build and
  fix A smoke folders.
- **Fix C's obligation.** Sol's text makes fix C record what it read, not only the copy-deals it plays.

Replace this v3 text:

> No other Phase 1 game has been played or read. The only Round 32 checkpoint files on Linux are these games; the
> campaign log has no Mac launch since the freeze, and the build and fix reports state no Mac access. Fix C may play at
> most 3 more smoke games of `identity30.tsv` (`fix_brief_C.md`). Their copy-deals are added here when played.

with (Sol round 2, verbatim):

> The recorded Round 32 Phase 1 launches and reads cover these three unique copy-deals. The Linux checkpoint inventory
> and host ledger agree with the reports. The campaign log records no Mac launch since the freeze, and the build and fix
> reports record no Mac access. Fix C may play at most 3 more smoke games from `identity30.tsv` under `fix_brief_C.md`.
> Add their copy-deals and what was read here when played.

**The item-6, item-2 and items-1-and-3-5 paragraph: keep v3's text, which is mine.** Sol's replacement also meets
conditions (b) to (d). It says "Item 2 cites the smoke pairs' on/off identity as evidence about the old capture reads",
it makes no all-items claim, and it names only "the 2.9 mid-window ratio". But v3's text says more about the evidence
behind item 2:
- what the identity evidence supports (loop-supplied reads inside the isolation assertion leave play unchanged);
- that the rule is narrower than the code that was smoked (it keeps the base read and removes the wrapper re-read);
- that the identity batch at the fix C head tests the permitted code.

Sol's text drops these points. They are the reason no text could have been steered by the smoke identity, so the
fuller paragraph is the more conservative disclosure. If the seats still differ on this paragraph after this round, the
coordinator should keep v3's paragraph and should not swap it together with the coverage paragraph.

**Chronology paragraph and "Correction to A1": AGREE**, unchanged from v2 apart from the commit times. I verified
those times in round 2.

Non-blocking: the phrase "Sol code review r2, the author of the six texts above" describes where v1's texts came from.
Items 1 to 3 now carry seat revisions, and the History records them. No change is needed.

## Could a text have been steered? (unchanged)

Item 3's extension came from Sol's synthetic check of `status()`, not from Phase 1 values. It applies to every rule and
can only withhold decisions. My round 2 answer stands.

## Premises verified (this round)

- `git diff 428a169ca 7c805ec1d -- amendment_A2.md` touches only the title, the History and "Not amendment text"
  header, item 3, the disclosure and the round line. Items 1, 2 and 4 to 6 are byte-identical to v2.
- v3 item 3 equals Sol r2's replacement, and the v3 disclosure equals my r2 replacement with Sol r2's fix A bullet
  swapped in. Both were checked by a whitespace-normalised token comparison, with no differences.
- Plan 3.4 (early row status), 6.5 (scoring roster, "only when"), 7 (status item 9, missing data) and
  `round32_rules.py:863-893` (`status`: the failed test runs on `emax_all.upper` before the gate, and roster
  `None`/`False` gives no slots).
- Fix B's K11 sentence, `fix_report_B.md:227`, is quoted exactly in the disclosure.
- No new games:
  - The host ledger `runs/round32_phase1/host_ledger.jsonl` has 29 rows, last written 07:22Z (15:22 SGT). The check
    ran at 08:06Z (16:06 SGT).
  - The fix C worktree (`t3/round32-fix-c`, head 73f328f67) has no Round 32 run folder.

RECOMMENDATION: Freeze A2 v3 with item 3 as it stands. In the disclosure, replace the "No other Phase 1 game"
paragraph with Sol's round 2 text above and keep every other paragraph as in v3. Send fix C the three mask changes
from item 2 and item 3's two-scenario test for the failed status and the roster.
