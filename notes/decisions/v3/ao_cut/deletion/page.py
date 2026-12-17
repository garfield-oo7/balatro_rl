"""Build ~/scratch/visuals/balatro_rl/ao-cut.html: the AO cut's deletion path list and the owner's questions.
Usage: page.py WORKTREE SCRATCH STAMP"""
import html
import json
import sys
from collections import defaultdict
from pathlib import Path

wt, S, stamp = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
D = S / "del"
groups = {k: [l.strip() for l in (D / f"{k}.txt").read_text().splitlines() if l.strip()] for k in ("A", "B", "C1c", "C2", "D")}
allpaths = {p for v in groups.values() for p in v}
imp = defaultdict(set)
for line in (S / "edges2.tsv").read_text().splitlines():
    a, b, _ = line.split("\t")
    if a.startswith(("scripts/", "tests/")):
        imp[b].add(a)
cmp = json.loads((D / "compare.json").read_text())


def importers(path):
    if not path.endswith(".py"):
        return ""
    stem = Path(path).stem
    who = sorted(imp.get(stem, ()))
    kept = [w for w in who if w not in allpaths]
    gone = len(who) - len(kept)
    parts = [f"<code>{html.escape(Path(w).name)}</code>" for w in kept]
    if gone:
        parts.append(f'<span class="d">{gone} on this list</span>')
    return ", ".join(parts) if parts else '<span class="d">none</span>'


def size(path):
    p = wt / path
    return p.stat().st_size if p.exists() else 0


def table(paths):
    rows = "".join(f"<tr><td><code>{html.escape(p)}</code></td><td>{importers(p)}</td>"
                   f"<td class=n>{size(p) / 1024:.0f} KB</td></tr>" for p in paths)
    return f"<table><tr><th>Path</th><th>Imported today by (kept files named; files on this list counted)</th><th>Size</th></tr>{rows}</table>"


def total(paths):
    return sum(size(p) for p in paths) / 1024 / 1024


SECTIONS = [
    ("A", "Group A · {n} files · the shop-era code held back on 17 Dec",
     "The <b>second-pass</b> rows of the main clean-up (17 Dec): scripted shop rules, teachers, and the checks and "
     "readouts of the closed rounds and shop campaigns. They waited for this cut because the old evaluation path "
     "imported them. Four files of those rows stay (question 4)."),
    ("B", "Group B · {n} files · the old evaluation path",
     "<code>rust_shop_panel.py</code> and <code>rust_scripted_shop.py</code>. <code>v3_play.py</code> replaces them "
     "for the no-reorder arm, with identical output on 50 test deals. Deleting them also removes "
     "<code>rust_shop_panel.py --record-from</code>, which re-exports an old shop-era panel to CSV; every one of "
     "those panels is already recorded in <code>data/</code>."),
    ("C1c", "Group C, part 1 · {n} files · the tests judged retired on 17 Dec (1c)",
     "Tests of the retired Python engine, the old converters and the scripted shops (<code>notes/decisions/disk/"
     "main_cleanup/remove-1c.txt</code>). Seven of the 25 known baseline failures are in these files (an eighth is in group A)."),
    ("C2", "Group C, part 2 · {n} files · tests and fixtures left with nothing to test",
     "Four test files that test only deleted code, a helper nothing imports any more, and the shop26 Stage C "
     "fixtures that only the deleted shop26c tests read."),
    ("D", "Group D · {n} files · kept on 17 Dec, broken by the cut",
     "These import deleted modules, so they would stop running: <code>board_matched</code>, "
     "<code>failure_analysis</code>, <code>shop_sample_size</code> (scripted-shop analyses), "
     "<code>round30_closeout</code>, <code>round31_closeout</code>, <code>shop19_check</code> (closed rounds) and "
     "<code>record_shop_labels</code>, <code>record_teacher</code> (they record scripted shop C as a teacher). "
     "Three data READMEs name <code>round27_record</code>, <code>round29_record</code> and "
     "<code>round31_closeout</code> as how their tables were made; <code>data/</code> does not change, and git "
     "history keeps the scripts."),
]

