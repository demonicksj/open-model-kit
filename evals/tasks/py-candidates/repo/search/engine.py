from search.text import normalize


def find(products, query):
    """이름에 검색어가 들어 있는 상품을 id순으로 돌려준다."""
    wanted = normalize(query)
    if not wanted:
        return []
    return sorted((p for p in products if wanted in normalize(p["name"])), key=lambda p: p["id"])
