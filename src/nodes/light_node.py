from collections import Counter

from src.core.block import BlockHeader
from src.core.blockchain import DIFFICULTY, Blockchain
from src.nodes.full_node import FullNode
from src.nodes.node import Node
from src.core.wallet import Wallet


class LightNode(Node):
    """Does not store the blockchain, only the block HEADERS + a local wallet cache. Otherwise, it asks the full nodes (majority vote)."""

    def __init__(self, name, verbose=False):
        super().__init__(name, verbose)
        self.load_genesis(None)
        self.wallet = Wallet(self.address, self.name)   # CACHE
        self.wallet_dirty = True                        # needs refresh

    def load_genesis(self, genesis_allocation):
        """Join a network: keep the header of its genesis block."""
        genesis = Blockchain(genesis_allocation).chain[0]
        self.headers = [BlockHeader(genesis.index, genesis.hash, genesis.previous_hash,
                                    genesis.timestamp.isoformat())]
        self.last_verified_block = 0

    def _full_peers(self):
        return [p for p in self.peers if isinstance(p, FullNode)]

    def _ask_full_nodes(self, question):
        answers = [question(peer) for peer in self._full_peers()]
        if not answers:
            raise RuntimeError(f"{self.name}: no full node reachable")
        return Counter(answers).most_common(1)[0][0]

    # ----- cache management -----
    def refresh_cache(self):
        """Update the local wallet cache from the full nodes (source of truth)."""
        if not self.wallet_dirty:
            return self.wallet.balance
        balance = self._ask_full_nodes(lambda p: p.get_wallet_balance(self.address))
        self.wallet.balance = balance
        self.wallet_dirty = False
        return balance

    def get_wallet_balance(self, address=None): 
        address = address or self.address
        if address == self.address:
            return self.refresh_cache()             # cached
        return self._ask_full_nodes(lambda p: p.get_wallet_balance(address))

    def get_available_balance(self, address=None):
        address = address or self.address
        return self._ask_full_nodes(lambda p: p.get_available_balance(address))

    # ----- headers -----
    def _headers_valid(self, headers):
        if headers[0].hash != self.headers[0].hash:
            return False
        for i in range(1, len(headers)):
            h = headers[i]
            if (h.index != i or h.previous_hash != headers[i - 1].hash
                    or not h.hash.startswith("0" * DIFFICULTY)):
                return False
        return True

    def request_block_header(self):
        best = self.headers
        for peer in self._full_peers():
            headers = peer.get_headers()
            if len(headers) > len(best) and self._headers_valid(headers):
                best = headers
        with self.lock:
            if len(best) > len(self.headers):
                self.wallet_dirty = True            # new blocks may change the balance
            self.headers = list(best)
            self.last_verified_block = len(best) - 1
            return self.headers[-1]

    def receive_block(self, block):
        with self.lock:
            if (block.index == len(self.headers)
                    and block.previous_hash == self.headers[-1].hash
                    and block.is_hash_valid()):
                self.headers.append(BlockHeader(block.index, block.hash,
                                                block.previous_hash,
                                                block.timestamp.isoformat()))
                self.last_verified_block = block.index
                self.wallet_dirty = True            # balance may have changed
                return True
        return False

    def verify_transaction(self, tx_id):
        self.request_block_header()
        for peer in self._full_peers():
            block = peer.find_block_with_transaction(tx_id)
            if block is None or block.index >= len(self.headers):
                continue
            if block.is_hash_valid() and block.hash == self.headers[block.index].hash:
                return True
        return False

    def __str__(self):
        return (f"LightNode {self.name} | headers: {len(self.headers)} | "
                f"last verified block: {self.last_verified_block} | "
                f"wallet cache: {self.wallet.balance:g}")