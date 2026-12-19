from catalog.listing import display_name, listing
from search.engine import find

PRODUCTS = [
    {"id": 1, "name": "USB 케이블"},
    {"id": 2, "name": "  HDMI   케이블 "},
    {"id": 3, "name": "usb 허브"},
]


def search_page(query):
    """검색 결과 화면에 보여 줄 이름."""
    return [display_name(p) for p in find(PRODUCTS, query)]


def home_page():
    return listing(PRODUCTS)
