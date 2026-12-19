class OrderRejected(Exception):
    """주문을 받을 수 없을 때 올린다. reason에 이유가 들어 있다."""

    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason
