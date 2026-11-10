# Handoff (written 10 Nov 2026, about 16:45 SGT, by the shop03 runs-and-results thread)

Supersedes the pre-launch handoff of 10 Nov 13:00 SGT (git history). **shop03 pass 1 is closed.** Next: the
**questions and next plan** thread (owner round, facts -> advisor -> plan -> owner approval). No build, training or
panel starts before the owner has answered and approved a plan.

## The experiment that just closed
- Pre-registration: `notes/decisions/rust_port/first_campaign/preregistration.md`, sha256
  `17330fbe00811329efefbc853e13ebc685ad82a218f115e03c093f2c15842592`, frozen at 6164c51 (owner Q-shop03-freeze-1 = A).
- Campaign log: `notes/decisions/jackdaw_rust_upgrade_campaign.tsv` (this pass: rows from 2026-11-10T05:48Z).
- Heartbeat: deleted at close-out (`...shop03-runs-heartbeat-1`).
- Readouts: `notes/decisions/rust_port/first_campaign/results/` (verdict outputs, secondaries, `scripts/` to rerun them);
  crash evidence `.../first_campaign/evidence/`. Data: `data/jackdaw_0.2.3/` (append-only checks in each commit).
- Reviews: results `notes/decisions/advisor/rust_port/shop03_results_sol_r1..r3.md` (r3 AGREE); close-out and trail
  `shop03_closeout_sol_r1..r2.md` (r2 AGREE).
- Owner-facing: lab notebook entry 43 and the results page Rust card on main (`site/`, commits 0740057, d355304,
  5a7e1a1, eeb6c63; served at http://lostcase.taile462c1.ts.net:8080/). README results rows on this branch. No push.

## Results (blinds per game, 300 panel seeds, official 0.2.3 wheel, greedy)
| | s1 | s2 | s3 | reading |
|---|---|---|---|---|
| shop02 (start) | 13.08 | 13.08 | 13.59 | base |
| shop02x (control, trunk frozen) | 13.48 | 13.12 | 14.11 | |
| shop03 (trunk trains) | 13.55 | 13.60 | 14.22 | |
| shop03 - shop02 (primary) | +0.47 | +0.51 | +0.62 | **HELPS** +0.54 (CI +0.21 to +0.86) |
| shop03 - shop02x (control) | +0.07 | +0.48 | +0.11 | **NO MEASURED READING** +0.22 (CI -0.09 to +0.52) |
| shop03 - ft01@1M + C (vs C) | +2.47 | +2.36 | +2.89 | **REACHES C** +2.58 (CI +2.10 to +3.05) |
| shop03 + C - ft01 + C | +0.64 | +0.19 | -0.10 | descriptive +0.25 (CI -0.03 to +0.52) |

Wins: shop03 8 / 900 (6 distinct seeds), shop02 5, shop02x 5; shop03's own shop never wins 100079 / 100279 (won by
every C arm). Hand-play agreement with shop02 at the final 57 / 60 / 66% (controls 100%). Ante 7 pass 27% of 117 vs
13% of 102 (shop02). Money at shop entry, own shop: Ante 5 $69, Ante 7 $103 (shop02 $52, $83; with C $19, $41); 93%
of Ante 4+ visits start above $25 held. Spectral guard not exercised (0 Ectoplasm, 0 Ankh). No gate fired.

## Disclosures to carry forward
- shop02x_s2 crashed at ~1,462,272 (`_native.IllegalActionError` "the consumable can't be used now", jackdaw-core
  action.rs:554): the mask offered a (consumable, targets) entry the engine refused. Both routes enumerate these entries
  the same way, so evaluation can meet it too. Exact state unknown; Sol's Cerulean Bell + Aura / Tarot-at-limit
  mechanism is plausible, not observed. Recovered from ppo_1451472 under the frozen rule; final counter 2,001,872.
  The recovery restarted the training-deal sequences: repeated-deal step count and score effect unknown.
- Hoarding is the leading candidate for the failure, not a proven cause (shop03 hoards more and scores higher;
  the Ante 5 wall, ~51% pass, is shared by every own-shop arm).

## Open decisions waiting on the owner (for the questions thread; none blocks anything running)
1. Next experiment (proposals in entry 43, not a plan): interest-cap/surplus feature; a 2M shop03 continuation as its
   own pre-registration; a late-shop offers check first to tell "head undervalues spending" from "nothing to buy".
2. Report the refused-consumable bug upstream (jackdaw)? Capture a state first?
3. How to exercise the Spectral guard when agents almost never use Spectral cards.
4. The strategy review's unapproved proposals (`notes/decisions/advisor/strategy_review_open_proposals.md`) and the
   superseded/still-open list in `notes/decisions/advisor/thread_audit_2026-11-10.md` ("Strategy questions to preserve").
5. Mac launch checkout cleanup (below).

## On the machines
- Mac: nothing running. `~/jru/wt_launch` (bundle clone at 6164c51) has three modified `data/jackdaw_0.2.3/*.csv`
  and nine untracked `shop_baseline/` folders (all copied into this branch), ft01 1M checkpoints in `runs/ft01_sK/ckpt`
  (sha256 s1 45eeaaef, s2 b5d284e6, s3 93c75062), panel caches in `runs/first_campaign_panels/`. A RECOVER preflight
  there refuses a dirty checkout. Run folders `runs/jackdaw_0.2.3+scoreapi.597d581/{shop03,shop02x}_sK` hold the models.
  Campaign venv (module c25bdbf6) untouched; never rebuild or upgrade it.
- Linux: no job from this pass.

## Standing owner instructions in force
Advisor round after every run and evaluation (built-in advisor tool; fresh GPT-6.1-Sol for councils, freezes,
close-outs, max 3 rounds then the owner); no Fable sub-agents; Opus 5.5 medium for new threads; questions in one round
with "Decision needed" first; times in SGT; steer/auto, never queue; the port backlog
(`notes/decisions/rust_port/port_backlog.md`) is parked and separate.