n_all = len(allpaths)
abc = [p for k in ("A", "B", "C1c", "C2") for p in groups[k]]
n_abc, mb_abc, n_d = len(abc), total(abc), len(groups["D"])
mb = total(allpaths)
c = cmp
body = f"""
<h1>AO cut: the files that go, and five questions</h1>
<p class="sub">balatro_rl · branch <code>ao-cut</code> · {html.escape(stamp)} · nothing has been deleted. The deletion
and its edits were rehearsed on a scratch copy of the branch; the test and old-results numbers come from that copy.</p>

<div class="card decide"><h2 style="margin-top:0">Decision needed</h2><ol>
<li><b>Delete the {n_abc} files in groups A-C below</b> ({mb_abc:.1f} MB), with the edits listed under "What changes in
kept files"? Three abilities go with them: <code>rust_shop_panel.py --record-from</code> (re-exports an old shop-era
panel; all of them are already in <code>data/</code>), <code>round28_record.py build</code> and
<code>shop06_check.py exposure</code> (both already ran; their outputs are committed).
<span class="rec">Recommended: yes.</span></li>
<li><b>Delete group D</b>, the {n_d} scripts you kept on 17 Dec that stop working once groups A-C go (listed below)?
The other choice keeps them as they are, unable to run. <span class="rec">Recommended: yes.</span></li>
<li><b>Trainer flags of the shop era:</b> <code>train_ppo_baseline.py</code> still reaches 6 of these modules behind
old flags (<code>--shop C</code>, <code>--shop-pool</code>, <code>--spectral-nudge</code>, <code>--pack-rules</code>,
<code>--am-rule</code>, <code>--teacher-*</code>, <code>--shop-teacher</code>). Either (a) the trainer refuses those
flags and their code goes, or (b) 43 of the files stay so the flags keep working.
<span class="rec">Recommended: (a).</span></li>
<li><b>Keep four files from the old lists:</b> <code>tests/test_rs_support.py</code> (5 kept tests import it),
<code>scripts/shop_swap_rule.py</code> (the agent's own swap mask, not a scripted move; the wrappers import it),
<code>scripts/pure_score.py</code> and <code>scripts/diagnose_hand_play.py</code>? The last two serve
<code>tests/test_pure_score.py</code>, which the A2 plan cites by line; it stays untouched. Neither plays a game
move: one scores hands, the other reports how a model's hand choices score. <span class="rec">Recommended: keep.</span></li>
<li><b>Approve the rewrite of <code>tests/test_ao_rule.py</code></b> (minimum test 5, the guard of your 16 Dec rule):
3 of its 13 tests (20 with their cases) read the old shop script and now read <code>arm_records.py</code> and <code>v3_play.py</code>; the
frozen list of 42 AO arms is unchanged. It is already committed; "no" reverts it.
<span class="rec">Recommended: yes.</span></li>
</ol></div>

<div class="card"><div class="stats">
<div><span class="big">{n_all}</span><small>files to delete</small></div>
<div><span class="big">{c['kept_same']:,}</span><small>kept tests with the same result after the deletion</small></div>
<div><span class="big">{c['new_fail']}</span><small>kept tests that newly fail</small></div>
<div><span class="big">{c['new_skip']}</span><small>kept tests that newly skip</small></div>
</div>
<p class="sub" style="margin:12px 0 0">Full test suite, three ways, each test compared by name.
<b>Before the cut</b> (50f606de): {html.escape(c['base_line'])}. <b>The branch now</b> (cut committed, nothing
deleted): {html.escape(c['head_line'])}. <b>Scratch copy with the deletion</b>: {html.escape(c['sim_line'])}.
From the branch to the scratch copy, all {c['common']:,} kept tests that exist in both give the same result. From before the
cut to the branch, {c['cut_common']:,} kept tests were compared; one changed, <code>test_allowlist_has_no_stale_rows</code>,
from fail to pass. It failed only in the pre-cut scratch copy, which had no git index for the test to read. Eight kept
tests were rewritten or retired by the committed cut (the AO-route checks in <code>test_ao_rule</code>,
<code>test_v3_eval</code>, <code>test_v3_integration</code>, <code>test_v3_reward</code> and <code>test_v3_trainer</code>).
The 540 skips before the cut, one more than the brief's 539, are this worktree's setup, not the cut. The failures left
after the deletion are 17 of the 25 known baseline failures (the other 8 are in deleted files) and one line of
<code>test_noao_smoke_check</code>. That line fails the same way on the code before the cut, because this worktree loads
another worktree's engine build (<code>proof/smoke_check_env.txt</code>). On the branch now, 16 more fail in two files on
this list (<code>test_shop26c_native</code>, <code>test_v3_ao1</code>). They test the AO joker layer that the training
commit removed, and they go with the deletion.</p></div>

<h2>Where the cut stands</h2>
<div class="flow">
<div class="step"><h3>1 · New evaluation path</h3><p><code>v3_play.py</code> plays the no-reorder arm with no scripted
code. Old path vs new path on 50 test deals, 1 chunk, 4 chunks and a resume across paths: identical.</p></div>
<div class="step"><h3>2 · Old results still read</h3><p>v3.0, A, A2 and v3.1: summaries, <code>panel_valid</code>
(all VALID) and exported rows are identical before the cut, on the branch, and on the scratch copy with the deletion.
The 12 rows equal <code>data/v3/v3_dev_eval.csv</code>.</p></div>
<div class="step"><h3>3 · Training</h3><p>Refuses <code>--joker-layer</code>; No-AO bundles still resume. Code reviews:
Astra PASS, Neon PASS.</p></div>
<div class="step"><h3>4 · Deletion (this page)</h3><p>After your answer: delete, edit, then Astra and Neon review the
deletion, then the final checks run once.</p></div></div>

<h2>What changes in kept files (no file removed)</h2>
<table><tr><th>File</th><th>Change</th></tr>
<tr><td><code>scripts/train_ppo_baseline.py</code></td><td>Question 3 (a): <code>check_args</code> refuses the shop-era
flags with "retired in the AO cut"; the code behind them goes (scripted shop C in the env factory, the Spectral and AM
layers, both teachers, the hand-pool workers). The options stay in the parser with their defaults, so every recorded
manifest's arguments read the same. A resume of a run that trained with one of them is refused. The v3 recipe already
refused every one of these flags, so the No-AO recipe is untouched (its tests pass, plus a new test for the
refusals).</td></tr>
<tr><td>{c['retired_files']} test files</td><td>{c['retired_tests']} test functions retire with the code they test (list
below); <code>test_rs_slot_head.py</code> loses an unused import; <code>test_v3_trainer.py</code> gains the refusal
test.</td></tr>
<tr><td><code>tests/test_data_csv_gz.py</code> (minimum test 6)</td><td>The stream-name guard read
<code>rust_shop_panel.py</code>; it now reads the committed <code>data/**/shop_baseline/*/</code> files, so it still
checks something real (Neon's design point 3).</td></tr>
<tr><td><code>notes/decisions/data_csv_gz/reader_audit.tsv</code></td><td>30 rows whose file or line is gone.</td></tr>
<tr><td><code>scripts/round28_record.py</code>, <code>scripts/shop06_check.py</code></td><td>Lose the subcommands that
need deleted modules (<code>build</code>, <code>exposure</code>). <code>round28_record.py check</code> still passes on
the committed pairs.</td></tr>
<tr><td><code>README.md</code>, <code>AGENTS.md</code> line 108, <code>scripts/finalize_panel.py</code> docstring</td>
<td>Six script-table rows go; the <code>--record-from</code> mentions go.</td></tr></table>
<details><summary>The {c['retired_tests']} retiring test functions</summary><ul class="bl">{c['retired_html']}</ul></details>

<h2>Left alone</h2><ul>
<li>12 lane scripts in <code>scripts/*_lanes.sh</code> (closed campaigns). Some name a deleted script, but a kept test
(<code>test_rs_first_campaign</code>) dry-runs the shop03 lane, so they stay.</li>
<li>{c['note_scripts']} scripts under <code>notes/decisions/</code> import a deleted module. They are frozen records of
past rounds; git history keeps what they ran against.</li>
<li>Everything in <code>data/</code>, <code>native/</code>, <code>jobs/</code> and <code>archive/</code>.</li></ul>

<h2>The path list</h2>
<p class="sub" style="margin:0">Every file is tracked in git, so the branch history and the tag
<code>archive/main-pre-cleanup-2026-12-17</code> keep a copy. None is a model or a raw result.</p>
"""
for key, title, text in SECTIONS:
    paths = groups[key]
    body += (f"<details><summary>{html.escape(title.format(n=len(paths)))} ({total(paths):.2f} MB)</summary>"
             f"<p>{text}</p>{table(paths)}</details>")

css = (S / "del" / "page.css").read_text()
out = Path.home() / "scratch/visuals/balatro_rl/ao-cut.html"
out.write_text(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport"
content="width=device-width,initial-scale=1"><title>balatro_rl: AO cut deletions, 18 Dec 2026</title><style>{css}</style>
</head><body><main>{body}</main></body></html>""")
print(out)
