def normalize(query):
    """검색어와 상품 이름을 비교하기 좋게 만든다. 앞뒤 공백을 떼고 이어진 공백을 하나로 줄인다."""
    return " ".join(query.split())
