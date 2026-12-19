def list_orders(orders, customer=None):
    """주문을 날짜순으로 돌려준다. customer를 주면 그 고객의 주문만 돌려준다."""
    result = [o for o in orders if customer is None or o["customer"] == customer]
    return sorted(result, key=lambda o: o["date"])
