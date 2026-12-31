# The log of finished stories

`story.md` and `proof.md` are working papers. When a story is done, a few lines in `LOG.md` take their place. It lies beside the story folders (`docs/stories/LOG.md`) and is written **for the next agent**, who has a new ticket and searches for a class, an endpoint or a word.

## One story, one entry

Not one per commit, slice, pull request or review round. Write it once, when the story is done. Later commits for the same story correct **that** entry, so it always says how things ended, not how they went.

Newest first, under the title `# Finished stories`. As short as it can be **without losing a major decision**. There is no limit on lines: a small bug may need three, a large story twenty. One sentence per line:

```text
## PROJ-123 · 2026-12-31 · Large orders wait for approval
- Changed: POST /orders answers WAITING_FOR_APPROVAL above 10,000. New: POST /orders/{id}/approval
- Why: finance must see large orders before they are paid
- Decided: exactly 10,000 is confirmed (product owner)
- Decided: nobody approves their own order, because the audit asks for two people
- Decided: a new status, not a flag on the order. A flag was tried and broke the report
- Watch out: old orders were not changed, their status can be missing
- Learned: Order.total can be null for imported orders, so check it before comparing (OrderImport.java)
- Not proven: two approvals at once on the real database
- Corrected by the user: 2
- Where: ApprovalPolicy, OrderService, table orders
```

- **Decided: every major decision, one line each, with its reason**, and the choice that was turned down if somebody could suggest it again. Go through `Decisions`, the answered `Questions` and the confirmed `assumed` rules in `story.md`. Major means: it changes what callers or users get, the data, the design or another service, or somebody would ask it again. Not major: names, the order of slices, how a test was written. Unsure → write it down. Who decided: a role, no name.
- **Watch out:** what the code does not show and somebody could get wrong.
- **Learned:** what this story found out the hard way and the next agent would get wrong again, as an instruction with its reason, and the file it is about. Only what has no better place: [learn.md](learn.md).
- **Corrected by the user:** how often, 0 as well. It shows whether the lessons help.
- **Not proven** is copied honestly from the proof. Nothing there → leave the line out, like any line with nothing to say.
- **Where** has the words somebody will search for.
- No test counts, no slices, no case numbers, no story of how it was built. The pull request has the details.
- A rule for **all** future work belongs in `AGENTS.md`, not here.

**The same ticket is reopened:** work from a new `story.md` if the old one is gone, then correct its entry, set the new date and move it to the top, also out of a `LOG-<year>.md`. **A new ticket changes the same thing** → its own entry. A merge conflict in this file: keep both entries.

## Remove the big files

`story.md` needs `Status: done` and its entry. Save points go first, because `slices.py` needs the folder:

```bash
python3 "<this skill>/scripts/slices.py" clean docs/stories/<ID>
python3 "<this skill>/scripts/story_check.py" tidy docs/stories/<ID>
```

The second line only shows what would go, whether git has a copy, and the decisions and lessons in `story.md`: compare them with the entry, and add what is missing first. Show that to the user, "gone for good" included. After a clear yes, run it again with `--yes`. It removes these two files and nothing else, and moves entries beyond the newest 30 to `LOG-<year>.md`. "Our way" says to keep the files → write the entry, and do not offer this.

**"Tidy the finished stories":** list the stories with `Status: done` (`story_check.py status <repo>`). Write the missing entries from their `story.md` and `proof.md`, show the entries and what would go, and ask once for all of them. Unfinished stories stay as they are.
