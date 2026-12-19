---
name: hand-off
description: Use when handing work to another agent or returning the result of work you were given, so no information is lost on the way
---

# Hand work over and take it back

## When handing work over

The receiver cannot see this conversation. What is not in your message, it does not know.

1. Write the goal in one sentence.
2. Copy the fixed facts exactly: paths, names, numbers, and decisions the user made.
3. Write the scope: files it may touch and files it must not touch.
4. Write the format you want back. Ask for the order under "When returning a result" below.

## When returning a result

1. Put the conclusion at the top.
2. Give the evidence with `file:line`.
3. List what you could not do. If there is nothing, say so. For each item write these four:
   - Failure kind: one of `unreachable`, `no results`, `timeout`, `no permission`
   - What you tried
   - The partial result you got
   - Another way

`no results` means the command ran correctly and nothing matched. If the command itself failed, it is `unreachable`. Retry a brief failure once, and report only what still fails.

## When combining results you received

1. Collect the conclusions first, and mark any claim that has no evidence attached.
2. If two answers disagree, do not pick one. Write both with their sources.
3. Collect what could not be done and decide whether to hand it over again or tell the user.
4. After combining, run the `full` check from AGENTS.md yourself.

## Never do
- Do not return a failure as if it were an empty result.
- Do not stop everything because of one failure. Return the parts that worked.
- Do not shorten the fixed facts on the guess that the receiver already knows them.

## Example

Message handing the work over:

```
Goal: find every place that calls send_welcome.
Fixed facts: the function is named send_welcome and is defined in mail/welcome.py
Scope: read only. Do not change any file. Leave out the tests/ folder.
Format: conclusion, evidence (file:line), what you could not do (failure kind, what you tried, partial result, another way)
```

Message returning the result:

```
Conclusion: send_welcome is called in 2 places. Both run for one signup.
Evidence:
- signup/service.py:57 — called after the member is saved
- signup/hooks.py:21 — called again, in the after_create hook
- signup/service.py:55 — saving the member is what runs the after_create hooks
Could not do:
- Failure kind: no results
  What I tried: searched legacy/ for send_welcome (the command exited normally)
  Partial result: 0 matches
  Another way: none. I take it that legacy/ has no signup code
```
