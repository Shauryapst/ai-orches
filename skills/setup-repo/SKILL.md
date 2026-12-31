---
name: setup-repo
description: Sets up one repository for DevFlow and re-checks it any time. Finds the build, test and run commands, which quality tools are there (Checkstyle, PMD, SpotBugs, JaCoCo, optional Sonar) and where the other services are, writes a short AGENTS.md section and one rule, and suggests checks from mistakes that happened here before. Use when you type /setup-repo, or ask to set up or re-check a repo for DevFlow, or after updating DevFlow.
---

# Set up a repo

Once per service, about five minutes, safe to repeat. **Mode: Agent.** Show every change to a file before you write it, and wait for a yes. Commit nothing.

## 1. Look

```bash
python3 "<this skill>/scripts/doctor.py" "<repo root>"
```

Several repos open → ask which one. Show the result as it is.

## 2. Fix what is on the to-do list

- **`AGENTS.md`:** add [templates/AGENTS.section.md](templates/AGENTS.section.md), filled with the commands the doctor found. Run Compile, and one small test class, to see that they work here. An old `## AI orchestrator` or `## TDD workflow` section: replace it, and keep its commands. Never invent a command: ask, or delete the row.
- **Story folder:** ask once: with the code (`docs/stories/`, the team can read why), or only on this machine (`local-docs/stories/`, plus a line in `.gitignore`).
- **Run it locally:** read the settings of the profile. An address that is not local → write "ask first" and name the kind of system, not the address.
- **Our way:** ask once whether the team does something differently (whole suite first, how often to stop, a check to leave out). Write each as one line under `### Our way`. "Change how DevFlow works here" → only this part.
- **Words we use:** compare the columns, entities, requests, responses and events. List the business words that have more than one name here, with how often each is used and one place. Suggest one, and **the user corrects the list**: the most frequent name is not always the right one.
- **Good examples:** suggest one class each for a controller, a service and a test, with the reason. The team picks: only they know which code they are proud of. Nobody knows → leave it empty.
- **The rule:** copy [templates/rules/devflow.mdc](templates/rules/devflow.mdc) to `.cursor/rules/`. Remove the rules of the old version.
- **Helpers missing, or version 1 still there:** the user runs `install.sh` and restarts Cursor. Do not delete installed skills yourself.
- **Competing skills:** name them and the choice (remove, or keep and type the DevFlow command). Never touch another tool's files.

## 3. Quality tools

A tool that is "configured, no XML report yet": run it once and look again. Still none → show the one build line that switches XML on, and ask. A tool that is not there: say in one line what it would find, and leave it. Sonar stays off unless the user wants it ([../_shared/stacks/java/quality.md](../_shared/stacks/java/quality.md)).

## 4. Learn from this repo's past

Offer it, it takes a few minutes: [references/past-mistakes.md](references/past-mistakes.md). It lists mistakes that happened here at least twice, and suggests a check for each. The team picks.

**Lessons that got old:** `python3 "<story skill>/scripts/lessons.py" check "<repo root>"` (`<story skill>` is the `story` folder beside this one). It lists lessons and good examples whose file is gone or moved. For each, suggest the new name or delete the line. Also look through `AGENTS.md` for lines a check covers now. Show the list, change nothing without a yes.

## 5. Say what happened

What was written, what was skipped and why, what the user still has to do, and which files to commit. Then: "Try `/impact` to see who uses this service, or `/story` with your next ticket."
