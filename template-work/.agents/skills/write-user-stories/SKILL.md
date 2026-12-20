---
name: write-user-stories
description: Use when the user asks to split a feature into user stories or to write acceptance criteria
---

# Write user stories

Split a feature into small stories that each give a user something and can each be checked.

1. Read the feature definition or the request. List the kinds of users and what each one is trying to get done.
2. Open `examples/user-stories.md` and look at the format.
3. Write one story per thing a user can do. Each story is one sentence in the form "As a <role>, I want <action>, so that <reason>", written in Korean.
4. Keep stories independent: one can be built and shipped without another. If two stories only make sense together, merge them.
5. Keep stories small. If a story hides several separate behaviors, split it.
6. Write the acceptance criteria for each story: statements that someone can check by using the product. Cover the normal case, the empty or first-time case, and the case where something goes wrong.
7. Write as many criteria as the story needs, usually three to six. Do not pad the list to reach a number.
8. Use plain words. A person outside the team should understand each line. Call each role and each thing by one name in every story and criterion, and use the name the user or the sources use. If you cannot tell whether two names mean one thing, list it under `확인이 필요한 것`.
9. List the stories in the order a user would meet them. Note anything you assumed.

## Never do
- Do not write a story for a task of the team ("set up the database"). A story is something a user gets.
- Do not write a criterion that cannot be checked ("works well", "is fast"). Say what is seen or measured.
- Do not invent numbers for limits or timings. Write `[확인 필요]`.
- Do not describe how to build it.
- Do not copy the content of the examples. Use them for format only.

## Output format

```
[스토리 1] 짧은 제목
<역할>로서, 나는 <하고 싶은 일>을 하고 싶다. <이유> 때문이다.

완료 조건
1. 확인할 수 있는 문장
2. 처음 쓰거나 비어 있을 때의 동작
3. 잘못됐을 때의 동작

[가정한 것]
- 요청에 없어서 정한 것

[확인이 필요한 것]
- 값이나 정책이 정해지지 않은 것
```

가정이나 확인할 것이 없으면 그 칸은 쓰지 않는다.
