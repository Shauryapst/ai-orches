# c4-docs

A Cursor plugin with one skill: it writes the architecture documentation of a Spring Boot repo in the C4 model, as Markdown pages with Mermaid diagrams in `docs/architecture`, and brings them up to date when the code changes.

It needs Python 3 and git, and no packages. It is separate from everything else in this repo: install it alone.

## Install

```bash
./install.sh               # as a local Cursor plugin: ~/.cursor/plugins/local/c4-docs
./install.sh --uninstall   # remove it
```

Then restart Cursor. Some company accounts must allow local plugins first; in that case copy `skills/c4-docs` to `~/.cursor/skills/`, or to `.cursor/skills/` in one repo. Use one of the two, or the command shows twice.

## Use

In an Agent chat, type `/c4-docs`, or ask in plain words: "write the C4 docs for this service".

| Page | Shows |
| --- | --- |
| `context.md` | Who uses the system, and which systems it needs |
| `containers.md` | Applications, databases and topics, and how they talk |
| `components-<app>.md` | What is inside each Spring Boot application, and its API |
| `flows.md` | The most important requests as sequence diagrams |
| `deployment.md` | What runs where, if the repo has deployment files |
| `README.md` | Links, open questions, and the team's own notes, which it never changes |

It asks once for what code cannot show, such as who calls the API. Every box has a link to its evidence, `told by <who>`, or `unconfirmed`. Config values that look like secrets are left out.

The script also runs without an agent:

```bash
python3 skills/c4-docs/scripts/c4_docs.py scan <repo>      # the facts, with file and line
python3 skills/c4-docs/scripts/c4_docs.py check <repo>     # are the pages right?
python3 skills/c4-docs/scripts/c4_docs.py changed <repo>   # which pages does the new code touch?
```

**Not tested yet:** in real Cursor.

## Tests

`python3 -m pytest -q plugins/c4-docs/tests` from the top of this repo; `make check` and CI run them too.
