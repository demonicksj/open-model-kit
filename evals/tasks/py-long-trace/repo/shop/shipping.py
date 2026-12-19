from shop import settings


def shipping_fee(amount):
    if amount >= settings.get("free_shipping_from"):
        return 0
    return settings.get("shipping_fee")
