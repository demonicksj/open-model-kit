---
name: define-feature
description: Use when the user asks to define a feature, write a short spec, or turn an idea into requirements
---

# Define a feature

Write down the problem, who has it, and what must be true when it is solved.

1. Restate the request in one sentence. If the user described a solution only, ask yourself what problem it solves and write that down as your reading.
2. Open `examples/feature-definition.md` and look at the format.
3. Write the problem before the solution: who has the problem, in what situation, and what it costs them today. Use what the user and `sources/` say. Mark anything you inferred.
4. Write the goals and the non-goals. A non-goal is something a reader might expect that this feature will not do.
5. List the requirements as statements that can be checked. Give each a priority: must, should, or later.
6. Call each thing (a feature, a screen, a role, a value) by one name in the whole answer. Use the name the user or the sources use. If they use two names for one thing, use the user's name and say so in one line. If you cannot tell whether two names mean one thing, list it as an open question.
7. Say how success will be seen: which behavior or number would show that the problem is solved. Name the measure; leave the target value to the user unless they gave one.
8. List the open questions, numbered from 1: decisions that only the user or another team can make.
9. Keep it to one page. Leave out a section that has nothing to say.

## Never do
- Do not invent target numbers, dates, or user research results. Write `[확인 필요]`.
- Do not describe screens or technical design unless the user asked. This is the what and the why.
- Do not add requirements to make the list look complete.
- Do not present your proposal as a decision. Say which parts are proposals.
- Do not copy the content of the examples. Use them for format only.

## Output format

```
[기능 이름]

[문제]
누가, 어떤 상황에서, 무엇 때문에 불편한지. 지금 어떻게 해결하고 있는지.

[목표]
- 이 기능으로 달라져야 하는 것

[목표가 아닌 것]
- 기대할 수 있지만 이번에는 하지 않는 것

[요구 사항]
| 요구 사항 | 우선순위 |
|---|---|
| 확인할 수 있는 문장 | 필수 / 권장 / 나중 |

[성공을 보는 방법]
- 무엇을 보면 해결됐다고 할 수 있는지. 목표 값은 [확인 필요]

[열린 질문]
1. 결정이 필요한 것과 결정할 사람
```

제안한 부분은 "제안"이라고 표시한다.
