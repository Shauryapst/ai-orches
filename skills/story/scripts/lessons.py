#!/usr/bin/env python3
"""Lessons of finished stories: find those that fit new work, and those that are out of date. Changes nothing.

  lessons.py find <repo> <word> [<word> ...]   entries of LOG.md and LOG-<year>.md that name a class, endpoint or word
  lessons.py check <repo>                      lessons and good examples whose file is gone, and corrections per story
"""
import argparse
import glob
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "_shared", "scripts"))
from devflow_common import git, read  # noqa: E402

SHOW = 5
FILE = re.compile(r"[\w./-]*\w\.(?:java|kt|sql|ya?ml|xml|gradle)\b")


def entries(repo):
    """[(file, text)], newest first: LOG.md, then the years backwards"""
    out = []
    for d in ("docs", "local-docs"):
        base = os.path.join(repo, d, "stories")
        for p in [os.path.join(base, "LOG.md"), *sorted(glob.glob(os.path.join(base, "LOG-*.md")), reverse=True)]:
            out += [(os.path.relpath(p, repo), e.strip()) for e in re.split(r"(?m)^(?=## )", read(p)) if e.startswith("## ")]
    return out


def find(repo, words):
    hits = []
    for i, (p, e) in enumerate(entries(repo)):
        n = sum(w.lower() in e.lower() for w in words)
        if n:
            hits.append((-n, i, p, e))
    if not hits:
        print(f"No finished story names: {', '.join(words)}")
        return
    hits.sort()
    print("\n\n".join(f"{e}\n(from {p})" for _, _, p, e in hits[:SHOW]))
    if len(hits) > SHOW:
        print(f"\n{len(hits) - SHOW} more fit: " + ", ".join(e.split()[1] for _, _, _, e in hits[SHOW:]) + ". Use a more exact word")


def check(repo):
    files = git(repo, "ls-files", "--cached", "--others", "--exclude-standard").splitlines()
    if not files:
        sys.exit("no files known to git here: nothing was checked")
    known = {f for f in files if os.path.exists(os.path.join(repo, f))}
    names = {os.path.basename(f) for f in known}
    log = entries(repo)
    lines = [(f"{p}, {e.split()[1]}", l) for p, e in log for l in e.splitlines() if re.match(r"- (Learned|Watch out):", l)]
    examples = re.search(r"(?ms)^### Good examples[^\n]*\n(.*?)(?=^#{1,3} |\Z)", re.sub(r"<!--.*?-->", "", read(os.path.join(repo, "AGENTS.md")), flags=re.S))
    lines += [("AGENTS.md, Good examples", l) for l in (examples.group(1).splitlines() if examples else []) if l.strip()]
    old = [(at, f, l) for at, l in lines for f in FILE.findall(l) if (f not in known if "/" in f else f not in names)]
    print(f"{len(lines)} lessons and examples, {len(old)} name a file that is gone or moved")
    for at, f, l in old:
        print(f"- {f} ({at}): {l.strip('- ')}")
    counts = [(e.split()[1], int(m.group(1))) for _, e in log for m in [re.search(r"(?m)^- Corrected by the user: (\d+)", e)] if m]
    if len(counts) >= 2:
        print("Corrections per story, newest first: " + ", ".join(f"{s} {n}" for s, n in counts[:10]))
    else:
        print(f"Corrections per story: {len(counts)} counted so far, too few to compare")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("find", "check"))
    ap.add_argument("repo")
    ap.add_argument("words", nargs="*")
    a = ap.parse_args()
    if a.command == "check":
        return check(a.repo)
    if not a.words:
        sys.exit("find what? Name classes, endpoints, tables or business words")
    find(a.repo, a.words)


if __name__ == "__main__":
    main()
