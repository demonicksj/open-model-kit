---
name: write-report-lines
description: Use when writing or shortening the wording of a business report, or fixing wording the user gave. Not for a review-only request; use review-draft for that
---

# Write report lines

Turn the facts and intent the user gave into short, exact report wording.

1. Read what the user gave: the text, the facts, and what they asked for. Change only the part the user pointed at. If the reader or the purpose is not stated, assume the most likely one and note it in one line after the wording.
2. Open `examples/report-lines.md` and look at the format and tone. If the user's document already has a style, that style wins.
3. Separate confirmed facts, the user's reading of them, and values that are not confirmed yet.
4. Put the key message first, in one line. Put the grounds, the roles, and the actions under it.
5. One message per line. If a line needs explaining, move the detail to a sub-item and keep only the grounds and the action there.
6. Check each cause-and-effect claim against the grounds. Do not write it stronger or weaker than the grounds allow.
7. Check who does what. Keep the unit that manages or supports apart from the unit that carries out the work. Do not use a word that sounds bigger than the real authority.
8. Tie every action to a criterion, an owner, a decision, or a follow-up. Holding a meeting or making a report is not an action by itself.
9. Compare every number, date, and name with what the user gave you. For a value that is not confirmed, write `00건` or `[확인 필요]` and list it as a question.
10. When a source lists every part of a total and also writes the total, add them up yourself. If the sum differs from the total as written, change no number: keep each as written and list `합계 불일치: <what> (부분의 합 <N>, 적힌 합계 <M>)`. Do the same for shares only when the source lists every part of the whole: if they do not add up to 100, list `합계 불일치: <what> (비율의 합 <N>)`. A partial list (a top three, only the companies compared, a survey that allows several answers) is not a mismatch, and neither is a gap that rounding explains. If they add up, say nothing about it. Do not work out a share or a growth rate from numbers that do not add up.
11. Give the finished wording first. Explain only what the user needs in order to decide.

## Follow the document
- Sentence endings (noun endings or full polite sentences), bullet symbols, and layout follow the existing convention of that document.
- If the text the user gave shows no convention, use the format in `examples/report-lines.md` and say so in one line. Do not stop to ask.
- Keep actual spending apart from the cost of internal staff time. They are different numbers.
- Do not compare two indicators as one benchmark when their definitions differ. Check the formula, the base, and the period first.

## Never do
- Do not fill in a value that is not confirmed.
- Do not claim a direct cause when the grounds only show that two things happened together.
- Do not soften a plain fact. If nothing was done, do not write that preparation was insufficient.
- Do not add content the user did not ask for. Propose a full rewrite only when the need is clear.
- Do not copy the content of the examples. Use them for format and tone only.

## Output format

```
[수정 문안]
□ 핵심 메시지 한 줄
 - 근거 또는 실행 내용
 - 근거 또는 실행 내용

[확인이 필요한 값]
- 00건: 무엇을 어디서 확인해야 하는지
- 합계 불일치: 무엇의 합계인지 (부분의 합 000, 적힌 합계 000)

[바꾼 이유]
- 필요할 때만, 두 줄 이내
```

위계 기호와 문장 끝은 사용자의 문서에 맞춘다. 확인이 필요한 값이 없으면 그 칸은 쓰지 않는다.
