"""Scratch: does a boss blind dict change preview_play totals, and does from_dict re-apply boss debuffs?"""
import copy, itertools, json, sys
sys.path.insert(0, 'scripts')
from jackdaw.core import Game
import rust_score as rs
BOSSES = ['bl_water','bl_house','bl_wall','bl_fish','bl_needle','bl_wheel','bl_mark','bl_mouth','bl_manacle','bl_pillar',
          'bl_head','bl_psychic','bl_window','bl_eye','bl_goad','bl_flint','bl_plant','bl_serpent','bl_ox','bl_hook','bl_tooth','bl_arm',
          'bl_club','bl_final_heart','bl_final_vessel','bl_final_leaf','bl_final_acorn','bl_final_bell']
def boss_game(seed, key, ante):
    d = Game.new(seed=seed).to_dict()
    rr = d['round_resets']; rr['ante'] = ante; rr['blind_ante'] = ante
    rr['blind_choices']['Boss'] = key
    rr['blind_states'] = {'Small': 'Skipped', 'Big': 'Skipped', 'Boss': 'Select'}
    d['game']['blind_on_deck'] = 'Boss'
    g = Game.from_dict(d)
    sel = [a for a in g.legal_actions() if type(a).__name__ == 'SelectBlind']
    g.step(sel[0])
    return g
def totals(g, combos):
    out = []
    for c in combos:
        try: out.append(int(g.preview_play(c).total))
        except Exception as e: out.append(f'ERR:{type(e).__name__}')
    return out
rows = []
for seed in ('SCRATCH1', 'SCRATCH2', 'SCRATCH3'):
    for key in BOSSES:
        ante = 8 if key.startswith('bl_final') else 5
        try:
            g = boss_game(seed, key, ante)
        except Exception as e:
            rows.append((seed, key, 'setup ' + repr(e)[:80])); continue
        d = g.to_dict()
        n = len(d['areas']['hand'])
        combos = [c for k in range(1, 6) for c in itertools.combinations(range(n), k)]
        live = totals(g, combos)
        nd = sum(1 for c in d['areas']['hand'] if c.get('debuff'))
        facedown = sum(1 for c in d['areas']['hand'] if c.get('facing') == 'back')
        # ShopBoard-style: debuffs cleared and face up, neutral small blind
        s = copy.deepcopy(d)
        for c in s['areas']['hand'] + s['areas']['deck']:
            c['debuff'] = False; c['facing'] = 'front'
        boss_blind = copy.deepcopy(s['blind'])
        s['blind'] = rs.small_blind_dict(boss_blind['chips']); s['game']['blind_on_deck'] = 'Small'
        neutral = totals(Game.from_dict(s), combos)
        # cleared debuffs but the boss blind dict kept: does from_dict re-apply the boss?
        b = copy.deepcopy(s); b['blind'] = boss_blind; b['game']['blind_on_deck'] = 'Boss'
        cleared_boss = totals(Game.from_dict(b), combos)
        diff = lambda x, y: sum(1 for p, q in zip(x, y) if p != q)
        rows.append((seed, key, f'hand {n} debuffed {nd} facedown {facedown} | combos {len(combos)} '
                     f'live!=neutral {diff(live, neutral)} cleared_boss!=neutral {diff(cleared_boss, neutral)} '
                     f'live!=cleared_boss {diff(live, cleared_boss)} max live {max(x for x in live if isinstance(x,int))} '
                     f'neutral errs {sum(isinstance(x,str) for x in neutral)} first err {next((x for x in neutral+cleared_boss+live if isinstance(x,str)),None)} hands {d["current_round"]["hands_left"]} discards {d["current_round"]["discards_left"]} '
                     f'hsize {d["game"]["hand_size"]} target {boss_blind["chips"]}'))
for r in rows: print(*r)
