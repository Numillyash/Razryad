"""Number of five-card hands from a deck of 52 cards."""
from razryad import BigInt

hands = BigInt(52).binomial(5)
assert hands == 2598960
print(hands)
