from shop import rules


def validate(order):
    """모든 규칙을 차례로 본다. 처음 어긴 규칙에서 OrderRejected가 올라간다."""
    for rule in rules.ALL:
        rule.check(order)
