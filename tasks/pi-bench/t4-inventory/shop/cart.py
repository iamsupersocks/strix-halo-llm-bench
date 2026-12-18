from .pricing import unit_price

class Cart:
    def __init__(self, items={}):
        self.items = items  # sku -> (base_cents, qty)

    def add(self, sku, base_cents, qty=1):
        old = self.items.get(sku, (base_cents, 0))
        self.items[sku] = (base_cents, old[1] + qty)

    def total_cents(self, tiers=None):
        total = 0
        for base, qty in self.items.values():
            p = unit_price(base, qty) if tiers is None else unit_price(base, qty, tiers)
            total += p * qty
        return total
