import threading
import time

from src.core.block import Block
from src.nodes.full_node import FullNode


class Miner(FullNode):
    """A FullNode that also creates blocks (Proof of Work)."""

    def __init__(self, name, verbose=False, mempool_size=5, computational_power=1.0):
        super().__init__(name, verbose, mempool_size)
        self.computational_power = float(computational_power)
        self.mining_status = "stopped"
        self._stop_event = threading.Event()
        self._miner_thread = None

    def create_block(self):
        if not self.validate_own_chain():
            self.log("my chain is INVALID -> syncing with my peers")
            self.sync_with_peers()
            if not self.validate_own_chain():
                self.log("cannot mine: no valid chain available")
                return None

        with self.lock:
            valid_txs = self._select_valid(self.mempool.take_all())
            if not valid_txs:
                return None
            previous_status, self.mining_status = self.mining_status, "mining"
            try:
                last = self.blockchain.get_last_block()
                block = Block(last.index + 1, valid_txs, last.hash)
                start = time.perf_counter()
                block.calculate_hash()                    # Proof of Work
                block.mining_time = time.perf_counter() - start
                self.blockchain.add_block(block)
                self._refresh_wallet()
            finally:
                self.mining_status = previous_status

        self.log(f"created block {block.index} (nonce {block.nonce}, "
                 f"{block.mining_time:.3f}s, {len(valid_txs)} transactions)")
        self._broadcast_block(block)
        return block

    def mine_if_full(self):
        with self.lock:
            if not self.mempool.is_full():
                return None
        self.log("mempool full -> creating a block")
        return self.create_block()

    def _after_transaction(self):
        self.mine_if_full()

    def mine_in_interval(self, seconds):
        if self._miner_thread and self._miner_thread.is_alive():
            return
        self._stop_event.clear()
        self.mining_status = "waiting"
        self._miner_thread = threading.Thread(
            target=self._mining_loop, args=(seconds,), daemon=True)
        self._miner_thread.start()
        self.log(f"mining every {seconds}s")

    def stop_mining(self):
        self._stop_event.set()
        if self._miner_thread:
            self._miner_thread.join()
        self.mining_status = "stopped"
        self.log("mining stopped")

    def _mining_loop(self, seconds):
        while not self._stop_event.wait(seconds / self.computational_power):
            try:
                self.create_block()
            except Exception as e:
                self.log(f"mining error: {e!r}")

    def __str__(self):
        return (super().__str__() + f" | power: {self.computational_power:g} | "
                f"status: {self.mining_status}")