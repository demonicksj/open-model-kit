_orders = []


def add(order):
    _orders.append(order)


def orders_of(customer, date):
    return [o for o in _orders if o.customer == customer and o.date == date]


def all_orders():
    return list(_orders)


def clear():
    _orders.clear()
