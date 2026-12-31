"""story_check.py: nothing lost between story, rules, cases and slices; approvals stop fitting when the page changes."""
import re

import pytest
from conftest import SKILLS, git, put, py
from story_check import GRID

HEAD = """# P-1: t

- Kind: new behaviour
- Size: normal
- Status: agree
- Contract approved: no
- Proof approved: no

## Goal

x

"""


def page(**change):
    grid = "\n".join(f"| {g} | {'C1' if g == 'Limits' else 'n/a: it cannot happen here'} |" for g in GRID)
    s = {
        "Story": "| S | says | Becomes |\n| --- | --- | --- |\n| S1 | a | R1 |\n| S2 | b | not testable: only background |",
        "Rules": "| Rule | must | From |\n| --- | --- | --- |\n| R1 | a | S1 |",
        "Contract": "POST /x",
        "Edge cases": f"| Kind | POST /x |\n| --- | --- |\n{grid}",
        "Cases": "| Case | Rule | When | Then |\n| --- | --- | --- | --- |\n| C1 | R1 | 1 | 2 |\n| C2 | R1 | 2 | 3 |",
        "Second list": "Nothing new",
        "Impact": "none found, 0 unresolved",
        "Questions": "| Q | Question | Answer | Blocking |\n| --- | --- | --- | --- |",
        "Learned": "nothing: it went as agreed",
        "Slices": "| Slice | adds | Cases | Status |\n| --- | --- | --- | --- |\n| 1 | a | C1-C2 | todo |",
    }
    s.update({k.replace("_", " "): v for k, v in change.items()})
    return HEAD + "\n\n".join(f"## {k}\n\n{v}" for k, v in s.items()) + "\n"


def check(tmp_path, text, stage="agree"):
    put(tmp_path, {"P-1/story.md": text})
    return py("story/scripts/story_check.py", "check", tmp_path / "P-1", "--for", stage)


def test_complete_page_passes(tmp_path):
    assert check(tmp_path, page()) == (0, "P-1: complete for 'agree'\n")


BASE = page()
BAD = [
    (BASE.replace("| S2 | b | not testable: only background |", "| S2 | b | |"), "S2 becomes nothing"),
    (BASE.replace("not testable: only background", "not testable"), "S2 becomes nothing"),
    (BASE.replace("| S1 | a | R1 |", "| S1 | a | R1, R9 |"), "R9, which does not exist"),
    (BASE.replace("| R1 | a | S1 |", "| R1 | a | S1 |\n| R2 | b | |"), "R2 has no sentence behind it"),
    (BASE.replace("| R1 | a | S1 |", "| R1 | a | S1 |\n| R2 | b | assumed: usual |"), "R2 has no case"),
    (BASE.replace("| Money | n/a: it cannot happen here |", "| Money | |"), "Money / POST /x needs a case"),
    (BASE.replace("| Money | n/a: it cannot happen here |", "| Money | n/a |"), "Money / POST /x needs a case"),
    (BASE.replace("| Money | n/a: it cannot happen here |", "| Money | C7 |"), "points to C7"),
    (BASE.replace("| Money | n/a: it cannot happen here |\n", ""), "the row 'Money' is missing"),
    (BASE.replace("| C2 | R1 | 2 | 3 |", "| C2 | R1 | 2 | |"), "C2 needs both"),
    (BASE.replace("Nothing new", ""), "second list is empty"),
    (BASE.replace("none found, 0 unresolved", "<!-- x -->"), "impact is empty"),
]


@pytest.mark.parametrize("text,want", BAD, ids=[w for _, w in BAD])
def test_gaps_are_named(tmp_path, text, want):
    code, out = check(tmp_path, text)
    assert code == 1 and want in out, out


def test_untouched_template_fails():
    import tempfile
    from pathlib import Path
    d = Path(tempfile.mkdtemp())
    code, out = check(d, (SKILLS / "story/templates/story.md").read_text())
    assert code == 1 and "placeholder" in out


