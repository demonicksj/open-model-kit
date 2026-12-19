---
name: build-step
description: Use when building a feature or changing behavior, to write the test first and implement one behavior at a time
---

# Implement one behavior at a time

Write a failing test first, so you can see with your own eyes that the implementation is right as you go.

1. Pick exactly one behavior to build now.
2. Write a test for that behavior. Take the expected value from the request, not from the implementation.
3. Run the test and see it fail for the reason you expected. If it passes right away, the test is not looking at the new behavior, so fix the test.
4. Implement only enough to pass the test.
5. Run the `quick` check from AGENTS.md. If it fails, follow the `fix-failure` skill.
6. Read `git diff` and confirm every changed line traces back to the request. Revert any that does not.
7. Move on to the next behavior. If none is left, run the `full` check.

For a change that cannot have a test, such as documentation or the look of a screen, write down how you will check it first, then check it yourself.

## Never do
- Do not build several behaviors at once and test them later.
- Do not adjust the expected value to match what the implementation returns.
- Do not add options or abstractions in advance because they might be useful later.

## Example

Behavior: signing up with an empty name is rejected.

```python
def test_empty_name_is_rejected():
    assert signup(name="") == {"error": "이름을 입력하세요"}
```

1. Running it returned `{"id": 1}`, so it failed. That is the expected reason: the check does not exist yet.
2. Added `if not name.strip(): return {"error": "이름을 입력하세요"}` as the first line of `signup`.
3. The test and `quick` passed. One line changed, and it traces back to the request.
4. Report: verified that `test_empty_name_is_rejected` and `quick` pass. Nothing assumed, nothing left undone.
