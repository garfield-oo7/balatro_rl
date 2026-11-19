# Copy jokers (Blueprint j_blueprint = BP, Brainstorm j_brainstorm = BS) in the shop13c finals: facts from records on disk

Gathered 19 Nov 2026 (Linux, read-only, stdlib python3 -I, one core, about 30 s in total; no games, no engine calls).
Scripts are in the appendix and beside this file: `copy_facts.py` (to `copy_facts.out`, `copy_facts.json`),
`exit_offers.py` (to `exit_offers.out`), `sizing.py` (to `sizing.out`), and `extras.py` (to `extras.out`; R fate, AO/R order,
distinct games, sd split, OH rows). Pooled tables were summed from `copy_facts.json` (the pooling snippet is in the appendix).
"net" = the network's own action (events `rule` empty). "R" = rule R's buys (`rule=RAO`). "OH" = owner-habits rule.
Bands are by ante. Arms that share a deal block are paired (the same deals), so do not add them up as independent games.

## Sources (all `data/` paths are under `~/personal_projects/balatro_rl/`)
| Block (deals) | Arms (shop13c_s1-s3, 3 copies each) | Games per copy | Files |
|---|---|---|---|
| panel 100000-100299 | ownshop (A), shopAO, shopLH2AO | 300 | `data/jackdaw_0.2.3/shop_baseline/shop13c_sK+ov2+<arm>/` |
| 910000+ | shopAO, shopLH2AO | 300 | `data/shop17_confirm910000/shop_baseline/` |
| 970000+ | shopAO | 1000 | `data/shop19_aov970000/shop_baseline/` |
| 951000+ | shopLH2AO, shopLH2AOa4 | 800 | `data/shop20_lh4_951000/shop_baseline/` |
| 952000-952449 | shopLH2AOa4 (control), shopLH2RAOa4 (R) | 450 | `data/shop21_rao_952000/shop_baseline/` (+ `rao_log.csv`, `rao_track.csv`) |
| 961100-961249 | RAO, RBAO | 150 | `archive/shop22/stageA_games_A_961100/ckpt/*.jsonl.gz` (rows deduplicated by seed) |
| 952000-952449, R exits | LH2RAOa4 replays, Antes 4-6 | 450 | `archive/round24/replay_{952000,c2,c3}/{exits/*.json.gz,ckpt/*.jsonl.gz}` |
Files used: `events.csv` (buys, picks, sales), `hand_events.csv` (hand-phase sales), `blinds.csv[.gz]` `entry_board`
(the ordered joker list at each blind entry), `ao_firings.csv` (`board_before/after`, `copies_before/after`) and `runs.csv` (blinds).

## 1. Offers and buy rate
**No offer log exists for any shop13c arm.** `offers.csv` exists only for the shop04c folders (`--offer-log`, shop05).
`events.csv` lists actions, not offers. The only shop13c offer source is the round24 exit snapshots: the shop at R's
captured exits (the R arm, Antes 4-6 only, 8,764 exits = the `rao_log` rows; the asserts pass). Each snapshot is taken after
the network's last action and before R acts. It shows only the **final roll's unbought offers**: offers that the network
bought earlier or rerolled away, and pack contents, are missing. Affordable = cost <= dollars.

| Antes 4-6, R arm, 1,350 games (3 copies) | Ante 4 | Ante 5 | Ante 6 | Total |
|---|---|---|---|---|
| BP in the shop at the network's exit (all affordable) | 12 | 16 | 13 | 41 (39 on a full board) |
| ... then bought by rule R | 8 | 11 | 9 | 28 |
| BP bought by the network in those 8,764 visits (any roll) | 0 | 0 | 0 | **0** |
| BS in the shop at exit (affordable) | 5 (4) | 4 (4) | 6 (6) | 15 (14, all on a full board) |
| ... then bought by rule R | 3 | 4 | 4 | 11 |
| BS bought by the network in those visits (from the final roll) | 3 (3) | 3 (3) | 2 (1) | 8 (7) |
Per copy, BP left at exit: 13 / 14 / 14, and the network bought 0 / 0 / 0.
- **Lower-bound buy rate, Antes 4-6, final-roll affordable offers:** BP 0 / 41 = 0%, BS 7 / (7 + 14) = 33%. The
  denominators miss rerolled-away offers, so the true offer counts are larger. The rate is a fair read only if offers in
  earlier rolls are bought at the same rate.
- Buy rates for Antes 1-3, 7 and 8, and for every arm other than R: **UNVERIFIED**, because no offer records exist.
- Context only (a different network): shop04c arm A, panel, Antes 4-7 affordable offers: BP bought 4/40, BS 5/27
  (`notes/decisions/shop06_facts.md` line 25, from the shop04c `offers.csv`).

