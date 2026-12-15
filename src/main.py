"""Main program simulating a network of nodes and demonstrating the features of the blockchain."""
import copy
import time

from src.core.block import Block
from src.core.blockchain import DIFFICULTY
from src.security.crypto import KeyPair
from src.nodes.full_node import FullNode
from src.nodes.light_node import LightNode
from src.nodes.miner import Miner
from core.transaction import Transaction

WIDTH = 74


def title(text):
    print(f"\n{'=' * WIDTH}\n{text}\n{'=' * WIDTH}")


def build_network(balances, light=()):
    """balances = {"Alice": 100, ...}; the FIRST node is the Miner.
    1) every node creates its keys  
    2) the genesis gives coins to the REAL addresses
    3) every node adopts this genesis  
    4) all nodes are connected."""
    nodes = {}
    for i, name in enumerate(balances):
        nodes[name] = (Miner(name) if i == 0 else LightNode(name) if name in light
                       else FullNode(name))
    allocation = {nodes[n].address: amount for n, amount in balances.items() if amount > 0}
    for node in nodes.values():
        node.load_genesis(allocation)
    people = list(nodes.values())
    for i, a in enumerate(people):
        for b in people[i + 1:]:
            a.connect(b)
    return nodes


def signed_tx(node, receiver_address, amount):
    tx = Transaction(node.address, receiver_address, amount)
    tx.sign(node.keypair)
    return tx


def forge_block(chain, transactions):
    """What a dishonest miner can do: build and mine a block WITHOUT checking the rules."""
    last = chain.get_last_block()
    block = Block(last.index + 1, transactions, last.hash)
    block.calculate_hash()
    return block


# --------------------------------------------------------------------------
def ex1_identity():
    title("EXERCISE 1 - Cryptographic identity of the nodes")
    net = build_network({"Alice": 100, "Bob": 50})
    alice, bob = net["Alice"], net["Bob"]
    for node in (alice, bob):
        print(f"{node.name:<6} public key: {node.keypair.public_key_hex}")
        print(f"{'':<6} address   : {node.address}")
    print(f"Two independent nodes have different addresses: {alice.address != bob.address}")
    print(f"Alice's balance read from the blockchain      : {alice.get_wallet_balance():g}")


def ex2_signatures():
    title("EXERCISE 2 - Digital signatures")
    net = build_network({"Alice": 100, "Bob": 0, "Mallory": 0})
    alice, bob, mallory = net["Alice"], net["Bob"], net["Mallory"]

    def check(label, tx, balance=100):
        ok, reason = tx.validate_transaction(balance)
        print(f"  {'ACCEPTED' if ok else 'REFUSED ':<8} {label:<36} -> {reason}")

    tx = signed_tx(alice, bob.address, 10)
    print(f"Alice signs: {tx}\n  signature: {tx.signature[:40]}...")
    check("valid transaction", tx)
    check("no signature", Transaction(alice.address, bob.address, 10))
    t = signed_tx(alice, bob.address, 10); t.amount = 90
    check("amount changed after signing", t)
    t = signed_tx(alice, bob.address, 10); t.receiver = mallory.address
    check("receiver changed after signing", t)
    t = Transaction(alice.address, mallory.address, 50)       # Mallory pretends to be Alice
    t.public_key_hex, t.signature = mallory.keypair.public_key_hex, mallory.keypair.sign(t.payload_to_sign())
    check("Mallory signs with HER key as Alice", t)
    check("valid signature but 5000 > balance", signed_tx(alice, bob.address, 5000))


def ex3_block_hash():
    title("EXERCISE 3 - Block hash and validate_block()")
    net = build_network({"Alice": 100, "Bob": 50})
    alice, bob = net["Alice"], net["Bob"]
    alice.create_transaction(bob.address, 30)
    block = alice.create_block()
    print(f"Block {block.index}: hash {block.hash[:20]}...  validate_block() = {block.validate_block()}")
    chain = copy.deepcopy(bob.blockchain)
    print(f"Chain valid before the attack: {chain.validate_chain()}")
    chain.chain[1].transactions[0].amount = 3000               # 30 -> 3000
    b = chain.chain[1]
    print("Someone changes the amount 30 -> 3000 inside block 1:")
    print(f"  stored hash     : {b.hash[:20]}...")
    print(f"  recomputed hash : {b.compute_hash()[:20]}...")
    print(f"  validate_block(): {b.validate_block()}   chain valid: {chain.validate_chain()}")


