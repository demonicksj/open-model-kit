from formats import format_won


def build_report(title, rows):
    """보고서 글을 만든다. rows는 (이름, 금액)의 목록이다."""
    lines = [f"# {title}", ""]
    lines += [f"- {name}: {format_won(amount)}" for name, amount in rows]
    lines.append(f"합계: {format_won(sum(amount for _, amount in rows))}")
    return "\n".join(lines)
