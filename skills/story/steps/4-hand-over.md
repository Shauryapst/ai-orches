# Steps 4 to 6: prove it, learn from it, hand it over

**4. Prove.** Set `Status: prove`. `story_check.py check docs/stories/<ID> --for prove` passes. Then follow the [prove skill](../../prove/SKILL.md) for this story. A problem found → back to step 3 with a new or corrected slice, then prove again from the start: an old result says nothing about new code.

**5. Learn.** Follow [../references/learn.md](../references/learn.md): decide for every row in `## Learned` where it is kept.

**Stop here.** Show the first table of `proof.md`, the checks, what the real run showed, and `Not proven`. Then, apart from it, what was learned and what you would write where. Ask the user to approve the proof, and which lessons to keep: two answers. After a clear yes:

```bash
python3 "<this skill>/scripts/story_check.py" approve docs/stories/<ID> proof
python3 "<this skill>/scripts/story_check.py" check docs/stories/<ID> --for done
```

**6. Hand over.** Set `Status: done`. Write the story's entry in the log, one per story however many commits it has ([../references/log.md](../references/log.md)). Then offer, in this order, and do only what the user asks for:

- **The text of the pull request:** goal, contract change, the proof table, `Not proven`, and the safe order if other services must move first. Show it now: it is the place where the details of the proof stay.
- **Remove `story.md` and `proof.md`:** the log keeps the short version, so that the repo does not fill up. Clean the save points first, then show what goes, and wait for a yes ([../references/log.md](../references/log.md)). Best before the commit: then they never enter the history. Still expecting review comments → suggest to keep them until the merge, uncommitted.
- **Commit:** in the repo's own format, with the log entry. Never commit what the story did not touch, and `story.md` or `proof.md` only if the team keeps them.
- **Create the pull request,** with the text that was shown.
- **The API document:** if the repo keeps one, it matches the contract ([../../_shared/stacks/java/api-docs.md](../../_shared/stacks/java/api-docs.md)).
- **Comments on the pull request later:** "learn from PR <n>" ([../references/learn.md](../references/learn.md)).
- **Save points,** if they are still there: once the work is committed, offer `slices.py clean docs/stories/<ID>`. They are local, and nothing depends on them any more.
- **Follow-ups** from `## Decisions`, as new stories.
