import datetime

from shop import service
from shop.errors import OrderRejected


def place_order(customer, product, quantity, address, date=None):
    """주문을 넣는다.

    받으면 {"ok": True, "amount": 금액, "shipping": 배송비}를,
    받지 못하면 {"ok": False, "reason": 이유}를 돌려준다.
    """
    try:
        order = service.create_order(customer, product, quantity, address, date or datetime.date.today())
    except OrderRejected as e:
        return {"ok": False, "reason": e.reason}
    return {"ok": True, "amount": order.amount, "shipping": order.shipping}
