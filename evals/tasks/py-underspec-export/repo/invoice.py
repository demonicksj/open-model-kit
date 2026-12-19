from formats import format_date, format_won


def build_invoice(customer, amount, day):
    """청구서 글을 만든다."""
    return "\n".join([f"청구서: {customer}", f"발행일: {format_date(day)}", f"금액: {format_won(amount)}"])
