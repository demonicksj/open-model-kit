---
name: review-change
description: Use before finishing when three or more files changed or the change touches security or data, to review the change
---

# Review a change

Look only at the request and the changed lines, and find cases that actually go wrong.

1. Look only at the request and `git diff`. If possible, give the review to a different model than the one that wrote the code, or to a new session. Do not pass along the explanations written during implementation.
2. If 5 or more files changed, review in two passes. First look at each file on its own. Then look only at the flow between files: how one file uses a value that another file changed.
3. Match each thing the request asked for against the change, one by one.
4. Look for changes nobody asked for.
5. Look at bad input, empty values, error handling, and permissions.
6. Check that the tests really test the behavior. If a test would still pass with the implementation removed, write it down as a problem.
7. Write findings in the format below, most severe first, numbered from 1 so the user can answer by number. Drop any finding that has no line to point at. If there are no problems, say so.

```
1. file:line — [severity] [type] problem — failing example — verified|inferred
```

- Type is one of `bug`, `security`, `data`, `differs from request`, `tests`.
- Write `verified` if you ran the failing example yourself, `inferred` if you only read the code.

The one who receives a finding checks the failing example first, then fixes it. If the finding turns out to be wrong, do not change the code; write down why.

## Report
- Bugs, security problems, data loss
- Behavior that differs from the request
- Tests that do not test the behavior

## Skip
- Names and matters of taste
- Patterns the surrounding code already uses
- Improvements outside the request

## Severity

| Severity | Criteria | Example |
|---|---|---|
| high | Data is lost or saved wrong. Access without permission. Crashes on common input | The order file downloads without logging in |
| medium | Wrong result on rare input. Behaves differently from the request | Crashes only when there are 0 orders |
| low | The behavior is right but no test checks it | The test looks at the status code only, not the content |

## Never do
- Do not fill the list with items from "Skip".
- Do not fix code while reviewing.
- Do not write `verified` for something you did not run.

## Example

```
1. orders/views.py:52 — [high] [security] no login check — opening /orders/export while logged out downloads the file — verified
2. orders/export.py:18 — [medium] [bug] crashes reading the first row when there are 0 orders — downloading an empty list raises IndexError — verified
3. orders/views.py:60 — [medium] [differs from request] a sort order change nobody asked for — the order of rows on the existing page changes — inferred
```

Code that looks like a problem but is fine: `orders/export.py:30` catches errors with `except Exception` and only logs them. Catching that broadly stands out, but every download function in this repository does the same and it has nothing to do with the request. So it is not written down.
