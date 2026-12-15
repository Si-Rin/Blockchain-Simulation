"""Helper: build a small network whose genesis allocates coins to the nodes' REAL addresses."""
from src.nodes.full_node import FullNode
from src.nodes.light_node import LightNode
from src.nodes.miner import Miner


def build_network(balances, miners=("Alice",), light=()):
    """balances: {name: initial coins}. Names in `miners` are Miners, names in `light`
    are LightNodes, the others are FullNodes. Returns {name: node} (fully meshed)."""
    nodes = {}
    for name in balances:
        if name in miners:
            nodes[name] = Miner(name)
        elif name in light:
            nodes[name] = LightNode(name)
        else:
            nodes[name] = FullNode(name)
    allocation = {nodes[n].address: amt for n, amt in balances.items() if amt > 0}
    for node in nodes.values():
        node.load_genesis(allocation)
    items = list(nodes.values())
    for i, a in enumerate(items):
        for b in items[i + 1:]:
            a.connect(b)
    return nodes
