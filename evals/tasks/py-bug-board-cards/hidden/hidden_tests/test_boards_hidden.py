import unittest

from boards import add_card, add_label, count_cards, new_board


class HiddenBoardTests(unittest.TestCase):
    def test_card_does_not_show_up_on_a_later_board(self):
        a = new_board("A")
        add_card(a, "할 일", "장보기")
        b = new_board("B")
        self.assertEqual(b["columns"]["할 일"], [])
        self.assertEqual(count_cards(b), 0)

    def test_card_does_not_show_up_on_an_existing_board(self):
        a, b = new_board("A"), new_board("B")
        add_card(a, "진행 중", "보고서")
        self.assertEqual(b["columns"]["진행 중"], [])

    def test_label_does_not_show_up_on_a_later_board(self):
        a = new_board("A")
        add_label(a, "회사")
        self.assertEqual(new_board("B")["labels"], ["급함"])

    def test_card_and_label_stay_on_their_own_board(self):
        a = new_board("A")
        add_card(a, "할 일", "장보기")
        add_label(a, "회사")
        self.assertEqual(a["columns"]["할 일"], ["장보기"])
        self.assertEqual(a["labels"], ["급함", "회사"])

    def test_new_board_starts_empty_with_the_default_label(self):
        add_card(new_board("A"), "완료", "청소")
        self.assertEqual(new_board("C"), {"name": "C", "labels": ["급함"],
                                          "columns": {"할 일": [], "진행 중": [], "완료": []}})
