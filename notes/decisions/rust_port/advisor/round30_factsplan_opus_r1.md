# Round 30 Stage F facts plan: Opus seat, plan council round 1 (Opus 5.5, high)

Written 23 Nov 2026 for `round30/facts_plan_council_brief.md` (sha256 2d2d618e...), reviewing
`round30/facts_plan.md` DRAFT v1 (sha256 efb9f462...). Read-only: no games, no training, no code edits, no commits.
**(recomputed)** marks my own pass over code or records; **(file)** marks a number taken from a file. Scratch:
`/tmp/round30_plan_opus/` (`probe_check.py`, `reroll_count.py`).

Disclosure: to read the shop19 probe records I copied `probe_check.py` to the Mac's `/tmp`, ran it at `nice` on one
core, and removed it. It only read the 36 archive files. No other Mac file was written. I did not compute F1, F4 or the
Round 29 redeem/skip/tag counts. Those are the plan's gated outputs, and the plan is not frozen yet.

## Answer in short

Stage F is the right shape: cheap stops first, Linux only, Track S bounded. Three items must change before the freeze.
F2's premise about the production route is false. One frozen default stops DC at its own expected value. The F4 gate
does not say which pool or which version decides. The rest are should-fix items, or points to carry into the Stage A
plan.

## Blocking items (must change before freeze)

### B1. F2's route premise is false: the panel route drops RerollBoss too

The plan says F2 runs "through the production route the DC arm would use (the panel controller, not `compat_env.py`,
which skips action type 21)". The native action table on the panel route skips type 21 as well:
`native/crates/balatro_native/src/table.rs:33-34` (`const SKIPPED: [u8; 2] = [21, 22]`) and `:144-146` (the loop
`continue`s on it) **(recomputed, read)**. Round 29's engine facts already say "Types 21 (RerollBoss) and 22 are
dropped from the action table on both routes" (`round29/facts/engine_facts.md:232-234`, file). Scripted rules act
only by table index (`scripts/rust_scripted_shop.py:1594`, `:1913` `env.step(int(a))`). So today no production route
can issue RerollBoss. As written, F2 item 1 ("legal with Director's Cut at blind select") either fails by construction
or needs a `native/` build, and section 6 forbids changing any frozen route in Stage F.

