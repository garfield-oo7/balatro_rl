"""Compare inventory TSVs with Git's per-ref counts, containment and ancestry checks."""

import csv
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import branch_inventory as inventory  # noqa: E402


def git(*args, stdin=None):
    return subprocess.run(["git", *args], input=stdin, text=True, capture_output=True, check=True).stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    git("init", "-q", "-b", "main")
    git("config", "user.name", "Inventory Test")
    git("config", "user.email", "inventory@example.invalid")
    git("commit", "-qm", "root", "--allow-empty")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    return tmp_path


@pytest.mark.parametrize("search", ["names", "shas"])
def test_citation_errors(repo, search):
    def matches(tree):
        if search == "names":
            return inventory.name_mentions([tree], ["topic"])
        return inventory.sha_citations([tree], {"topic": [git("rev-parse", "HEAD")]})

    assert matches("HEAD") == {"topic": set()}
    with pytest.raises(subprocess.CalledProcessError) as error:
        matches("missing-citation-tree")
    assert error.value.returncode == 128


def branches(large=False):
    """Build a diamond, a fork off its base and an unrelated history in one import."""
    commands = []

    def commit(name, *parents):
        mark = f":{len(commands) + 1}"
        lines = [f"commit refs/remotes/origin/{name}", f"mark {mark}",
                 "committer Test <test@example.invalid> 1700000000 +0000", f"data {len(name)}", name]
        for i, parent in enumerate(parents):
            lines.append(f"{'merge' if i else 'from'} {parent}")
        commands.append("\n".join(lines) + "\n\n")
        return mark

    root = git("rev-parse", "HEAD")
    base = commit("base", root)
    left = commit("left", base)
    right = commit("right", base)
    commit("diamond", left, right)
    commit("fork", base)
    commit("held", right)
    orphan = commit("orphan")
    commit("orphan-child", orphan)
    if large:
        parent = root
        for i in range(200):
            parent = commit(f"chain-{i // 8:02d}", parent)
    git("fast-import", "--quiet", stdin="".join(commands))
    git("update-ref", "refs/remotes/origin/alias", "origin/left")
    git("worktree", "add", "-q", "-b", "work", "checkout", "origin/diamond")
    git("tag", "work", "origin/right")  # Git must disambiguate the kept branch's short name.
    if large:
        remaining = 120 - len(git("for-each-ref", "refs/heads", "refs/remotes/origin").splitlines())
        git("update-ref", "--stdin", stdin="".join(
            f"create refs/remotes/origin/merged-{i} {root}\n" for i in range(remaining)))


def run_inventory(monkeypatch, *trees):
    output = Path("inventory.tsv")
    monkeypatch.setattr(sys, "argv", ["branch_inventory.py", str(output), "--in-use", "held", "--cite-trees", *trees])
    inventory.main()
    with output.open() as f:
        return list(csv.DictReader(f, delimiter="\t"))


def test_only_durable(repo, monkeypatch):
    rows = run_inventory(monkeypatch)
    assert len(rows) == 2
    assert all(r["class"] == "keep" and r["unique"] == "0" and r["in_durable"] == "origin/main" for r in rows)


def test_no_refs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    git("init", "-q", "-b", "main")
    assert run_inventory(monkeypatch) == []


def test_matches_per_ref_git(repo, monkeypatch):
    branches()
    git("update-ref", "refs/remotes/origin/merged", "HEAD")
    prefix = git("rev-parse", "--short", "origin/base")
    Path("README.md").write_text(f"left {prefix}\n")
    git("add", "README.md")
    git("commit", "-qm", "citations")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    rows = run_inventory(monkeypatch, "HEAD")
    by_name = {r["branch"]: r for r in rows}
    assert by_name["merged"]["class"] == "merged"
    assert by_name["work"]["worktree"] == str((repo / "checkout").resolve())
    assert by_name["diamond"]["unique"] == "4"
    assert by_name["left"]["covered_by"] == "heads/work"
    assert by_name["left"]["inside"] == "alias,diamond"
    assert by_name["left"]["named_in"] == "1: README.md"
    assert by_name["left"]["sha_cited_in"] == f"1: README.md ({prefix})"
    assert by_name["orphan"]["inside"] == "orphan-child"
    assert by_name["orphan-child"]["class"] == "stale-unmerged"
    assert by_name["base"]["covered_by"] == "heads/work,origin/held"
    assert by_name["fork"]["class"] == "stale-unmerged"

    # Force the original Git queries with the same durable refs and compare every column in order.
    monkeypatch.setattr(inventory, "unmerged_by_tip", lambda rows: None)
    assert run_inventory(monkeypatch, "HEAD") == rows


