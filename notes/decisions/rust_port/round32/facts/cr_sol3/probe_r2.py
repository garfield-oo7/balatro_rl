import ast
import copy
from pathlib import Path
import round32_capture as cap
import round32_check as C

src=Path('/home/lostcase/.t3/worktrees/balatro_rl/round32/notes/decisions/rust_port/round32/facts/cr_sol2_probe.py')
src_capture=Path('/home/lostcase/.t3/worktrees/balatro_rl/t3-7b5c985d-50fade9b2edbcbe6/runs/round32_fixa_smoke/walk1_13')
targets={'hidden_blob':'hidden','changed_hand':'packs','missing_continuation':'decisions','helper_identity':'firings','cashouts':'values'}
funcs=ast.Module(body=[x for x in ast.parse(src.read_text()).body if isinstance(x,ast.FunctionDef) and x.name in targets],
                 type_ignores=[])
ns={'cap':cap}
exec(compile(funcs,str(src),'exec'),ns)
key=(1,980607)
off,on=(C.accepted_games(src_capture,s)[key] for s in ('off','on'))
g=on['line']
data=C.load_capture(g,on['capture_dir'])
b=C.coverage_failures(key,g,data)
ok=not C.archive_failures(key,g) and not C.onoff_failures('saved r2',off['line'],g) and {f for f,v in b.items() if v}=={'masks'}
print('fix_a_archive_onoff_and_expected_pre_A2_mask_difference', 'PASS' if ok else 'FAIL')
for name,field in targets.items():
    m=copy.deepcopy(data)
    ns[name](m)
    got=C.coverage_failures(key,g,m)
    print('r2_'+name,'PASS' if bool(got[field]) else 'FAIL',flush=True)
