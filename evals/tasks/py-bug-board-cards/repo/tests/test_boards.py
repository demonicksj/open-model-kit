import unittest

from boards import add_card, add_label, count_cards, new_board


class BoardTests(unittest.TestCase):
    def test_new_board_has_its_name_and_three_columns(self):
        board = new_board("집안일")
        self.assertEqual(board["name"], "집안일")
        self.assertEqual(list(board["columns"]), ["할 일", "진행 중", "완료"])

    def test_added_card_is_in_its_column(self):
        board = new_board("집안일")
        before = count_cards(board)
        add_card(board, "할 일", "빨래")
        self.assertIn("빨래", board["columns"]["할 일"])
        self.assertEqual(count_cards(board), before + 1)

    def test_unknown_column_is_an_error(self):
        with self.assertRaises(KeyError):
            add_card(new_board("집안일"), "보류", "빨래")

    def test_same_label_is_added_once(self):
        board = new_board("집안일")
        add_label(board, "주말")
        add_label(board, "주말")
        self.assertEqual(board["labels"].count("주말"), 1)
