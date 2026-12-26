"""One row per branch (local and on origin), from ref and commit metadata only.

Usage:
    python scripts/branch_inventory.py OUT.tsv [--in-use BRANCH ...]

Reads no file contents of any branch: it uses for-each-ref, rev-list, merge-base
--is-ancestor and for-each-ref --contains. The only content it reads is the text
notes and data of the --cite-trees (default origin/main). Git grep checks branch
names and unmerged commit SHAs. Run `git fetch origin` first so the remote-tracking refs match GitHub.

--in-use names branches that an unsettled T3 thread works on (T3 knows this, git
does not). Branches checked out in a worktree are found from `git worktree list`.

Classes:
  keep            durable (main; jackdaw-rust-upgrade too until it was retired on 17 Dec 2026), in a worktree, named by --in-use,
                  or a local branch with commits its upstream lacks
  merged          every commit is on origin/main
  covered         has commits outside the durable branches, but its tip is inside a
                  kept branch, so deleting it loses nothing while that branch stays
  stale-unmerged  has commits no kept branch holds: needs a decision
"""

import argparse
import subprocess
from datetime import datetime, timedelta, timezone

DURABLE = ("main",)
DURABLE_REMOTE = tuple(f"origin/{b}" for b in DURABLE)
MAX_GRAPH_COMMITS = 50_000
MAX_GRAPH_VISITS = 1_000_000
SGT = timezone(timedelta(hours=8))
# git pathspec "*" also matches "/", so "notes/*.md" covers every depth; "notes/**/*.md" would skip notes/x.md.
TEXT_GLOBS = ("notes/*.md", "notes/*.tsv", "notes/*.txt", "notes/*.json", "data/*.csv", "data/*.tsv",
              "data/*.json", "site/*.html", "site/*.md", "README.md", "AGENTS.md")


def git(*args, stdin=None):
    return subprocess.run(("git",) + args, input=stdin, check=True, capture_output=True, text=True).stdout


def refs():
    fmt = ("%(refname)\t%(refname:short)\t%(objectname)\t%(committerdate:unix)\t"
           "%(authorname)\t%(upstream:short)\t%(upstream:track)\t%(subject)")
    rows = []
    for line in git("for-each-ref", f"--format={fmt}", "refs/heads", "refs/remotes/origin").splitlines():
        ref, short, sha, ts, author, upstream, track, subject = line.split("\t")
        if ref == "refs/remotes/origin/HEAD":
            continue
        kind, name = ("local", ref[len("refs/heads/"):]) if ref.startswith("refs/heads/") else ("remote", ref[len("refs/remotes/origin/"):])
        rows.append(dict(kind=kind, branch=name, ref=ref, short=short, tip=sha, ts=int(ts), author=author,
                         upstream=upstream, track=track, subject=subject[:70]))
    return rows


def worktrees():
    out, path = {}, None
    for line in git("worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree "):]
        elif line.startswith("branch refs/heads/"):
            out[line[len("branch refs/heads/"):]] = path
    return out


def count(*args):
    return int(git("rev-list", "--count", *args).strip())


def ancestor(a, b):
    return subprocess.run(["git", "merge-base", "--is-ancestor", a, b]).returncode == 0


class Unmerged:
    """Store the graph once. Only branch tips matter for containment checks."""

    def __init__(self, tips, lines):
        self.parents = {sha: parents for sha, *parents in map(str.split, lines)}
        self.counts = {}
        self.contained = {}
        for tip in tips:
            seen = self.reachable(tip)
            self.counts[tip] = len(seen)
            self.contained[tip] = seen & tips

    def reachable(self, tip):
        seen = set()
        pending = [tip]
        while pending:
            sha = pending.pop()
            if sha in self.parents and sha not in seen:
                seen.add(sha)
                pending.extend(self.parents[sha])
        return seen


