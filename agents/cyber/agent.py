"""Cyber agent: gateway + tools + store, following analyst/builder.

``dispatch(skill_name, params)`` is the single entry point. The
authorization gate is enforced here for every network skill
(recon, probes, hardening, network_scan): with no config-loaded
authorization store, or with a refused decision, dispatch returns a
``refused`` result and the skill module is never called. Local skills
(code review, defensive analysis, wireless/Azure audits, tooling and
exploit mapping, reports) need no network authorization.

Gateway use follows the analyst pattern (``make_request`` then
``gateway.infer``) and only for the optional ``summarize`` skill.
With no gateway configured, summarize fails cleanly with
``gateway_not_configured`` — never a simulated summary.
"""

from __future__ import annotations

from agents._common import make_request
from agents.cyber import defensive, exploit_map, hardening, network_scan
from agents.cyber import probes as probes_module
from agents.cyber import recon as recon_module
from agents.cyber import reports as reports_module
from agents.cyber import review as review_module
from agents.cyber import tooling, wireless, azure
from tools.workspace_reader.reader import WorkspaceReader

SKILLS = {
    "authorization": {"gated": False, "description": "Check a config authorization entry"},
    "recon": {"gated": True, "description": "Passive recon (headers, DNS, TLS, robots, sitemap, metadata)"},
    "probes": {"gated": True, "description": "Web vulnerability detection probes (SQLi, reflected XSS, CSRF gaps)"},
    "review": {"gated": False, "description": "Local code security review with diff proposals"},
    "hardening": {"gated": True, "description": "Security-header / exposure / directory-listing checks"},
    "report": {"gated": False, "description": "Build and persist a finding report"},
    "network_scan": {"gated": True, "description": "Port/service discovery with in-repo CVE matching"},
    "phishing_analysis": {"gated": False, "description": "Defensive phishing-indicator analysis of a supplied message"},
    "malware_indicators": {"gated": False, "description": "Defensive malware-indicator analysis of supplied file bytes"},
    "tooling": {"gated": False, "description": "Map a finding type to standard tools (knowledge only)"},
    "exploit_map": {"gated": False, "description": "Map a CVE/finding to a Metasploit module name (reporting only)"},
    "wireless_audit": {"gated": False, "description": "Wireless configuration audit (no attacks)"},
    "azure_audit": {"gated": False, "description": "Azure posture checklist on supplied config (no live Azure)"},
    "summarize": {"gated": False, "description": "Summarize findings via the gateway (needs a configured gateway)"},
}

NETWORK_SKILLS = {name for name, spec in SKILLS.items() if spec["gated"]}


