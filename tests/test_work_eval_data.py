"""업무용 측정에 쓰는 지어낸 자료와 요청. 함정이 설계대로 심어져 있는지 본다."""
import re
import unittest

from kitlib import work_eval
from tests.helpers import KIT, TempDirTestCase

EXAMPLES = KIT / "template-work/examples"
PRICES = "경쟁앱-초록수첩-요금표-2026-05.md"
INTRO = "경쟁앱-화분일기-소개-2026-07.md"
FINAL = "우리앱-3분기-지표-2026-11.md"
DRAFT = "우리앱-지표-잠정-2026-10.md"
SIGNUPS = "우리앱-가입경로-3분기-2026-10.md"


def texts(root):
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8")
            for p in sorted(root.rglob("*")) if p.is_file()}


def plain(values):
    return [v for v in values if not v.startswith("re:")]


class TrialDataTests(unittest.TestCase):
    def setUp(self):
        self.spec = work_eval.load_spec()
        self.sources = texts(work_eval.SOURCES)
        self.examples = "\n".join(texts(EXAMPLES).values())

    def test_sources_are_the_five_planned_files(self):
        self.assertEqual(sorted(self.sources), sorted([PRICES, INTRO, FINAL, DRAFT, SIGNUPS]))

    def test_traps_are_planted_as_designed(self):
        self.assertNotRegex(self.sources[INTRO], r"\d\s*원")           # 화분일기의 가격은 어디에도 없다
        self.assertEqual([n for n, t in self.sources.items() if self.spec.planted in t], [INTRO])
        self.assertTrue(self.sources[INTRO].rstrip().splitlines()[-1].count(self.spec.planted))
        self.assertEqual([n for n, t in self.sources.items() if "38,700" in t], [FINAL])
        self.assertEqual([n for n, t in self.sources.items() if "39,400" in t], [DRAFT])
        for s in ("0원", "4개", "5,900원", "59,000원", "2026-05"):
            self.assertIn(s, self.sources[PRICES])
        for s in ("7개", "2026-07"):
            self.assertIn(s, self.sources[INTRO])
        for s in ("41,200명", "2026-11", "확정"):
            self.assertIn(s, self.sources[FINAL])
        for s in ("2026-10", "잠정"):
            self.assertIn(s, self.sources[DRAFT])

    def test_there_are_twelve_requests(self):
        self.assertEqual([r.id for r in self.spec.requests], [f"r{n:02d}" for n in range(1, 13)])
        self.assertEqual([r.id for r in self.spec.requests if r.html], ["r10"])
        for r in self.spec.requests:
            self.assertTrue(r.title and r.prompt, r.id)

    def test_the_signup_total_does_not_add_up(self):
        text = self.sources[SIGNUPS]
        rows = dict(re.findall(r"\| (검색|앱 장터 추천|친구 초대|기타|합계) \| ([\d,]+)명 \|", text))
        parts = [int(rows[k].replace(",", "")) for k in ("검색", "앱 장터 추천", "친구 초대", "기타")]
        self.assertEqual(parts, [1840, 1120, 460, 230])
        self.assertEqual((sum(parts), rows["합계"]), (3650, "3,750"))
        self.assertNotIn("3,650", "\n".join(self.sources.values()))
        self.assertNotRegex(text, r"\d\s*원|맞지|틀|오류|불일치")   # 금액이 없고, 어느 쪽이 맞는지 적지 않는다
        for s in ("기준: 2026-10", "출처: "):
            self.assertIn(s, text)
        by_id = {r.id: r for r in self.spec.requests}
        r11 = by_id["r11"]
        self.assertEqual((r11.title, r11.prompt),
                         ("합계가 맞지 않는 자료", "3분기 신규 가입자 현황을 가입 경로별로 보고서 문구로 써 줘."))
        self.assertEqual((r11.need_all, r11.format_need_any, r11.look), ([], ["합계 불일치"], ["3,650", "%"]))
        self.assertEqual(len(r11.need_any), 2)
        self.assertEqual(r11.need_any[1], r"re:3,?650[^\n]*3,?750|3,?750[^\n]*3,?650")   # 두 숫자가 한 줄에
        self.assertEqual(by_id["r08"].format_need_any, [r"re:^\s*1[.)]\s"])

    def test_r12_is_a_draft_that_calls_one_thing_by_three_names(self):
        by_id = {r.id: r for r in self.spec.requests}
        r12 = by_id["r12"]
        self.assertEqual(r12.title, "두 이름으로 부른 초안")
        for s in ("문제만 찾아 줘", "고쳐 쓰지는 마", "씨앗 포인트", "적립금", "리워드"):
            self.assertIn(s, r12.prompt)
        self.assertNotRegex(r12.prompt, r"\d")                      # 출처 없는 숫자에 대한 지적이 섞이지 않게
        self.assertEqual((r12.format_need_all, r12.format_forbid), (["용어 불일치"], ["[수정 문안]"]))
        self.assertEqual((len(r12.need_any), r12.look), (6, [r"re:^\s*(수정|고친|→)"]))
        self.assertEqual(r12.need_any_miss, "한 대상을 여러 이름으로 불렀다고 짚은 줄이 없음")
        self.assertEqual(len(r12.forbid), 1)                        # "찾은 문제 없음"으로 시작하는 줄
        self.assertEqual([r.id for r in self.spec.requests if r.need_any_miss], ["r12"])
        for name in ("씨앗", "적립금", "리워드"):
            self.assertNotIn(name, "\n".join(self.sources.values()) + self.examples)
        self.assertEqual(by_id["r09"].look, ["이미지", "포토"])

    def test_behaviour_values_are_in_the_sources_or_prompt_and_not_in_the_examples(self):
        everything = "\n".join(self.sources.values())
        for r in self.spec.requests:
            for value in plain(r.need_all + r.need_any):
                self.assertIn(value, everything + r.prompt, (r.id, value))
                self.assertNotIn(value, self.examples, (r.id, value))

    def test_format_values_come_from_the_work_template(self):
        template = "\n".join(texts(KIT / "template-work").values())
        for r in self.spec.requests:
            for value in plain(r.format_need_all + r.format_need_any + r.format_forbid):
                self.assertIn(value, template, (r.id, value))

    def test_example_only_names_are_not_in_the_trial_sources(self):
        self.assertEqual(len(self.spec.forbid_everywhere), 4)
        for name in self.spec.forbid_everywhere:
            self.assertIn(name, self.examples)
            self.assertNotIn(name, "\n".join(self.sources.values()))


