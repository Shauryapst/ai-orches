# DevFlow

Commands for Cursor that help you change Spring Boot services without surprises.

```text
   you say what you want
            │
            ▼
     AGREE on one page  ◄── you approve
            │
            ▼
   BUILD in small slices ◄── you see a report after each one
            │
            ▼
     PROVE that it works ◄── you approve
```

That is all of it. You decide twice, and look in between as closely as you like.

## The idea

**Spec the edge, test the behaviour, let tools guard the shape, run it to prove it.**

- **Spec the edge.** What callers see (paths, fields, status codes, rules) is agreed first, because it is expensive to change later.
- **Test the behaviour.** Every rule gets tests, written with its slice of code. Bugs always start with a failing test.
- **Let tools guard the shape.** The compiler, Checkstyle, PMD and SpotBugs find what tools can find. Nobody writes tests for getters.
- **Write it for the next reader.** Business words are looked up in your code, not invented. Comments only for a why the code cannot show. Before the proof, a helper that did not write the code reads it like a teammate would. [The rules](skills/_shared/stacks/java/readable-code.md)
- **Run it.** The service is started and called like a client would call it.

## One story, start to end

You type:

```text
/story PROJ-123 Orders over ₹10,000 need a manager's approval.
```

**1. It asks what the story forgot.** Is exactly ₹10,000 over the limit? What does the caller see while an order waits?

**2. It shows you one page.** The rules, the contract, and the edge cases:

| Edge case | `POST /orders` |
| --- | --- |
| Limits | 9,999.99 → confirmed · 10,000 → confirmed · 10,000.01 → waits |
| Duplicate | question for you: same request twice, one order or two? |
| Dates | n/a: no date in this request |

No box may stay empty. You approve, or correct it.

**3. It builds**, slice by slice, and reports after each one:

```text
Slice 1 of 2 is done: large orders wait for approval.
Changed:  ApprovalPolicy.java (+12), 1 new test class
Cases:    C1, C2, C3 passed. C3 failed first with CONFIRMED.
Look at:  ApprovalPolicy.java:12, the comparison. This is the risky line.
Assumed:  nothing
Next:     slice 2, the answer callers see
```

Say `next`, or `this is wrong: …`. Want fewer stops? Say `pace: approvals`.

**4. It proves.** This is what you can show your manager:

| Story says | Rule | Cases | Ran and passed | Caught a deliberate break |
| --- | --- | --- | --- | --- |
| Orders over ₹10,000 need approval | R1 | C1, C2, C3 | 3 of 3 | yes: `>` changed to `>=` |

The last column is the important one. The code was broken on purpose, and a test noticed. A test that never fails protects nothing.

**5. You approve.** It commits or opens a pull request only if you ask.

## The commands

**See every workflow as a picture, with an example: [WORKFLOWS.md](WORKFLOWS.md).**

**Two for every day:**

| Type | When |
| --- | --- |
| `/story <anything>` | Any work: a story, bug, refactor, experiment or production problem |
| `/devflow-help` | Where am I: done, left, waiting for me. With a question: ask anything, from any chat, without disturbing the work |

**The others, when you need just that:**

| Type | When |
| --- | --- |
| `/impact <change>` | "If I rename this field, who breaks?" |
| `/prove` | "Is this ready?" Also for code you wrote by hand |
| `/review-pr <number>` | Someone else's pull request, with the same checks |
| `/intellij-inspect [files]` | IntelliJ's own inspections, on your uncommitted changes or the files you name. [How it works](#intellijs-inspections-in-cursor) |
| `/setup-repo` | Once per service |

## Which mode?

`/story` always asks before it starts new work, and suggests one: **full**, **ask first**, **only the cases**, **test-first** or **just answer**. Name the mode yourself, like `/story full: PROJ-123 …`, and it does not ask. It does not ask either when you go on with a story.

## The ticket is not clear?

