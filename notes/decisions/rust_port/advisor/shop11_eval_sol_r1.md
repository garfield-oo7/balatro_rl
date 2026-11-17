AGREE

Independent GPT-6.1-Sol result review at a8c49b452c8afd8454438363b89a80400fd5ad2e, 14 Nov 2026 (SGT).
The shop11 arithmetic is right and HELPS stands: adding LH v2 to AO improves blinds beaten on these three fixed
shop10v copies, under the pre-data rule. No blocking finding or required rerun.
Read-only inspection and shell/awk/jq calculations; no Python, pytest, cargo, builds, SSH or experiments. Only this
review file was written; no commit. The pre-existing untracked shop10 regression_run.sh was left untouched.

## Blocking findings

None. No evidence makes a recorded number or the verdict wrong.

## Should-fix

1. **Future failure-message count:** `scripts/shop11_check.py:365` counts unique `f.split(':')[0]` strings to display
   how many deals matched. Every early-failure string begins with the same cell name before that colon, so multiple
   failed deals would still print "299 of 300 deals equal". Count distinct failing deal IDs instead (or omit this
   derived display count). This does not affect validity's failure decision or this all-equal result: `eb` is empty
   in all six cells, independently confirmed from the recorded CSVs.

## Evidence and notes

1. **Pairing and independent arithmetic.** I read `data/jackdaw_0.2.3/per_seed.csv` with awk, selected exactly
   `shop10v_s[123]+ov2` and their AO/LH2/LH2AO cells in greedy mode, keyed by (copy, arm, game seed).
   All twelve cells have exactly 300 rows on 100000-100299; zero duplicate or missing keys.
   For each deal s, I formed p_s = sum_k(LH2AO[k,s] - AO[k,s])/3, then computed
   mean(p), and h = 1.96 * sqrt((sum(p*p) - sum(p)^2/300)/299/300).

   | Contrast | Mean difference | Half-width | Lower | Upper |
   |---|---:|---:|---:|---:|
   | P | 0.420000000 | 0.122192820 | 0.297807180 | 0.542192820 |
   | L_A | 0.352222222 | 0.107754836 | 0.244467386 | 0.459977059 |
   | O_LH | 0.336666667 | 0.117775685 | 0.218890981 | 0.454442352 |
   | O_A | 0.268888889 | 0.091275708 | 0.177613181 | 0.360164597 |
   | I | 0.067777778 | 0.085119886 | -0.017342108 | 0.152897664 |

   For copy 1, sum(d)=141 and sum(d*d)=843: d=141/300=0.470000000,
   h=1.96*sqrt((843-141^2/300)/299/300)=0.182387424; CI [0.287612576,0.652387424].
   Copy 2: sum=144, sumsq=1038, d=0.480000000, h=0.203701790. Copy 3: sum=93, sumsq=727,
   d=0.310000000, h=0.172918095. Better/worse/same counts also match 77/23/200, 76/17/207, 62/25/213.
   These reproduce `shop11/results/readout.txt:3-27` (paths here under `notes/decisions/rust_port/`).
   The implementation correctly averages the three differences *within each deal* before calculating the CI,
   including interaction (`scripts/shop11_check.py:464-484`; `scripts/shop09_check.py:553-561`).

2. **Exposure and decision rule.** From the six runs.csv files, the primary arm's changed-game counts are
   229/225/227; decisions 4775/4534/4530; stepped aside 370/412/396; changes 3061/2801/2696.
   I also summed the LH decision logs: their row/change totals agree with runs.csv, all active decisions are
   Ante 5+, both action types are PlayHand/Discard, face-down counts are zero, preview seed spans stay below 10^7.
   The owner fixed P before data (`notes/decisions/owner_questions.md:424,505,551-553`); all copies exceed the
   30-game gate and P's lower end is strictly positive (`scripts/shop11_check.py:446-499`). No subset filtering.

