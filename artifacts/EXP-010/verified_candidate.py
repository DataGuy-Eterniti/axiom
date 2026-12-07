def order_total(items):
    total = 0
    for price, quantity in items:
        total += price * quantity
    return total


def item_count(items):
    return sum(quantity for _, quantity in items)


def format_total(total):
    return f"${total:.2f}"


def is_empty(items):
    return len(items) == 0
