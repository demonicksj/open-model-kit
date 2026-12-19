"""운영 설정. 값은 get()으로 읽는다. 운영자는 override()로 값을 바꾼다."""

DEFAULTS = {
    "max_quantity": 20,           # 한 번에 주문할 수 있는 수량
    "min_amount": 1000,           # 최소 주문 금액(원)
    "max_orders_per_day": 5,      # 고객 한 명이 하루에 넣을 수 있는 주문 수
    "bulk_discount_from": 10,     # 이 수량부터 묶음 할인
    "bulk_discount_percent": 5,
    "free_shipping_from": 30000,  # 이 금액부터 배송비 없음
    "shipping_fee": 3000,
}
_overrides = {}


def get(name):
    """설정값을 돌려준다. override()로 바꾼 값이 있으면 그 값이다."""
    return _overrides.get(name, DEFAULTS[name])


def override(**values):
    """운영 중에 설정값을 바꾼다."""
    for name in values:
        if name not in DEFAULTS:
            raise KeyError(name)
    _overrides.update(values)


def reset():
    """바꾼 값을 모두 처음으로 돌린다."""
    _overrides.clear()
