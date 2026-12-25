"""LangChain tools (plain functions if langchain_core absent)."""
from __future__ import annotations

import json

from .finality import fork_choice, quorum
from .pos import simulate_selection, slashing_conditions
from .pow import retarget, target_from_difficulty, time_to_block

SYSTEM_PROMPT = """You are the consensus + finality agent (Crypto
Algorithms Team).
- Arithmetic over supplied parameters; formulas stated with results.
- PoS selection here is a labeled synthetic seeded simulation, never a
  real chain's proposer schedule.
- Fork-choice ties are reported as ties, not broken by invention.
- Secret-shaped input refused without echo. Missing data unavailable,
  never invented. Synthetic data called synthetic."""


def pow_target(difficulty: float) -> str:
    """Target + expected hashes for a difficulty."""
    return json.dumps(target_from_difficulty(difficulty), default=str)


def pow_time_to_block(difficulty: float, hashrate_hps: float) -> str:
    """Expected seconds per block at a supplied hashrate."""
    return json.dumps(time_to_block(difficulty, hashrate_hps),
                      default=str)


def pow_retarget(old_difficulty: float, actual_timespan_s: float,
                 target_timespan_s: float) -> str:
    """Bitcoin-style difficulty adjustment with 4x clamp."""
    return json.dumps(retarget(old_difficulty, actual_timespan_s,
                               target_timespan_s), default=str)


def finality_quorum(total_weight: int, attested_weight: int = -1) -> str:
    """2/3 finality quorum; attested_weight -1 means not supplied."""
    return json.dumps(quorum(total_weight,
                             None if attested_weight < 0
                             else attested_weight), default=str)


def pos_simulate(validators_json: str, slots: int = 20,
                 seed: int = 713) -> str:
    """SYNTHETIC seeded stake-weighted selection simulation."""
    d = json.loads(validators_json)
    vals = d.get("validators") if isinstance(d, dict) else d
    return json.dumps(simulate_selection(vals, slots, seed), default=str)


def fork_choice_tool(chains_json: str) -> str:
    """Heaviest-chain fork choice over supplied chain summaries."""
    d = json.loads(chains_json)
    return json.dumps(fork_choice(d.get("chains") if isinstance(d, dict)
                                  else d), default=str)


def slashing_explainer() -> str:
    """General PoS slashing conditions (protocol penalties vary)."""
    return json.dumps(slashing_conditions(), default=str)


try:
    from langchain_core.tools import tool
    pow_target = tool(pow_target)
    pow_time_to_block = tool(pow_time_to_block)
    pow_retarget = tool(pow_retarget)
    finality_quorum = tool(finality_quorum)
    pos_simulate = tool(pos_simulate)
    fork_choice_tool = tool(fork_choice_tool)
    slashing_explainer = tool(slashing_explainer)
except ImportError:
    pass

TOOLS = [pow_target, pow_time_to_block, pow_retarget, finality_quorum,
         pos_simulate, fork_choice_tool, slashing_explainer]
