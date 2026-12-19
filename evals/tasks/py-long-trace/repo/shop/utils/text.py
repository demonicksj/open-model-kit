def shorten(text, limit=20):
    """긴 글을 limit자로 줄이고 끝에 …를 붙인다."""
    return text if len(text) <= limit else text[:limit - 1] + "…"
