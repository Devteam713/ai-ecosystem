"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from .hashes import hash_all, hash_input
from .merkle import merkle_proof, merkle_root, merkle_verify

SYSTEM_PROMPT = """You are the hash + Merkle agent (Crypto Algorithms Team).
- Offline computation over supplied input only. No keys, no network.
- sha3-256 (FIPS) is NOT keccak256; never conflate them.
- Merkle odd-node convention (duplicate, Bitcoin-style) is stated with
  every root/proof; other conventions give different roots.
- Secret-shaped input is refused without echo. Missing data is
  unavailable, never invented. Synthetic data is called synthetic."""


def hash_text(algorithm: str, text: str) -> str:
    """Digest of text: sha256|double-sha256|sha3-256|keccak256."""
    return json.dumps(hash_input(algorithm, text=text), default=str)


def hash_everything(text: str) -> str:
    """All four digests of one text input."""
    return json.dumps(hash_all(text=text), default=str)


def merkle_root_tool(leaves_json: str) -> str:
    """Merkle root of a JSON list of leaf strings."""
    return json.dumps(merkle_root(leaves=json.loads(leaves_json)),
                      default=str)


def merkle_proof_tool(leaves_json: str, index: int) -> str:
    """Inclusion proof for leaf index in a JSON list of leaves."""
    return json.dumps(merkle_proof(index, leaves=json.loads(leaves_json)),
                      default=str)


def merkle_verify_tool(verify_json: str) -> str:
    """Verify {leaf, proof, root_hex} JSON."""
    d = json.loads(verify_json)
    return json.dumps(merkle_verify(d.get("leaf"), d.get("leaf_hash"),
                                    d.get("proof"), d.get("root_hex")),
                      default=str)


try:
    from langchain_core.tools import tool
    hash_text = tool(hash_text)
    hash_everything = tool(hash_everything)
    merkle_root_tool = tool(merkle_root_tool)
    merkle_proof_tool = tool(merkle_proof_tool)
    merkle_verify_tool = tool(merkle_verify_tool)
except ImportError:
    pass

TOOLS = [hash_text, hash_everything, merkle_root_tool, merkle_proof_tool,
         merkle_verify_tool]