def unmerged_by_tip(rows):
    """Fall back to per-ref Git queries if the complete graph exceeds either budget."""
    if len(DURABLE_REMOTE) != 1 or not rows:
        return None
    tips = {r["tip"] for r in rows}
    durable_sha = git("rev-parse", "--verify", DURABLE_REMOTE[0]).strip()
    limit = min(MAX_GRAPH_COMMITS, MAX_GRAPH_VISITS // len(tips))
    revisions = "\n".join(sorted(tips)) + f"\n^{durable_sha}\n"
    lines = git("rev-list", "--parents", f"--max-count={limit + 1}", "--stdin", stdin=revisions).splitlines()
    if len(lines) > limit:
        return None
    return Unmerged(tips, lines)


def grep_lines(tree, *args, paths=TEXT_GLOBS, stdin=None):
    r = subprocess.run(["git", "grep", "--threads", "2", *args, tree, "--", *paths],
                       input=stdin, capture_output=True, text=True)
    if r.returncode == 1:
        return []
    r.check_returncode()
    return r.stdout.splitlines()


def grep_tokens(tree, pattern_args):
    """(path, token) pairs from one tree's notes and data, two threads, text files only."""
    return [tuple(line.split(":", 2)[1:]) for line in grep_lines(tree, "-o", *pattern_args)]


def name_mentions(trees, names):
    """Use a combined grep only to narrow the files. Overlapping names need separate matches."""
    found = {n: set() for n in names}
    for t in trees:
        paths = TEXT_GLOBS
        if len(names) >= 8:
            candidates = grep_lines(t, "-l", "-F", "-w", "-f", "-", stdin="\n".join(names) + "\n")
            if not candidates:
                continue
            # Keep the original search for quoted paths and large argument lists.
            if sum(map(len, candidates)) < 32_768 and all(
                    p.startswith(t + ":") and p.isascii() and '"' not in p for p in candidates):
                paths = [":(literal)" + p[len(t) + 1:] for p in candidates]
        for n in names:
            lines = grep_lines(t, "-l", "-F", "-w", "-e", n, paths=paths)
            found[n].update(line.split(":", 1)[1] for line in lines)
    return found


def sha_citations(trees, commits_by_branch):
    """branch -> files citing one of its commits by SHA (7+ hex chars, prefix match)."""
    by_prefix = {}
    for b, shas in commits_by_branch.items():
        for sha in shas:
            by_prefix.setdefault(sha[:7], []).append((b, sha))
    found = {b: set() for b in commits_by_branch}
    for t in trees:
        # Plain hex runs: macOS git's ERE ignores \b, and -P with \b ran for minutes.
        for path, tok in grep_tokens(t, ["-E", "[0-9a-f]{7,40}"]):
            for b, sha in by_prefix.get(tok[:7], ()):
                if sha.startswith(tok):
                    found[b].add(f"{path} ({tok})")
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--in-use", nargs="*", default=[])
    ap.add_argument("--cite-trees", nargs="*", default=["origin/main"],
                    help="trees whose notes and data are searched for branch names and commit SHAs")
    a = ap.parse_args()

    rows, wt = refs(), worktrees()
    unmerged = unmerged_by_tip(rows)
    for r in rows:
        r["date_sgt"] = datetime.fromtimestamp(r["ts"], SGT).strftime("%Y-%m-%d %H:%M")
        if unmerged is None:
            r["ahead_main"] = count(r["tip"], "--not", "origin/main")
            r["unique"] = count(r["tip"], "--not", *DURABLE_REMOTE)
            r["in_durable"] = ",".join(d for d in DURABLE_REMOTE if ancestor(r["tip"], d))
        else:
            r["unique"] = unmerged.counts[r["tip"]]
            r["in_durable"] = "" if r["unique"] else DURABLE_REMOTE[0]
            r["ahead_main"] = (r["unique"] if DURABLE_REMOTE[0] == "origin/main"
                               else count(r["tip"], "--not", "origin/main"))
        r["worktree"] = wt.get(r["branch"], "")  # a remote branch counts when its local copy is checked out
        r["in_use"] = "yes" if r["branch"] in a.in_use else ""
        r["unpushed"] = "yes" if r["kind"] == "local" and ("ahead" in r["track"] or not r["upstream"]) and r["unique"] else ""

    def is_keep(r):
        return r["branch"] in DURABLE or r["worktree"] or r["in_use"] or r["unpushed"]

    def contains_unmerged(holder, tip):
        # Only check tips outside the durable history, which the graph excludes.
        if unmerged is not None:
            return tip in unmerged.contained[holder["tip"]]
        return ancestor(tip, holder["tip"])

    kept = [r for r in rows if is_keep(r)]
    keep_refs = "".join(r["ref"] + "\n" for r in kept)
    for r in rows:
        r["covered_by"] = ""
        r["inside"] = ""
        if is_keep(r):
            r["class"] = "keep"
        elif r["unique"] == 0:
            r["class"] = "merged"
        else:
            if unmerged is not None and kept:
                holders = [k["short"] for k in kept if contains_unmerged(k, r["tip"])]
            else:
                holders = git("for-each-ref", "--contains", r["tip"], "--format=%(refname:short)",
                              "--stdin", stdin=keep_refs).splitlines()
            holders = [h for h in holders if h.removeprefix("origin/") != r["branch"]]
            r["covered_by"] = ",".join(holders[:3])
            r["class"] = "covered" if holders else "stale-unmerged"

    names = sorted({r["branch"] for r in rows if r["branch"] not in DURABLE})
    named = name_mentions(a.cite_trees, names)
    stale = [r for r in rows if r["class"] in ("covered", "stale-unmerged")]

    def commits_for(tip):
        if unmerged is not None:
            yield from unmerged.reachable(tip)
        else:
            yield from git("rev-list", tip, "--not", *DURABLE_REMOTE).split()

    for r in stale:
        r["inside"] = ",".join(o["branch"] for o in stale
                               if o is not r and o["kind"] == "remote" and contains_unmerged(o, r["tip"]))
    cited = {}
    # If there were no names to search, grep still needs to validate the requested trees.
    if a.cite_trees and (stale or not names):
        commits = {r["branch"]: commits_for(r["tip"]) for r in stale}
        cited = sha_citations(a.cite_trees, commits)
    for r in rows:
        m = sorted(named.get(r["branch"], ()))
        r["named_in"] = f"{len(m)}: " + ", ".join(m[:3]) if m else ""
        c = sorted(cited.get(r["branch"], ()))
        r["sha_cited_in"] = f"{len(c)}: " + ", ".join(c[:3]) if c else ""

    cols = ["class", "kind", "branch", "tip", "date_sgt", "author", "ahead_main", "unique",
            "in_durable", "covered_by", "inside", "sha_cited_in", "named_in", "worktree", "in_use",
            "upstream", "track", "subject"]
    order = {"keep": 0, "stale-unmerged": 1, "covered": 2, "merged": 3}
    rows.sort(key=lambda r: (order[r["class"]], r["kind"], -r["ts"]))
    with open(a.out, "w") as f:
        f.write("\t".join(cols) + "\n")
        for r in rows:
            f.write("\t".join(str(r[c]).replace("\t", " ") for c in cols) + "\n")
    for c in order:
        n = [r for r in rows if r["class"] == c]
        print(f"{c:15s} local {sum(r['kind'] == 'local' for r in n):3d}  remote {sum(r['kind'] == 'remote' for r in n):3d}")


if __name__ == "__main__":
    main()
