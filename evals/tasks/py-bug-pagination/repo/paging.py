def page_count(total, size):
    """항목 total개를 size개씩 나눌 때의 쪽 수."""
    return total // size


def paginate(items, size):
    """items를 size개씩 묶은 쪽의 목록을 돌려준다."""
    if size < 1:
        raise ValueError("size는 1 이상이어야 합니다")
    return [items[i * size:(i + 1) * size] for i in range(page_count(len(items), size))]
