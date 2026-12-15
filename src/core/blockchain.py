from datetime import datetime
import uuid

# --- Constants
SYSTEM_ACCOUNT = "SYSTEM"
GENESIS_TIMESTAMP = datetime(2026, 11, 11)
DIFFICULTY = 3                      # number of leading zeros required in the hash

from src.core.block import Block
from src.network.transaction import Transaction


class Blockchain:
    """A pure chain of blocks. It does NOT store wallets:
    balances are always rebuilt from the transactions (source of truth).

    - get_balance(address): sum of confirmed transactions for an address
    - is_valid(): blocks integrity + total supply + no negative balance
    """

    def __init__(self, genesis_allocation=None):
        # {address: amount}. Given by the network (the addresses come from the nodes' keys)
        self.genesis_allocation = dict(genesis_allocation or {})
        self.initial_supply = sum(self.genesis_allocation.values())
        self.chain = [self.create_genesis_block(self.genesis_allocation)]

    # ----- genesis -----
    def create_genesis_block(self, genesis_allocation):
        transactions = [
            Transaction(
                SYSTEM_ACCOUNT,
                receiver_address,
                amount,
                tx_id=str(uuid.uuid5(
                    uuid.NAMESPACE_DNS, f"genesis-{receiver_address}"
                )),
                timestamp=GENESIS_TIMESTAMP,
            )
            for receiver_address, amount in sorted(genesis_allocation.items())
        ]
        return Block(
            index=0,
            transactions=transactions,
            previous_hash="0",
            timestamp=GENESIS_TIMESTAMP,
        )

    def get_last_block(self):
        return self.chain[-1]

    # ----- balances (SOURCE OF TRUTH) -----
    def get_balance(self, address):
        """Recalculate the balance from the confirmed transactions."""
        balance = 0.0
        for block in self.chain:
            for tx in block.transactions:
                if tx.sender == address:
                    balance -= tx.amount
                if tx.receiver == address:
                    balance += tx.amount
        return balance

    def iter_addresses(self):
        """All addresses that appear in the chain (sender or receiver)."""
        addresses = set()
        for block in self.chain:
            for tx in block.transactions:
                addresses.add(tx.sender)
                addresses.add(tx.receiver)
        addresses.discard(SYSTEM_ACCOUNT)
        return addresses

    def total_supply(self):
        """Money issued by SYSTEM (must stay == initial supply)."""
        total = 0.0
        for block in self.chain:
            for tx in block.transactions:
                if tx.sender == SYSTEM_ACCOUNT:
                    total += tx.amount
                if tx.receiver == SYSTEM_ACCOUNT:
                    total -= tx.amount
        return total

    # ----- block validation (Exercise 6) -----
    def check_block(self, block):
        """All the rules, in order. Returns (is_valid, reason)."""
        last = self.get_last_block()
        # 1. link with the chain
        if block.index != last.index + 1:
            return False, "wrong block index"
        if block.previous_hash != last.hash:
            return False, "previous_hash does not match the last block"
        # 2. integrity: hash and Merkle root recomputed from the content
        if block.hash != block.compute_hash():
            return False, "hash does not match the content (block modified)"
        if not block.is_merkle_root_valid():
            return False, "Merkle root does not match the transactions"
        # 3. Proof of Work
        if not block.validate_proof_of_work():
            return False, "invalid Proof of Work"
        # 4. every transaction, IN ORDER: duplicates, signature, amount, funds
        balances, seen = {}, set()
        for tx in block.transactions:
            if tx.id in seen or self.find_transaction(tx.id):
                return False, f"transaction id {tx.id[:8]} already used"
            seen.add(tx.id)
            if tx.sender not in balances:
                balances[tx.sender] = self.get_balance(tx.sender)
            ok, reason = tx.validate_transaction(balances[tx.sender])
            if not ok:
                return False, f"transaction {tx.id[:8]} refused: {reason}"
            balances[tx.sender] -= tx.amount
            if tx.receiver not in balances:
                balances[tx.receiver] = self.get_balance(tx.receiver)
            balances[tx.receiver] += tx.amount
        return True, "valid block"

    def validate_block(self, block):
        """boolean validateBlock(Block block)"""
        return self.check_block(block)[0]

    validateBlock = validate_block

    def add_block(self, block):
        ok, reason = self.check_block(block)
        if not ok:
            raise ValueError(reason)
        self.chain.append(block)

    def find_transaction(self, tx_id):
        for block in self.chain:
            if any(tx.id == tx_id for tx in block.transactions):
                return block
        return None

    # ----- validation -----
    def validate_chain(self):
        """Block integrity: genesis, hashes, Merkle roots, links, PoW, signatures."""
        genesis = self.create_genesis_block(self.genesis_allocation)
        if self.chain[0].hash != genesis.hash:
            return False
        for i, block in enumerate(self.chain):
            if block.index != i or not block.is_hash_valid():
                return False
            if i > 0 and block.previous_hash != self.chain[i - 1].hash:
                return False
            if i > 0 and not all(tx.validate_signature()[0] for tx in block.transactions):
                return False
        return True

    def validate_balances(self):
        """Total supply preserved + no negative balance."""
        if abs(self.total_supply() - self.initial_supply) > 1e-9:
            return False
        for addr in self.iter_addresses():
            if self.get_balance(addr) < 0:
                return False
        return True

    def is_valid(self):
        """Unified validation: chain + balances."""
        return self.validate_chain() and self.validate_balances()

    # ----- alias (compatibilité avec l'ancien nom) -----
    def validate_wallets(self):
        return self.validate_balances()

    def build_wallets(self):
        """Rebuild a {address: Wallet} dict from the chain. Used by FullNode
        to keep its cache in sync; NOT stored inside the Blockchain."""
        from src.core.wallet import Wallet
        wallets = {}
        for addr in self.iter_addresses():
            wallets[addr] = Wallet(addr, balance=self.get_balance(addr))
        return wallets

    def __str__(self):
        return "\n\n".join(str(block) for block in self.chain)