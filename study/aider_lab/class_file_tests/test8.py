class Inventory:
    def __init__(self):
        self.stock: dict[str, int] = {}

    def receive(self, item: str, quantity: int) -> None:
        self.stock[item] = self.stock.get(item, 0) + quantity

    def available(self, item: str) -> int:
        return self.stock.get(item, 0)
