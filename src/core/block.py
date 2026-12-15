import hashlib
import json
from collections import namedtuple
from datetime import datetime


BlockHeader = namedtuple("BlockHeader", ["index", "hash", "previous_hash", "timestamp"])


class Block:
    """A block groups transactions and is linked to the previous block."""

    def __init__(self, index, transactions, previous_hash, timestamp=None):
        self.index = index
        self.transactions = transactions
        self.timestamp = timestamp or datetime.now()
        self.previous_hash = previous_hash
        self.merkle_root = self.compute_merkle_root()
        self.nonce = 0
        self.mining_time = 0.0                     # seconds spent mining (not part of the hash)
        self.hash = self.compute_hash()

    def compute_merkle_root(self):
        """
        Merkle root of the transactions: the unique fingerprint of the block's transactions. 
        Empty block -> hash of empty string.
        """
        if not self.transactions:
            return hashlib.sha256(b"").hexdigest()
        # Level 0: hash each transaction (deterministic JSON)
        hashes = [
            hashlib.sha256(
                json.dumps(tx.to_dict(), sort_keys=True).encode()
            ).hexdigest()
            for tx in self.transactions
        ]
        # Build the tree, duplicating the last hash when odd
        while len(hashes) > 1:
            if len(hashes) % 2:
                hashes.append(hashes[-1])
            hashes = [
                hashlib.sha256((hashes[i] + hashes[i + 1]).encode()).hexdigest()
                for i in range(0, len(hashes), 2)
            ]
        return hashes[0]

    def compute_hash(self):
        """One SHA-256 over the whole block, including merkle_root and nonce."""
        content = {
            "index": self.index,
            "timestamp": self.timestamp.isoformat(),
            "transactions": [tx.to_dict() for tx in self.transactions],
            "previous_hash": self.previous_hash,
            "merkle_root": self.merkle_root,
            "nonce": self.nonce,
        }
        return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()

    def calculate_hash(self, difficulty=None):
        """Proof of Work: loop over the nonce until hash starts with `difficulty` zeros."""
        if difficulty is None:
            from src.core.blockchain import DIFFICULTY as difficulty
        target = "0" * difficulty
        self.nonce = 0
        self.hash = self.compute_hash()
        while not self.hash.startswith(target):
            self.nonce += 1
            self.hash = self.compute_hash()
        return self.hash

    def validate_proof_of_work(self, difficulty=None):
        """The hash is the real hash of the block AND starts with enough zeros.
        One single hash computation: no nonce search. (Genesis is not mined.)"""
        if self.hash != self.compute_hash():
            return False
        if difficulty is None:
            from src.core.blockchain import DIFFICULTY as difficulty
        return self.index == 0 or self.hash.startswith("0" * difficulty)

    def is_merkle_root_valid(self):
        return self.merkle_root == self.compute_merkle_root()

    def validate_block(self):
        """Recompute the Merkle root and the hash: are they consistent with the content?"""
        return self.is_merkle_root_valid() and self.hash == self.compute_hash()

    def is_hash_valid(self, difficulty=None):
        """Consistent content AND valid Proof of Work."""
        return self.validate_block() and self.validate_proof_of_work(difficulty)

    def __str__(self):
        lines = [
            f"Block {self.index}",
            f"  Timestamp     : {self.timestamp:%Y-%m-%d %H:%M:%S}",
            f"  Previous hash : {self.previous_hash}",
            f"  Merkle root   : {self.merkle_root}",
            f"  Nonce         : {self.nonce}",
            f"  Hash          : {self.hash}",
            "  Transactions  :",
        ]
        if self.transactions:
            lines += [f"    - {tx}" for tx in self.transactions]
        else:
            lines.append("    (none)")
        return "\n".join(lines)