def test_approval_and_change_after_it(tmp_path):
    code, out = check(tmp_path, page(), "build")
    assert code == 1 and "not approved" in out
    f = tmp_path / "P-1/story.md"
    code, out = py("story/scripts/story_check.py", "approve", tmp_path / "P-1", "contract")
    assert code == 0 and re.search(r"yes \d{4}-\d\d-\d\d #\w{8}", out)
    go = lambda: py("story/scripts/story_check.py", "check", tmp_path / "P-1", "--for", "build")
    assert go()[0] == 0
    f.write_text(f.read_text().replace("| todo |", "| done |"))
    assert go()[0] == 0, "progress must not undo the approval"
    f.write_text(f.read_text().replace("| C1 | R1 | 1 | 2 |", "| C1 | R1 | 1 | 5 |"))
    code, out = go()
    assert code == 1 and "changed after the approval" in out
    put(tmp_path, {"docs/stories/P-1/story.md": f.read_text().replace("Status: agree", "Status: build")})
    assert "your approval again: it changed" in py("story/scripts/story_check.py", "status", tmp_path)[1]


def test_cannot_approve_an_incomplete_page(tmp_path):
    put(tmp_path, {"P-1/story.md": page(Impact="")})
    code, out = py("story/scripts/story_check.py", "approve", tmp_path / "P-1", "contract")
    assert code == 1 and "Fix these first" in out and "approved: no" in (tmp_path / "P-1/story.md").read_text()


def test_build_needs_answers_confirmations_and_every_case_once(tmp_path):
    t = page(Questions="| Q | Question | Answer | Blocking |\n| --- | --- | --- | --- |\n| Q1 | what? | | |",
             Slices="| Slice | adds | Cases | Status |\n| --- | --- | --- | --- |\n| 1 | a | C1 | todo |")
    t = t.replace("| R1 | a | S1 |", "| R1 | a | S1 |\n| R2 | b | assumed: usual |").replace("| C2 | R1 |", "| C2 | R2 |")
    _, out = check(tmp_path, t, "build")
    assert "Q1 is not answered" in out and "R2 is assumed and nobody confirmed it" in out and "C2 is in 0 slices" in out


def test_only_a_small_change_skips_the_approval(tmp_path):
    t = page().replace("Contract approved: no", "Contract approved: not needed: small")
    assert "needs approval" in check(tmp_path, t, "build")[1]
    assert check(tmp_path, t.replace("Size: normal", "Size: small"), "build")[0] == 0


def test_done_needs_breaks_that_were_caught(tmp_path):
    proof = "# Proof\n\n## Deliberate breaks\n\n| Rule | What | Result | Noticed by |\n| --- | --- | --- | --- |\n| R1 | `>` | **not caught** | - |\n"
    put(tmp_path, {"P-1/proof.md": proof})
    t = page().replace("| todo |", "| done |")
    assert "was not caught" in check(tmp_path, t, "done")[1]
    put(tmp_path, {"P-1/proof.md": proof.replace("**not caught**", "yes")})
    put(tmp_path, {"P-1/story.md": t})
    for what in ("contract", "proof"):
        assert py("story/scripts/story_check.py", "approve", tmp_path / "P-1", what)[0] == 0
    code, out = py("story/scripts/story_check.py", "check", tmp_path / "P-1", "--for", "done")
    assert code == 0, out


def test_status_lists_stories(tmp_path):
    put(tmp_path, {"docs/stories/P-1/story.md": page()})
    out = py("story/scripts/story_check.py", "status", tmp_path)[1]
    assert "| P-1 | new behaviour | agree | 0 of 1 | your approval of the contract |" in out


def finished(tmp_path, entry="## P-1 · 2026-12-31 · x waits\n- Changed: POST /x\n- Why: y\n", status="done"):
    put(tmp_path, {"P-1/story.md": page().replace("Status: agree", f"Status: {status}"), "P-1/proof.md": "p", "LOG.md": "# Finished stories\n\n" + entry})
    return tmp_path / "P-1"


