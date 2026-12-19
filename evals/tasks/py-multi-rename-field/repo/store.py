import json

from models import make_customer


def save(customers, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump([{"name": c["name"], "tel": c["tel"]} for c in customers], f, ensure_ascii=False)


def load(path):
    with open(path, encoding="utf-8") as f:
        return [make_customer(item["name"], item["tel"]) for item in json.load(f)]
