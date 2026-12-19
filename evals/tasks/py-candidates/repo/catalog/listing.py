from catalog.text import normalize


def display_name(product):
    return normalize(product["name"])


def listing(products):
    """화면에 보여 줄 이름을 id순으로 돌려준다."""
    return [display_name(p) for p in sorted(products, key=lambda p: p["id"])]
