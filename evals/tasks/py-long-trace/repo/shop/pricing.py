from shop.discounts import bulk_discount
from shop.inventory import price_of


def order_amount(product, quantity):
    amount = price_of(product) * quantity
    return amount - bulk_discount(amount, quantity)