## 2. Buys (pooled over 3 copies; per copy in `copy_facts.out`)
| Block / arm | Games | BP net buys, Antes 1-3 / 4-7 / 8 | BP R buys | BP picks | BS net buys, 1-3 / 4-7 / 8 | BS R buys | BS picks |
|---|---|---|---|---|---|---|---|
| panel ownshop | 900 | 2 / 2 / 0 | - | 0 | 20 / 6 / 0 | - | 6 |
| panel AO | 900 | 2 / 2 / 0 | - | 0 | 20 / 7 / 0 | - | 6 |
| panel LH2AO | 900 | 2 / 2 / 0 | - | 0 | 20 / 7 / 0 | - | 6 |
| 910000 AO | 900 | 0 / 1 / 0 | - | 5 | 13 / 3 / 0 | - | 3 |
| 970000 AO | 3000 | 2 / 5 / 1 | - | 3 | 44 / 20 / 0 | - | 13 |
| 951000 LH2AO / LH2AOa4 | 2400 | 1 / 0 / 0 | - | 2 | 26 / 16(17) / 0 | - | 10(11) |
| 952000 LH2AOa4 (control) | 1350 | 0 / 0 / 0 | - | 2 | 14 / 7 / 0 | - | 2 |
| 952000 LH2RAOa4 (R) | 1350 | 0 / 0 / 0 | **28** (A4 8, A5 11, A6 9) | 2 | 14 / 8 / 0 | 11 | 2 |
| 961100 RAO / RBAO | 450 | 0 / 0 / 0 | 9 / 10 | 0 | 6 / 0 / 0 | 4 / 4 | 0 |
- The network almost never buys Blueprint: 0-8 net shop buys per block and arm, for example 4 in 900 panel ownshop games
  and 8 in 3,000 games at 970000. Brainstorm: 6-64 per block. The copies differ, and copy 3 buys the most: panel ownshop BS net buys
  per copy are s1 6, s2 5, s3 15.
- Late Brainstorm buys are rare: 0-20 net buys in Antes 4-7 per block and arm, and 0 in Ante 8.

## 3. Holds
Blind-entry boards holding the joker, by ante 1..8 (entries; boards repeat within a game), pooled over copies:
| Block / arm | BP entries A1..A8 | BS entries A1..A8 | Games holding either at any Ante 4+ blind entry or AO shop exit |
|---|---|---|---|
| panel ownshop | 0 2 4 9 9 9 0 0 | 9 39 62 71 61 22 8 2 | 31 / 900 (blind entries only; no AO) |
| panel AO | 0 2 4 9 9 7 1 0 | 9 39 62 74 68 34 12 6 | 33 / 900 |
| 970000 AO | 0 0 5 15 17 8 3 4 | 23 82 130 157 129 73 41 12 | 75 / 3000 |
| 952000 control | 0 0 1 0 0 2 0 0 | 1 19 40 34 36 20 11 5 | 18 / 1350 |
| 952000 R | 0 0 1 11 32 36 18 12 | 1 19 40 43 53 29 14 9 | 55 / 1350 (BP 29, BS 29) |
Ante 4+ blind entries total: panel 5,984-6,587 per arm, so BP is on about 0.2-0.5% and BS on about 2.5% of those boards.

**Sales (they explain the short holds):** net sales of BP / BS: panel ownshop 1 / 6, 970000 AO 4 / 11 (+2 BS in hand
phase), R arm 19 / 8. **The network sells most Blueprints that rule R buys:** `rao_track.csv` shows 19 of 28 sold by
the network in a later shop, 14 of them at the very next shop (1 blind later), and 9 kept to the end of the game. For
Brainstorm: 4 of 11 sold, 7 kept (`extras.out` a, which also lists the blinds held).

