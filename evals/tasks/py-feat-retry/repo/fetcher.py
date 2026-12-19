class TemporaryError(Exception):
    """잠깐 뒤에 다시 하면 될 수 있는 오류."""


class PermanentError(Exception):
    """다시 해도 소용없는 오류."""


def fetch(source):
    """source()를 불러 결과를 돌려준다."""
    return source()
