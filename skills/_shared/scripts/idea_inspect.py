#!/usr/bin/env python3
"""Run IntelliJ IDEA's inspections on uncommitted changes, or on chosen files. Changes nothing in the code.

  idea_inspect.py <project> [file or folder ...] [--profile XML] [--idea inspect.sh]
  idea_inspect.py <project> [file or folder ...] --list     only say whether IntelliJ is open, and which files and lines count

Without files: everything uncommitted, new files included, and problems on changed lines are listed apart.
IntelliJ can only inspect a folder, so this runs the smallest folder that holds the files and filters the result.
Exit 0: no problems. 1: problems found. 2: not run, which is never a pass.
"""
import argparse
import glob
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict

PLACES = ("/Applications/IntelliJ IDEA*.app/Contents/bin/inspect.sh", "~/Applications/IntelliJ IDEA*.app/Contents/bin/inspect.sh",
          "/opt/idea*/bin/inspect.sh", "/opt/intellij*/bin/inspect.sh", "/snap/intellij-idea-*/current/bin/inspect.sh",
          "~/.local/share/JetBrains/Toolbox/apps/intellij-idea*/bin/inspect.sh")
# The program itself, not any command that only mentions it, such as the shell that started this script
APP = re.compile(r"(^|/)idea(64)?$", re.M)
JAVA = re.compile(r"^\S*java\s.*\bcom\.intellij\.idea\.Main\b", re.M)
ORDER = ["ERROR", "WARNING", "WEAK WARNING"]


def not_run(why):
    print("not run: " + why)
    sys.exit(2)


def git(repo, *args):
    r = subprocess.run(["git", "-C", repo, "-c", "core.quotepath=off", *args], capture_output=True, text=True, errors="replace")
    return r.stdout if r.returncode == 0 else not_run(f"git {args[0]} failed: {r.stderr.strip()}")


def uncommitted(repo):
    """({file: changed line numbers}, new files): staged, unstaged and untracked. Paths are relative to repo."""
    lines, new, cur, old = defaultdict(set), set(), None, None
    for l in git(repo, "diff", "-U0", "--no-color", "--no-ext-diff", "--src-prefix=a/", "--dst-prefix=b/", "--relative", "HEAD", "--", ".").splitlines():
        if l.startswith("diff --git"):
            cur = old = None
        elif l.startswith("--- ") and cur is None:
            old = l[4:].rstrip("\t")
        elif l.startswith("+++ ") and cur is None:
            cur = l[6:].rstrip("\t")
            if l[4:] == "/dev/null":
                cur = ""                      # deleted: nothing left to inspect
            else:
                lines[cur]
                if old == "/dev/null":
                    new.add(cur)
        elif l.startswith("@@") and cur:
            m = re.search(r"\+(\d+)(?:,(\d+))?", l)
            lines[cur].update(range(int(m[1]), int(m[1]) + int(m[2] or 1)))
    for f in git(repo, "ls-files", "--others", "--exclude-standard", "--", ".").splitlines():
        lines[f]
        new.add(f)
    return lines, new


def find_idea(given):
    if given:
        return given if os.path.isfile(given) else not_run(f"no such file: {given}")
    hits = [p for x in PLACES for p in sorted(glob.glob(os.path.expanduser(x)), reverse=True)]
    return hits[0] if hits else not_run("IntelliJ IDEA was not found. Installed somewhere else? Add --idea <path to inspect.sh>")


def find_profile(repo, given):
    if given:
        return os.path.abspath(given) if os.path.isfile(given) else not_run(f"no such profile: {given}")
    d = os.path.join(repo, ".idea", "inspectionProfiles")
    default = os.path.join(d, "Project_Default.xml")
    if os.path.isfile(default):
        return default
    other = [p for p in sorted(glob.glob(os.path.join(d, "*.xml"))) if os.path.basename(p) != "profiles_settings.xml"]
    if len(other) == 1:
        return other[0]
    if other:
        not_run("several profiles, choose one with --profile: " + ", ".join(os.path.relpath(p, repo) for p in other))
    not_run("the project has no inspection profile. In IntelliJ: Settings > Editor > Inspections, copy the profile to the project, then Apply")


def problems(out, repo):
    """[(severity, file relative to repo, line, inspection, message)], or None when a report cannot be read."""
    rows = set()
    for p in glob.glob(os.path.join(out, "**", "*.xml"), recursive=True):   # glob leaves out .descriptions.xml
        try:
            root = ET.parse(p).getroot()
        except (ET.ParseError, OSError):
            return None
        for x in root.iter("problem"):
            f = re.sub(r"^file://", "", (x.findtext("file") or "").strip()).replace("$PROJECT_DIR$", repo)
            if not f:
                continue
            f = os.path.relpath(os.path.realpath(f), repo).replace(os.sep, "/")
            c = x.find("problem_class")
            sev = (c.get("severity") if c is not None else "") or "WARNING"
            kind = (c.get("id") or c.text or "") if c is not None else ""
            msg = re.sub(r"\s+", " ", re.sub(r"</?\w+[^>]*>", "", x.findtext("description") or "")).strip()
            rows.add((sev, f, int(x.findtext("line") or 0), kind or os.path.basename(p)[:-4], msg))
    return sorted(rows, key=lambda r: (ORDER.index(r[0]) if r[0] in ORDER else len(ORDER), r[1:]))


