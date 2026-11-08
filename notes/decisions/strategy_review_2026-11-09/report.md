# Strategy review, synthesis (9 Nov 2026)

Coordinator: Claude Opus 5.5 (this thread). Inputs: `facts.md` (this folder), two independent reviews on the same brief,
`review_sol.md` (GPT-6.1-Sol, high effort, via T3 delegate_task) and `review_opus.md` (Claude Opus 5.5, high effort, via
T3 delegate_task; it consulted the built-in advisor tool twice). Every reviewer claim used below was checked against the
files; section 4 lists the checks and the corrections. The built-in advisor tool (Claude Fable) reviewed this synthesis
before it was sent. Nothing was trained, played or evaluated.

Caveat on agreement: both briefs listed example directions (search, value function, Mac, curriculum, imitation, process).
Where the reviewers agree on those, the agreement is partly anchored by the list and weaker than two blind convergences.
The win-clustering finding and the Rust plan's own forecast were not in the brief.

## 1. Verdict

**Partly on track** (both reviewers, independently). Blinds have risen in real, honest steps: 7.8 (run07) to 11.2-11.7
(+ shop C) to 13.1-13.6 (lookahead + C; shop02 with its own shop). The measurement method is sound. But the win rate
has not moved from about 1% in four weeks. The recipe line now in progress (one change at a time on the shop02
recipe, each worth a predicted 0.3-1.0 blinds) does not lead to 50%. A change in kind is needed.

50% is close to human-level play. The survey cites "skilled human ~70%" (`02_research_survey.md:131`, from
taggarttufte's write-up) and no faithful-simulator bot anywhere reports more than about 7% (JackPotts, unverified,
`03_github_projects.md:50`). No known method is sure to reach the bar. An honest interim target is 5% wins on a panel
large enough to measure it.

## 2. The binding bottleneck

**Board strength in Antes 5-8, set by the shop, the economy and deck building.** Hand play is a real but smaller
second limiter. Both reviewers agree. The evidence:

1. **Wins come from a handful of deals.** Across every recorded row on both jackdaw versions, only **15 of the 300
   panel deals have ever been won by any agent** (counted here from `data/jackdaw_*/per_seed.csv`). On 42404f6, 68 of
   82 winning rows fall on four deals (100279: 24, 100079: 22, 100230: 13, 100276: 9). Many of those rows share shop C,
   so they are correlated; but shop02, a different shop, won four *other* deals and none of C's
   (`data/shop02/vs_C.txt`). Plain reading: today's agents win only the deals that hand them a strong multiplier early.
   They do not yet build winning boards. (Opus found this; it is not in `facts.md`.)
2. **With strong hand play, deaths are weak boards.** The lookahead plays the best combo in 100% of fatal hands, yet
   67% of its deaths are on a board no tested player clears from (`failure_analysis/summary_lookahead.txt:3,8`). At
   Ante 8 every death in both analyses is a weak board. X-mult jokers at death: 0.18-0.20 per game.
