"""AO cut, deletion step: train_ppo_baseline drops the branches that import retired modules (scripted shop C,
the Spectral and AM layers, the LH and shop teachers). The options stay in the parser with their defaults, so every
manifest's args are unchanged; check_args refuses them."""
import re
import sys
from pathlib import Path

p = Path(sys.argv[1])
t = p.read_text()


def sub(old, new, count=1):
    global t
    n = t.count(old)
    assert n == count, (n, old[:120])
    t = t.replace(old, new)


# make_env: no scripted shop in the loop
sub('''# SB3 / torch are imported inside the functions that use them: hand-pool helpers (scripts/hand_pool.py)
# are spawned from the env workers and re-import this file as __mp_main__; with torch at the top each
# helper held ~225 MB instead of ~50 MB (measured 18 Oct 2026, 32 helpers per run).
''', '''# SB3 / torch are imported inside the functions that use them (the env workers re-import this file as __mp_main__).
''')
sub('''             scored_menu: bool = False, honest_menu: bool = False, shop: str = "none", shop_pool: int = 0, discard_menu: bool = False,''',
    '''             scored_menu: bool = False, honest_menu: bool = False, discard_menu: bool = False,''')
sub('''        # with a scripted shop in the loop the cap counts the agent's own decisions (wrapper note 8);
        # the base env's cap then only guards against a runaway controller
        base = make_base_env(max_steps=max_steps * 4 if shop != "none" else max_steps, seed_prefix=f"{seed_prefix}{index}",''',
    '''        base = make_base_env(max_steps=max_steps, seed_prefix=f"{seed_prefix}{index}",''')
sub('''        env = RunWrapper(base, max_agent_steps=max_steps if shop != "none" else None)''',
    '''        env = RunWrapper(base, max_agent_steps=None)''')
sub('''        if shop != "none":                       # run08: a scripted shop acts in the shop phases (scripts/shop_in_loop.py)
            from shop_in_loop import ScriptedShopWrapper
            env = ScriptedShopWrapper(env, index=index, arm=shop, pool=shop_pool)
''', '')

# the readouts of the retired layers
t, n = re.subn(r'# shop04\'s Spectral layer.*?"am/other"\)\n', '', t, count=1, flags=re.S)
assert n == 1

# nondaemon_subproc_vec_env served only --shop-pool
t, n = re.subn(r'\ndef nondaemon_subproc_vec_env\(.*?\n    return venv\n\n', '\n', t, count=1, flags=re.S)
assert n == 1, "nondaemon"

# checkpoints: no Spectral sidecar
sub('''def milestone_callback(save_dir: Path, anchor: int, every: int = MILESTONE, layer=None, ledger: str | None = None):''',
    '''def milestone_callback(save_dir: Path, anchor: int, every: int = MILESTONE, ledger: str | None = None):''')
sub('''history of the checkpoint it resumes, so no update is lost at the boundary (Sol r2 finding 2). With a Spectral
    `layer` (shop04), its sidecar ppo_<milestone>_steps.layer.json (the nudge counters) is written after the zip and
    before the .json, so every finished checkpoint has one (shop04 plan section 10 item 4). With `ledger` (the run''',
    '''history of the checkpoint it resumes, so no update is lost at the boundary (Sol r2 finding 2). With `ledger` (the run''')
sub('''                if layer is not None:
                    import spectral_layer as sl
                    sl.write_sidecar(layer, save_dir / f"ppo_{self.next}_steps.zip")
''', '')
sub('''def save_final(model, out: Path, layer=None, ledger: str | None = None) -> None:''',
    '''def save_final(model, out: Path, ledger: str | None = None) -> None:''')
sub('''    if layer is not None:
        import spectral_layer as sl
        sl.write_sidecar(layer, out / "final.zip")
''', '')

# check_args
sub('''        if args.spectral_nudge or args.pack_rules or args.am_rule or args.shop_swaps:
            p.error("--late-starts is not combined with the other layers (shop13 changes one thing)")''',
    '''        if args.shop_swaps:
            p.error("--late-starts is not combined with the other layers (shop13 changes one thing)")''')
