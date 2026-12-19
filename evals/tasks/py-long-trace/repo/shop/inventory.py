from shop.errors import OrderRejected

REORDER_LEVEL = 50   # 재고가 이보다 적으면 발주한다
PRICES = {"pen": 1200, "note": 2500, "bag": 18000}
_stock = {"pen": 5000, "note": 3000, "bag": 400}


def price_of(product):
    if product not in PRICES:
        raise OrderRejected(f"없는 상품입니다: {product}")
    return PRICES[product]


def in_stock(product):
    return _stock.get(product, 0)


def take(product, quantity):
    _stock[product] -= quantity


def needs_reorder(product):
    return in_stock(product) < REORDER_LEVEL