def test_tidy_shows_first_and_removes_only_with_yes(tmp_path):
    d = finished(tmp_path)
    code, o = py("story/scripts/story_check.py", "tidy", d)
    assert code == 0 and "would remove: P-1/story.md (NOT in git, gone for good)" in o and (d / "proof.md").exists()
    code, o = py("story/scripts/story_check.py", "tidy", d, "--yes")
    assert code == 0 and "removed: P-1/proof.md" in o and not d.exists() and "P-1" in (tmp_path / "LOG.md").read_text()


def test_tidy_says_when_git_has_a_copy(tmp_path):
    d = finished(tmp_path)
    git(tmp_path, "init", "-qb", "main")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "x")
    (d / "proof.md").write_text("changed after the commit")
    o = py("story/scripts/story_check.py", "tidy", d)[1]
    assert "P-1/story.md (in git, can be brought back)" in o and "P-1/proof.md (NOT in git" in o


@pytest.mark.parametrize("change", [{"status": "prove"}, {"entry": "## P-1 · 2026-12-30 · first commit\n- a\n- b\n\n## P-1 · 2026-12-31 · second commit\n- a\n- b\n"}, {"entry": "## P-10 · 2026-12-31 · other\n- a\n- b\n"}, {"entry": "## P-1 · 2026-12-31 · x\n"}])
def test_tidy_refuses_unfinished_unlogged_or_empty(tmp_path, change):
    d = finished(tmp_path, **change)
    assert py("story/scripts/story_check.py", "tidy", d, "--yes")[0] != 0 and (d / "story.md").exists() and (d / "proof.md").exists()


def test_tidy_keeps_other_files_and_the_log_short(tmp_path):
    many = "## P-1 · 2026-12-31 · x\n- a\n- b\n\n" + "".join(f"## O-{i} · {2026 if i < 31 else 2025}-01-01 · t\n- a\n- b\n\n" for i in range(33))
    d = finished(tmp_path, many)
    put(d, {"notes.md": "mine"})
    code, o = py("story/scripts/story_check.py", "tidy", d, "--yes")
    log, y26, y25 = [(tmp_path / f).read_text() for f in ("LOG.md", "LOG-2026.md", "LOG-2025.md")]
    assert code == 0 and "stays: notes.md" in o and (d / "notes.md").exists()
    assert log.count("\n## ") == 30 and log.startswith("# Finished stories") and "## P-1 " in log and "## O-28 " in log and "## O-29 " not in log
    assert y26.index("## O-29 ") < y26.index("## O-30 ") and y25.index("## O-31 ") < y25.index("## O-32 ")


def test_tidy_shows_the_decisions_and_takes_a_long_entry(tmp_path):
    d = finished(tmp_path, "## P-1 · 2026-12-31 · x\n" + "- Decided: a, because b\n" * 20)
    put(d, {"story.md": (d / "story.md").read_text() + "\n## Decisions\n\n<!-- hint -->\n2026-12-30: a status, not a flag\n"})
    code, o = py("story/scripts/story_check.py", "tidy", d)
    assert code == 0 and "a status, not a flag" in o and "hint" not in o
    assert py("story/scripts/story_check.py", "tidy", d, "--yes")[0] == 0 and not d.exists()


@pytest.mark.parametrize("learned,ok", [("", False), ("nothing", False), ("nothing: it went as agreed", True),
                                        ("| What | By | Kept as |\n| --- | --- | --- |\n| the name | user | |", False),
                                        ("| What | By | Kept as |\n| --- | --- | --- |\n| the name | user | Words we use |", True)])
def test_a_story_ends_only_when_each_lesson_has_a_place(tmp_path, learned, ok):
    assert ("Learned" not in check(tmp_path, page(Learned=learned), "done")[1]) == ok
    assert "Learned" not in check(tmp_path, page(Learned=learned), "prove")[1], "it does not stop the proof"