t, n = re.subn(r'    teacher = \[f for f in \("teacher_coef".*?and --teacher-labels"\)\n', '', t, count=1, flags=re.S)
assert n == 1, "teacher checks"
sub('''                                ("--scored-menu", args.scored_menu), ("--shop C", args.shop != "none"), ("--shop-pool", bool(args.shop_pool)))''',
    '''                                ("--scored-menu", args.scored_menu))''')
sub('''    if (args.spectral_nudge or args.pack_rules) and not args.native:
        p.error("--spectral-nudge and --pack-rules wrap the native vector: they need --native")
    if args.am_rule and not args.native:
        p.error("--am-rule wraps the native vector: it needs --native")
    if args.am_rule and (args.spectral_nudge or args.pack_rules):
        p.error("--am-rule and the Spectral layer are not combined (shop05 drops the Spectral arm)")
''', '')
sub('''    if args.shop_swaps and (args.am_rule or args.spectral_nudge or args.pack_rules):
        p.error("--shop-swaps is not combined with --am-rule or the Spectral layer (shop08 changes one thing)")
''', '')
sub('''    if not 0.0 <= args.spectral_nudge <= 1.0:
        p.error("--spectral-nudge is a probability")
''', '')
sub('''        p.error("--freeze-trunk is for a ShopHeadPolicy model: it needs --shop-actions")
    check_v3_args(p, args)
''', '''        p.error("--freeze-trunk is for a ShopHeadPolicy model: it needs --shop-actions")
    check_v3_args(p, args)
    retired = [flag for flag, on in (
        ("--shop C", args.shop != "none"), ("--shop-pool", bool(args.shop_pool)), ("--spectral-nudge", bool(args.spectral_nudge)),
        ("--pack-rules", args.pack_rules), ("--am-rule", args.am_rule),
        ("--teacher-*", any(hasattr(args, f) for f in RETIRED_TEACHER)),
        ("--shop-teacher", hasattr(args, "shop_teacher") or hasattr(args, "shop_teacher_lineage"))) if on]
    if retired:
        p.error(f"{', '.join(retired)}: retired in the AO cut (18 Dec 2026) with the scripted shop, the Spectral and AM "
                "layers and the teachers; their modules are gone")
''')
sub('''V3_REFUSED = (''', '''RETIRED_TEACHER = ("teacher_labels", "teacher_coef", "teacher_steps", "teacher_batch", "teacher_target")
V3_REFUSED = (''')

# the teacher's resume helpers
t, n = re.subn(r'\ndef check_resume_teacher\(.*?\n\ndef check_resume_obs_version', '\ndef check_resume_obs_version', t, count=1, flags=re.S)
assert n == 1, "teacher helpers"

# run_manifest: no training shop
sub('''    if args.shop != "none":                            # pin the training shop on disk next to the model
        from dataclasses import asdict

        import scripted_shop as ss
        m.update(shop_arm=args.shop, shop_thresholds=asdict(ss.ARM_THRESHOLDS[args.shop]), n_hands=ss.N_HANDS)
    return m''', '''    return m''')

# main
sub('''                    scored_menu=args.scored_menu, honest_menu=args.honest_menu, shop=args.shop, shop_pool=args.shop_pool,
''', '''                    scored_menu=args.scored_menu, honest_menu=args.honest_menu,
''')
sub('''    if args.shop_actions and args.shop != "none":
        p.error("--shop-actions is for a policy that plays its own shop; --shop C takes the shop phases")
    if args.shop_pool and not args.subproc:
        p.error("--shop-pool needs --subproc (one pool per env worker)")
    layer = None
''', '')
sub('''        if args.spectral_nudge or args.pack_rules:
            import spectral_layer as sl
            env = layer = sl.SpectralLayer(env, nudge_p=args.spectral_nudge, pack_rules=args.pack_rules,
                                           train_seed=args.seed, log_path=out / "spectral_layer.jsonl")
            if args.resume:                        # the nudge counters of the checkpoint, before the first draw
                sl.load_sidecar(layer, args.resume)
        if args.am_rule:                           # per-visit counters only: a recovery restarts episodes, no sidecar
            import shop_search_rule as sr
            env = sr.SearchLayer(env)
''', '')
sub('''        env = nondaemon_subproc_vec_env(fns) if args.shop_pool else SubprocVecEnv(fns)''', '''        env = SubprocVecEnv(fns)''')
sub('''    if layer is not None:
        import spectral_layer as sl
        manifest["spectral_layer"] = {**layer.config(), "module_sha256": zip_sha256(Path(sl.__file__))}
    if args.am_rule:
        import shop_search_rule as sr
        manifest["search_layer"] = {**sr.CONFIG, "module_sha256": zip_sha256(Path(sr.__file__))}
''', '')
sub('''        check_resume_teacher(p, args, old_manifest)
''', '''        retired = [k for k in RETIRED_MANIFEST_KEYS if old_manifest.get(k)]
        if retired:
            p.error(f"--resume: this run trained with {', '.join(retired)}, retired in the AO cut (18 Dec 2026)")
''')
sub('''def check_resume_obs_version(''', '''RETIRED_MANIFEST_KEYS = ("shop_arm", "spectral_layer", "search_layer", "teacher", "shop_teacher")


def check_resume_obs_version(''')
sub('''    if args.shop != "none" and not manifest["git_commit"]:
        p.error("--shop runs must be launched from the repository (the manifest pins the git commit)")
''', '')
t, n = re.subn(r'    if hasattr\(args, "teacher_labels"\):                  # shop12.*?bank \{manifest\[\'shop_teacher\'\]\[\'sha256\'\]\[\'fit\'\]\[:12\]\}"\)\n',
               '', t, count=1, flags=re.S)
