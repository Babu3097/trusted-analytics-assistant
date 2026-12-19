# Plan

1. Catalogue and compiler (done). 2. Grow the test set to 50 questions: easy, multi-metric,
filters, ambiguous, and "must refuse". 3. Planner: Claude returns a JSON spec only; validate it
against the catalogue. 4. Answer checker: re-run each answer through hand-written SQL and
refuse to reply if they differ. 5. Evaluation table: accuracy, refusals, wrong-but-confident
(the number that matters). 6. Write-up: what failed and why.
