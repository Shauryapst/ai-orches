# Standalone commands

Not part of DevFlow: `install.sh` does not install them, and they need nothing from it.

## /intellij-inspect

Runs IntelliJ IDEA's inspections on uncommitted changes, or on the files you name, and fixes what they find.
Needs Python 3 and an installed IntelliJ, which must be closed during the run. The project needs a saved inspection profile
(Settings > Editor > Inspections, copy the profile to the project).

Install from this repo's root, then restart Cursor:

```bash
mkdir -p ~/.cursor/commands ~/.cursor/scripts && cp standalone/commands/intellij-inspect.md ~/.cursor/commands/ && cp standalone/scripts/idea_inspect.py ~/.cursor/scripts/
```

Type in Cursor's Agent chat:

```text
/intellij-inspect                       uncommitted changes, new files included
/intellij-inspect @OrderService.java    chosen files or folders
```

Remove it: `rm ~/.cursor/commands/intellij-inspect.md ~/.cursor/scripts/idea_inspect.py`

Tested with a stand-in for IntelliJ. Not yet run with a real IntelliJ or in Cursor.