3. **Validity and identity binding.** All 1,800 new (deal, blinds) values agree among per_seed.csv, runs.csv and
   validity.json's stored vectors. Each game's blinds also equal the count of beaten rows in its blinds.csv;
   won flags agree with blinds >=24. Each cell has 300 unique game-end rows and no truncations, masked actions or
   dead ends. The three LH2AO cells satisfy engine_steps = steps = agent_steps + rule_swaps, rule_swaps = ao_swaps,
   and the firing-log counts and scope/no-op rules. No Sort/Swap shop-policy events were found.
   I compared all six exported identities (excluding export-only model/thresholds) with E11: equal. Their canonical
   hashes match validity.json; removing lh gives exactly the historical A/AO identity of the same copy. A's folder
   is `<agent>+ownshop` (`scripts/rust_shop_panel.py:396-398`). The three model hashes match the shop10 finals pins;
   both trained/evaluated observations are v2, digest 7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357.
   Every exported Ante 1-4 blind row equals its historical comparator, including board fields and order. All base
   fields of early-ending game rows match, and their LH counters are zero.
   The validator enforces these checks (`scripts/shop11_check.py:254-368`); record/readout bind input bytes to the
   PASS hashes and pinned shop10 file (`scripts/shop11_check.py:377-435,568-604`). E11 and validity.json themselves
   hash to the values recorded by validity/readout. The two results hashes agree across results.sha256, validity,
   readout and record logs; shop10's hash agrees with its historical pin. Raw Mac results.json files and model bytes
   are outside this checkout: I verified the committed binding chain and exported evidence, not a fresh remote hash.
   The logged run commit is 1c53de3; no scripts/tests/native changes occur between it and this review commit.

4. **Honesty and execution.** The executor diff since f83a2e07 adds LH2AO and keys panel refusal/diagnostics/export
   on flags; it does not change A/AO's behavior or LH's algorithm. LH routes only the network's Ante 5+ hand actions
   (`scripts/rust_scripted_shop.py:1113-1126`; `scripts/lookahead_hand_rule.py:156-158`). It steps aside before search
   under F (hidden dealt cards), J (hidden joker order), and Stone suppression; an unexpected back-facing hand card
   raises. The active view scrubs private base metadata, fixes Stone bases, and sorts the deck by public_key
   (`scripts/lookahead_hand_rule.py:238-278`; `scripts/public_view.py:116-125,138-179`). Remaining-deck composition
   outside F is the allowed public information; actual pile order is not sampled.
   Draws and previews use constant LH_SEED and decision counter k, never self.deal (`lookahead_hand_rule.py:349-390`).
   Independent scoring forces the copied-dict route, replacing both RNG streams and run seed before preview
   (`scripts/rust_score.py:530-570,599-605,648-660`); it does not score the live RNG's future rolls.
   Offered choices are mask/forced-card filtered; execution asserts legality and unchanged live state/generators.
   AO remains public shop-exit reordering, checks base-mask legality, and extends the cap only by its actual swaps
   (`scripts/rust_scripted_shop.py:1144-1157`; `scripts/joker_order_rule.py:364-403`). LH adds no steps or cap budget.
   Maximum new-cell game length is 230 steps, with no truncation/stall signal. I found no gain from a loophole.
   This matches shop09 preregistration section 3 and the invariance/isolation coverage in tests/test_shop09_lh.py;
   I read tests/test_shop11.py's arithmetic, gate, identity, early-equality and hash-refusal cases without running them.

5. **Interpretation and next plan.** The readout correctly labels normal-approximation deal uncertainty conditional
   on these three copies, and all other contrasts as descriptive (`shop11/results/readout.txt:28-33`). HELPS means
   more blinds beaten with this controller; it establishes neither a general training-seed effect nor improved
   learned weights. Wins remain rare: LH2AO 12/900 versus AO 9/900; copy 1 is 1 versus 1. AO with LH loses three of
   copy 1's LH-only wins despite improving mean blinds (readout.txt:14). Interaction includes zero: no synergy claim.
   The next plan may use LH as a hand-play teacher, never a reward term. Generate labels on fresh training deals,
   never these 300 panel deals; preserve gates, independent RNG, legal-action mapping and live-state isolation.
   Report teacher coverage/step-aside and changed-label rates, especially late-game boards. LH is a finite-search
   heuristic, not an optimal oracle; cloning accuracy alone cannot establish a win-rate gain. Distillation changes
   the student's visited states and potentially its shops, so pre-register a controlled continuation comparison,
   retain AO consistently, and evaluate multiple training copies on the full unchanged panel with wins/tail diagnostics.

---
Thread response (14 Nov 2026): should-fix 1 checked against the code and not taken. Every message of
`early_failures` begins `f"{name} deal {s}: ..."` (`scripts/shop11_check.py:286-316`), so `f.split(':')[0]` is
"<cell> deal <id>" and the set counts distinct failing deals; the displayed count is already right.