def ex4_double_spend():
    title("EXERCISE 4 - Mempool, validation and double spending")
    net = build_network({"Alice": 100, "Bob": 0, "Charlie": 0})
    alice, bob, charlie = net["Alice"], net["Bob"], net["Charlie"]
    t1 = signed_tx(alice, bob.address, 80)
    t2 = signed_tx(alice, charlie.address, 70)
    print(f"Alice owns 100 and signs:\n  T1 {t1}\n  T2 {t2}")
    for name, t in (("T1", t1), ("T2", t2)):
        ok = bob.receive_transaction(t)
        print(f"Bob receives {name}: {'ACCEPTED' if ok else 'REFUSED - ' + bob.last_rejection}")
    print(f"Bob receives T1 again (same id): REFUSED - "
          f"{bob.last_rejection if not bob.receive_transaction(t1) else '?'}")

    print("\nA dishonest miner puts T1 AND T2 in a block (hash and PoW are correct):")
    bad = forge_block(bob.blockchain, [t1, t2])
    print(f"  validate_block() on the block itself: {bad.validate_block()}, "
          f"PoW: {bad.validate_proof_of_work()}")
    for node in net.values():
        ok = node.receive_block(bad)
        print(f"  {node.name:<8} -> {'ACCEPTED' if ok else 'REFUSED - ' + node.last_rejection}")

    alice.create_block()
    print("\nHonest block: " + "  ".join(
        f"{n} = {alice.blockchain.get_balance(net[n].address):g}" for n in net)
        + f"   supply = {alice.blockchain.total_supply():g}")


def ex5_pow():
    title("EXERCISE 5 - Proof of Work")
    kp = KeyPair()
    print(f"Difficulty = {DIFFICULTY} zeros")
    for difficulty in (1, 2, 3, 4):
        tx = Transaction(kp.address, KeyPair().address, 1); tx.sign(kp)
        block = Block(1, [tx], "0" * 64)
        start = time.perf_counter()
        block.calculate_hash(difficulty)
        mining = time.perf_counter() - start
        start = time.perf_counter()
        ok = block.validate_proof_of_work(difficulty)
        check = time.perf_counter() - start
        print(f"  {difficulty} zero(s): nonce {block.nonce:>7}  mining {mining * 1000:8.1f} ms"
              f"  | verification {check * 1e6:5.0f} us ({ok})")
    block.nonce += 1
    print(f"Nonce changed afterwards -> validate_proof_of_work(): {block.validate_proof_of_work(4)}")


def ex6_full_validation():
    title("EXERCISE 6 - validateBlock(block): three scenarios")
    net = build_network({"Alice": 100, "Bob": 50})
    alice, bob = net["Alice"], net["Bob"]
    chain = bob.blockchain

    def run(label, block):
        ok, reason = chain.check_block(block)
        print(f"{label}\n   hash consistent: {block.validate_block()}  PoW: "
              f"{block.validate_proof_of_work()}  -> validateBlock = {ok}\n   reason: {reason}")

    run("Scenario 1 - valid block", forge_block(chain, [signed_tx(alice, bob.address, 30)]))

    block = forge_block(chain, [signed_tx(alice, bob.address, 30)])
    block.transactions[0].amount = 90
    run("Scenario 2 - a transaction was modified", block)

    block = forge_block(chain, [signed_tx(alice, bob.address, 5000)])
    run("Scenario 3 - correct hash, but the amount exceeds the balance", block)
    print(f"Bob receives it: {bob.receive_block(block)} (chain length: {len(bob.blockchain.chain)})")


def demo_light_node():
    title("DEMO - Light node")
    net = build_network({"Alice": 600, "Bob": 400, "Charlie": 0}, light=("Charlie",))
    alice, bob, charlie = net["Alice"], net["Bob"], net["Charlie"]
    charlie.request_block_header()
    tx = alice.create_transaction(charlie.address, 25)
    alice.create_block()
    print(f"Charlie verifies the transaction: {charlie.verify_transaction(tx.id)}")
    print(f"Charlie's balance: {charlie.get_wallet_balance():g}, total supply: "
          f"{alice.blockchain.total_supply():g}, chain valid: {bob.validate_own_chain()}")


if __name__ == "__main__":
    ex1_identity()
    ex2_signatures()
    ex3_block_hash()
    ex4_double_spend()
    ex5_pow()
    ex6_full_validation()
    demo_light_node()
