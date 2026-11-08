"""A3 check, 42404f6 side (py-42404f6): rebuild fish_prepped_at_deal and ch_stencil_swashbuckler on their seeds (equal to the records), play card 0, print the face-down cards, the debuffed jokers and blind.prepped. Pair: prepped_check_rs.py."""
import sys, gzip, json
sys.path[:0] = ['/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/tests/parity', '/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade/notes/decisions/rust_port/stage2/build']
import fixtures_py as FP, exporter as X
fx = {r["id"]: r for r in (json.loads(l) for l in gzip.open('/tmp/jru/stage2_testdata/fixtures/fixtures.jsonl.gz','rt'))}
for fid, build in (("fish_prepped_at_deal", lambda f: f.boss("bl_fish").select()),
                   ("ch_stencil_swashbuckler", lambda f: f.boss("bl_final_heart", ante=8).joker("j_stencil").joker("j_stencil").joker("j_swashbuckler").joker("j_joker").select())):
    f = build(FP.Fx(fx[fid]["seed"]))
    s0 = X.snap(f.raw, f.tracker.hist)
    assert s0 == fx[fid]["snap"], fid            # the same state as the record
    f.play((0,))
    s1 = X.snap(f.raw, f.tracker.hist)
    print(fid, "42404f6 after play: facedown", [c["front"] for c in s1["areas"]["hand"] if c["facing"] == "back"],
          "debuffed", [j["center"] for j in s1["areas"]["jokers"] if j["debuff"]], "prepped", s1["blind"]["prepped"])
    type(f.env).step = f.original