assert n == 1, "teacher main"
sub('''        callbacks.append(milestone_callback(out / "ckpt", anchor, layer=layer, ledger=ledger) if anchor is not None else''',
    '''        callbacks.append(milestone_callback(out / "ckpt", anchor, ledger=ledger) if anchor is not None else''')
sub('''        save_final(model, out, layer, ledger)''', '''        save_final(model, out, ledger)''')
sub('''        for rel in ("final.zip", "shop_teacher.jsonl"):''', '''        for rel in ("final.zip",):''')

for name in ("lh_teacher", "scripted_shop", "shop_in_loop", "shop_search_rule", "shop_teacher", "spectral_layer", "hand_pool"):
    hits = [i + 1 for i, line in enumerate(t.splitlines()) if re.search(rf"\bimport {name}\b|from {name} import", line)]
    assert not hits, (name, hits)
p.write_text(t)
print("ok")

# second pass: prose that named the removed code
t = p.read_text()
sub('''    """final.zip (and a Spectral layer's sidecar beside it); with `ledger` (shop26 Stage C), final.zip and the teacher
    log, which is complete once training ends, enter artifacts.jsonl (`record_artifact`)."""''',
    '''    """final.zip; with `ledger` (the run name), it enters artifacts.jsonl (`record_artifact`)."""''')
RET = "retired in the AO cut (18 Dec 2026) and refused; kept so recorded manifests parse. "
sub('''    p.add_argument("--shop", default="none", choices=["none", "C"], help="run08: ''',
    f'''    p.add_argument("--shop", default="none", choices=["none", "C"], help="{RET}run08: ''')
sub('''    p.add_argument("--shop-pool", type=int, default=0, help="''', f'''    p.add_argument("--shop-pool", type=int, default=0, help="{RET}''')
sub('''    # shop04 (notes/decisions/shop04_plan.md): the Spectral layer around the native vector (scripts/spectral_layer.py)''',
    '''    # shop04 (notes/decisions/shop04_plan.md): the Spectral layer; retired in the AO cut (18 Dec 2026), refused by check_args''')
sub('''    # shop05 (notes/decisions/shop05_plan.md section 2): the AM search rule in the training mask''',
    '''    # shop05 (notes/decisions/shop05_plan.md section 2): the AM search rule; retired in the AO cut, refused by check_args''')
sub('''    # shop12 (scripts/lh_teacher.py): LH v2 labels as an auxiliary imitation loss after every PPO update; never a reward
    # term. Absent from args unless given, so plain manifests are unchanged and the plain trainer runs as before.''',
    '''    # shop12: LH v2 labels as an auxiliary imitation loss; retired in the AO cut (18 Dec 2026), refused by check_args.''')
sub('''    # shop26 Stage C arm OT (scripts/shop_teacher.py): the copier teacher on the AO1-consistent bank, updates 1-195 only.''',
    '''    # shop26 Stage C arm OT: the copier teacher; retired in the AO cut (18 Dec 2026), refused by check_args.''')
p.write_text(t)
print("ok2")
