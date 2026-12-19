from shop import storage
from shop.utils.dates import format_date
from shop.utils.money import won


def daily_total(date):
    return sum(o.amount for o in storage.all_orders() if o.date == date)


def daily_line(date):
    return f"{format_date(date)} 매출 {won(daily_total(date))}"
