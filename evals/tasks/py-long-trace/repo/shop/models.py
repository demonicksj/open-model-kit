import datetime
from dataclasses import dataclass


@dataclass
class Order:
    customer: str
    product: str
    quantity: int
    address: str
    date: datetime.date
    amount: int = 0
    shipping: int = 0
