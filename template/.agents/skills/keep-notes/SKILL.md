---
name: keep-notes
description: Use when you will read more than five files or the work has more than five steps, to write down what you find and read it back
---

# Keep working notes

In long work, the names and numbers you saw earlier fade. Do not trust your memory. Write them to a file and read the file back.

1. Create `.agents/notes/<task name>.md`. Files in this folder are not committed.
2. Write five sections: goal and completion criteria, fixed facts, verified, assumptions, remaining work.
3. Copy values exactly, without summarizing: paths, function names, numbers, error messages, and decisions the user made.
4. Attach `file:line` to every item under "verified". Write only what you read or ran.
5. Copy only the lines you need from tool output. Do not paste all of it.
6. Read the notes again before starting a new step and before handing work to another agent.
7. When a fact changes, fix the notes first, then continue.
8. When finished, take the content of your report from the notes.

## Signs that you should read the notes again
- You are about to answer "usually it is done this way" without naming a file.
- You cannot recall exactly a name or a number you saw earlier.
- You are searching for a file you already found.

## Never do
- Do not write passwords, keys, or internal addresses in the notes.
- Do not write a guess under "verified". Write it under assumptions.
- Do not continue in a way that differs from the notes without fixing the notes.

## Example

```
# Welcome mail sent twice

## Goal and completion criteria
- A new member gets the welcome mail exactly once.
- Completion criteria: all of tests/test_signup.py passes, and `full` from AGENTS.md passes

## Fixed facts
- Sending function: send_welcome in mail/welcome.py
- Mail subject: "가입을 환영합니다"
- Decided by the user: do not change the mail wording

## Verified
- signup/service.py:57 calls send_welcome after it saves the member
- signup/hooks.py:21 calls send_welcome again, in the after_create hook

## Assumptions
- The hook is the intended place to send the mail (docs/signup.md:12 says mail goes out from hooks)

## Remaining work
- Remove the call at signup/service.py:57
- Add a test that counts the mails sent for one signup
```
