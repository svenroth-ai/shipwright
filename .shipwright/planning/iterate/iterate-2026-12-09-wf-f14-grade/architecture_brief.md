# Architecture Brief: correct statements in the grade skill text and help

## The problem
Several sentences in the grade skill's instruction text, its safety reference, the command help and two code headers say something the code no longer does (for example that all git calls use one runner, that every GitHub call needs a flag, that only a local path can be graded). A reader or the model following the text is told something false.

## What would newly, permanently exist
Nothing. This changes machinery that already exists: wording in existing files, plus one test file that runs each corrected statement against the code.

## Options on the table
- **A:** Correct each sentence and add a test that runs the statement against the code.
- **B:** Correct each sentence only.
- **C:** Do nothing.

## Constraints that are not negotiable
No behaviour of the grader may change.
