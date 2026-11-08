"""Rust-native snapshot for a seed string. Usage: export_rs.py SEEDSTR OUT [select]"""
import json, sys
from jackdaw.core import GameBuilder
b = GameBuilder(seed=sys.argv[1])
if len(sys.argv) > 3: b = b.select_blind()
json.dump(b.build().to_dict(), open(sys.argv[2], "w"))