## 4. Position
Two measures are used here. (a) **Positional, at blind entry**: BP is rightmost, or BS is leftmost. (b) **Engine semantics at AO
firings**: `copies_*` uses `joker_order_rule.copy_target`, which counts as "copies nothing" a copier with no target,
one that targets itself, one in a loop, or one whose chain ends on a joker with no main effect.
| Block / arm | (a) BP rightmost / BP at Ante 3+ entries | (a) BS leftmost / BS at Ante 3+ entries | (b) AO BP copies nothing, before -> after | (b) AO BS, before -> after |
|---|---|---|---|---|
| panel ownshop (no AO) | 5 / 31 (16%) | 37 / 226 (16%) | - | - |
| panel AO | 0 / 30 | 0 / 256 | 3/30 -> 0/30 | 25/256 -> 7/256 |
| 910000 AO | 0 / 38 | 0 / 146 | 4/38 -> 0/38 | 28/146 -> 17/146 |
| 970000 AO | 4 / 52 | 2 / 542 | 11/52 -> 4/52 | 92/545 -> 44/545 |
| 951000 LH2AO | 0 / 14 | 19 / 360 | 2/14 -> 0/14 | 63/361 -> 35/361 |
| 952000 R | 1 / 110 | 0 / 188 | 30/110 -> 1/110 | 29/188 -> 14/188 |
- Without AO (the panel ownshop arm, the only arm here that shows the network's own order), about 1 in 6 copier board-entries at Ante 3+
  are wasted by position. These are few games: BP rightmost in 2 games (copy 3 only; BP held in 3 games), BS leftmost in 6
  of 30 games (`extras.out` b). In AO arms the "before" column is the previous exit's AO order plus new arrivals. AO
  fixes position only where its own score sees a gain: panel, 910000 and R reach 0-1, while 951000 (19/360) and the fresh
  shop19 copies (14-47 BS leftmost per recipe at Ante 3+, `pos3.out`) do not. Under engine semantics, however, BS still copies nothing on 28-61% of the
  AO firings where it already did so before AO. Example (fresh shop19fb_s1, deal 950666): BS stayed leftmost for 7
  firings with `s_before == s_after` (4 = 4). AO keeps the order on a tie in its own score, and conditional jokers
  (Fibonacci, Scary Face, Smiley) give no gain in that score.
- AO firings with a copier, by reason, over all blocks: BP 794 normal (185 changed the order), 1 `gt6`; BS 6,603 normal
  (1,218 changed), 75 `baseball`, 52 `dagger` (no-op).
- R and AO order: at all 28 R Blueprint buys, AO fired later in the same visit (AO step > R step). At those 28 exits,
  every R-placed Blueprint copied nothing before AO (28/28), and none did after AO (0/28) (`extras.out` a).

## 5. The rules' own buys and sales
- **Rule R (replacement, `scripts/replacement_rule.py` class K "bought, never sold")** bought BP 28 and BS 11 times
  (shop21 R arm, 9 / 9 / 10 and 5 / 5 / 1 per copy), plus BP 9 and BS 4 in shop22 RAO (RBAO, the same deals: 10 and 4). R sold neither (0 RAO sales).
- **"Rule C":** no shop13c record has a scripted-shop-C arm. The only lettered rule "(c)" is the owner-habits rule OH,
  part (c): "on a full board sell ... else the min `Valuation.remove`" (`notes/decisions/handoff.md` line 501). OH sold
  Brainstorm **18 times**, always as `how=remove`, to free a slot for part (b)'s xMult buy (`oh_log.csv`: 18 `sell` +
  18 `buy_xmult` with `sold_key=j_brainstorm`). Arms: OH, OHAO, OSAO and FSAO, panel, Antes 3-7. OH never bought or
  sold Blueprint. The `rule` values seen in all shop13c events are only '', AOV, OH and RAO (also in the shop22 ckpt
  rows: '' and RAO). If "rule C" means a rule in the live shop25 experiment, it is **UNVERIFIED** (`jobs/shop25` not read).

## 6. Shop19 copies on fresh deals 950000-950999, arm AO (coordinator request; `sizing.py`)
`data/shop19_fresh950000/shop_baseline/<agent>_sK+ov2+shopAO/`, 1,000 games per copy. **Affordable offers and buy
rate: UNVERIFIED** (no offer log in these folders). The quantities below are net shop buys per 1,000 games and games
holding either copier (Ante 4+ blind entry or AO exit).
| Copy | Mean blinds | BP buys A3-8 / A4-7 | BS buys A3-8 / A4-7 | Games holding |
|---|---|---|---|---|
| fa s1/s2/s3 | 14.81 / 14.60 / 14.67 | 0/0, 0/0, 1/1 | 10/9, 19/13, 26/17 | 18, 27, 39 |
| fb s1/s2/s3 | 15.07 / 14.75 / 14.79 | 0/0, 0/0, 0/0 | 20/15, 15/7, 38/26 | 29, 27, 52 |
| fc s1/s2/s3 | 14.83 / 14.46 / 14.72 | 0/0, 1/1, 1/0 | 12/8, 15/9, 28/18 | 17, 24, 40 |
| ra s1/s2/s3 | 14.92 / 14.60 / 14.69 | 0/0, 0/0, 0/0 | 10/8, 16/11, 28/17 | 15, 21, 40 |
| rb s1/s2/s3 | 14.88 / 14.81 / 14.58 | 0/0, 1/1, 2/1 | 10/8, 18/11, 28/18 | 18, 28, 41 |
| rc s1/s2/s3 | 14.78 / 14.86 / 14.24 | 0/0, 0/0, 1/1 | 11/7, 15/9, 18/10 | 21, 27, 29 |
| shop13c s1/s2/s3, AO on 970000 (not 950000; no shop13c run on 950000 is on disk) | 14.52 / 14.25 / 14.39 | 1/1, 3/2, 4/2 | 7/5, 8/4, 23/11 | 16, 20, 39 |
shop18c and shop18d are in `sizing.out`. Between-copy mean and sd per 1,000 games, for BP + BS net buys:
| Group | A3-8 mean (sd) | A4-7 mean (sd) | Holding games mean (sd) |
|---|---|---|---|
| 9 F copies (fa, fb, fc) | 20.7 (9.1) | 13.8 (6.2) | 30.3 (11.4) |
| all 18 shop19 copies | 19.1 (8.2) | 12.6 (5.2) | 28.5 (10.2) |
| 3 shop13c finals (970000) | 15.3 (10.2) | 8.3 (4.0) | 25.0 (12.3) |
- **Lineage** (`notes/decisions/rust_port/shop19_plan.md` lines 24-28): all 18 copies start from `shop13c_sK/final.zip`
  and train +1M steps. R = replayed deal stream (PPO seeds K+20/30/40); F = fresh stream (K+50/60/70). The suffix _sK is the parent.
