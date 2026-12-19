---
name: plan-work
description: Use before changing code when you will change three or more files or the request is vague, to make a plan first
---

# Make a plan

Decide first what "finished" means, which files will change, and how you will check the result.

1. Restate the request in one sentence.
2. Write the completion criteria as statements you can check. Not "it works well" but "an empty file produces the error message".
3. Read the related files and list the files you will change. Do not list a file you have not read.
4. Write the fixed facts at the top of the plan, word for word: file paths, function and setting names, numbers, error messages, and decisions the user made. Do not summarize or reword them.
5. Look for places where the request can be read in more than one way. If the answer changes the result, ask. If it does not, write it down as an assumption.
6. If there are two or more candidates and the request cannot tell them apart, do not pick one. Ask. If there is nobody to ask, find evidence in the code, pick, and write that evidence under assumptions.
7. Check once whether a simpler way exists. If an existing function does the job, do not write a new one.
8. Write a list of `step → how to check it`. If it goes past seven steps, split the work.

Once the plan is written, start the first step right away. Follow the `build-step` skill for the implementation. If there are more than five steps, write the plan into the notes file from the `keep-notes` skill.

## Never do
- Do not put features nobody asked for into the plan.
- Do not ask the user what you can learn by reading the code.
- Do not trust your memory for fixed facts. Look at the values you wrote down.

## Example

### Example 1: assuming and continuing is fine

Request: "I want to download the order list so I can open it in Excel"

- Fixed facts: the page is `order_list` in `orders/views.py`; the search filters are `status` and `date_from`
- Restated: download the orders currently shown on the order list page as a CSV file.
- Completion criteria: the file opens in Excel with Korean text intact and shows the same orders as the page.
- Files to change: `orders/views.py`, `orders/urls.py`, `tests/test_orders.py`
- Assumption: the filters applied on the page also apply to the file. Leaving them out would make the file differ from the page, which breaks the completion criteria, so I decided without asking.
- Steps
  1. Function that builds the CSV → a test comparing the output for two orders
  2. Download URL → a test checking the response type and file name
  3. Final check → the `full` check from AGENTS.md

### Example 2: you have to ask

Request: "The date display function handles weekends wrong. Fix it"

- Fixed facts: `format_day` in `utils/date.py` and `format_day` in `common/dates.py`. Both are used by several pages.
- Both functions deal with weekends, and the request does not say which page. Picking one could fix the wrong one.
- Question: "`format_day` exists in both `utils/date.py` and `common/dates.py`. On which page did you see the problem?"
- If there is nobody to ask: pick the one that a failing test or an error log points to, and write it under assumptions, for example "Evidence: the failure in `tests/test_report.py` goes through `common/dates.py`".
