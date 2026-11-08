from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter
env = BalatroGymnasiumEnv(adapter_factory=DirectAdapter)
env.reset(seed=12345)
inner = env._inner; print(type(inner), list(vars(inner)))
ad = getattr(inner, "_adapter", None) or getattr(inner, "adapter", None); print(type(ad), list(vars(ad)) if ad else None)
gs = getattr(ad, "raw_state", None) or getattr(ad, "_gs", None) or getattr(ad, "state", None)
print(type(gs))
for k, v in (gs or {}).items():
    extra = ""
    if isinstance(v, list) and v: extra = type(v[0]).__name__
    if isinstance(v, dict): extra = list(v)[:10]
    print(" ", k, type(v).__name__, extra)
c = gs["hand"][0] if gs and gs.get("hand") else None
print(type(c), [a for a in vars(c)] if c is not None else None)
