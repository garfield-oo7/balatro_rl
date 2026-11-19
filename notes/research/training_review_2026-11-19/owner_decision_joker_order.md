# Owner decision, 19 Nov 2026: joker order goes into training

## What the owner said

The owner objected that moving jokers is a basic part of the game (+Mult on the left, xMult on the right) and that
the agent cannot learn the value of order-dependent jokers such as Blueprint while order is missing from training.
The owner remembered the earlier plan as a limit on the number of swaps, not a full mask.

**Decision (owner, 19 Nov 2026):** option (a). Run the existing joker-order rule (AO, `scripts/joker_order_rule.py`)
inside training as a free, automatic reorder at each shop exit. Option (b), learned swaps with a cap, no step cost and
a block on undoing the last swap, is held as the follow-up if copy-joker buying does not rise. A planning thread
gathers the facts and brings a plan back to the owner before anything is built.

## Evidence checked on 19 Nov (main 221e5ee0e)

- AO runs at evaluation only, at the agent's shop exit in Antes 3-8. Training has no reorder:
  `notes/decisions/shop08_plan.md` section 3.6 ("AO inside training: OUT for this pass").
- Joker swaps (action types 15 and 16) are masked as idle actions in training:
  `native/crates/balatro_native/src/table.rs:36-37, 234-244`.
- A bought joker is appended at the right end of the joker row: jackdaw `jackdaw-core/src/shop.rs:279` calls
  `emplace(..., front = false)`, and `area.rs:375-379` pushes to the end. A Blueprint at the right end copies nothing.
- The agent buys Blueprint at 4 of 40 and Brainstorm at 5 of 27 affordable Ante 4-7 offers
  (`notes/decisions/shop08_facts.md:224-226`, citing `shop07_facts.md` section 3). Blueprint was on 7 and Brainstorm on
  30 of 1,864 Ante 4-8 blind-entry boards; Blueprint was rightmost on 3 of its 7 (`notes/decisions/shop07_facts.md:69-70`).
  These counts are small and come from the shop04c copies (obs v1), not shop13c.
- The owner's memory of a swap limit is right: shop08 unmasked swaps with a cap of 10 per shop visit
  (`notes/decisions/shop08_plan.md:91-95`). Result: -0.040 (CI -0.345 to +0.265), no measured reading; 41% / 33% / 34%
  of swaps undid the previous swap (`site/lab_notebook.html` entry 48). It was not a fair test of learned order: each
  swap cost -0.02, and AO overwrote the learned order at evaluation in both arms.
- The swap rule R scores every candidate board in AO's target order (`scripts/replacement_rule.py:29, 236, 299`), so R
  does not undervalue Blueprint by position.

## What speaks against order as the whole cause

- Brainstorm does not depend on its own position and is also bought rarely (5 of 27).
- The shop08 copies that could move jokers in training did not buy more copy jokers. Buy rows in
  `data/jackdaw_0.2.3/shop_baseline/shop08{c,r}_s{1,2,3}+shopAO/events.csv` (900 panel games per recipe, counted with
  `grep -i buy | grep -c j_blueprint`): Blueprint 8 (control) against 6 (learned swaps); Brainstorm 24 against 28.
  Offer counts were not matched, so this is descriptive.

## Points the plan must settle

- A reorder inside training must cost no step reward and must not count toward the 600-step cap. Today every native
  step is an agent step (`shop08_plan.md` section 3.6). `scripts/spectral_layer.py` holds the precedent for scripted
  steps that stay out of PPO's rollout.
- AO values Blueprint only when it copies a +Mult or xMult joker, skips boards with Baseball Card or Ceremonial
  Dagger, and starts at Ante 3. Whether training should start it at Ante 1 is open.
- Readout: the buy and hold rate of Blueprint and Brainstorm first. Blinds need about 15 copies per arm (shop19).
