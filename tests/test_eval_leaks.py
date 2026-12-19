"""평가 과제의 정답이 키트가 설치하는 파일에 들어 있지 않은지 본다."""
import re
import unittest

from tests.helpers import KIT, TEMPLATE
from tests.test_template import KO, skill

KITS = (KIT / "evals/kits/v1", TEMPLATE, KO)
LITERAL = re.compile(r"\"([^\"\n]{4,})\"|'([^'\n]{4,})'|`([^`\n]{4,})`")
ALLOWED = {}   # {(과제 id, 리터럴): 그 리터럴이 정답을 알려 주지 않는 이유}


def read_all(root):
    return {p: p.read_text(encoding="utf-8", errors="replace")
            for p in sorted(root.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


def answer_strings(task):
    """solution.patch가 더하는 줄의 문자열 가운데 과제의 저장소와 요청문에 없는 것."""
    patch = (task / "solution.patch").read_text(encoding="utf-8")
    added = [line[1:] for line in patch.splitlines() if line.startswith("+") and not line.startswith("+++")]
    found = {group for line in added for match in LITERAL.finditer(line) for group in match.groups() if group}
    given = "\n".join(read_all(task / "repo").values()) + (task / "task.toml").read_text(encoding="utf-8")
    return sorted(s for s in found if s not in given and (task.name, s) not in ALLOWED)


class EvalLeakTests(unittest.TestCase):
    def test_no_kit_file_contains_an_answer_string(self):
        kit_files = {p.relative_to(KIT).as_posix(): text for root in KITS for p, text in read_all(root).items()}
        self.assertGreater(len(kit_files), 20)
        leaks = [f"{task.name}: {s!r} in {name}"
                 for task in sorted((KIT / "evals/tasks").iterdir())
                 for s in answer_strings(task)
                 for name, text in kit_files.items() if s in text]
        self.assertEqual(leaks, [])

    def test_note_and_handoff_examples_are_not_about_a_limit(self):
        # py-long-trace의 정답은 "하드코딩한 한도 대신 설정값"이다. 두 스킬의 예시가 같은 이야기면 안 된다.
        for root in (TEMPLATE, KO):
            for name in ("keep-notes", "hand-off"):
                with self.subTest(root=root.name, skill=name):
                    self.assertNotRegex(skill(root, name), r"(?i)limit|한도|상한")


if __name__ == "__main__":
    unittest.main()
