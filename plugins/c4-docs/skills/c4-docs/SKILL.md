---
name: c4-docs
description: Writes and updates architecture documentation in the C4 model for Spring Boot repositories, as Markdown pages with Mermaid diagrams under docs/architecture. Covers system context, containers, components, key API flows as sequence diagrams, and deployment, each with links to the code that proves it. Use when you type /c4-docs, or ask for C4 diagrams, architecture or technical documentation of a service, a system context, container or component diagram, a picture of how a service works or what it depends on, or to bring existing architecture docs up to date with the code.
---

# C4 docs: architecture pages that match the code

People trust an architecture diagram without checking it, so a wrong box is worse than a missing one. The script finds
facts, you name and group them, and whatever the code cannot show is asked or marked `unconfirmed`. Never guess.

**Mode: Agent.** Write only in the docs folder (`docs/architecture`, unless the user names another). Never change code or commit.

**Done when:** `check` reports 0 errors, you have dealt with each warning, and the user has the list of open questions.

`S` below is this skill's own folder. Without python3, gather the same facts by reading the files, and say the check did not run.

**Which way:** `docs/architecture/README.md` has a line `Checked against commit:` → go to **Update**. Otherwise start at 1.

## 1. Scan

```bash
python3 "S/scripts/c4_docs.py" scan "<repo root>"
```

Every line has its file and line number. For a long result, add `--module <name>` and do one application at a time.

Then open the files, because the scan sees names and not meaning:

1. The README, and the older architecture docs it lists. They give names and purpose; for facts the code wins.
2. Every class under **Talks to the outside** and **In-house libraries**: who is called, what for, what happens on failure.
3. The controllers and listeners, then the services they use.
4. The deployment files.

Read `references/c4-rules.md` before you decide what is a system, a container or a component.

## 2. Ask once

Show the user this, short, and wait:

- **System:** its name, and one sentence on what it does.
- **Inside it:** the applications, databases and topics.
- **Around it:** people and external systems. Who calls the API is almost never in the code, so always ask it.
- **Flows:** the 3 to 5 you would draw. Prefer those that change data or cross to another system.
- **Not sure:** each open point with your best candidate, so that "yes" is an answer.

If the user says to go on without answers, go on: use `unconfirmed` and list the points under Open questions.

## 3. Write

Copy the forms in `references/templates.md`. Write one page, run `check`, correct it, then start the next, in this order,
because each page takes its names from the one before:

1. `context.md`
2. `containers.md`
3. `components-<app>.md`, one for each Spring Boot application
4. `flows.md`
5. `deployment.md`. No deployment files in the repo → do not write the page; say in the README where deployment is described, or ask.
6. `README.md`, last. `Checked against commit:` gets the output of `git rev-parse --short HEAD`.

Rules that matter most:

- **One name for one thing on every page**, letter for letter.
- **Every box has a table row with evidence**, and every arrow says what for.
- **Follow a flow through the code**, method by method, before you draw it. Draw the failure path too when the code has one.
- **No secrets, no internal addresses.** Name the system, not its host. Do not open secret values that the scan left out.
- Plain, short sentences. No "robust", "scalable" or "seamless": say what it does.

## 4. Check

```bash
python3 "S/scripts/c4_docs.py" check "<repo root>"
```

Add `--docs <folder>` if the pages are elsewhere. While pages are still to come, errors about missing pages are expected.
Correct the page, never the evidence: if a link does not prove the box, find the right file or write `unconfirmed`.
"Not mentioned" warnings list classes that the components page forgot; add each to the row of the component it belongs to.

Then check what a script cannot: open the evidence of each arrow on the containers page once more. Does that code really make
that call, in that direction?

## 5. Tell the user

- The pages, with links, and the result of the last `check`.
- **Open questions** and everything marked `unconfirmed`.
- **Surprises** found on the way: a shared table, a call without a timeout, an event sent before the commit, an old document
  that is wrong. One line each with file and line. Do not fix them.
- To look at the diagrams: Cursor's Markdown preview may need a Mermaid extension; GitHub and GitLab draw them by themselves.

## Update

```bash
python3 "S/scripts/c4_docs.py" changed "<repo root>"
```

It lists the changed files that matter and the pages that use them.

1. Read the diff of each listed file (`git diff <old commit> -- <file>`). Most changes do not touch the architecture. Say so when none does.
2. Change only the affected boxes, arrows, rows and flows. Keep the wording of the rest, so that the review shows only what is new.
3. A name that changes, changes on every page. Something deleted goes from every page.
4. Never change **Notes from the team**. If a note is now wrong, tell the user.
5. Line numbers move: correct the evidence links into changed files.
6. Run `check`, set the new commit in the README, and tell the user what changed and why.
