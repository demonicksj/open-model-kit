def find(customers, text):
    """이름이나 전화번호에 text가 들어 있는 고객을 돌려준다."""
    return [c for c in customers if text in c["name"] or text in c["tel"]]
