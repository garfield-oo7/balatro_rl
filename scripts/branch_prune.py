"""Delete one batch of branches from the approved plan, then prove nothing else moved.

Usage:
    python scripts/branch_prune.py BATCH            # dry run: checks and git push --dry-run
    python scripts/branch_prune.py BATCH --apply    # tag, delete, verify, log

The plan is notes/decisions/disk/branches/batches_2026-12-17.tsv (one row per branch:
batch, kind, branch, tip, action, restore_from). Actions:
  delete      the tip is on origin/main or origin/jackdaw-rust-upgrade; restore with
              git push origin <tip>:refs/heads/<branch>
  tag+delete  push an annotated tag archive/<branch> at the tip first, check it on the
              remote, then delete; restore with
              git push origin archive/<branch>^{commit}:refs/heads/<branch>

Safe to rerun: a branch already gone whose tip is still reachable counts as done.
Each remote delete is pinned to the recorded tip (--force-with-lease), so a branch that
moved since the inventory is refused, and the whole batch goes in one atomic push.
"""

import argparse
import csv
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path("notes/decisions/disk/branches")
PLAN = HERE / "batches_2026-12-17.tsv"
LOG = HERE / "prune_log.tsv"
DURABLE = ("refs/remotes/origin/main", "refs/remotes/origin/jackdaw-rust-upgrade")
PROTECTED = {"main", "jackdaw-rust-upgrade", "a2-two-step-tarot"}
TAG_MESSAGE = "Archived 17 Dec 2026: branch {b} deleted from origin. See notes/decisions/disk/branches/README.md."


def git(*args, check=True):
    r = subprocess.run(("git",) + args, capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"git {' '.join(args)} failed:\n{r.stderr}")
    return r


def remote_refs(prefix):
    """refname -> commit, tags peeled to the commit they point at."""
    out = {}
    for line in git("ls-remote", "origin", f"{prefix}*").stdout.splitlines():
        sha, ref = line.split("\t")
        out[ref.removesuffix("^{}")] = sha
    return out


def on_durable(sha):
    return any(git("merge-base", "--is-ancestor", sha, d, check=False).returncode == 0 for d in DURABLE)


