from datetime import datetime
import json
import math
import uuid

from src.security.crypto import address_from_public_key, is_valid_address, verify_signature


class Transaction:
    """A transfer of INGCoin from one wallet address to another, signed by the sender."""

    def __init__(self, sender, receiver, amount, tx_id=None, timestamp=None,
                 signature=None, public_key_hex=None):
        self.id = tx_id or str(uuid.uuid4())          # transactionId
        self.sender = sender                          # sender's wallet address
        self.receiver = receiver                      # receiver's wallet address
        self.amount = float(amount)                   # amount (Double)
        self.timestamp = timestamp or datetime.now()  # creation date
        self.signature = signature                    # digital signature (hex)
        self.public_key_hex = public_key_hex          # lets everybody verify the signature

    # ----- signature -----
    def payload_to_sign(self):
        """The data covered by the signature: id, sender, receiver, amount, date."""
        data = {
            "id": self.id,
            "sender": self.sender,
            "receiver": self.receiver,
            "amount": self.amount,
            "timestamp": self.timestamp.isoformat(),
        }
        return json.dumps(data, sort_keys=True).encode()

    def sign(self, keypair):
        """Only the owner of the sender address can sign (private key)."""
        if keypair.address != self.sender:
            raise ValueError("only the owner of the sender address can sign")
        self.public_key_hex = keypair.public_key_hex
        self.signature = keypair.sign(self.payload_to_sign())

    def validate_signature(self):
        """Returns (is_valid, reason)."""
        if not self.signature or not self.public_key_hex:
            return False, "signature missing"
        # the public key must belong to the sender (otherwise anybody could sign with his own key)
        try:
            if address_from_public_key(self.public_key_hex) != self.sender:
                return False, "public key does not match the sender address"
        except ValueError:
            return False, "malformed public key"
        if not verify_signature(self.public_key_hex, self.payload_to_sign(), self.signature):
            return False, "invalid signature (transaction modified or forged)"
        return True, "valid signature"

    def to_dict(self):
        """Plain dictionary (used to compute the block hash): signature included."""
        return {
            "id": self.id,
            "sender": self.sender,
            "receiver": self.receiver,
            "amount": self.amount,
            "timestamp": self.timestamp.isoformat(),
            "signature": self.signature,
            "public_key_hex": self.public_key_hex,
        }

    def is_valid_address(self, address):
        """A well-formed Base58Check address (see crypto.py)."""
        return is_valid_address(address)

    def validate_transaction(self, sender_balance):
        """Business rules + signature. `sender_balance` is what the sender can spend.
        Returns (is_valid, reason). It only READS: a refused transaction
        never modifies any balance."""
        if not self.is_valid_address(self.sender) or not self.is_valid_address(self.receiver):
            return False, "sender and receiver must be identified (valid wallet addresses)"
        if self.sender == self.receiver:
            return False, "sender and receiver must be different"
        if not (math.isfinite(self.amount) and self.amount > 0):
            return False, "the amount must be strictly positive"
        ok, reason = self.validate_signature()
        if not ok:
            return False, reason
        if sender_balance < self.amount:
            return False, (f"insufficient balance (available: {sender_balance:.2f}, "
                           f"requested: {self.amount:.2f})")
        return True, "valid transaction"

    def __str__(self):
        return (f"[{self.id[:8]}] {self.sender[:8]}... -> {self.receiver[:8]}... : "
                f"{self.amount:.2f} INGCoin")
