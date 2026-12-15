import threading

from src.security.crypto import KeyPair
from src.network.transaction import Transaction


_print_lock = threading.Lock()


class Node:
    """A participant of the network: identity, peers, transactions.

    Sub-classes add:
      FullNode  keeps and validates the whole chain + a local wallet cache
      Miner     is a FullNode that also creates blocks (Proof of Work)
      LightNode keeps only block headers + a local wallet cache
    """

    def __init__(self, name, verbose=False):
        self.name = name
        self.keypair = KeyPair()                  # private key + public key
        self.address = self.keypair.address       # address derived from the public key
        self.verbose = verbose  # a flag to print logs
        self.peers = []
        self.lock = threading.RLock()

    def log(self, message):
        if self.verbose:
            with _print_lock:
                print(f"[{self.name}] {message}")

    # ----- peering -----
    def connect(self, other):
        if other is not self and other not in self.peers:
            self.peers.append(other)
            other.peers.append(self)

    # ----- wallet (implemented by subclasses) -----
    def get_wallet_balance(self, address=None):
        raise NotImplementedError

    def get_available_balance(self, address=None):
        return self.get_wallet_balance(address)

    # ----- transactions -----
    def _check_and_store(self, tx):
        ok, reason = tx.validate_transaction(self.get_available_balance(tx.sender))
        if not ok:
            raise ValueError(reason)

    def _after_transaction(self):
        pass

    def _broadcast_transaction(self, tx):
        for peer in list(self.peers):
            peer.receive_transaction(tx)

    def _broadcast_block(self, block):
        for peer in list(self.peers):
            peer.receive_block(block)

    def create_transaction(self, receiver_address, amount):
        tx = Transaction(self.address, receiver_address, amount)
        tx.sign(self.keypair)                     # signed with MY private key
        self._check_and_store(tx)
        self.log(f"new transaction {tx}")
        self._broadcast_transaction(tx)
        self._after_transaction()
        return tx

    def receive_transaction(self, tx):
        return False

    def receive_block(self, block):
        return False

    def __str__(self):
        return f"{type(self).__name__} {self.name}"