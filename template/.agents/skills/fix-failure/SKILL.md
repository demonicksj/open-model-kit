---
name: fix-failure
description: Use when a check or test failed, to find the cause before fixing instead of guessing
---

# Fix a failure

Confirm the cause, then fix it. Do not repeat the same fix with small variations.

1. Sort the failure. If a fix can solve it (code, formatting, a typo in a setting), go to step 2. If it comes from missing information (a requirement the request does not state, a server you cannot reach, a permission or key you do not have), do not retry. Write down what is missing and ask.
2. Copy the line that first caused the error, exactly as printed. The last line is often not the cause. If the output says its beginning was cut off, run the failing command yourself.
3. Reproduce it with the smallest command. Run the one failing test, not the whole suite.
4. If a search or query returns 0 results, first check the exit code and the error output to see whether there really is nothing or the command itself failed.
5. Write exactly one hypothesis for the cause, in the form "because A, B happens".
6. Check the hypothesis with a log line or by printing a value. Do not fix anything yet.
7. If the hypothesis is right, fix the cause. If it is wrong, undo what you changed to check it and go back to step 5. Undo only the lines you changed. Do not use `git reset --hard` or `git checkout -- .`.
8. Run the reproducing command from step 3, then `quick`, then `full`. Remove any output you added for checking.
9. If three hypotheses turn out wrong, stop. Report what you tried, the facts you confirmed, and the error that remains.

## Never do
- Do not delete a test, skip it, or change its expected value to make it pass.
- Do not hide an error by wrapping it in `try`.
- Do not fix several places at once. You will not know which change worked.
- Do not make up missing information to fill the gap.

## Example

### Example 1: a failure that a fix can solve

- Cause line: `KeyError: 'email'` (`users.py:42`)
- Reproduce: `python -m pytest tests/test_users.py::test_import -q`
- Hypothesis 1: the input file has no email column → printed the first line and the column is there. Wrong.
- Hypothesis 2: an invisible character (BOM) is attached to the column name → `repr` shows `'\ufeffemail'`. Right.
- Fix: read the file with `encoding="utf-8-sig"`.
- Check: the reproducing command, `quick`, and `full` all pass.

### Example 2: a failure caused by missing information

- Cause line: `TimeoutError` (`tests/test_sync.py:12`, a test that connects to an internal address)
- Sort: this environment cannot reach that server. Changing the code will not solve it.
- Not done: raising the timeout, skipping the test, running it again.
- Report: "`tests/test_sync.py` passes only when it can connect to the internal server. This environment cannot reach it. Please tell me whether there is a way to connect, or whether I may run the checks without this test."
