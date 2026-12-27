# Inspect: what IntelliJ would underline

Run IntelliJ IDEA's own inspections on uncommitted changes or on the files and folders named after `/intellij-inspect`, and fix what they find. Needs Agent mode. An open IntelliJ is asked through its MCP server, a closed one is started from the command line.

## 1. Which files?

| The user says | Run |
| --- | --- |
| `/intellij-inspect`, "my changes", "uncommitted" | no file names: staged, unstaged and new files |
| `/intellij-inspect @OrderService.java`, a class, a package | those paths. Only a class name → find the file. Several match → ask which |

## 2. Open or closed?

From the project root, the folder that holds `.idea`:

```bash
I="$(find ~/.cursor/skills/devflow ~/.cursor/plugins -name idea_inspect.py 2>/dev/null | head -1)"; echo "script: $I"
python3 "$I" . --list                                       # uncommitted
python3 "$I" . src/main/java/shop/OrderService.java --list  # selected files or folders
```

Run the first line together with the one you need. It prints whether IntelliJ is open, the project path, the files, and for uncommitted ones the changed lines.

No script found → say that DevFlow has to be installed again with `./install.sh`, and stop. Do not write your own. More than 50 files → give the number, and ask before you go on.

## 3a. IntelliJ is open: ask it through MCP

Use the `lint_files` tool of IntelliJ's MCP server: `files` = the listed paths, `min_severity` = `warning`, `projectPath` = the printed project. Only `get_file_problems` there → one call per file, with `errorsOnly` = false.

Leave out files IntelliJ does not inspect, such as images. An answer is complete only when every file you asked for came back:

- `more: true` or `timedOut: true` → ask again for the missing files, fewer at a time. Still missing after two tries → "not run" for those.
- `notAnalyzedReason` → "not run" for that file, with the reason.
- The project is not open in IntelliJ, or the tool fails → "not run", with the reason.

**No such tool?** The MCP server is not connected. Say so, and let the user choose: connect it (IntelliJ: Settings > AI > MCP Server, enable it, copy the client configuration into `~/.cursor/mcp.json`, restart Cursor; needs 2025.2 or later), or close IntelliJ and type the command again. Then stop. Do not edit `mcp.json` yourself, and use no other tool of that server.

## 3b. IntelliJ is closed: its command line

The same call without `--list`:

```bash
python3 "$I" .                                       # uncommitted
python3 "$I" . src/main/java/shop/OrderService.java  # selected files or folders
```

It opens the project in a hidden IntelliJ and can take several minutes: give it time, or run it in the background. Run it only in a project the user trusts, because IntelliJ may run its build.

**"Not run"**, on either way → show the reason and what to do, and stop. It is never a pass. Do not close IntelliJ, install it or create a profile yourself: the user does that.

## 4. Read before you fix

- Many "Cannot resolve symbol" in code that compiles → the project or its JDK is not set up in IntelliJ. Say so, and fix nothing.
- "Unused" on something Spring, JSON, JPA or a test calls by reflection → not unused. Leave it.
- A finding that would change behaviour, a public API or a JSON field → ask first.

## 5. Fix

- **Uncommitted:** fix the problems on changed lines. Older problems in the same files: give the number, and leave them.
- **Selected:** more than ten problems → show them grouped by kind, and ask which to fix. Otherwise fix them.
- Never add a suppression or edit the profile to make a finding go away. A finding is wrong → say why, and let the user decide.

Then compile, and run the tests of the changed classes. Run the inspection again if you changed code: the old result no longer counts. An open IntelliJ still reports a problem you fixed → it may not have read the file again: ask the user to click into IntelliJ once (or File > Reload All from Disk), then repeat.

## 6. Answer

Which way it ran (open or closed), fixed, left alone and why, files that were not run, tests, and whether the last inspection is newer than the last edit. Commit nothing.
