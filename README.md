# Blockchain Simulation in Python

A Python-based simulation of a blockchain system featuring cryptographic transactions, digital signatures, Proof of Work mining, and communication between different types of nodes.

## Overview

This project implements a simplified blockchain architecture to demonstrate how blockchain components interact.

It simulates the creation and validation of blocks, transaction management, wallet operations, mining, and interactions between full nodes and light nodes.

## Features

- **Blockchain management:** Creation of blocks and maintenance of the blockchain.
- **Cryptographic operations:** Hashing and digital signatures using elliptic curve cryptography.
- **Wallet management:** Generation and management of cryptographic keys.
- **Transaction handling:** Creation and validation of signed transactions.
- **Mempool:** Management of pending transactions.
- **Proof of Work:** Mining blocks through a Proof of Work mechanism.
- **Full nodes:** Maintain and manage the blockchain.
- **Light nodes:** Participate in the network with a lightweight approach.
- **Node communication:** Simulation of interactions between network participants.

## Project Structure

```text
Blockchain-Simulation/
│
├── README.md
├── requirements.txt
├── .gitignore
│
├── src/
│   ├── __init__.py
│   │
│   ├── main.py
│   │
│   ├── core/
│   │   ├── __init__.py
│   │   ├── block.py
│   │   ├── blockchain.py
│   │   ├── mempool.py
│   │   └── wallet.py
│   │
│   ├── network/
│   │   ├── __init__.py
│   │   ├── network.py
│   │   └── transaction.py
│   │
│   ├── nodes/
│   │   ├── __init__.py
│   │   ├── node.py
│   │   ├── full_node.py
│   │   ├── light_node.py
│   │   └── miner.py
│   │
│   ├── security/
│   │   ├── __init__.py
│   │   └── crypto.py
```

## Technologies

- **Python** – Main programming language.
- **ECDSA** – Elliptic Curve Digital Signature Algorithm for transaction signing and verification.
- **SHA-256** – Cryptographic hashing.
- **Proof of Work** – Consensus mechanism simulated through mining.
  
## Installation

### 1. Clone the repository

```bash
git clone https://github.com/Si-Rin/Blockchain-Simulation.git
cd Blockchain-Simulation
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it:

**Windows**
```bash
venv\Scripts\activate
```

**Linux / macOS**
```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

## Running the Project

From the repository root, run:

```bash
python -m src.main
```

## Blockchain Concepts Demonstrated

| Concept | Description |
|---|---|
| Block | Stores blockchain data and cryptographic references. |
| Hashing | Produces a unique digest used to identify and link blocks. |
| Digital signatures | Support transaction authentication and verification. |
| Wallet | Manages cryptographic keys used for transactions. |
| Mempool | Holds pending transactions before inclusion in a block. |
| Mining | Searches for a valid block through Proof of Work. |
| Full node | Maintains and validates the blockchain. |
| Light node | Participates without maintaining the complete blockchain. |