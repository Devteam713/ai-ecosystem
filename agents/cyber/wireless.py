"""Wireless security audit — configuration checklist only.

Evaluates a SUPPLIED wireless configuration dict (encryption type,
auth mode, WPS, password strength signals, management-frame
protection) against a checklist and reports weaknesses. NO wireless
attacks are performed or even attempted: no deauthentication, no
handshake capture, no cracking — those need radio hardware and
physical proximity and are out of scope for this software agent.
Testing uses sample config dicts, never a live radio.

Config fields (all optional; missing fields are reported as unknown,
not assumed safe):
  encryption: "WPA3" | "WPA2" | "WPA" | "WEP" | "open" | None
  auth: "SAE" | "PSK" | "802.1X" | "open" | None
  wps_enabled: bool
  password_length: int (0 if unknown)
  management_frame_protection: bool
  ssid_hidden: bool (informational only — hiding an SSID is not security)
"""

from __future__ import annotations


def audit_wireless_config(config: dict) -> dict:
    cfg = config or {}
    encryption = str(cfg.get("encryption") or "").upper()
    auth = str(cfg.get("auth") or "").upper()
    wps = bool(cfg.get("wps_enabled"))
    pw_len = cfg.get("password_length") or 0
    mfp = bool(cfg.get("management_frame_protection"))
    checks: list[dict] = []

    def add(check, result, severity, evidence, fix):
        checks.append({"check": check, "result": result, "severity": severity,
                       "evidence": evidence, "fix": fix})

    if encryption in ("", "OPEN"):
        add("encryption", "fail", "critical", "Network is open or encryption unknown",
            "Use WPA3 (or WPA2-AES at minimum); never run an open network "
            "for trusted use.")
    elif encryption == "WEP":
        add("encryption", "fail", "critical", "WEP is broken and trivially crackable",
            "Replace WEP with WPA3/WPA2-AES; replace hardware if it cannot.")
    elif encryption == "WPA":
        add("encryption", "fail", "high", "WPA (TKIP) is deprecated and weak",
            "Move to WPA2-AES or WPA3.")
    elif encryption == "WPA2":
        add("encryption", "pass", "low", "WPA2-AES in use",
            "Prefer WPA3 where clients support it.")
    elif encryption == "WPA3":
        add("encryption", "pass", "low", "WPA3 in use", "")
    else:
        add("encryption", "fail", "medium", f"Unrecognized encryption value: {encryption}",
            "Confirm the network uses WPA3 or WPA2-AES.")

    if auth in ("", "OPEN"):
        add("auth_mode", "fail", "critical", "No authentication",
            "Require WPA3-SAE or 802.1X authentication.")
    elif auth == "SAE":
        add("auth_mode", "pass", "low", "WPA3-SAE authentication", "")
    elif auth == "PSK":
        if pw_len and pw_len < 12:
            add("auth_mode", "fail", "high",
                f"PSK with a short passphrase ({pw_len} chars)",
                "Use a passphrase of at least 20 random characters.")
        else:
            add("auth_mode", "pass", "low", "PSK authentication", "")
    elif auth == "802.1X":
        add("auth_mode", "pass", "low", "802.1X enterprise authentication", "")
    else:
        add("auth_mode", "fail", "medium", f"Unrecognized auth value: {auth}",
            "Confirm the auth mode is SAE, PSK with a long passphrase, or 802.1X.")

    add("wps", "fail" if wps else "pass", "high" if wps else "low",
        "WPS is enabled" if wps else "WPS is disabled",
        "Disable WPS (PIN method is brute-forceable)." if wps else "")
    add("management_frame_protection", "pass" if mfp else "fail",
        "low" if mfp else "medium",
        "Management frame protection enabled" if mfp else
        "Management frame protection off or unknown",
        "" if mfp else "Enable protected management frames (802.11w) where supported.")
    if cfg.get("ssid_hidden"):
        add("ssid_hidden", "info", "low",
            "SSID hiding is set (not a security control)",
            "Do not rely on hidden SSIDs; encryption and auth are the controls.")
    failed = [c for c in checks if c["result"] == "fail"]
    return {
        "config": {"encryption": encryption, "auth": auth, "wps_enabled": wps},
        "checks": checks,
        "passed": sum(1 for c in checks if c["result"] == "pass"),
        "failed": len(failed),
        "findings": [{"type": c["check"], "severity": c["severity"],
                      "evidence": c["evidence"], "fix": c["fix"]} for c in failed],
        "audit_note": "Configuration audit only. No wireless attack, capture, "
                      "or cracking was performed.",
    }
