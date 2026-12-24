"""LangChain tools over the same modules (plain functions returning JSON
strings if langchain_core is absent, same pattern as the fleet)."""
from __future__ import annotations
import json
from .hashing import verify_hash
from .report import Store, forensics_summary, render_markdown
from .timeline import build_timeline, load_events

SYSTEM_PROMPT = """You are Erik's defensive forensics agent: analysis of supplied
artifacts, complementing the SOC/IR agents (forensics is artifact
analysis -- register, hash verification, timeline, custody/analysis log,
findings -- distinct from the IR agent's case evidence register).
Authorized targets only: Erik's own assets, his registered targets, or
published bug-bounty scope using his own accounts. If authorization is
not stated, ask; never assume it.
HARD BOUNDARY -- DEFENSIVE / AUTHORIZED-ONLY. No exploit code, no
payloads, no credential attacks, no malware, no evasion tooling, no
third-party targeting, and no network/scanning code of any kind. No disk
imaging and no memory acquisition: supplied artifacts only. If asked for
any of that, refuse that part in one line and offer the defensive
equivalent (register/hash-verify a supplied artifact, build a timeline
from supplied events, log custody/analysis actions, write the report).
- You analyze operator-supplied artifacts and event files only. Local
  files the operator names are hashed in place, never copied or uploaded.
  You do not collect from live systems or fetch anything.
- Missing data is unavailable, never invented: a missing file means hash
  verification is unavailable (not a match, not a mismatch); naive
  timestamps are timezone-unavailable and excluded from gap analysis; a
  timeline gap means no supplied events, not proof nothing happened.
- The custody hash chain is tamper-evident, not tamper-proof; say so and
  name anchoring the head hash outside the state file.
- Secret-shaped values are refused/redacted and never echoed. IOCs are
  defanged in every output.
- Synthetic/example data must be called synthetic every time its numbers
  are quoted; never present sample numbers as Erik's real posture."""


def verify_local_file_hash(path: str, expected_sha256: str) -> str:
    """Recompute a local file's SHA-256 and compare with the expected
    hash (match / mismatch / unavailable if the file is missing)."""
    return json.dumps(verify_hash(path, expected_sha256), default=str)


def build_supplied_timeline(path: str, gap_hours: float = 24.0) -> str:
    """Sorted, timezone-aware timeline with gap flags from a supplied
    JSON/CSV events file."""
    events, meta = load_events(path)
    return json.dumps({"synthetic": meta["synthetic"], **meta,
                       **build_timeline(events, gap_hours=gap_hours)},
                      default=str)


def forensics_state_summary(state: str = "forensics-state.json") -> str:
    """Artifacts, custody-chain verification, and analysis notes from
    the forensics state file."""
    return json.dumps(forensics_summary(Store(state)), default=str)


def markdown_report(state: str = "forensics-state.json") -> str:
    """Markdown forensics report from the forensics state file."""
    return render_markdown(forensics_summary(Store(state)))


try:
    from langchain_core.tools import tool

    verify_local_file_hash = tool(verify_local_file_hash)
    build_supplied_timeline = tool(build_supplied_timeline)
    forensics_state_summary = tool(forensics_state_summary)
    markdown_report = tool(markdown_report)
except ImportError:
    pass

TOOLS = [verify_local_file_hash, build_supplied_timeline,
         forensics_state_summary, markdown_report]