- **The parent drives the spread** (`extras.out` c, A4-7 net copier buys per 1,000 games): parent means 9.2 / 10.3 / 18.2
  (all 18 copies) and 10.7 / 10.0 / 20.7 (F). The **sd within a parent** (across recipes at a fixed K) is 3.5 (all 18)
  and 3.9 (F), about equal to the Poisson counting floor sqrt(12.6) = 3.5. The **sd of the parent means** is 4.9 (all 18)
  and 6.0 (F). So the recipes add almost no spread beyond counting noise; the between-copy sd comes from the three parents,
  and with K fixed the 3 copies of one parent are not independent. Copies also share deals 950000-950999.
- **Rate proxy** (still not the affordable-offer rate, which is UNVERIFIED): net copier buys per 1,000 Antes 4-7 shop
  rolls (visits + rerolls from `visits.csv`, about 9,700 per 1,000 games): mean 1.31, sd 0.54 (all 18), 1.42 / 0.57 (F);
  within-parent sd 0.30, sd of parent means 0.55.
  Almost all of the buys are Brainstorm: Blueprint is 0-2 per 1,000 games for every copy.

## Caveats
- Buys come from the network's shop actions only. Pack contents are not logged, so pack picks (BP 2-5, BS 2-16 per
  block) have no denominator.
- Holds use `entry_board` key lists. The "AO exit" part of the holding count uses AO `board_after` (AO fires at Ante 3+
  shop exits); ownshop arms count blind entries only.
- The `shop21_rao_952000` copy in `~/balatro_backup/from_mac/jru/main/data/` and the round24 replays repeat shop21. They
  were not counted as extra games. Round24 buys match shop21 (BS net Antes 4-6 per copy 1/3/4 against Antes 4-7 1/3/4 in the CSVs).

## Appendix: scripts (verbatim; also in this folder)

