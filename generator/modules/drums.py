
def generate_drum_prices(rng, length=10):
    if length < 5:
        raise ValueError("Drum length must be at least 5")

    prices = [
        rng.randint(5, 500)
        for _ in range(length)
    ]

    # Ensure the prices are not simply proportional to length.
    prices[0] = 7
    prices[1] = 25
    prices[2] = 18

    return [
        {
            "length": index + 1,
            "price": price,
        }
        for index, price in enumerate(prices)
    ]


def validate_drum_prices(prices):
    if len(prices) < 5:
        return False

    if [x["length"] for x in prices] != list(range(1, len(prices) + 1)):
        return False

    if any(not 1 <= x["price"] <= 500 for x in prices):
        return False

    # Proportional prices would have the same price/length ratio.
    ratios = {
        x["price"] / x["length"]
        for x in prices
    }

    return len(ratios) > 1

