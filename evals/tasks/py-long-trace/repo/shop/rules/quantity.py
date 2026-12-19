from shop.errors import OrderRejected

LIMIT = 50


def check(order):
    if order.quantity < 1:
        raise OrderRejected("수량은 1 이상이어야 합니다")
    if order.quantity > LIMIT:
        raise OrderRejected(f"한 번에 {LIMIT}개까지 주문할 수 있습니다")