3. **shop02 stops at a mid-game wall.** Summed over its three copies: 310 of 900 games end in Ante 5 and 220 in Ante 6;
   13 reach Ante 8; 5 win (`data/shop02/readouts.txt` item 2, Sol's sum, rechecked). It reaches Ante 7-8 shops with $80-88
   and buys little (`advisor/shop02_result.md:118-123`).
4. **No teacher in the project can show a deck plan.** Shop C values a joker on one hand today, buys fading jokers most,
   never opens Tarot/Spectral/Standard packs (`notes/design_ideas.md:44-57`). C3's Arcana valuation gave no gain
   (+0.18 ± 0.27), so deck building is a capability to test, not a proven cure (Sol).
5. **Hand play's share.** Seven hand-play experiments after run07 moved nothing. The lookahead's edge over the networks is
   +1.4 to +1.9 blinds with the same ~1% wins. Hand play is worth about one ante, not the win.

Not the bottleneck: simulator fidelity (no exploit found in shop02's review) or raw speed of the plain env (upstream's
30M-step PPO on Rust: 4.5 blinds, 0 wins, `advisor/overall_and_rust_training.md:61-66`). Compute and process speed are
enabling limits: they set how fast the project can test a fix.

## 3. Where the reviewers agree and disagree

| Topic | Sol | Opus | Synthesis |
|---|---|---|---|
| On track? | Partly | Partly | Agree |
| Bottleneck | Late-game board construction; hand play second | Same, sharper (wins on few deals) | Agree |
| Search | A: honest full-run search planner (Rust batched rollouts), shop choices first | C: 1-ply shop search scored by shop02's critic, Python, no training for the first test | Same idea; Opus's version is the cheaper first test |
| Learned value / curriculum | B: value model of win chance from mid-game states, Antes 4-7 | A: train from Ante 4-7 start states (fresh RNG), 10x steps | Agree on the late-game curriculum |
| Scored shop features | not proposed | B: give the shop head C's with/without values as features | Fits the project's best past pattern (scored menu); include |
| Stronger teacher | C: build one; mine JackPotts/makemake for ideas | Not now: cloning never beat its teacher (5 of 5) | Not a teacher now; use external bots as ideas and baselines |
| Mac | D: make it a regular compute resource, measure first | Use it for training now; ~4-5x combined throughput (estimate) | Agree; measure with a 10-min smoke first |
| Win measurement | Untouched confirmation set; win rate detectable for large jumps | D: 3,000-seed win panel; per-ante pass rates as the lead secondary | Agree |
| Process | E: one approved research block with gates | F: one round approves a sequence with branch rules | Agree |
| shop03 | Run once, keep the control arm | Run, seeds + control in parallel on the Mac; last single-change step | Agree to run it |
| Rust port | Continue, add a speed gate on real workloads, defer historical retrains, build a native search route beside it | Pause after Stage 1; reopen when the API lands or search needs it | **Disagree**: owner decision (Q2) |

## 4. Checks of reviewer claims (done here)

Confirmed:
- Win clustering (Opus): recounted, 15 distinct deals ever won; on 42404f6 68 of 82 winning rows on four deals (Opus's 62
  of 70 excludes the c/c3/C3 variants; same picture). shop02 won 100060, 100236, 100078, 100261.
- Rust plan's own forecast (Opus): `jackdaw-rust-upgrade:notes/decisions/advisor/jackdaw_rust_upgrade_plan.md` section 10:
  "Agent time about 7-9 weeks for Stages 0-6", "Speed is not part of done", shop C 0.12-0.5 s per visit vs 0.33 s today,
  honest-menu recipes about 1.2-1.6x on deterministic boards and slower on random boards, plain env about 3x.
- Reward has a step cost of -0.02 (Opus): `scripts/balatro_wrappers.py:8,161`. `facts.md` omitted it.
- Human reference "skilled human ~70%" (Opus): `02_research_survey.md:131`.
- Board-dump counterfactual (Sol): masking the dumps recovers about 0.02 blinds per game (`shop01_campaign.tsv`
  row 2026-11-08T14:03:55Z). Fixing board-selling is not a route to wins.
- makemake's 74.6% (both): a pylatro number with a full-state oracle and selected seeds (Sol, from the dataset card);
  pylatro has 74 of 150 jokers (Opus, `03_github_projects.md:105`). Not a reference point for this project.
- Stale Fable instructions (Opus): `AGENTS.md` "The advisor" section and `campaign_protocol.md` still say to use fresh
  Fable sub-agents, against the owner's 9 Nov rule. AGENTS.md also still says "the project is at L1" and that own-shop wins
  are only on 100281 (Sol); shop02 contradicts both.

Corrected:
- **My facts file's win-rate interval was wrong** (Sol). Wilson 95%: 3/300 is 0.34-2.90%; 4/300 is 0.52-3.38%; 5/900 is
  0.24-1.29% (recomputed here). "Not measurable" was too strong: a 300-seed panel detects large jumps, not small changes
  near 1%. Opus repeated my wrong figure.
- **In-reach shares mixed two definitions** (Sol, Opus): 68% is the full label (includes a sampled replay); the ante bands
  84% / 48% / 40% are the deterministic definition, 62% overall.
- **"The upstream API request was never filed" (Opus) needs context:** the owner deferred upstream suggestions on 1 Nov
  ("Rust investigated later and upstream suggestions filed from that investigation, not now",
  `jackdaw_upgrade_campaign.tsv` 2026-11-01T03:10:48Z). It was deferred by decision, not forgotten.
- Opus's "the wins come from lucky deals, not from skill" is too strong in wording: shop02 wins different deals than C, so
  policy matters. The fair reading is "today's skill wins only the easiest few percent of deals".
- Opus's premise for 2a holds: the shop head reads item and joker encodings, costs and affordability, but no computed
  value (`scripts/shop_view.py:1-30`).
- Opus's Mac estimates (4-5x combined throughput; 3 seeds x 10M in 11-12 h) are unmeasured. The Mac is now doing Rust
  port helper jobs.

## 5. Ranked recommendations

Each is a change of direction; gains are reviewer estimates, unmeasured. Strategy enters only as features, search or
training-state choice, never as a reward term; evaluation stays the full-run panel from Ante 1.

1. **Measure wins where they can move (cheap, first).** Add a separate win panel of about 3,000 fresh game seeds (outside
   every training, panel and pilot range), used only for final candidates; make per-ante pass rates at Antes 5-8 a
   standing secondary. Cost about half an agent-day; about 3 h per copy on the Linux box. At 1% wins, 3,000 games give
   roughly ±0.4 points, so 1% vs 2.5% becomes readable. First check: replay shop02_s1 and ft01_s1@1M + C on it and see
   whether wins still cluster on a few deals. Protocol change: owner decision.
2. **Re-aim shop training at the late game.** Two pieces, tested in this order:
   (a) a *scored shop*: the shop head reads C's with/without value for each offered and held joker (and rule-derived
   flags: X-mult, grows, fades, deck-gated) as features. The scored menu was the largest hand-play gain (+2.1 to +3.4);
   this is the same pattern on the shop. Opus: +0.5 to +1.5 blinds, ~50%.
   (b) a *late-game start-state curriculum*: about half of training episodes start from Ante 4-7 states harvested from
   the agent's own training games, with a **fresh RNG** so no future is replayed; then budgets of 10M steps, not 1M.
   Opus: +1 to +3 blinds, ~40% for at least +1. First check: half a day proving a restored, reseeded jackdaw state plays
   a different future and keeps every rule.
