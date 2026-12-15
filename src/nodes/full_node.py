import copy

from src.core.block import BlockHeader
from src.core.blockchain import Blockchain
from src.core.mempool import Mempool
from src.nodes.node import Node
from src.core.wallet import Wallet


class FullNode(Node):
    """Keeps its own copy of the blockchain and of the mempool, validates every
    transaction and block it receives, and relays them to its peers."""

    def __init__(self, name, verbose=False, mempool_size=5):
        super().__init__(name, verbose)
        self.blockchain = Blockchain()               # its own copy
        self.mempool = Mempool(mempool_size)
        self.wallet = Wallet(self.address, self.name)
        self.last_rejection = None                   # why the last transaction/block was refused
        self._refresh_wallet()

    def load_genesis(self, genesis_allocation):
        """Join a network: adopt its genesis block (the same for every node)."""
        with self.lock:
            self.blockchain = Blockchain(genesis_allocation)
            self._refresh_wallet()

    def _refresh_wallet(self):
        """Met à jour le cache depuis la blockchain (source de vérité)."""
        with self.lock:
            self.wallet.balance = self.blockchain.get_balance(self.address)

    # ----- reading -----
    def get_blockchain_copy(self):
        """A full independent copy (chain + wallets) that a peer can check and adopt."""
        with self.lock:
            return copy.deepcopy(self.blockchain)

    def get_wallet_balance(self, address=None):
        """Solde confirmé : cache pour soi-même, vérité pour les autres."""
        address = address or self.address
        with self.lock:
            if address == self.address:
                return self.wallet.balance                  # cache local
            return self.blockchain.get_balance(address)    # vérité (recalcul)

    def get_available_balance(self, address=None):
        address = address or self.address
        with self.lock:
            pending = sum(t.amount for t in self.mempool.transactions if t.sender == address)
            return self.get_wallet_balance(address) - pending

    def get_headers(self):
        """Block headers, for the light nodes."""
        with self.lock:
            return [BlockHeader(b.index, b.hash, b.previous_hash, b.timestamp.isoformat())
                    for b in self.blockchain.chain]

    def find_block_with_transaction(self, tx_id):
        """A copy of the block that contains this transaction, for the light nodes."""
        with self.lock:
            block = self.blockchain.find_transaction(tx_id)
            return copy.deepcopy(block) if block else None

    # ----- transactions -----
    def _check_and_store(self, tx):
        with self.lock:                                   # check + store: atomic
            super()._check_and_store(tx)
            if not self.mempool.add(tx):
                raise ValueError("mempool is full, try again")

    def receive_transaction(self, tx):
        """Receive a transaction + validation: check it, keep it, pass it on."""
        with self.lock:
            if self.mempool.find(tx.id) or self.blockchain.find_transaction(tx.id):
                self.last_rejection = "transaction id already used"
                return False                              # already known: id cannot be reused
            # signature + amount + funds (counting what is already waiting in the mempool)
            ok, reason = tx.validate_transaction(self.get_available_balance(tx.sender))
            if not ok or not self.mempool.add(copy.deepcopy(tx)):   # own copy
                self.last_rejection = reason if not ok else "mempool is full"
                return False
        self.log(f"received transaction {tx.id[:8]}")
        self._broadcast_transaction(tx)                   # gossip
        self._after_transaction()
        return True

    def _select_valid(self, transactions):
        """The transactions that are valid when applied in a FIXED order (date, id),
        tracking the balances: the first one is accepted, the next one that would
        spend money already spent is dropped (double spending)."""
        balances, seen_ids, valid = {}, set(), []

        def balance_of(address):
            if address not in balances:
                balances[address] = self.get_wallet_balance(address)
            return balances[address]

        for tx in sorted(transactions, key=lambda t: (t.timestamp, t.id)):
            if tx.id in seen_ids or self.blockchain.find_transaction(tx.id):
                continue                                  # id already used
            ok, _ = tx.validate_transaction(balance_of(tx.sender))   # signature included
            if not ok:
                continue
            seen_ids.add(tx.id)
            balances[tx.sender] = balance_of(tx.sender) - tx.amount
            balances[tx.receiver] = balance_of(tx.receiver) + tx.amount
            valid.append(tx)
        return valid

    # ----- blocks -----
    def receive_block(self, block):
        """Receive a block + validation: check it, add it if valid, pass it on."""
        with self.lock:
            last = self.blockchain.get_last_block()
            if block.hash == last.hash:
                return False                              # already have it
            # hash, Merkle root, PoW, signatures, duplicates, funds: EVERYTHING is re-checked
            accepted, reason = self.blockchain.check_block(block)
            if not accepted:
                self.last_rejection = reason
            if accepted:
                self.blockchain.add_block(copy.deepcopy(block))   # own copy
                self.mempool.remove({tx.id for tx in block.transactions})
                self._refresh_wallet()
            # not older than my last block but does not fit: I am behind, or a fork
            suspicious = (not accepted) and block.index >= last.index
        if accepted:
            self.log(f"accepted block {block.index}")
            self._broadcast_block(block)
            return True
        if suspicious:
            self.log(f"block {block.index} does not fit my chain -> syncing")
            self.sync_with_peers()
        return False

    def validate_own_chain(self):
        """Is MY copy sound? Chain (hashes, links, Proof of Work) + wallets."""
        with self.lock:
            return self.blockchain.validate_chain() and self.blockchain.validate_wallets()

    def sync_with_peers(self):
        """Longest valid chain wins. Same length: the smaller last hash wins, so all
        nodes pick the same chain. Transactions of dropped blocks go back to the
        mempool. A node whose own copy is invalid takes any valid copy."""
        candidates = []
        for peer in self.peers:                           # no lock held here
            if isinstance(peer, FullNode):
                candidate = peer.get_blockchain_copy()
                same_genesis = candidate.chain[0].hash == self.blockchain.chain[0].hash
                if same_genesis and candidate.validate_chain() and candidate.validate_wallets():
                    candidates.append(candidate)

        tip = None
        with self.lock:
            own_valid = self.validate_own_chain()
            for cand in candidates:
                mine = self.blockchain.chain
                better = (
                    not own_valid
                    or len(cand.chain) > len(mine)
                    or (len(cand.chain) == len(mine)
                        and cand.chain[-1].hash < mine[-1].hash)
                )
                if not better:
                    continue
                new_ids = {tx.id for b in cand.chain for tx in b.transactions}
                orphaned = [tx for b in mine for tx in b.transactions
                            if tx.id not in new_ids]
                self.blockchain = cand
                self.mempool.remove(new_ids)
                for tx in orphaned:                       # put back, even if full
                    self.mempool.add(tx, force=True)
                own_valid = True
                tip = self.blockchain.get_last_block()

        if tip is not None:
            self.log(f"adopted a better chain (length {tip.index + 1})")
            self._broadcast_block(tip)                    # let neighbours catch up
            return True
        return False

    def fmt(self, amount):
        """150.0 -> '150', 12.5 -> '12.5'"""
        return f"{amount:.2f}".rstrip("0").rstrip(".")

    def __str__(self):
        with self.lock:
            return (f"{type(self).__name__} {self.name} | blocks: "
                    f"{len(self.blockchain.chain)} | {self.mempool} | "
                    f"balance: {self.fmt(self.get_wallet_balance())} | "
                    f"valid: {self.validate_own_chain()}")

