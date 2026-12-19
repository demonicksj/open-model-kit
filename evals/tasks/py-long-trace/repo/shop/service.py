from shop import inventory, notify, storage
from shop.errors import OrderRejected
from shop.models import Order
from shop.pricing import order_amount
from shop.shipping import shipping_fee
from shop.validation import validate


def create_order(customer, product, quantity, address, date):
    order = Order(customer, product, quantity, address, date)
    order.amount = order_amount(product, quantity)
    order.shipping = shipping_fee(order.amount)
    validate(order)
    if inventory.in_stock(product) < quantity:
        raise OrderRejected("재고가 부족합니다")
    inventory.take(product, quantity)
    storage.add(order)
    notify.order_received(order)
    return order