def worktree_branches():
    return {l[len("branch refs/heads/"):] for l in git("worktree", "list", "--porcelain").stdout.splitlines()
            if l.startswith("branch refs/heads/")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("batch")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    rows = [r for r in csv.DictReader(PLAN.open(), delimiter="\t") if r["batch"] == a.batch]
    if not rows:
        sys.exit(f"no rows for batch {a.batch} in {PLAN}")
    if bad := [r["branch"] for r in rows if r["action"] not in ("delete", "tag+delete")]:
        sys.exit(f"refusing: no delete action in the plan for {bad}")
    guarded = PROTECTED | worktree_branches()
    if bad := [r["branch"] for r in rows if r["branch"] in guarded]:
        sys.exit(f"refusing: protected or checked out in a worktree: {bad}")

    git("fetch", "origin")
    heads_before, tags_before = remote_refs("refs/heads/"), remote_refs("refs/tags/archive/")
    worktrees_before = {b: git("rev-parse", f"refs/heads/{b}").stdout.strip() for b in worktree_branches()}

    todo, done, problems = [], [], []
    for r in rows:
        b, tip = r["branch"], r["tip"]
        if r["kind"] == "remote":
            now = heads_before.get(f"refs/heads/{b}")
        else:
            now = git("rev-parse", "-q", "--verify", f"refs/heads/{b}", check=False).stdout.strip() or None
        if r["action"] == "delete" and not on_durable(tip):
            problems.append(f"{b}: tip {tip[:9]} is not on a durable branch")
        elif now is None:
            if r["action"] == "tag+delete" and tags_before.get(f"refs/tags/archive/{b}") != tip:
                problems.append(f"{b}: already gone, but origin has no archive/{b} tag at {tip[:9]}")
            else:
                done.append(b)
        elif now != tip:
            problems.append(f"{b}: moved since the inventory ({tip[:9]} -> {now[:9]})")
        else:
            todo.append(r)
    if problems:
        sys.exit("refusing the batch:\n  " + "\n  ".join(problems))
    print(f"batch {a.batch}: {len(todo)} to delete, {len(done)} already gone")

    tagged = [r for r in todo if r["action"] == "tag+delete"]
    missing = [r for r in tagged if tags_before.get(f"refs/tags/archive/{r['branch']}") != r["tip"]]
    for r in missing:
        if git("rev-parse", "-q", "--verify", f"refs/tags/archive/{r['branch']}", check=False).returncode:
            if a.apply:
                git("tag", "-a", f"archive/{r['branch']}", r["tip"], "-m", TAG_MESSAGE.format(b=r["branch"]))
    for r in missing if a.apply else []:
        ref = f"refs/tags/archive/{r['branch']}"
        if (git("cat-file", "-t", ref).stdout.strip() != "tag"
                or git("rev-parse", f"{ref}^{{commit}}").stdout.strip() != r["tip"]):
            sys.exit(f"local {ref} is not an annotated tag at {r['tip'][:9]}; nothing pushed or deleted")
    if missing:
        tag_refs = [f"refs/tags/archive/{r['branch']}" for r in missing]
        if a.apply:
            git("push", "--atomic", "origin", *tag_refs)
            tags = remote_refs("refs/tags/archive/")
            if bad := [r["branch"] for r in tagged if tags.get(f"refs/tags/archive/{r['branch']}") != r["tip"]]:
                sys.exit(f"archive tags missing or wrong on origin, nothing deleted: {bad}")
            print(f"pushed and checked {len(missing)} archive tags")
        else:
            print(f"would push {len(missing)} archive tags: {', '.join(t.split('/', 3)[3] for t in tag_refs)}")

    remote = [r for r in todo if r["kind"] == "remote"]
    if remote:
        push = ["push", "--atomic", "origin"]
        push += [f"--force-with-lease=refs/heads/{r['branch']}:{r['tip']}" for r in remote]
        push += [f":refs/heads/{r['branch']}" for r in remote]
        if not a.apply:
            push.insert(1, "--dry-run")
        out = git(*push)
        print(out.stderr.strip())
    for r in todo:
        if r["kind"] == "local":
            print(("deleting" if a.apply else "would delete") + f" local branch {r['branch']}")
            if a.apply:
                git("update-ref", "-d", f"refs/heads/{r['branch']}", r["tip"])  # refuses if it moved
    if not a.apply:
        return

    git("fetch", "--prune", "origin")
    heads_after, tags_after = remote_refs("refs/heads/"), remote_refs("refs/tags/archive/")
    gone = {f"refs/heads/{r['branch']}" for r in rows if r["kind"] == "remote"}
    checks = {
        "batch branches gone from origin": not (gone & heads_after.keys()),
        # Another thread may push meanwhile, so a fast-forward counts as unchanged.
        "every other origin branch unchanged or fast-forwarded": heads_after.keys() == heads_before.keys() - gone and all(
            git("merge-base", "--is-ancestor", v, heads_after[k], check=False).returncode == 0
            for k, v in heads_before.items() if k not in gone),
        "durable branches unchanged": all(
            heads_before.get(h) is not None and heads_after.get(h) == heads_before.get(h)
            for h in (f"refs/heads/{d.removeprefix('refs/remotes/origin/')}" for d in DURABLE)),
        "worktree branches unchanged": all(git("rev-parse", f"refs/heads/{b}").stdout.strip() == s
                                           for b, s in worktrees_before.items()),
        "a2-two-step-tarot still tracks origin": git("rev-parse", "a2-two-step-tarot@{upstream}", check=False).returncode == 0,
        "every deleted tip restorable": all(
            on_durable(r["tip"]) if r["action"] == "delete" else tags_after.get(f"refs/tags/archive/{r['branch']}") == r["tip"]
            for r in rows),
    }
    for name, ok in checks.items():
        print(f"{'ok  ' if ok else 'FAIL'} {name}")
    when = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M SGT")
    new = not LOG.exists()
    with LOG.open("a") as f:
        if new:
            f.write("when\tbatch\tkind\tbranch\ttip\taction\tresult\n")
        for r in rows:
            result = "deleted" if r in todo else "already gone"
            f.write(f"{when}\t{a.batch}\t{r['kind']}\t{r['branch']}\t{r['tip']}\t{r['action']}\t{result}\n")
    if not all(checks.values()):
        sys.exit("verification failed: see FAIL lines; restore from the plan's tip column")


if __name__ == "__main__":
    main()
