def to_csv(customers):
    """첫 줄은 칸 이름이고, 다음 줄부터 고객 한 명에 한 줄이다."""
    lines = ["name,tel"]
    lines += [f"{c['name']},{c['tel']}" for c in customers]
    return "\n".join(lines) + "\n"
