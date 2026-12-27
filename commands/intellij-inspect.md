# Inspect: what IntelliJ would underline

Run IntelliJ IDEA's own inspections from the command line, on uncommitted changes or on the files and folders named after `/intellij-inspect`, and fix what they find. Needs Agent mode. It is slow, and IntelliJ must be closed.

## 1. Which files?

| The user says | Run |
| --- | --- |
| `/intellij-inspect`, "my changes", "uncommitted" | no file names: staged, unstaged and new files |
| `/intellij-inspect @OrderService.java`, a class, a package | those paths. Only a class name → find the file. Several match → ask which |

## 2. Run it

From the project root, the folder that holds `.idea`:

Run the first line together with the one you need:

```bash
I="$(find ~/.cursor/skills/devflow ~/.cursor/plugins -name idea_inspect.py 2>/dev/null | head -1)"; echo "script: $I"
python3 "$I" .                                       # uncommitted
python3 "$I" . src/main/java/shop/OrderService.java  # selected files or folders
```

It opens the project in a hidden IntelliJ and can take several minutes: give it time, or run it in the background. Run it only in a project the user trusts, because IntelliJ may run its build.

No script found → say that DevFlow has to be installed again with `./install.sh`, and stop. Do not write your own.

**"Not run"** → show the reason and what to do, and stop. It is never a pass. Do not close IntelliJ, install it or create a profile yourself: the user does that. IntelliJ must stay open → they can use **Code > Inspect Code** there, and paste the findings here.

## 3. Read before you fix

- Many "Cannot resolve symbol" in code that compiles → the project or its JDK is not set up in IntelliJ. Say so, and fix nothing.
- "Unused" on something Spring, JSON, JPA or a test calls by reflection → not unused. Leave it.
- A finding that would change behaviour, a public API or a JSON field → ask first.

## 4. Fix

- **Uncommitted:** fix the problems on changed lines. Older problems in the same files: give the number, and leave them.
- **Selected:** more than ten problems → show them grouped by kind, and ask which to fix. Otherwise fix them.
- Never add a suppression or edit the profile to make a finding go away. A finding is wrong → say why, and let the user decide.

Then compile, and run the tests of the changed classes. Run the inspection again if you changed code: the old result no longer counts.

## 5. Answer

Fixed, left alone and why, tests, and whether the last inspection is newer than the last edit. Commit nothing.
