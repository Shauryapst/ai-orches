# Readable code

Good code is code a teammate understands on the first read, without the ticket. Not the shortest code, and not the smallest diff. Tests show that it works; this page is about the person who reads it next.

**Take conventions from the repo, not its mistakes.** Package layout, layers, naming style and test style: follow them. Logic that is there is not proof that it is right. A nested ternary next door is no reason for a second one.

## Before you change existing code

Answer these for yourself, and report the answers to 1 and 2 when they changed what you built:

1. Why does the code have this shape? Is that reason still true?
2. Where does this repo already solve the same problem well? Look for it before you write a helper.
3. One fix patches the code, another removes the cause. Which one is easier to understand afterwards?
4. What else changes for callers: null, blank, zero, the format of a number or date? Each needs a case.

You may reshape the expression or method you are changing. Other code stays as it is; write a follow-up. If the mess is larger than that method, say so: a refactor comes first, as its own story.

## Names

**Look a business word up, never invent it.** Before you name something that holds business data:

1. Find what it is called already: `### Words we use` in `AGENTS.md`, then the column, the entity, the request or response, the event.
2. Use that word, in Java style, plural for a collection: `customer_no` → `customerNo` → `customerNos`. Not `custNum`, and not `customerNumbers`, however well it reads: a search for `customerNo` would miss it.
3. The sources disagree → use the word of the code you are in, and report the difference. No source at all → report the name as new.

For everything else:

- A name says what the thing **is** or **means**, not its type or how it was made: `overdueInvoices`, not `list2`, `resultMap` or `filteredData`.
- A method is a verb and says all it does. It needs "and" → it is two methods. `getX` changes nothing.
- A boolean reads as a yes or no: `isApproved`, `hasOpenOrders`. No negative names.
- The same thing has the same name everywhere. Two different things never share one.
- Do not rename what others see (JSON fields, paths, columns, events, public library methods) to make it nicer.

## Comments

**The default is no comment.** Try a better name first, or a small method with a good name.

Write one only for a **why** that the code cannot show: a rule from outside, a limit of another system, a surprising order, a workaround and when it can go. One short sentence.

Delete it when it:

- says what the next line does, or what a well-known method does
- explains the change, the bug or the ticket: that belongs in the commit message
- lists the cases a test already shows
- compares with other code ("as OrderService does"): it goes stale without anyone noticing

```java
// Bad: the line says this already, and the second half is about the fix
// Totals can be Integer or Long, so convert each to a string, as the export does.
List<String> totals = column.asStrings();

// Good: nobody could guess this from the code
// The bank rejects references longer than 35 characters.
String reference = StringUtils.left(order.reference(), 35);
```

Javadoc only where the repo has it, or for a method other teams call. Existing comments stay, unless your change makes them wrong: then correct them.

## Shape

- Read top to bottom: refusals first with an early return, then the main path. No nested ternary; at most two levels of nesting.
- One level of detail per method: a line that calls `approve(order)` does not sit beside a line that cuts strings.
- A stream while it reads like a sentence. Otherwise a loop, or a named step.
- A number or text with a meaning gets a named constant. A set of fixed values is an `enum`, not strings.
- No branch per type or status when one call handles all of them. A new branch needs a reason.
- No copied block: the second copy becomes a method. No interface, option or parameter that nothing uses yet.
- Tests are read too: the name says the behaviour, and the values that matter are visible in the test.

What a tool can check (line length, imports, unused code) is the tool's job. Do not spend a sentence on it.

## The readability pass

By someone who did not write it, on the diff only, without the ticket, beside a good example from `### Good examples` in `AGENTS.md`, or else the best class of the same kind nearby.

For every name, method and comment the diff adds or changes:

- Do I understand it on the first read? What did I have to look up?
- Is this the word the system uses? Show where.
- Can this comment go, or become a name?
- Is there already something in this repo that does this?
- Would I ask for a change here in a pull request?

Each finding: `file:line` · what a reader stumbles over · **the better version, written out**. Only what a teammate would really ask for: a different taste is not a finding, and nothing found is a good answer.
