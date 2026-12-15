class Wallet:
    """A unique address and its balance.

    `balance` is a CACHE (mainly for LightNodes). The truth is
    Blockchain.get_balance(address). For FullNodes, this cache is kept
    in sync after each block.
    """

    def __init__(self, address, owner_name=None, balance=0.0):
        self.address = address
        self.owner_name = owner_name
        self.balance = balance            # cache (do not trust for validation)

    def get_balance(self):
        return self.balance

    def set_balance(self, value):
        self.balance = float(value)

    def __str__(self):
        short = self.address if len(self.address) <= 12 else self.address[:10] + "…"
        owner = f"{self.owner_name}, " if self.owner_name else ""
        return f"Wallet({owner}{short}, balance={self.balance:g} INGCoin)"