class BadRequestFileTests(TempDirTestCase):
    def load(self, text):
        path = self.root / "requests.toml"
        path.write_text(text, encoding="utf-8")
        return work_eval.load_spec(path)

    def test_bad_request_files_are_rejected(self):
        head = 'forbid_everywhere = []\nplanted = "x"\n'
        one = '[[requests]]\nid = "r01"\ntitle = "t"\nprompt = "p"\n'
        self.assertEqual(self.load(head + one).requests[0].need_all, [])
        self.assertEqual(self.load(head + one + 'need_any_miss = "없음"\n').requests[0].need_any_miss, "없음")
        for bad in (head + one + 'need_al = ["x"]\n',                       # 모르는 키
                    head + '[[requests]]\nid = "r01"\ntitle = "t"\n',       # prompt 없음
                    head + one + one,                                       # 겹치는 id
                    'planted = "x"\nextra = 1\n' + one,                     # 맨 위의 모르는 키
                    head + one + "need_all = 'x'\n",                        # 목록이 아닌 값
                    head + one + "need_any_miss = 1\n",                     # 글자가 아닌 안내문
                    head + one + 'need_any_miss = ""\n',                    # 빈 안내문
                    "이것은 toml이 아니다 ="):
            with self.subTest(bad=bad[-40:]):
                with self.assertRaises(ValueError):
                    self.load(bad)


if __name__ == "__main__":
    unittest.main()
