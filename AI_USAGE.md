# AI usage

Keep all three headings exactly as they are. If this file is missing or any heading is
missing, the grader stops and gives 0 ("AI_USAGE.md missing or incomplete"). The content
is not scored, but your Track Mentor reads it and the W8 defence can ask about it.

## Tools

- Claude, for the first draft of the tests; I ran and reviewed them.

## What AI got wrong

-Its first run of the suite stopped with 2 collection errors in the contract tests, because it used an old environment without `jsonschema`

- The mutants it tested against were its own guesses from the task description, not DSC's real ones, so the grader result is the real check.

## In my own words

<!-- Answer without AI, one or two sentences each. -->

1. Pick one mutant your first draft of tests did not kill. Why not, and what did you add?
   M13 (approval does not credit the destination). A test that only checks that approve returns 200 and "approved" still passes, because the broken code returns the same response.
   I added a test that reads the destination branch's stock after approving and checks it went up by the quantity.

2. Why is a test that only asserts `status_code == 409` weaker than one that asserts the problem `type`?
   Two different errors use 409: not-pending and below-reserve. A test that only checks 409 can't tell them apart, so if the code returned the wrong one, the test would still pass.
