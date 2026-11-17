"""readers/ PROTOTYPE, Rust 0.2.3 side of debuff_py: the lookahead swap board (node = live hand) for every case, with the
joker debuff flags as dumped; per case, combos equal to 42404f6 ("py") and to the Lua-rule patch ("lua"). Also reports
whether the board kept the debuff flags and the derived Stencil x_mult / Swashbuckler mult. Usage: debuff_rs.py DUMP.jsonl"""
import collections, json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "upstream_0ca1802")]
import canon, board
st = collections.defaultdict(lambda: [0, 0, 0, 0]); info = {}
for line in open(sys.argv[1]):
    c = json.loads(line); live = canon.from_json_compatible(c["snap"])
    g = board.swap_board(live, c["ids"])
    js = g.to_dict()["areas"]["jokers"]
    info.setdefault(c["case"], [(j["center"], j["debuff"], j["ability"].get("x_mult"), j["ability"].get("mult")) for j in js])
    for combo, py, lua in zip(c["combos"], c["py"], c["lua"]):
        rs = g.clone().preview_play(tuple(combo)).total
        s = st[c["case"]]; s[0] += 1; s[1] += rs == py; s[2] += rs == lua; s[3] += py != lua
for k, (n, eq_py, eq_lua, py_ne_lua) in st.items():
    print(f"{k:28s} combos {n:4d}  rust==42404f6 {eq_py:4d}  rust==lua-rule {eq_lua:4d}  42404f6!=lua-rule {py_ne_lua:4d}  jokers(center,debuff,x_mult,mult) {info[k]}")
