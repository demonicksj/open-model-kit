---
name: build-html-page
description: Use when the user asks for something made in HTML, such as a one-page report, a comparison table, a landing page draft, a screen mockup, or a simple chart page
---

# Build an HTML page

Make one file that opens anywhere, with the structure settled before the styling.

1. Decide what the page is for: a document to read, a screen mockup, or a page to present. If the request does not say, write your assumption in one line.
2. Open `examples/page.html`. Copy its `<style>` block unchanged and build the body from the classes in it. Add a CSS rule only when no class fits. If the sample has no `<style>` block, follow its fonts, colors, and spacing. If the user asked for a different look, follow the user.
3. Write the structure first: the title, the sections, and what goes in each. Add the styling after that.
4. Make it one file. Put the CSS in a `<style>` block and any script in a `<script>` block inside the file.
5. No external addresses that the page loads: no CDN, no web fonts, no remote images, no remote scripts. A link the reader clicks to visit another site is fine.
6. Use fonts that are already on the PC: `font-family: "Malgun Gothic", "Apple SD Gothic Neo", sans-serif`. Draw charts and shapes with SVG or CSS.
7. Start with `<!doctype html>`, `<html lang="ko">`, `<meta charset="utf-8">`, and a `<title>`.
8. The content follows the same rules as any answer: facts come from sources, and a number with no source is written as `[확인 필요]`.
9. If you can write files, save the page as `outputs/<name>.html`. Then run `{{PYTHON}} tools/check_html.py outputs/<name>.html`. If it fails, read the message, fix that place, and run it again.
10. If you cannot run commands, give the user that command to run. If you cannot write files, put the whole page in one code block.
11. When asked to change the page, change only the part that was asked. Do not rewrite the whole file.

## Never do
- Do not load a library to draw a chart or lay out the page.
- Do not put placeholder text such as "Lorem ipsum" in a page you hand over. Use the real content or `[확인 필요]`.
- Do not make up numbers so that a chart looks complete.
- Do not send anything from the page to another address (forms, tracking, analytics).
- Do not say the page is finished when the check failed.
- Do not copy the text and numbers of the example page. Its `<style>` block is there to be copied.

## Output format

```
[만든 파일]
outputs/<이름>.html

[검사 결과]
통과 또는 실패. 실패했으면 남은 문제를 그대로 적는다.
돌리지 못했으면 사용자가 돌릴 명령을 적는다.

[가정한 것]
- 용도나 구성에서 요청에 없어 정한 것

[확인이 필요한 것]
- 페이지에 [확인 필요]로 남긴 값
```

해당하는 내용이 없는 칸은 쓰지 않는다.
