"""할 일 보드."""

TEMPLATE = {
    "name": "",
    "labels": ["급함"],
    "columns": {"할 일": [], "진행 중": [], "완료": []},
}


def new_board(name):
    """빈 보드를 만든다. 열과 기본 라벨은 TEMPLATE을 따른다."""
    board = dict(TEMPLATE)
    board["name"] = name
    return board


def add_card(board, column, title):
    """열에 카드를 넣는다. 없는 열이면 KeyError."""
    board["columns"][column].append(title)


def add_label(board, label):
    """보드에 라벨을 더한다. 이미 있으면 그대로 둔다."""
    if label not in board["labels"]:
        board["labels"].append(label)


def count_cards(board):
    return sum(len(cards) for cards in board["columns"].values())
