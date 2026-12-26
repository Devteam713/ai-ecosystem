"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from .graph import fan_analysis, parse_graph, trace_flow
from .heuristics import (common_input_clusters, peel_chains, risk_flags)

SYSTEM_PROMPT = """You are the on-chain forensics agent (Crypto
Algorithms Team). Defensive, supplied-graph only:
- Analyze ONLY the transaction graph supplied. No live chain fetching,
  no external attribution databases, no deanonymization claims.
- Every finding is a heuristic, not proof of ownership, identity, or
  wrongdoing; state the caveats (CoinJoin/exchange/shared custody).
- Privacy-tool shapes (CoinJoin/peel) are not evidence of wrongdoing.
- Secret-shaped input refused without echo. Missing data unavailable.
  Synthetic demo graph called synthetic."""


def _txs(graph_json):
    return parse_graph(json.loads(graph_json))


def analyze_graph(graph_json: str) -> str:
    """Fan analysis + clusters + peel chains + flags (heuristics)."""
    txs = _txs(graph_json)
    return json.dumps({"fan": fan_analysis(txs),
                       "clusters": common_input_clusters(txs),
                       "peel": peel_chains(txs),
                       "flags": risk_flags(txs),
                       "heuristic_not_proof": True}, default=str)


def cluster_addresses(graph_json: str) -> str:
    """Common-input clustering heuristic with caveats."""
    return json.dumps(common_input_clusters(_txs(graph_json)),
                      default=str)


def find_peel_chains(graph_json: str) -> str:
    """Peel-chain heuristic with caveats."""
    return json.dumps(peel_chains(_txs(graph_json)), default=str)


def trace_flow_tool(graph_json: str, address: str,
                    direction: str = "forward",
                    max_depth: int = 10) -> str:
    """BFS flow trace over the supplied graph."""
    return json.dumps(trace_flow(_txs(graph_json), address, max_depth,
                                 direction), default=str)


try:
    from langchain_core.tools import tool
    analyze_graph = tool(analyze_graph)
    cluster_addresses = tool(cluster_addresses)
    find_peel_chains = tool(find_peel_chains)
    trace_flow_tool = tool(trace_flow_tool)
except ImportError:
    pass

TOOLS = [analyze_graph, cluster_addresses, find_peel_chains,
         trace_flow_tool]
