"""주문 규칙. 규칙마다 check(order)가 있고, 어기면 OrderRejected를 올린다."""
from shop.rules import address, amount, daily, quantity

ALL = (address, quantity, amount, daily)
