import sys
from jackdaw.core import GameBuilder
for s in sys.argv[1:]:
    g = GameBuilder(seed=s).select_blind().build(); print(s, [c.front for c in g.hand])
