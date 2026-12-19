from shop import settings


def bulk_discount(amount, quantity):
    """많이 사면 깎아 주는 금액."""
    if quantity < settings.get("bulk_discount_from"):
        return 0
    return amount * settings.get("bulk_discount_percent") // 100