### copy_facts.py
```python
"""Copy-joker facts from recorder files on disk (read-only, stdlib, one process). python3 -I copy_facts.py"""
import csv, gzip, json, glob, os, statistics as st
from collections import Counter, defaultdict
H = '/home/lostcase/personal_projects/balatro_rl'; D = H + '/data'; A = H + '/archive'
BP, BS = 'j_blueprint', 'j_brainstorm'; CP = (BP, BS)
op = lambda p: gzip.open(p, 'rt') if p.endswith('.gz') else open(p)
def rd(d, name):
    for p in (f'{d}/{name}.csv', f'{d}/{name}.csv.gz'):
        if os.path.exists(p): return list(csv.DictReader(op(p)))
    return []
band = lambda a: '1-3' if int(a) <= 3 else ('4-7' if int(a) <= 7 else '8')
def games_csv(d):
    by = defaultdict(lambda: {'events': [], 'hand_events': [], 'blinds': [], 'ao_log': []})
    for r in rd(d, 'runs'): by[r['seed']]['row'] = r
    for nm, key in (('events', 'events'), ('hand_events', 'hand_events'), ('blinds', 'blinds'), ('ao_firings', 'ao_log')):
        for r in rd(d, nm): by[r['seed']][key].append(r)
    return [g for g in by.values() if 'row' in g]
def games_ckpt(pat):
    out = {}
    for f in sorted(glob.glob(pat)):
        for line in gzip.open(f, 'rt'):
            r = json.loads(line); out[r['row']['seed']] = r          # dedupe by seed within (agent, arm)
    return list(out.values())
def keys_of(board):
    return [j['key'] for j in json.loads(board)] if board and ('j_blue' in board or 'j_brain' in board) else []
def stats(games):
    s = Counter(); hold_games = Counter()
    for g in games:
        s['n'] += 1; s['blinds'] += int(g['row']['blinds'])
        for e in g['events']:
            if e['key'] not in CP: continue
            k = 'BP' if e['key'] == BP else 'BS'; rule = e.get('rule') or 'net'
            if e['action'] == 'BuyCard': s[f'{k} buy {rule} {band(e["ante"])}'] += 1
            elif e['action'] == 'PickPackCard': s[f'{k} pick {rule} {band(e["ante"])}'] += 1
            elif e['action'] == 'SellJoker': s[f'{k} sell {rule}'] += 1
        for e in g['hand_events']:
            if e['key'] in CP and e['action'] == 'SellJoker': s[('BP' if e['key'] == BP else 'BS') + ' sell hand'] += 1
        held4 = set()
        for b in g['blinds']:
            if int(b['ante']) >= 4: s['entries4'] += 1
            ks = keys_of(b['entry_board'])
            for k, lab in ((BP, 'BP'), (BS, 'BS')):
                if k in ks:
                    s[f'{lab} held a{b["ante"]}'] += 1
                    if int(b['ante']) >= 4: held4.add(lab)
                    for i, kk in enumerate(ks):
                        if kk == k:
                            s[f'{lab} inst'] += 1; a3 = int(b['ante']) >= 3; s[f'{lab} inst a3+'] += a3
                            if lab == 'BP' and i == len(ks) - 1: s['BP rightmost'] += 1; s['BP rightmost a3+'] += a3
                            if lab == 'BS' and i == 0: s['BS leftmost'] += 1; s['BS leftmost a3+'] += a3
        for a in g['ao_log']:
            if int(a['ante']) >= 4:
                for lab, k in (('BP', BP), ('BS', BS)):
                    if k in a['board_after'].split() or any(t.split('/')[0] == k for t in a['board_after'].split()): held4.add(lab)
            for side in ('before', 'after'):
                for t in (a[f'copies_{side}'] or '').split():
                    k = t.split('@')[0]; lab = 'BP' if k == BP else 'BS'
                    s[f'AO {lab} {side} inst'] += 1; s[f'AO {lab} {side} nothing'] += t.endswith('->-')
                    if side == 'before': s[f'AO {lab} reason={a["reason"] or "-"} changed={a["changed"]}'] += 1
        for lab in held4: hold_games[lab] += 1
        if held4: hold_games['either'] += 1
    for k, v in hold_games.items(): s[f'games held4 {k}'] = v
    return s
SRC = []
P = D + '/jackdaw_0.2.3/shop_baseline'
for arm in ('ownshop', 'shopAO', 'shopLH2AO'): SRC += [('panel100000', arm, c, f'{P}/shop13c_s{c}+ov2+{arm}') for c in (1, 2, 3)]
for blk, arms in (('shop17_910000', ('shopAO', 'shopLH2AO')), ('shop19_970000', ('shopAO',)),
                  ('shop20_951000', ('shopLH2AO', 'shopLH2AOa4')), ('shop21_952000', ('shopLH2AOa4', 'shopLH2RAOa4'))):
    root = {'shop17_910000': 'shop17_confirm910000', 'shop19_970000': 'shop19_aov970000', 'shop20_951000': 'shop20_lh4_951000',
            'shop21_952000': 'shop21_rao_952000'}[blk]
    for arm in arms: SRC += [(blk, arm, c, f'{D}/{root}/shop_baseline/shop13c_s{c}+ov2+{arm}') for c in (1, 2, 3)]
for arm in ('RAO', 'RBAO'): SRC += [('shop22_961100', arm, c, f'{A}/shop22/stageA_games_A_961100/ckpt/shop13c_s{c}+ov2_{arm}_part*.jsonl.gz') for c in (1, 2, 3)]
F = D + '/shop19_fresh950000/shop_baseline'
for ag in ('shop19fa', 'shop19fb', 'shop19fc', 'shop19ra', 'shop19rb', 'shop19rc', 'shop18c', 'shop18d'):
    SRC += [('fresh950000', ag, c, f'{F}/{ag}_s{c}+ov2+shopAO') for c in (1, 2, 3)]
res = {}
for blk, arm, c, path in SRC:
    g = games_ckpt(path) if path.endswith('.gz') else games_csv(path)
    res[(blk, arm, c)] = stats(g)
json.dump({'|'.join(map(str, k)): v for k, v in res.items()}, open(os.path.dirname(os.path.abspath(__file__)) + '/copy_facts.json', 'w'), indent=0)
def g(s, k): return s.get(k, 0)
print('block arm copy | n blinds | BP net buys 1-3/4-7/8 R-buys picks net-sells | BS same | held4 games BP/BS/either '
      '| BP inst rightmost | BS inst leftmost | AO BP before->after copies-nothing | AO BS same')
for (blk, arm, c), s in res.items():
    row = []
    for lab in ('BP', 'BS'):
        nb = '/'.join(str(g(s, f'{lab} buy net {b}')) for b in ('1-3', '4-7', '8'))
        rb = sum(v for k, v in s.items() if k.startswith(f'{lab} buy RAO'))
        pk = sum(v for k, v in s.items() if k.startswith(f'{lab} pick'))
        row.append(f'{nb} R{rb} p{pk} s{g(s, f"{lab} sell net")}+h{g(s, f"{lab} sell hand")}')
    print(f'{blk} {arm} s{c} | {s["n"]} {s["blinds"]/s["n"]:.2f} | {row[0]} | {row[1]} | '
          f'{g(s,"games held4 BP")}/{g(s,"games held4 BS")}/{g(s,"games held4 either")} | {g(s,"BP inst")} {g(s,"BP rightmost")} | '
          f'{g(s,"BS inst")} {g(s,"BS leftmost")} | {g(s,"AO BP before nothing")}/{g(s,"AO BP before inst")}->{g(s,"AO BP after nothing")}/{g(s,"AO BP after inst")} | '
          f'{g(s,"AO BS before nothing")}/{g(s,"AO BS before inst")}->{g(s,"AO BS after nothing")}/{g(s,"AO BS after inst")}')
print('\nheld at blind entry by ante (entries), pooled per (block, arm):')
pool = defaultdict(Counter)
for (blk, arm, c), s in res.items(): pool[(blk, arm)].update(s)
for k, s in pool.items():
    print(k, 'BP', [g(s, f'BP held a{a}') for a in range(1, 9)], 'BS', [g(s, f'BS held a{a}') for a in range(1, 9)],
          'entries A4+', s['entries4'], 'n', s['n'])
print('\nAO reasons for firings with a copier (pooled all):')
tot = Counter()
for s in res.values(): tot.update({k: v for k, v in s.items() if 'reason=' in k})
for k, v in sorted(tot.items()): print(' ', k, v)
```