3. **Search the shop, not only the hand.** The project's only search is inside one blind. Cheapest test, no training: at
   each shop decision, try each deterministic action (buy, sell, use, next round) on a game copy and pick the one shop02's
   critic values most; leave reroll and pack actions to the policy (stepping them would peek). Pilot seeds, then the panel,
   paired against shop02_s1. Gain −1 to +2 blinds, low confidence (the critic may reward hoarding). If it works, Sol's
   larger version (determinized full-run rollouts, then a learned win-value model) is the next step, and that is where a
   fast engine would pay.
4. **Put the MacBook back on training.** Both reviewers. A 10-minute smoke of shop02's recipe with 1, 2 and 3 runs side
   by side tells the real figure. Models replay identically across machines (README.md:133). The Rust helper jobs would
   have to yield it for those hours.
5. **Rust port: keep it, but let it not hold up the strategy work (owner decision, Q2).** The owner chose to port on
   8 Nov because upstream moved to Rust and fixes Python-engine bugs only there (`jackdaw-rust-upgrade` campaign log,
   2026-11-08T15:07:25Z). That is a maintenance and fidelity reason, and it stands; speed was not the reason. The port's own
   plan forecasts about 1x on shop C and 1.2-1.6x on the honest-menu recipes for 7-9 agent-weeks, so it will not speed up
   the next block either. Recommendation (Sol's middle path, chosen over Opus's "pause after Stage 1" because of the
   owner's reason): the port continues at its own pace on at most 2 cores; the Mac and the box go to the strategy block
   first; the historical retrain chain (owner decision 1, option B, 30-40 box-hours) waits until the new direction has a
   result, so only recipes still in use are rebuilt; and the port records a speed table on real workloads (shop C visits,
   lookahead decisions, game copies for search) as information, not a pass condition. If recommendation 3 shows shop
   search pays and needs more simulations than Python gives, a native Rust search route becomes the reason to speed the
   port up. This review does not steer the port thread.
6. **Approve work in sequences, not single steps.** One owner round approves two or three experiments with pre-registered
   branch rules (for example: shop03; then 2a; if Ante 6-8 pass rates rise, 2b at 10M; else 3). Keep the fresh freeze
   review and the result review; make per-seed advisor rounds exception-only. Fix the stale Fable lines in AGENTS.md and
   `campaign_protocol.md`.

**Stop doing:** hand-play-only experiments; cloning weak teachers (5 of 5 stayed below their teacher); 1M as the default
shop budget; reading 300-seed win counts as evidence; justifying work by board-dump fixes (0.02 blinds per game);
treating the plain-env 20x Rust number as a speedup for this project's recipes.

**shop03:** run it as round 4 recommends, including the control arm. Running seeds and control side by side on the Mac
is possible only if the 10-minute smoke shows it: README's "three runs cost about 10%" was measured on run07's recipe, not
on shop03's 5 envs + 4 learner threads, and parallel lanes would change the owner's 6-worker budget (round 3 Q2). Treat it as the last single-change step on this recipe, and build recommendation 1 and 2a's
tooling while it trains.

## 6. Questions for the owner (one round)

1. Adopt the direction change (recommendations 1-3: win panel, scored shop + late-game curriculum, shop search) as the
   next block after shop03? A yes / B keep the single-change shop line / C other. Rec A.
2. Rust port pacing? A continue at its own pace, strategy block first on the Mac and box, historical retrains wait for the
   new direction's result, a real-workload speed table recorded / B continue exactly as planned / C pause after Stage 1.
   Rec A.
3. MacBook for training: free it from Rust helper jobs for a 10-minute shop02-recipe speed smoke, then use it for shop03 and
   later runs? Yes / no. Rec yes.
4. Add a 3,000-seed win panel for final candidates, with per-ante pass rates as a standing secondary? Yes / no. Rec yes.
5. shop03: answer round 4 as recommended (control arm yes); move it to the Mac only if the smoke supports it? Yes / changes.
   Rec yes.
6. Approve future work as sequences with branch rules; per-seed advisor rounds only on exceptions? Yes / no. Rec yes.
7. Interim milestone: 5% wins on the 3,000-seed panel, keeping the 50% Blue Deck bar? Yes / other. Rec yes.
8. Fix the stale lines in AGENTS.md / `campaign_protocol.md` (Fable sub-agents; "at L1"; own-shop wins)? Yes / no. Rec yes.

Not asked: upstream filings. The owner settled them on 9 Nov in the port thread ("none now beyond the Aura PR; any later
filing needs its own measurement"). This review agrees; a shop-search result (recommendation 3) would be that measurement.
