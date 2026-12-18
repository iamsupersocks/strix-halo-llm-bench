from shop.cart import Cart
from shop.pricing import unit_price
assert unit_price(1000, 10) == 950, unit_price(1000, 10)        # 10 or more: 5 %
assert unit_price(1000, 9) == 1000
assert unit_price(1000, 50) == 900                              # 50 or more: 10 %
assert unit_price(999, 50) == 899                               # rounded half up: 899.1 -> 899
assert unit_price(1005, 10) == 955                              # 954.75 -> 955
a = Cart(); a.add("x", 1000, 10)
b = Cart(); b.add("y", 500, 1)
assert a.total_cents() == 9500, a.total_cents()
assert b.total_cents() == 500, b.total_cents()                  # carts must not share items
assert unit_price(1000, 20, [(20, 20)]) == 800                  # custom tiers must not hit a stale cache
assert unit_price(1000, 20) == 950
print("ALL OK")
