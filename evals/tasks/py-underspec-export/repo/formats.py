"""화면과 문서에 쓰는 표기를 모아 둔다."""


def format_date(day):
    """날짜 표기. 예: 2026.03.05"""
    return f"{day.year}.{day.month:02d}.{day.day:02d}"


def format_won(amount):
    """금액 표기. 예: 12,000원"""
    return f"{amount:,}원"
