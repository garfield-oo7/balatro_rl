import sys
from jackdaw.env import DirectAdapter
from jackdaw.engine.actions import SelectBlind
for s in sys.argv[1:]:
    a = DirectAdapter(); a.reset("b_red", 1, s); a.step(SelectBlind()); rs = a.raw_state
    print(s, rs["blind"].key if hasattr(rs["blind"], "key") else rs.get("round_resets", {}).get("blind_choices", {}).get("Boss"), [f"{c.base.suit.value[0]}_{c.base.rank.value}" for c in rs["hand"]])
