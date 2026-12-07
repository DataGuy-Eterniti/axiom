def order_total(items):
    total = 0
    for price, quantity in items:
        total += price * quantity
    return total