class CyberAgent:
    agent_id = "cyber_agent"

    def __init__(self, gateway=None, authorization_store=None, data_dir=None,
                 workspace_root=None) -> None:
        self.gateway = gateway
        self.authorization_store = authorization_store
        self.data_dir = data_dir
        self.workspace_root = workspace_root
        self.report_store = reports_module.ReportStore(data_dir)

    # -- helpers ------------------------------------------------------
    def _refused(self, skill: str, reason: str) -> dict:
        return {"skill": skill, "status": "refused", "reason": reason, "data": None}

    def _target_of(self, params: dict) -> str:
        for key in ("target", "url", "host"):
            if params.get(key):
                return str(params[key])
        return ""

    def _gate(self, skill: str, params: dict):
        """Return a refused dict, or None when the gate passes."""
        if self.authorization_store is None:
            return self._refused(
                skill, "refused: no authorization store configured — network "
                       "skills require entries from configs/agents/authorizations.yaml")
        decision = self.authorization_store.authorize(self._target_of(params), skill)
        if not decision.allowed:
            return self._refused(skill, decision.reason)
        return None

    # -- dispatch -----------------------------------------------------
    def dispatch(self, skill_name: str, params: dict | None = None) -> dict:
        params = dict(params or {})
        if skill_name not in SKILLS:
            return {"skill": skill_name, "status": "error",
                    "reason": f"unknown skill: {skill_name}", "data": None}
        if skill_name in NETWORK_SKILLS:
            refused = self._gate(skill_name, params)
            if refused is not None:
                return refused
        try:
            data = self._run(skill_name, params)
        except PermissionError as exc:
            return self._refused(skill_name, str(exc))
        except Exception as exc:
            return {"skill": skill_name, "status": "error",
                    "reason": f"{type(exc).__name__}: {exc}", "data": None}
        return {"skill": skill_name, "status": "completed", "reason": "", "data": data}

    def _run(self, skill_name: str, params: dict):
        if skill_name == "authorization":
            store = self.authorization_store
            if store is None:
                raise PermissionError("no authorization store configured")
            decision = store.authorize(params.get("target", ""), params.get("action", ""))
            return decision.to_dict()
        if skill_name == "recon":
            return recon_module.recon(params["url"], self.authorization_store,
                                      timeout=params.get("timeout", 5.0))
        if skill_name == "probes":
            return probes_module.run_probes(
                params["url"], self.authorization_store,
                param=params.get("param", "q"), data_dir=self.data_dir,
                max_probes=params.get("max_probes", probes_module.DEFAULT_MAX_PROBES),
                delay_seconds=params.get("delay_seconds", 0.0),
                timeout=params.get("timeout", 5.0))
        if skill_name == "review":
            reader = params.get("reader")
            if reader is None:
                if not self.workspace_root:
                    raise ValueError("review needs a reader or workspace_root")
                reader = WorkspaceReader(self.workspace_root)
            findings = review_module.review_file(reader, params["rel_path"])
            proposals = [p.diff for p in review_module.proposals_for_file(reader, params["rel_path"])]
            return {"findings": findings, "proposals": proposals}
        if skill_name == "hardening":
            return hardening.check_hardening(params["url"], self.authorization_store,
                                             timeout=params.get("timeout", 5.0))
        if skill_name == "network_scan":
            return network_scan.scan_host(params["host"], params.get("ports", []),
                                          self.authorization_store,
                                          timeout=params.get("timeout", 1.0))
        if skill_name == "report":
            return self.report_store.build_and_save(
                params.get("target", ""), params.get("findings", []),
                title=params.get("title"), source_skill=params.get("source_skill", ""))
        if skill_name == "phishing_analysis":
            return defensive.analyze_message(params.get("text", ""),
                                             sender=params.get("sender", ""),
                                             links=params.get("links"),
                                             attachments=params.get("attachments"))
        if skill_name == "malware_indicators":
            data = params.get("data")
            if data is None:
                raise ValueError("malware_indicators needs 'data' bytes")
            if isinstance(data, str):
                data = data.encode("utf-8")
            return defensive.analyze_file_bytes(data, params.get("filename", ""))
        if skill_name == "tooling":
            return {"tools": tooling.tools_for_finding(params.get("finding_type", ""))}
        if skill_name == "exploit_map":
            if params.get("cve"):
                return {"mapping": exploit_map.map_cve(params["cve"])}
            return {"mappings": exploit_map.map_finding(params.get("finding", {}))}
        if skill_name == "wireless_audit":
            return wireless.audit_wireless_config(params.get("config", {}))
        if skill_name == "azure_audit":
            return azure.audit_azure_config(params.get("config", {}))
        if skill_name == "summarize":
            if self.gateway is None:
                raise RuntimeError("gateway_not_configured: no gateway was "
                                   "supplied to CyberAgent, so no summary "
                                   "can be produced")
            request = make_request(self.agent_id, "generate", "summarize",
                                   params.get("text", ""), preferred_group="fast_general")
            return self.gateway.infer(request)["output"]
        raise ValueError(f"unhandled skill: {skill_name}")

    # Convenience wrappers (thin, dispatch-backed)
    def check_authorization(self, target: str, action: str) -> dict:
        return self.dispatch("authorization", {"target": target, "action": action})