@pytest.mark.parametrize("durable", [("origin/main", "origin/left"), ("origin/left",)])
def test_other_durable_refs(repo, monkeypatch, durable):
    branches()
    monkeypatch.setattr(inventory, "DURABLE_REMOTE", durable)
    rows = {r["branch"]: r for r in run_inventory(monkeypatch)}
    assert rows["left"]["in_durable"] == "origin/left"
    assert rows["left"]["class"] == "merged"
    assert rows["diamond"]["ahead_main"] == "4"
    assert rows["diamond"]["unique"] == "2"
    assert rows["orphan"]["inside"] == "orphan-child"


def test_many_refs(repo, monkeypatch):
    branches(large=True)
    rows = run_inventory(monkeypatch)
    assert len(rows) == 120
    chain = sorted((r for r in rows if r["branch"].startswith("chain-")), key=lambda r: r["branch"])
    assert len(chain) == 25
    for i, r in enumerate(chain):
        assert r["class"] == "stale-unmerged"
        assert int(r["unique"]) == 8 * (i + 1)
        assert r["inside"] == ",".join(other["branch"] for other in chain[i + 1:])
    assert all(r["class"] == "merged" for r in rows if r["branch"].startswith("merged-"))


@pytest.mark.parametrize("budget", ["MAX_GRAPH_COMMITS", "MAX_GRAPH_VISITS"])
def test_graph_budget_falls_back_to_git(repo, monkeypatch, budget):
    branches()
    expected = run_inventory(monkeypatch, "HEAD")
    monkeypatch.setattr(inventory, budget, 2)
    assert run_inventory(monkeypatch, "HEAD") == expected


def test_invalid_tree_without_topics(repo, monkeypatch):
    with pytest.raises(subprocess.CalledProcessError) as error:
        run_inventory(monkeypatch, "missing-citation-tree")
    assert error.value.returncode == 128
    assert not Path("inventory.tsv").exists()


def test_holder_with_nonbreaking_space(repo, monkeypatch):
    git("commit", "-qm", "topic", "--allow-empty")
    git("update-ref", "refs/remotes/origin/topic", "HEAD")
    git("update-ref", "refs/heads/keep\u00a0me", "HEAD")
    for durable in [("origin/main",), ("origin/main", "origin/main")]:
        monkeypatch.setattr(inventory, "DURABLE_REMOTE", durable)
        rows = run_inventory(monkeypatch)
        topic = next(r for r in rows if r["branch"] == "topic")
        assert topic["covered_by"] == "keep\u00a0me,main"


def test_overlapping_name_citations(repo):
    Path("notes").mkdir()
    Path("notes/topic.md").write_text("sub/topic-fix alpha.beta foo+bar _hidden xword word2\n")
    Path("notes/other.md").write_text("topic-fixup prefixalpha.beta\n")
    git("add", "notes")
    git("commit", "-qm", "citations")
    names = ["topic", "sub/topic", "sub/topic-fix", "topic-fix", "fix", "alpha.beta", "foo+bar", "hidden", "word"]
    actual = inventory.name_mentions(["HEAD"], names)
    assert actual["topic"] == {"notes/topic.md", "notes/other.md"}
    assert actual["word"] == actual["hidden"] == set()
    for name in names[1:-2]:
        assert actual[name] == {"notes/topic.md"}

    with pytest.raises(subprocess.CalledProcessError) as error:
        inventory.name_mentions(["missing-citation-tree"], names)
    assert error.value.returncode == 128
