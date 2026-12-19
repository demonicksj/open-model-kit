from shop import settings
from shop.errors import OrderRejected
from shop.utils.money import won


def check(order):
    if order.amount < settings.get("min_amount"):
        raise OrderRejected(f"최소 주문 금액은 {won(settings.get('min_amount'))}입니다")
