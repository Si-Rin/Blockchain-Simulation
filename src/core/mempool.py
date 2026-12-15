class Mempool:
    """Waiting room for transactions that are not in a block yet."""

    def __init__(self, max_size=5):
        if max_size < 1:
            raise ValueError("max_size must be at least 1")
        self.max_size = max_size
        self.transactions = []

    def add(self, tx, force=False):
        if self.find(tx.id) or (self.is_full() and not force):
            return False
        self.transactions.append(tx)
        return True

    def is_full(self):
        return len(self.transactions) >= self.max_size

    def remove(self, tx_ids):
        if isinstance(tx_ids, str):
            tx_ids = {tx_ids}
        self.transactions = [t for t in self.transactions if t.id not in tx_ids]

    def find(self, tx_id):
        return next((t for t in self.transactions if t.id == tx_id), None)

    def take_all(self):
        taken, self.transactions = self.transactions, []
        return taken

    def __len__(self):
        return len(self.transactions)

    def __str__(self):
        return f"Mempool({len(self)}/{self.max_size})"