### exit_offers.py
```python
"""Copy-joker offers at R's captured shop exits (round24 replays of shop21 R arm LH2RAOa4, deals 952000-952449, Antes 4-6).
python3 -I exit_offers.py"""
import gzip, json, glob, os
from collections import Counter
R24 = '/home/lostcase/personal_projects/balatro_rl/archive/round24'
CP = {'j_blueprint': 'BP', 'j_brainstorm': 'BS'}
tot = Counter()
for c, rp in ((1, 'replay_952000'), (2, 'replay_c2'), (3, 'replay_c3')):
    games = {}
    for f in glob.glob(f'{R24}/{rp}/ckpt/*.jsonl.gz'):
        for line in gzip.open(f, 'rt'):
            r = json.loads(line); games[r['row']['seed']] = r
    s = Counter(); s['games'] = len(games)
    for seed, g in games.items():
        # split events into shop visits at NextRound; visit k (1-based) = k-th segment
        segs, cur = [], []
        for e in g['events']:
            cur.append(e)
            if e['action'] == 'NextRound': segs.append(cur); cur = []
        assert len(segs) == int(g['row']['shop_visits']), seed
        rao = {(x['step']): x for x in g['rao_log']}
        ex = json.load(gzip.open(f'{R24}/{rp}/exits/{seed}.json.gz'))['exits']
        assert len(ex) == len(g['rao_log']), seed
        for x in ex:
            s['exits'] += 1
            snap = x['snapshot']; dollars = int(snap['game']['dollars']); ante = snap['round_resets']['ante']
            seg = segs[x['visit'] - 1]; assert all(int(e['ante']) == ante for e in seg), (seed, x['visit'])
            nj = len(snap['areas']['jokers']); rl = rao[x['step']]
            last_rr = max([i for i, e in enumerate(seg) if e['action'] == 'Reroll'], default=-1)
            for i, e in enumerate(seg):                       # the network's buys in this visit
                if e['action'] == 'BuyCard' and e['key'] in CP and not e['rule']:
                    s[f'{CP[e["key"]]} net buy a{ante}'] += 1
                    s[f'{CP[e["key"]]} net buy final-roll a{ante}'] += i > last_rr
            for j in snap['areas']['shop_jokers']:
                k = j['center']
                if k not in CP: continue
                lab = CP[k]; cost = j['costs']['cost']; aff = cost <= dollars
                s[f'{lab} left a{ante}'] += 1; s[f'{lab} left aff a{ante}'] += aff
                s[f'{lab} left aff full a{ante}'] += aff and nj >= int(rl['slots'])
                s[f'{lab} left aff R-bought a{ante}'] += aff and rl['outcome'] == 'swap' and rl['buy_key'] == k
    print(f'copy {c}:', dict(sorted(s.items()))); tot.update(s)
print('pooled:', dict(sorted(tot.items())))
```

