VERDICT: DISAGREE

The six round-2 items are resolved. One new blocking issue affects both F paths. A preview snapshot with synthetic card ids above an unchanged `sim.next_sort_id` fails jackdaw's importer before it scores a hand.

## Round-2 items

| Item | Status | Check against r3 |
|---|---|---|
| R2-B1 | RESOLVED | §3.3 records public guard events throughout the blind. A PlayHand with DNA drops the order guard for the rest of the blind. The Mark guard remains independent. §3.4 step 1 uses the feasible assignment rule. H5 covers a contested endpoint, an infeasible hand, and a DNA insertion with zero sorting draws. |
| R2-B2 | RESOLVED | §3.1 rebuilds a canonical public snapshot on the plain path. It retains LH v2's swap model and plain seeds. T1 tests canonical input and the non-F diagnostic increments, with full counter equality on a game with no F decisions. The snapshot import requirement below applies to both paths. |
| R2-B3 | RESOLVED | §3.4 step 5 applies the terminal checks before a continuation score or greedy iteration on both paths. It covers a positive-need empty hand and spends no scorer seed on a terminal node. |
| R2-B4 | RESOLVED | §5 includes the Boss's ante in the shop and pack comparison. New games use pre-action hand-event steps on both arms. The archived divergence Boss uses the same-length leading sequence and labels the check as partial. The first-F entry is checked independently for Δ1. |
| N1 | RESOLVED | The sampler admits a pick only if it leaves a full assignment. The common Mark filter preserves interval matching. §3.4 step 1 leaves unused members in canonical deck order. H5 includes the one-Stone case and a brute-force check. |
| N2 | RESOLVED | §3.4 step 4 fixes a separate `LookaheadV2(1, 1)`, one continuation draw per searched option, canonical remainder order, and a fresh continuation generator for each candidate and sample. The wrapped LH v2 search keeps eight draws. |

[Draft r3](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/notes/decisions/rust_port/round29_plan.md:60)

## Blocking item

### R3-B1. The preview snapshot needs its own card id counter

§3.6 puts synthetic ids above the game's id counter and gives no rule for the counter in the scorer snapshot. The dict scorer clones the live game and passes the edited snapshot to `replace_state`. The importer rejects the snapshot if `sim.next_sort_id` is at or below any card id. The first preview with a synthetic card above an unchanged counter would fail the smoke's completeness gate. The preview must also leave a free id for cards created during scoring, such as a DNA copy. [Plan §3.6](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/notes/decisions/rust_port/round29_plan.md:210), [Scorer dict route](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/rust_score.py:648), [Snapshot validation](/home/lostcase/personal_projects/jackdaw-wt/score-api-023/crates/jackdaw-core/src/snapshot.rs:1348), [DNA copy](/home/lostcase/personal_projects/jackdaw-wt/score-api-023/crates/jackdaw-core/src/joker/batch_d.rs:333)

Replace the synthetic-id sentence in §3.6 with this text.

> On both F paths, assign fresh deterministic synthetic ids to the reconstructed cards. Allocate them consecutively from the live snapshot's `sim.next_sort_id` in the board's canonical reconstruction order. Keep each id with its card as it moves between areas in simulated descendants. Before importing any F preview snapshot, set that snapshot's `sim.next_sort_id` to the first id after the allocated range. Check that all imported card ids are unique and below that counter. Use the live counter only as the allocation start and leave the live game untouched.

Append this text to H2.

> On both F paths, import a root and a descendant through the real dict scorer with at least one synthetic id at or above the live `sim.next_sort_id`. Require successful import and a preview counter above the largest imported id. Verify that the live counter is unchanged.

## Should-fix

- In §3.3, say explicitly that matching orders upper bounds and eligible cards by **rank-sort key**. Use `public_key` to enumerate candidates and break equal rank-sort keys. The orderings differ for suits. With a visible Jack of Clubs between two hidden slots and a pool of one Jack of Diamonds and one Jack of Clubs, the lower interval needs to take the Diamond to leave a Club for the upper interval. Ordering by `public_key` would take the Club first. The plan's exact matching requirement already rules that implementation out. [Public card key](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/public_view.py:116), [Engine suit order](/home/lostcase/personal_projects/jackdaw-wt/score-api-023/crates/jackdaw-core/src/card.rs:58)
- In §3.5, change “per F decision” in the stream bullet to “per hidden-path F decision” to match §3.1. In §3.4 step 6, qualify the House's run sorting with “when the order guard is active.” §3.3 already specifies slot order when the guard drops.
- Name the raw checkpoint or merged JSON streams as the checker's inputs. They preserve hand-event steps and LHF row fields. The existing fixed CSV headers omit those fields. [Checkpoint writer](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/rust_shop_panel.py:412), [CSV exporter](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/rust_shop_panel.py:585)

## Verification

- Compared both round-2 notes against r3 at `a97fca037`. Traced LH v2's option loop, its live draw diagnostic, the pre-action LH log, and the post-action hand recorder. Read jackdaw's snapshot validator and its existing counter test at engine commit `cb107f4`. [LH v2](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/lookahead_hand_rule.py:289), [Hand recorder](/home/lostcase/.t3/worktrees/balatro_rl/round29-d0b6d924b04f5652/scripts/blind_recorder.py:105), [Importer test](/home/lostcase/personal_projects/jackdaw-wt/score-api-023/crates/jackdaw-core/src/snapshot.rs:1518)
- Compared greedy matching with brute force on 17,535 small multiset, interval, and filter cases. They agreed throughout. Reproduced the Jack of Clubs case with both key orders.
- Checked Round 27's raw control checkpoints for game seed 966000. Training copy 2 entered its first F Boss, The House, in Ante 6 at step 107. The same-ante prefix contains shop rerolls that the old previous-ante cut would miss. [Raw checkpoint](/home/lostcase/personal_projects/balatro_rl/archive/round27/from_mac/B01_control/ckpt/shop13c_s2+ov2_LH2RRAOa4_part0of4.jsonl)

The diagnostics ran in a single process at nice 19. No games ran. Only this note was written.
