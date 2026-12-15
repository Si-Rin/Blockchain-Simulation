"""Cryptographie : clés, adresse (méthode Bitcoin) et signature.

    clé privée --> clé publique --SHA-256--> --RIPEMD-160--> empreinte de 160 bits
    adresse = Base58Check( 0x00 + empreinte )
"""
import hashlib

from ecdsa import SECP256k1, BadSignatureError, SigningKey, VerifyingKey

ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def sha256(data):
    return hashlib.sha256(data).digest()


def hash160(data):
    """RIPEMD-160(SHA-256(data)) : empreinte de 160 bits (20 octets)."""
    sha = sha256(data)
    try:
        return hashlib.new("ripemd160", sha).digest()
    except ValueError:                       # certaines installations d'OpenSSL n'ont pas RIPEMD-160
        return sha[:20]                      # repli simple : 20 octets de SHA-256


def base58check(payload):
    """payload + 4 octets de contrôle, écrits en Base58."""
    data = payload + sha256(sha256(payload))[:4]
    number = int.from_bytes(data, "big")
    text = ""
    while number:
        number, rest = divmod(number, 58)
        text = ALPHABET[rest] + text
    zeros = len(data) - len(data.lstrip(b"\x00"))      # chaque octet 0 de tête devient '1'
    return "1" * zeros + text


def address_from_public_key(public_key_hex):
    return base58check(b"\x00" + hash160(bytes.fromhex(public_key_hex)))


def is_valid_address(address):
    """Adresse bien formée : la reconstruire depuis ses 21 premiers octets redonne la même."""
    if not isinstance(address, str) or not 26 <= len(address) <= 35:
        return False
    try:
        number = 0
        for char in address:
            number = number * 58 + ALPHABET.index(char)
        raw = number.to_bytes(25, "big")
    except (ValueError, OverflowError):
        return False
    return raw[0] == 0 and base58check(raw[:21]) == address


class KeyPair:
    """Une clé privée (secrète) et la clé publique + l'adresse qui en découlent."""

    def __init__(self):
        self._private_key = SigningKey.generate(curve=SECP256k1)
        verifying_key = self._private_key.get_verifying_key()
        self.public_key_hex = verifying_key.to_string("compressed").hex()
        self.address = address_from_public_key(self.public_key_hex)

    def sign(self, message):
        """Signature (hex) de `message` (bytes) avec la clé privée."""
        return self._private_key.sign(message, hashfunc=hashlib.sha256).hex()

    def __repr__(self):
        return f"KeyPair({self.address})"            # on n'affiche jamais la clé privée


def verify_signature(public_key_hex, message, signature_hex):
    """True seulement si la signature a été faite sur `message` par le propriétaire de la clé."""
    try:
        key = VerifyingKey.from_string(bytes.fromhex(public_key_hex), curve=SECP256k1,
                                       hashfunc=hashlib.sha256)
        return key.verify(bytes.fromhex(signature_hex), message)
    except (BadSignatureError, ValueError, TypeError):
        return False
