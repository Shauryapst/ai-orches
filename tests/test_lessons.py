"""lessons.py: the next story gets what fits, older years included, and lessons about code that is gone are named."""
from conftest import git, put, py

L = "story/scripts/lessons.py"
LOG = """# Finished stories

## P-3 · 2026-12-31 · approval
- Changed: POST /orders
- Learned: total can be null (Order.java)
- Corrected by the user: 1

## P-2 · 2026-12-30 · export
- Changed: the export
- Watch out: slow for large customers (Export.java)
- Corrected by the user: 4
"""


def repo(tmp_path):
    put(tmp_path, {"docs/stories/LOG.md": LOG, "docs/stories/LOG-2025.md": "# Older stories\n\n## P-1 · 2025-01-01 · orders\n- Decided: orders and customers stay apart\n",
                   "src/Order.java": "", "AGENTS.md": "## DevFlow\n\n### Good examples\n\n<!-- Example: `src/Nope.java` -->\nService: src/Order.java\nTest: src/old/OrderTest.java\n\n### Judgment calls\n\nsrc/Other.java\n"})
    git(tmp_path, "init", "-qb", "main")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "x")
    return tmp_path


def test_find_looks_in_every_year_and_puts_the_best_first(tmp_path):
    r = repo(tmp_path)
    code, o = py(L, "find", r, "ORDERS", "customers")
    assert code == 0 and o.index("## P-1 ") < o.index("## P-3 ") and "(from docs/stories/LOG-2025.md)" in o and "total can be null" in o
    assert "No finished story names: invoice" in py(L, "find", r, "invoice")[1]
    assert py(L, "find", r)[0] != 0


def test_find_shows_five_and_names_the_rest(tmp_path):
    put(tmp_path, {"docs/stories/LOG.md": "".join(f"## P-{i} · 2026-01-01 · order\n- a\n\n" for i in range(7))})
    o = py(L, "find", tmp_path, "order")[1]
    assert o.count("## P-") == 5 and "2 more fit: P-5, P-6" in o


def test_check_names_only_what_is_gone(tmp_path):
    o = py(L, "check", repo(tmp_path))[1]
    assert "4 lessons and examples, 2 name a file" in o and "- Export.java (docs/stories/LOG.md, P-2)" in o and "- src/old/OrderTest.java (AGENTS.md" in o
    assert "Nope" not in o and "Other.java" not in o and "newest first: P-3 1, P-2 4" in o


def test_check_does_not_guess_without_git(tmp_path):
    put(tmp_path, {"docs/stories/LOG.md": LOG})
    code, o = py(L, "check", tmp_path)
    assert code != 0 and "nothing was checked" in o