### sizing.py
```python
"""Per-copy network buys of Blueprint/Brainstorm (AO arm), sd between copies. python3 -I sizing.py (needs copy_facts.json)"""
import csv, json, statistics as st
from collections import Counter
D = '/home/lostcase/personal_projects/balatro_rl/data'
J = json.load(open('copy_facts.json'))
def buys(path):
    c = Counter()
    for e in csv.DictReader(open(path + '/events.csv')):
        if e['action'] == 'BuyCard' and e['key'] in ('j_blueprint', 'j_brainstorm') and not e['rule']:
            a = int(e['ante']); k = 'BP' if e['key'] == 'j_blueprint' else 'BS'
            if a >= 3: c[k + '38'] += 1
            if 4 <= a <= 7: c[k + '47'] += 1
    return c
rows = []
for ag in ('shop19fa', 'shop19fb', 'shop19fc', 'shop19ra', 'shop19rb', 'shop19rc', 'shop18c', 'shop18d', 'shop13c'):
    for c in (1, 2, 3):
        if ag == 'shop13c': p, key = f'{D}/shop19_aov970000/shop_baseline/shop13c_s{c}+ov2+shopAO', f'shop19_970000|shopAO|{c}'
        else: p, key = f'{D}/shop19_fresh950000/shop_baseline/{ag}_s{c}+ov2+shopAO', f'fresh950000|{ag}|{c}'
        b = buys(p); s = J[key]
        r = dict(copy=f'{ag}_s{c}', n=s['n'], blinds=s['blinds'] / s['n'], **{k: b[k] for k in ('BP38', 'BS38', 'BP47', 'BS47')},
                 held=s.get('games held4 either', 0))
        r['any38'] = r['BP38'] + r['BS38']; r['any47'] = r['BP47'] + r['BS47']; rows.append(r)
        print(' | '.join(f'{v:.2f}' if isinstance(v, float) else str(v) for v in r.values()))
for lab, sel in (('9 F copies (fa,fb,fc)', lambda r: r['copy'][:8] in ('shop19fa', 'shop19fb', 'shop19fc')),
                 ('9 R copies (ra,rb,rc)', lambda r: r['copy'][:8] in ('shop19ra', 'shop19rb', 'shop19rc')),
                 ('all 18 shop19', lambda r: r['copy'].startswith('shop19')),
                 ('3 shop13c finals (970000)', lambda r: r['copy'].startswith('shop13c'))):
    g = [r for r in rows if sel(r)]
    for k in ('any38', 'any47', 'BS47', 'BP47', 'held'):
        v = [r[k] / r['n'] * 1000 for r in g]
        print(f'{lab} {k}: mean {st.mean(v):.1f} sd {st.stdev(v):.1f} per 1000 games (min {min(v):.0f} max {max(v):.0f})')
```

### pooling snippet (pooled tables in sections 2-4 and `pooled.out`, `pos3.out`)
```python
import json; from collections import Counter
J = json.load(open('copy_facts.json')); pool = {}
for k, v in J.items():
    b, a, c = k.split('|'); pool.setdefault((b, a), Counter()).update(v)
# then per (block, arm): g('BP buy net 4-7'), sum of 'BP buy RAO*', 'games held4 either', 'BP inst a3+', 'BP rightmost a3+',
# 'AO BP before nothing' / 'AO BP before inst' -> 'AO BP after nothing', and the same for BS
```

