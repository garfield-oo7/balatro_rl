import sys, collections, numpy as np, torch
sys.path.insert(0, "/home/lostcase/personal_projects/balatro_rl/scripts")
torch.set_num_threads(2)
from sb3_contrib import MaskablePPO
import shop_view as sv
from train_bc import load_shop_games, stack, full_slot_sells, shop_logits
from jackdaw.env import ActionType
model = MaskablePPO.load("/home/lostcase/personal_projects/balatro_rl/runs/shop01b_s1/final.zip", device="cpu")
policy = model.policy; policy.eval()
games = load_shop_games(["/tmp/g0b_review/held"], policy)
seeds = np.concatenate([np.full(len(g["label"]), s) for s, g in games])
data = stack([g for s, g in games]); n = len(data["label"])
with torch.no_grad():
    lg = torch.cat([shop_logits(policy, data, slice(i, i + 4096)) for i in range(0, n, 4096)])
pred = lg.argmax(1).numpy(); label = data["label"].astype(int)
types = data["shop_actions"][:, :, sv.TYPE.start:sv.TYPE.stop].argmax(2)
nm = lambda i: ActionType(int(sv.SHOP_TYPES[i])).name
pt = np.array([nm(t) for t in types[np.arange(n), pred]]); lt = np.array([nm(t) for t in types[np.arange(n), label]])
wrong = pred != label; r0 = seeds < 3000; G = 299
ante = data["ante"].astype(int)
print(f"held-out decisions {n}; disagreements {wrong.sum()} ({wrong.mean():.3f}); per r0 game: {wrong[r0].sum()/G:.2f}")
c = collections.Counter(zip(lt[wrong & r0], pt[wrong & r0]))
print("r0 games, label -> pred, count, per game:")
for k, v in c.most_common(16): print(f"  {k[0]:>14} -> {k[1]:<14} {v:5d}  {v/G:.2f}")
print("\nby ante, per r0 game: missed buys (label BuyCard/PickPackCard -> other type), false buys (other -> BuyCard), missed sells, false sells, reroll/leave swaps")
for a in (1,2,3,4,5):
    m = wrong & r0 & (ante == a)
    mb = (np.isin(lt, ['BuyCard']) & ~np.isin(pt, ['BuyCard']) & m).sum(); wb = (np.isin(lt, ['BuyCard']) & np.isin(pt, ['BuyCard']) & m).sum()
    fb = (~np.isin(lt, ['BuyCard']) & np.isin(pt, ['BuyCard']) & m).sum()
    ms = ((lt == 'SellJoker') & (pt != 'SellJoker') & m).sum(); fsl = ((lt != 'SellJoker') & (pt == 'SellJoker') & m).sum(); ws = ((lt == 'SellJoker') & (pt == 'SellJoker') & m).sum()
    rl = (np.isin(lt, ['Reroll','NextRound']) & np.isin(pt, ['Reroll','NextRound']) & m).sum()
    print(f"  A{a}: missed buy {mb/G:.2f} wrong item {wb/G:.2f} false buy {fb/G:.2f} | missed sell {ms/G:.2f} wrong joker {ws/G:.2f} false sell {fsl/G:.2f} | reroll<->leave {rl/G:.2f} | total {m.sum()/G:.2f}")
