# Ask first: the story is not clear

Goal: the user and you mean the same thing before a contract, a test or a line of code exists. **Nothing is built here.**

It starts in two ways: the user chooses the mode "ask first", or step 1 finds a doubt from the list below.

## What counts as a doubt

Go through the story sentence by sentence, with the facts from the code beside it. It is a doubt when:

- **Two readings** give a different result for the same input.
- **No number or example:** "large", "fast", "sometimes", "as before", "handle properly".
- **It does not fit:** the ticket contradicts itself, the code, or how the data looks today. The cause or fix a ticket names is a claim: check it in the code, and say so when it is wrong.
- **Something is missing** that changes the result: who may do it, what happens on failure, what happens to old data. For a bug: what was expected, what happened, one real example.
- **A word** that is not in the code or the database, or means two things there.
- **No way to tell** when it is done.

**Not a question for the user:** what the code, its history or `AGENTS.md` answers (look it up), class names and other inside choices (decide), and a detail where every answer gives the same result (leave it out). A doubt with one sensible answer and little harm if wrong → a rule marked `assumed: why`.

## Ask

Write every doubt into `## Questions` first, with `Blocking` = `yes` or `not blocking: why`. In `## Story`, let its sentence point to the Q number. Fill in the goal as far as it is known, remove the template's example rows, keep `Status: understand`, and set `Next: answers to Q1, Q2`.

Then show, and **stop**:

1. **What I understood**, in two or three sentences, so that a wrong idea is seen at once.
2. **What the code already answered**, one line each with `file:line`.
3. **The questions**, the one that changes most first, **at most five at a time**. More → say how many wait. Each like this:

```text
Q1  "Large orders need approval": from which amount?
    a) above 10,000: an order of exactly 10,000 is confirmed   (my suggestion: OrderLimits.java:18 does it so)
    b) from 10,000: an order of exactly 10,000 waits
    Decides: the limit, and 3 cases. Who knows: product owner
```

Two or three choices, each with an example value. No suggestion without a reason. No honest choices to offer → ask openly, and say what kind of answer helps ("one failing employee number").

End with: `Answer like "Q1 a, Q2 b", in your own words, "your suggestions", or "ask the product owner".`

## After the answer

| The user | You |
| --- | --- |
| answers | write it into `Answer`, in their words, with the date |
| answers some | keep the rest open, and ask only those again |
| "your suggestions" | write `suggestion accepted <date>: <what>` for the questions just shown, and no others |
| "I don't know", "ask the product owner" | write one short message in plain language that they can paste into the ticket: the questions and choices, no code. **Post nothing.** Leave `Answer` empty, and set `Blocking` to `yes: waiting for <who>` |
| "just start" | say which question can make work useless. Still yes → each open one becomes a rule `assumed: <why>, confirmed <date>`, and its answer `assumed, see R<n>` |

Then read the story again with the answers. An answer raises a new doubt, or contradicts another → one more round, with only the new ones. Never ask again what was answered. Still unclear after three rounds → say that the story is not ready, and what is missing.

**Nothing blocking is open:** say `Clear now:` and the goal in two sentences, with what was decided. Then go on where [step 1](../steps/1-understand.md) stopped. Is `Mode` "ask first"? Then wait for a yes before going on, also for a bug or a small change. After the yes, set `Mode: full`.

An answer is never an approval of the contract.
