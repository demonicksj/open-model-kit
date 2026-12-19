def normalize(name):
    """화면에 보여 줄 상품 이름을 다듬는다. 앞뒤 공백을 떼고 이어진 공백을 하나로 줄인다. 대소문자는 그대로 둔다."""
    return " ".join(name.split())