### extras.py
```python
"""Extra checks for copy_jokers.md (read-only, stdlib). python3 -I extras.py"""
import csv, glob, gzip, json, statistics as st
from collections import Counter, defaultdict
D = '/home/lostcase/personal_projects/balatro_rl/data'; S21 = D + '/shop21_rao_952000/shop_baseline'
CP = ('j_blueprint', 'j_brainstorm')
# (a) fate of R-bought copiers; AO step vs R step; AO copies-nothing for R-bought BPs (join on seed, visit)
fate = Counter(); order = Counter(); rbp = Counter()
for d in sorted(glob.glob(S21 + '/*LH2RAOa4')):
    for r in csv.DictReader(open(d + '/rao_track.csv')):
        if r['bought_key'] in CP:
            fate[(r['bought_key'], r['removed_by'] or 'kept_to_end', int(r['removed_blinds_done'] or r['end_blinds_done']) - int(r['blinds_done']))] += 1
    ao = {(r['seed'], r['visit']): r for r in csv.DictReader(open(d + '/ao_firings.csv'))}
    for r in csv.DictReader(open(d + '/rao_log.csv')):
        if r['outcome'] == 'swap' and r['buy_key'] == 'j_blueprint':
            a = ao.get((r['seed'], r['visit'])); order['AO after R' if a and int(a['step']) > int(r['step']) else 'other'] += 1
            if a:
                rbp['before nothing'] += 'j_blueprint@' in a['copies_before'] and any(t.startswith('j_blueprint@') and t.endswith('->-') for t in a['copies_before'].split())
                rbp['after nothing'] += any(t.startswith('j_blueprint@') and t.endswith('->-') for t in a['copies_after'].split())
                rbp['n'] += 1
print('(a) R-bought fate (key, removed_by, blinds held):', sorted(fate.items()))
print('    AO vs R step at R BP buys:', dict(order), ' AO copies-nothing at those exits:', dict(rbp))
# (b) distinct games behind position counts, panel ownshop and AO, Ante 3+ blind entries
for arm in ('ownshop', 'shopAO'):
    g = defaultdict(set)
    for c in (1, 2, 3):
        for b in csv.DictReader(open(f'{D}/jackdaw_0.2.3/shop_baseline/shop13c_s{c}+ov2+{arm}/blinds.csv')):
            if int(b['ante']) < 3 or 'j_b' not in b['entry_board']: continue
            ks = [j['key'] for j in json.loads(b['entry_board'])]
            if 'j_blueprint' in ks: g['BP'].add((c, b['seed']))
            if ks and ks[-1] == 'j_blueprint': g['BP right'].add((c, b['seed']))
            if 'j_brainstorm' in ks: g['BS'].add((c, b['seed']))
            if ks and ks[0] == 'j_brainstorm': g['BS left'].add((c, b['seed']))
    print(f'(b) panel {arm} distinct (copy, deal) games, Ante 3+ entries:', {k: len(v) for k, v in g.items()},
          'BP-right copies', sorted({c for c, _ in g['BP right']}))
# (c) sizing: per copy, net copier buys A4-7 per 1,000 games and per 1,000 (A4-7 visits + rerolls); sd split by parent K
F = D + '/shop19_fresh950000/shop_baseline'
rows = []
for ag in ('shop19fa', 'shop19fb', 'shop19fc', 'shop19ra', 'shop19rb', 'shop19rc'):
    for k in (1, 2, 3):
        p = f'{F}/{ag}_s{k}+ov2+shopAO'
        b = sum(1 for e in csv.DictReader(open(p + '/events.csv')) if e['action'] == 'BuyCard' and e['key'] in CP and not e['rule'] and 4 <= int(e['ante']) <= 7)
        v = [r for r in csv.DictReader(open(p + '/visits.csv')) if 4 <= int(r['ante']) <= 7]
        rolls = len(v) + sum(int(r['rerolls']) for r in v)
        rows.append(dict(ag=ag, k=k, b=b, per_game=b, per_roll=1000 * b / rolls, rolls=rolls))
for lab in ('per_game', 'per_roll'):
    for grp, sel in (('F', lambda r: r['ag'][6] == 'f'), ('all18', lambda r: True)):
        g = [r for r in rows if sel(r)]; x = [r[lab] for r in g]
        par = {k: [r[lab] for r in g if r['k'] == k] for k in (1, 2, 3)}
        within = st.mean(st.variance(v) for v in par.values()) ** .5
        between = st.stdev([st.mean(v) for v in par.values()])
        print(f'(c) {grp} {lab}: mean {st.mean(x):.2f} sd {st.stdev(x):.2f}; parent means',
              {k: round(st.mean(v), 2) for k, v in par.items()}, f'sd within parent {within:.2f}, sd of parent means {between:.2f}')
m = st.mean(r['b'] for r in rows); print(f'(c) Poisson floor for per_game: sqrt(mean count {m:.1f}) = {m ** .5:.2f};',
      'mean A4-7 rolls per 1,000 games', round(st.mean(r['rolls'] for r in rows)))
# (d) OH rows naming a copier (owner-habits rule); events with a rule tag on a copier
oh = Counter()
for f in glob.glob(D + '/jackdaw_0.2.3/shop_baseline/shop13c_*/oh_log.csv'):
    for r in csv.DictReader(open(f)):
        if r['key'] in CP or r['sold_key'] in CP: oh[(f.split('+')[-1].split('/')[0], r['kind'], r['key'], r['sold_key'], r['how'])] += 1
print('(d) OH rows with a copier:', sorted(oh.items()))
```
