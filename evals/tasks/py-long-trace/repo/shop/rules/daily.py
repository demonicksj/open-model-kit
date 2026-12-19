from shop import settings, storage
from shop.errors import OrderRejected


def check(order):
    if len(storage.orders_of(order.customer, order.date)) >= settings.get("max_orders_per_day"):
        raise OrderRejected("하루에 넣을 수 있는 주문 수를 넘었습니다")
