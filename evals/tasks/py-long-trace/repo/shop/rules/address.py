from shop.errors import OrderRejected


def check(order):
    if not order.address.strip():
        raise OrderRejected("배송 주소가 비어 있습니다")
