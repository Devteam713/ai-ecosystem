"""Network scanning, Nmap/Nessus-style — stdlib only, detection only.

Implemented with ``socket`` connect + read-only banner grabs; this
module does NOT shell out to nmap, nessus, or any third-party binary
(those are not part of this repo and the sandbox never executes).
Vulnerability matching uses a small IN-REPO knowledge base below, not
a live CVE feed — that is a stated limitation: matches are "possible"
by port/banner, never confirmed, and an absent match means "not in
this small list", not "safe".

Requires gate approval for ``network_scan``. Read-only: a connect and
a banner read change no server state.
"""

from __future__ import annotations

import socket

from agents.cyber.authorization import require_authorization

DEFAULT_TIMEOUT = 1.0
DEFAULT_BANNER_TIMEOUT = 0.5
MAX_PORTS = 100

PORT_SERVICES = {
    21: "ftp", 22: "ssh", 23: "telnet", 25: "smtp", 53: "dns",
    80: "http", 110: "pop3", 143: "imap", 443: "https",
    445: "smb", 993: "imaps", 995: "pop3s", 1433: "mssql",
    3306: "mysql", 5432: "postgresql", 6379: "redis",
    8080: "http-proxy", 8443: "https-alt",
}

# Small in-repo knowledge base — NOT a live feed, NOT exhaustive.
# Each entry: (banner substring or None for port-only, CVE, note).
CVE_KNOWLEDGE = [
    (None, 21, "CLEARtext-FTP", "FTP transmits credentials in cleartext; prefer SFTP/FTPS."),
    (None, 23, "CLEARtext-TELNET", "Telnet transmits everything in cleartext; disable it."),
    ("Apache/2.4.49", None, "CVE-2021-41773",
     "Apache 2.4.49 path traversal / RCE — upgrade Apache."),
    ("Apache/2.4.50", None, "CVE-2021-42013",
     "Apache 2.4.50 path traversal / RCE — upgrade Apache."),
    ("OpenSSH_7.2", None, "CVE-2016-10009",
     "Old OpenSSH version with known issues — upgrade OpenSSH."),
    ("vsFTPd 2.3.4", None, "CVE-2011-2523",
     "vsFTPd 2.3.4 backdoor — replace this build immediately."),
    ("SMB", 445, "CVE-2017-0144",
     "SMBv1 / EternalBlue class issue — disable SMBv1 and patch."),
]


def match_cves(service: str, banner: str, port: int) -> list[dict]:
    matches = []
    for banner_sub, kb_port, cve, note in CVE_KNOWLEDGE:
        if kb_port is not None and kb_port != port:
            continue
        if banner_sub is not None and banner_sub.lower() not in banner.lower():
            continue
        matches.append({"cve": cve, "note": note, "matched_by": "port/banner",
                        "confirmed": False})
    return matches


def _grab_banner(sock: socket.socket, port: int, timeout: float) -> str:
    sock.settimeout(timeout)
    try:
        data = sock.recv(1024)
        if data:
            return data.decode("utf-8", errors="replace").strip()[:500]
    except Exception:
        pass
    # HTTP-style services only speak after a request; a HEAD is read-only.
    if port in (80, 8080, 8443, 443):
        try:
            sock.sendall(b"HEAD / HTTP/1.0\r\nHost: localhost\r\n\r\n")
            data = sock.recv(1024)
            return data.decode("utf-8", errors="replace").strip()[:500]
        except Exception:
            return ""
    return ""


def scan_host(host: str, ports, authorization, timeout: float = DEFAULT_TIMEOUT,
              banner_timeout: float = DEFAULT_BANNER_TIMEOUT) -> dict:
    """Connect-scan ``ports`` on ``host`` (gated, read-only)."""
    require_authorization(authorization, host, "network_scan")
    port_list = list(ports or [])
    if len(port_list) > MAX_PORTS:
        raise ValueError(f"port list capped at {MAX_PORTS} ports per run")
    for port in port_list:
        if not isinstance(port, int) or not (1 <= port <= 65535):
            raise ValueError(f"invalid port: {port!r}")
    results = []
    for port in port_list:
        entry = {"port": port, "open": False, "service": PORT_SERVICES.get(port, "unknown"),
                 "banner": "", "cve_matches": [], "error": None}
        try:
            with socket.create_connection((host, port), timeout=timeout) as sock:
                entry["open"] = True
                entry["banner"] = _grab_banner(sock, port, banner_timeout)
        except Exception as exc:
            entry["error"] = f"{type(exc).__name__}"
        if entry["open"]:
            entry["cve_matches"] = match_cves(entry["service"], entry["banner"], port)
        results.append(entry)
    return {
        "target": host,
        "ports_scanned": len(port_list),
        "open_ports": [r for r in results if r["open"]],
        "results": results,
        "cve_database_note": "In-repo knowledge base only (see CVE_KNOWLEDGE); "
                             "not a live feed and not exhaustive. Matches are "
                             "possible, never confirmed.",
    }
