sent = []


def order_received(order):
    sent.append(f"{order.customer}님의 주문을 받았습니다 ({order.product} {order.quantity}개)")