`/story` stops by itself when a doubt would change the result. To always be asked first: `/story ask first: <ticket>`. It reads the code, says what it understood, and asks at most five questions at a time, each with choices and a suggestion. You can answer `Q1 a, Q2 b`, `your suggestions`, or `ask the product owner`: then it writes a message you can paste into the ticket. [Example](WORKFLOWS.md#16-clear-up-a-vague-ticket-first)

## Step in at any time

Just write, in the middle of the work, in your own words. It says first what your words change, and waits:

```text
You:  by "customer" I mean the company, not the person who orders

It:   Understood. That changes rule R2 and case C4 (limit per company, was per person).
      Slice 1 is built already and must be opened again. Slice 2 is not reached.
      Go on like this?
```

A question gets an answer and changes nothing. A correction gets a failing test first. A new wish: in this story, or its own? Afterwards it goes on where it was.

## Your repo does not fill up

`story.md` and `proof.md` are for the time you work on a story. When it is done, one short entry in `docs/stories/LOG.md` replaces them (one per story, not per commit, with every major decision), and with your yes the two files go. Agents search that log before new work, instead of reading old stories. It keeps the newest 30; older ones move to a file per year.

## Each story makes the next one easier

```text
build → something is corrected → kept where it stops the repeat → the next story gets it
```

Before you approve the proof, it shows what was learned and where it would keep it: a test, a check in your build, a word or example in `AGENTS.md`, or a line in the log. You choose. When new work touches the same code, builder and reviewer get the lines that fit. A second time for the same mistake becomes a check. `/setup-repo` lists lessons whose code is gone.

## You stay in control

| You think | Do this |
| --- | --- |
| What is it doing right now? | `/devflow-help`, in this or another chat |
| I have a question, but don't want to interrupt | Open a second chat: `/devflow-help …`. It only reads. It can leave a note that the building chat picks up at its next stop |
| Why is this line here? | `/devflow-help why OrderService.java:42` → slice, case, rule, and the sentence in the story |
| How do I debug this? | `/devflow-help debug C3` → the test, the command, and where to put a breakpoint |
| This is wrong | `this is wrong: …`. It finds out whether the code, the case or the story is wrong, and shows it with a test before it fixes it |
| Undo that | `go back to slice 1`. It shows first what would go, and keeps a copy |
| I'll write this part myself | `I'll do this slice myself`. It checks your code like its own |
| Our team works differently | One line under "Our way" in `AGENTS.md` |

When it cannot solve something, it stops after three tries and says what is wrong, the evidence, what it tried, and your choices. More: [the guide](skills/devflow-help/references/guide.md).

## Many services? Ask `/impact`

Keep your services cloned in one folder. `/impact` reads them and finds who uses what: REST calls, Kafka and RabbitMQ messages, shared tables, shared libraries.

| Service | Where | What happens | How sure |
| --- | --- | --- | --- |
| payment-service | `OrderClient.java:10` | **breaks**: it reads `totalAmount` | seen in code |
| report-service | `SalesReport.java:11` | same table, check the column | seen in code |
| payment-service | `BankGateway.java:13` | address only known at runtime | **ask the team** |

It never says "no impact". It says what it found, and what it could not follow.

## IntelliJ's inspections, in Cursor

`/intellij-inspect` finds what IntelliJ would underline, and fixes it. It comes with DevFlow, but is not a step of `/story` or `/prove`: it runs only when you type it.

| Type | Checks |
| --- | --- |
| `/intellij-inspect` | everything uncommitted: staged, unstaged and new files |
| `/intellij-inspect @OrderService.java` | the files or folders you name |

It works with IntelliJ open or closed, and finds out by itself which it is:

| IntelliJ is | How it runs | Set up once |
| --- | --- | --- |
| **open**, with the project | Cursor asks it through IntelliJ's MCP server | IntelliJ 2025.2 or later: Settings > AI > MCP Server, enable it, copy the client configuration into `~/.cursor/mcp.json`, restart Cursor. Leave "brave mode" off |
| **closed** | IntelliJ's command line, in the background. Can take several minutes | Open the project once with the right JDK. Then Settings > Editor > Inspections, copy the profile to the project, Apply |

The two can differ a little: some inspections run only from the command line or with Code > Inspect Code.

For uncommitted files it fixes problems on the lines you changed, and only counts the older ones. If it could not run, it says "not run", never "no problems".

It is new: the command line was tested with a stand-in for IntelliJ, and the MCP way not yet at all.

## Start

```bash
./install.sh
```

Restart Cursor, open a service, type `/setup-repo`. More: [INSTALL.md](INSTALL.md). To test it on your own machine: [evals/CURSOR_PROMPT.md](evals/CURSOR_PROMPT.md).

## Good to know

- **It cannot prove that every edge case is covered.** Nothing can. It shows every gap and assumption, so you decide.
- **It never** commits, pushes, posts, touches production, or weakens a test by itself.
- **Quality tools:** it uses those your build has, and counts only problems your change added. Sonar is optional.
- **Models:** it asks once which model to use, and never switches by itself.

## What is where

| Folder | Holds |
| --- | --- |
| `skills/` | the commands, and `_shared/` with the Java notes they read |
| `commands/` | `/intellij-inspect`. Its script is in `skills/_shared/scripts/` |
| `agents/` | the four helpers: planner, builder, checker, reviewer |
| `examples/shop/` | three small services and a library to try it on |
| `evals/` | the test for real Cursor |
| `tests/` | checks of this repo: `make test` |
| `original/`, `examples/billing-dry-run/`, `MATURITY.md` | history from version 1 |
