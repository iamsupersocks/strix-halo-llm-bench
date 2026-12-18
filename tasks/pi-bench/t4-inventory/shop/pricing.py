_cache = {}

def unit_price(base_cents, qty, tiers=[(10, 5), (50, 10)]):
    """Price per unit in cents after volume discount. tiers: (min_qty, percent)."""
    key = (base_cents, qty)
    if key in _cache:
        return _cache[key]
    pct = 0
    for min_qty, p in tiers:
        if qty > min_qty:
            pct = p
    price = base_cents * (100 - pct) // 100
    _cache[key] = price
    return price