**Replacement text (F2 lead-in):** "Items 1-3 and 5 run at the engine level: a jackdaw `Game` on one probe deal, put
into the state by a snapshot edit (as `boss_list.py`'s engine method does), with action type 21 checked against
jackdaw-env's own mask and step. The production route has no RerollBoss entry (`table.rs:33-34`, `144-146`). A route
that lets the scripted layer issue RerollBoss, never shown in the network's mask, is a build item for the DC plan. It
changes `native/`, so it needs the clean-clone regression. Item 4 (obs v2, blind recorder) and the off-trigger
identity are checked on that route in the DC plan's smoke. A route not yet built is not an F2 failure."

### B2. The default "stop if fewer than 30 rerolls per copy" fires at its own expected value

This threshold came from Opus r1, whose list included Wall, Needle and Water at Antes 5-7. With the Ante 8-only list
(F3), a reroll needs a game that reaches the Ante 8 Boss, faces Vessel, Acorn or Heart, and owns DC.

- Games in the LHF world on 980000-980999 that reach the Ante 8 Boss: 104 / 99 / 138 per copy. Those facing a listed
  boss: **66 / 61 / 85 per copy** **(recomputed: `pairs.csv` `world_blinds >= 23`, Ante 8 boss from
  `boss_list.replica`; on every loss at that boss, the recorded end key matches the list, 0 mismatches)**.
- Ownership cannot exceed the offer share. Over 8 antes that share is about 1 - (15/16)^8 = 40%. The probe records
  show DC in 109 of 1,800 (deal, ante) cells, 6.1% **(recomputed)**. So the upper bound is about **27 / 25 / 34
  rerolls per copy**.
- Under the $35 ownership model (0.29, Opus r2 `r2_own.py`, file): about **19 / 18 / 25 per copy**.

Two of three copies sit below 30 even at the bound. The default would stop DC on a correct mechanism.

**Replacement text (section 4 rule 2):** "stop if any copy rerolls fewer than half the count F4 predicts for that copy
on the Stage A deals (the predicted counts are written in the F4 readout before Stage A starts), or zero times."

### B3. The F4 gate does not say which pool or version decides

The brief asks whether the go-forward rule is "unambiguous and checkable before any output is read". F4 is not, in
four places:
1. "The Round 27 and Round 29 Stage B LHF-world pools." Round 27 (966000-966599) has no LHF world: its arms are
   LH2RR78AOa4 and LH2RRAOa4 (`data/round27_rr78_966000/shop_baseline/` folder names, read). Round 29 Stage A also
   played LHF on 966000-966599 (`handoff.md:92-94`, file). The plan must name which games form each pool.
2. "In-sample; reported beside the held-out Round 27 version." Which of the two gates at +0.3 is not stated.
3. "Some visit … had at least $35." The moment is not stated (visit entry, or any shop step). The records give
   `dollars_in` at visit entry, which Opus r2's model used. The DC rule should buy at that moment too, before the
   network or RR spends.
4. Whether a game counts only if it has at least $10 when the reroll is made is not stated.

**Replacement text (F4):** "Gate: the **smaller** of (a) in-sample, using boss rates from the 3,000 Round 29 Stage B
LHF-world games, and (b) held-out, using boss rates from [name one: the Round 27 LH2RR78AOa4 games on 966000-966599,
or the Round 29 Stage A LHF games there]. A game owns DC when some shop visit in an ante whose F1 voucher is Director's
Cut has `dollars_in` of at least $35 at visit entry. A game counts as rerolling only with at least $10 at the Ante 8
Boss blind select. Report the per-copy predicted reroll counts (for B2) and the per-ante purchase split."

Using the smaller of the two costs little. Opus r2's figures put both versions above +0.3: 1.58 x 0.29 = 0.46
in-sample and 1.43 x 0.29 = 0.41 held-out (file, `round30_lever_opus_r2.md`).

## Should-fix items

1. **F1 build list.** Validation needs the lists for 932000-932299, but F1 lists only 980000-980999 and the fresh
   block. Add it. Report the cells validated per ante. The probe reached Ante 7 on only 96 deals and Ante 8 on 45
   **(recomputed)**, so the late antes rest on few cells. They use the same key mechanism, so this is a limit to
   state, not a stop.
2. **Engine provenance.** The probe games ran on the jackdaw 0.2.3 macOS wheel (sha256 cded1ff5...; record
   `identity`, recomputed). `pools.rs` has changed since then (`c874172` "resolve voucher links … by id", git log,
   read). Record both provenances. An exact match then also checks across engine versions. On a mismatch, check the
   version first.
3. **Define "ante" for the list.** Use `round_resets.ante` at the shop visit, as shop19 did (`shop19/facts/money.md`,
   "Definitions"). Ante k's voucher is in the shop after the Ante k-1 Boss and the two shops of Ante k. In the probe
   data every (deal, ante) cell has exactly one voucher across all its shop steps **(recomputed)**. So a DC bought in
   an Ante 8 shop can still be used at the Ante 8 Boss select, and Ante 8 offers count.
4. **The replica must model the in-shop exclusion.** `in_pool` drops a voucher already in `shop_vouchers`
   (`pools.rs:238-244`), and the draw happens at `end_round_final` (`round.rs:197`). The replica has to know what
   that area holds at the draw. Validation will catch an error; naming the risk up front saves a stop-and-explain
   cycle.
5. **"Until explained" (F1).** Write that after an explained mismatch, DC resumes only through a dated amendment and
   an exact re-validation of the rebuilt list.
6. **Freeze the reroll timing**: at the Ante 8 Boss blind select, after the last Ante 8 shop, which is when cash is
   highest. Extend F2 item 6 from readers of the no-play list to readers of the **live** boss:
   - `Valuation.target = boss_target(raw)` (`rust_scripted_shop.py:575`, `rust_shop_state.py:222-225`) is read in
     shop valuations (`:769`, `:807`). So the Ante 8 shops value against the boss shown, including Vessel's larger
     target, before any reroll.
   - Obs v2's blind block encodes only the current blind's effect (boss flag, mult, debuff suits and face;
     `jackdaw-env/src/observation.rs:723-736`), not a boss key. F2 item 4 should name the feature it checks: the boss
     round's blind block matches the new boss.
7. **Owned-voucher input.** The native env uses jackdaw-env's `Encoder` (`native/.../env.rs:11`). Its global block
   sets one bit per owned voucher (`observation.rs:714-721`, slots [90:122]). With no redemption on record, the
   network has likely never seen the DC bit set. Add a descriptive F2 item: on the probe's decision states, count how
   often the greedy action changes when the DC bit is set. The DC plan then decides whether to keep the bit visible,
   and says why.
8. **Retcon (carry to the Stage A plan).** Retcon enters the pool only after DC is redeemed (`requires`,
   `pools.rs:238-243`). The network's shop mask allows RedeemVoucher (`engine_facts.md`, C8). Enforce honesty
   condition 3 by masking RedeemVoucher on `v_retcon` in the DC arm, instead of relying on the network never
   redeeming.
9. **Harm measure (carry to the Stage A plan).** "Paired blinds through Ante 4" catches only early purchases. Most
   buys at $35 or more come later. Add the paired blinds beaten before the Ante 8 Boss (0-23), since everything
   before the reroll is pure purchase cost.
10. **Power sizing (carry to the Stage A plan).** Size at the smaller of +0.5 points and F4's gating headroom (B3), not
    at +0.5 whatever F4 finds. Also report from F1 and F4, descriptively, the share of games that buy at any ante.
    Those games carry the divergence noise, not only the games that reroll. My rough projection: about 650-1,300
    screened deals, about 13-19 Mac hours at +0.5, which is close to the 16-hour cap.
11. **Screen validity (carry to the Stage A plan).** Section 4.2 dropped Sol r2's sampled check of screened-out deals.
    The structural zero on non-offered deals holds only with no redemption, no Voucher Tag and no
    Hieroglyph/Petroglyph in the control arm. Keep a random sample of excluded deals played in both arms, or a
    justification from zero counts on the fresh control.
12. **Track S rule 3.** "Exposure times plausible effect" is not mechanical. Name the estimate (the affected share
    times the conversion observed downstream among clears, conservative). Say that a council judges it.

## Premises checked (Q4)

- **The shop19 probe records hold the voucher at every visit** **(recomputed, 36 files, 900 games, 300 deals)**:
  - 30,441 shop steps: 0 without a voucher, 0 with two (so no Voucher Tag), `uv` (used vouchers) empty at every step
    (so no redemption).
  - 1,800 (deal, ante) cells, each with one voucher. The 1,593 cells seen by two or more copies all agree, so the
    voucher is fixed by the deal.
  - DC is offered at a reached ante on 93 of 300 deals.
- **Engine voucher draw** (`jackdaw-core/src/pools.rs:170-226`, `:283-286`, read):
  - The key is `Voucher` plus the ante. A miss resamples on `Voucher<ante>_resample<i>`. The Voucher Tag uses the
    separate key `Voucher_fromtag`.
  - `in_pool` excludes redeemed vouchers, vouchers whose `requires` is unmet, and vouchers already in the shop.
  - It is called at run start for Ante 1 (`run.rs:325`) and at each Boss's `end_round_final` (`round.rs:197`). With
    no redemption and no tag, the list depends on the deal only. That matches the probe.
- **`get_new_boss`** (`select.rs:161-201`, read):
  - It keeps the least-used eligible bosses (showdown bosses only at `ante % win_ante == 0`), draws from `'boss'`,
    and adds one to the drawn boss's use count.
  - `reroll_boss` (`:112-119`) sets `boss_rerolled` and debits $10 unless it comes from a tag. `reroll_boss_body`
    (`:122-129`) draws the new boss.
  - `can_reroll_boss` (`:132-138`) needs $10 above `bankrupt_at`, plus Retcon, or DC with `boss_rerolled` false.
    The flag resets only in `reset_blinds` after a defeated Boss (`:147-157`).
  - At Ante 8 the shown showdown boss has been used once and the other four never, so a reroll is uniform among those
    four (inferred). This matches the plan's F2 items 2-3 and F4's "mean of the four other" bosses.
- **RerollBoss on the production route:** absent (B1).

## Thresholds

- **25% offer share:** keep it. The model expects about 40% on a full 8-ante list, and the probe's 31% (93 of 300) is
  cut short by how far games reach. The gate catches a structural surprise, not noise.
- **+0.3 F4 headroom:** keep it, applied to the smaller version (B3). The headroom has a standard error of roughly
  0.1 point, from 55-78 fights behind each boss's rate, so +0.3 sits about 1.5 SE below the central 0.45.
- **30 rerolls per copy:** replace it (B2).
- **4 h, 16 h, 80% power at +0.5:** keep them as defaults, with should-fix 10.

VERDICT: DISAGREE