def is_open():
    def ps(column):
        return subprocess.run(["ps", "-axo", column + "="], capture_output=True, text=True, errors="replace").stdout
    return bool(APP.search(ps("comm")) or JAVA.search(ps("command")))


def ranges(lines):
    out = []
    for n in sorted(lines):
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in out) or "none, only deletions"


def list_files(repo, want, changed, new_files):
    """What an open IntelliJ has to be asked for: single files, because it takes no folders."""
    names = []
    for p in want:
        rel = os.path.relpath(p, repo)
        if os.path.isdir(p):
            names += [f for f in git(repo, "ls-files", "-co", "--exclude-standard", "--", rel).splitlines() if os.path.isfile(os.path.join(repo, f))]
        else:
            names.append(rel.replace(os.sep, "/"))
    print("IntelliJ: " + ("open" if is_open() else "closed"))
    print("project: " + repo)
    for f in dict.fromkeys(names):
        print("- " + f + ("" if changed is None else " · changed lines: " + ("all, new file" if f in new_files else ranges(changed[f]))))


def show(title, rows):
    if rows:
        print(f"\n{title} ({len(rows)}):")
        print("\n".join(f"- {s} · {f}:{n} · {k} · {m}" for s, f, n, k, m in rows[:60]))
        if len(rows) > 60:
            print(f"- … {len(rows) - 60} more")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("files", nargs="*")
    ap.add_argument("--profile", default="")
    ap.add_argument("--idea", default="")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    repo = os.path.realpath(a.project)

    changed, new_files = None, set()
    if a.files:
        want = []
        for f in a.files:
            p = next((os.path.realpath(x) for x in (os.path.join(repo, f), f) if os.path.exists(x)), None)
            if p is None:
                not_run(f"no such file: {f}")
            if os.path.commonpath([p, repo]) != repo:
                not_run(f"outside the project: {f}")
            want.append(p)
    else:
        changed, new_files = uncommitted(repo)
        want = [os.path.join(repo, f) for f in sorted(changed) if os.path.isfile(os.path.join(repo, f))]
        if not want:
            not_run("nothing is uncommitted. Name the files to inspect instead")

    if a.list:
        list_files(repo, want, changed, new_files)
        return

    idea = find_idea(a.idea)
    profile = find_profile(repo, a.profile)
    if is_open():
        not_run("IntelliJ is open, and its command line works only when it is closed. Ask the open one through its MCP server, or close it and try again")

    folder = os.path.commonpath([p if os.path.isdir(p) else os.path.dirname(p) for p in want])
    out = tempfile.mkdtemp(prefix="idea-inspect-")
    cmd = [idea, repo, profile, out, "-format", "xml", "-v1"] + (["-d", folder] if folder != repo else [])
    print("$ " + shlex.join(cmd), flush=True)
    r = subprocess.run(cmd, cwd=repo, capture_output=True, text=True, errors="replace")
    tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-15:])
    if r.returncode:
        not_run(f"IntelliJ ended with code {r.returncode}\n{tail}")
    if not any(f.endswith(".xml") for _, _, fs in os.walk(out) for f in fs):
        not_run(f"IntelliJ wrote no report\n{tail}")
    rows = problems(out, repo)
    if rows is None:
        not_run(f"a report could not be read, see {out}")
    shutil.rmtree(out, ignore_errors=True)

    names = [os.path.relpath(p, repo).replace(os.sep, "/") for p in want]
    mine = [x for x in rows if any(n == "." or x[1] == n or x[1].startswith(n + "/") for n in names)]
    print(f"\nIntelliJ inspections, {'uncommitted changes' if changed is not None else 'selected'}: {len(names)} file(s) or folder(s), profile {os.path.basename(profile)}")
    if changed is not None:
        # Line 0: the finding is about the whole file, so it is shown and not hidden among the old ones
        new = [x for x in mine if x[1] in new_files or not x[2] or x[2] in changed[x[1]]]
        show("On lines you changed", new)
        show("Older, in the same files", [x for x in mine if x not in new])
    else:
        show("Problems", mine)
    if not mine:
        print("No problems found.")
    sys.exit(1 if mine else 0)


if __name__ == "__main__":
    main()
