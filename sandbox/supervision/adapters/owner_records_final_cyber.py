#!/usr/bin/env python3
"""Owner-records adapter, final cyber subset (4 supplied agents).

security-awareness: REAL register anchored in MEMORY.md (solo operator;
family lockdown pending after 3 compromises, Malwarebytes installed
2026-12-12). One pending training/lockdown record for the one anchored
person, 0 completed, 0 campaigns/policies/calendar -- nothing invented.

signatures-keys: supplied TEST triple only. A throwaway secp256k1 test
keypair is generated in-process, used once to sign a labeled test hash,
and discarded; only the public triple (public_key/msg_hash/r/s), labeled
synthetic/test-vector in the input file, reaches the verify-only CLI.
Never Erik's keys; no private key is stored, logged, or summarized.

sustainability-esg: public cited emission factors (US EPA GHG Emission
Factors Hub 2025, last modified 2025-01-15) supplied as factor records
with activity_amount=null -- Erik has no activity data on record (the
2008 Altima is anchored but no mileage/fuel), so every record is
excluded by the CLI for missing activity and the emissions total stays
unavailable, never a fake zero. EPA factors are kg CO2 (combustion
only, CH4/N2O separate in the Hub), labeled as such in factor_unit.

zk-concepts: supplied labeled synthetic circuit
(examples/synthetic_circuit.json, _synthetic=true checked at run time)
run through check + cost. proof_generated stays false.

run() -> list[{agent, ok, source, summary(counts only numeric), error}]
Does not touch live.py/feed and pushes nothing.
"""
from __future__ import annotations

import datetime
import hashlib
import hmac
import json
import os
import secrets
import subprocess
import tempfile

WS = os.path.expanduser("~/workspace")
HOME = os.path.expanduser("~")
AS_OF = datetime.date.today().isoformat()

EPA_PDF = ("US EPA, Emission Factors for Greenhouse Gas Inventories "
           "(GHG Emission Factors Hub 2025, last modified 2025-01-15), "
           "https://www.epa.gov/system/files/documents/2025-01/"
           "ghg-emission-factors-hub-2025.pdf")


class Missing(Exception):
    pass


def read(path):
    with open(os.path.join(HOME, path), encoding="utf-8",
              errors="replace") as f:
        return f.read()


def anchor(text, *needles, what="record"):
    for n in needles:
        if n not in text:
            raise Missing(f"source anchor missing for {what}: {n!r} "
                          "(record no longer in memory; re-supply it)")


class Runner:
    def __init__(self, tmp):
        self.tmp = tmp

    def write(self, name, obj):
        path = os.path.join(self.tmp, name)
        with open(path, "w") as f:
            f.write(obj if isinstance(obj, str) else json.dumps(obj))
        return path

    def cli(self, agent, *args):
        p = subprocess.run(["python3", *args], cwd=os.path.join(WS, agent),
                           capture_output=True, text=True, timeout=60)
        if p.returncode != 0:
            raise Missing(f"CLI exit {p.returncode}: {p.stderr.strip()[-200:]}")
        try:
            return json.loads(p.stdout)
        except Exception:
            return {}


def ok(agent, source, summary):
    assert all(isinstance(v, (int, float)) and not isinstance(v, bool)
               for v in summary.values()), f"{agent} summary not counts-only"
    return {"agent": agent, "ok": True, "source": source,
            "summary": summary, "error": None}


def not_ok(agent, source, error):
    return {"agent": agent, "ok": False, "source": source,
            "summary": {"records_supplied": 0}, "error": error}


# --- secp256k1 test-vector signing (throwaway test key only) --------------
_P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
_G = (0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
      0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8)


def _add(a, b):
    if a is None:
        return b
    if b is None:
        return a
    x1, y1 = a
    x2, y2 = b
    if x1 == x2 and (y1 + y2) % _P == 0:
        return None
    if a == b:
        m = (3 * x1 * x1) * pow(2 * y1, _P - 2, _P) % _P
    else:
        m = (y2 - y1) * pow((x2 - x1) % _P, _P - 2, _P) % _P
    x3 = (m * m - x1 - x2) % _P
    return x3, (m * (x1 - x3) - y1) % _P


def _mul(k, point=_G):
    out = None
    while k:
        if k & 1:
            out = _add(out, point)
        point = _add(point, point)
        k >>= 1
    return out


def test_signature_triple():
    """One labeled synthetic/test vector; test private key never leaves
    this function and is never stored or returned."""
    priv = secrets.randbelow(_N - 1) + 1  # throwaway TEST key only
    pub_x, pub_y = _mul(priv)
    msg_hash = hashlib.sha256(
        b"TEST VECTOR ONLY - signatures-keys-agent adapter self-check, "
        b"not a real wallet, identity, or transaction").digest()
    z = int.from_bytes(msg_hash, "big")
    # RFC6979-style deterministic nonce (HMAC-SHA256), low-s normalized.
    bx = priv.to_bytes(32, "big") + (z % _N).to_bytes(32, "big")
    v, k_state = b"\x01" * 32, b"\x00" * 32
    k_state = hmac.new(k_state, v + b"\x00" + bx, hashlib.sha256).digest()
    v = hmac.new(k_state, v, hashlib.sha256).digest()
    k_state = hmac.new(k_state, v + b"\x01" + bx, hashlib.sha256).digest()
    v = hmac.new(k_state, v, hashlib.sha256).digest()
    while True:
        v = hmac.new(k_state, v, hashlib.sha256).digest()
        nonce = int.from_bytes(v, "big")
        if 1 <= nonce < _N:
            r = _mul(nonce)[0] % _N
            if r:
                s = pow(nonce, _N - 2, _N) * (z + r * priv) % _N
                if s:
                    break
        k_state = hmac.new(k_state, v + b"\x00", hashlib.sha256).digest()
        v = hmac.new(k_state, v, hashlib.sha256).digest()
    if s > _N // 2:
        s = _N - s  # BIP146 low-s
    del priv
    return {
        "_synthetic": True,
        "label": "SYNTHETIC TEST VECTOR ONLY - throwaway test keypair "
                 "generated locally by the adapter and discarded; not "
                 "Erik's key, not a real wallet or identity",
        "public_key": ("03" if pub_y & 1 else "02") + f"{pub_x:064x}",
        "msg_hash": msg_hash.hex(),
        "r": f"{r:064x}",
        "s": f"{s:064x}",
    }


def run():
    memory = read("MEMORY.md")
    results = []

    with tempfile.TemporaryDirectory(prefix="owner-records-final-cyber-") as tmp:
        r = Runner(tmp)

        def attempt(agent, source, fn):
            try:
                results.append(ok(agent, source, fn()))
            except Missing as e:
                results.append(not_ok(agent, source, str(e)))
            except Exception as e:  # fail closed, never invented
                results.append(not_ok(agent, source,
                                      f"{type(e).__name__}: {e}"))

        # 1 security-awareness: real register, 1 anchored pending person
        def secaware():
            anchor(memory, "Grandma's lockdown awaiting Erik's visit findings",
                   "Hacked 3 times", "Dad installed Malwarebytes 2026-12-12",
                   what="family lockdown register")
            bundle = {
                "as_of": AS_OF,
                "campaigns": [],  # no simulations ever sent (tracker only)
                "training": [{
                    "person_id": "family-member-1",
                    "department": "family",
                    "course": "Family security lockdown checklist "
                              "(pending visit findings)",
                    "completed": False,
                    # no due_date on record -> omitted, not invented
                }],
                "policies": [],
                "calendar": [],
            }
            p = r.write("secaware.json", bundle)
            out = r.cli("security-awareness-agent", "-m", "secaware",
                        "analyze", p)
            counts = out.get("coverage", {}).get("counts", {})
            training = out.get("training", {})
            return {
                "people_in_register": counts.get("training", 0),
                "training_records": training.get("records", 0),
                "training_completed": training.get("completed", 0),
                "training_not_completed": training.get("not_completed", 0),
                "campaigns": counts.get("campaigns", 0),
                "policies": counts.get("policies", 0),
                "calendar_items": counts.get("calendar", 0),
                "family_compromises_on_record": 3,
                "malwarebytes_installs_on_record": 1,
            }
        attempt("security-awareness-agent",
                "MEMORY.md: solo operator; grandma lockdown awaiting visit "
                "findings, hacked 3 times, Malwarebytes installed "
                "2026-12-12 -- 1 pending lockdown/training record, "
                "0 completed, 0 campaigns/policies/calendar (honest zeros)",
                secaware)

        # 2 signatures-keys: labeled synthetic TEST triple, verify-only CLI
        def sigkeys():
            p = r.write("test_signature.json", test_signature_triple())
            out = r.cli("signatures-keys-agent", "-m", "sigkeys",
                        "verify", "--file", p)
            if not out.get("valid"):
                raise Missing("test vector did not verify via CLI")
            return {
                "test_vectors_supplied": 1,
                "synthetic_test_vectors": 1,
                "signatures_valid": 1 if out.get("valid") else 0,
                "high_s_flagged": 1 if out.get("s_malleability", {})
                                      .get("s_is_high") else 0,
                "real_keys_supplied": 0,
            }
        attempt("signatures-keys-agent",
                "SYNTHETIC TEST VECTOR ONLY: throwaway test secp256k1 "
                "keypair generated locally, test hash signed, triple "
                "verified via agent CLI; test key discarded, never "
                "Erik's keys, 0 real keys supplied",
                sigkeys)

        # 3 sustainability-esg: cited EPA factors, no activity on record
        def esg():
            anchor(memory, "2008 Nissan Altima 3.5 SE",
                   what="Altima record (vehicle only, no mileage/fuel)")
            # kg CO2, combustion only; CH4/N2O are separate Hub columns.
            factors = [
                ("EPA-GASOLINE", "scope_1", "mobile_combustion_gasoline",
                 "gallon", 8.78, "kgCO2 per gallon (CO2 only)",
                 f"{EPA_PDF} Table 2 Mobile Combustion CO2: Motor "
                 "Gasoline 8.78 kg CO2 per gallon (tank-to-wheel)"),
                ("EPA-DIESEL", "scope_1", "mobile_combustion_diesel",
                 "gallon", 10.21, "kgCO2 per gallon (CO2 only)",
                 f"{EPA_PDF} Table 2 Mobile Combustion CO2: Diesel "
                 "Fuel 10.21 kg CO2 per gallon (tank-to-wheel)"),
                ("EPA-NATGAS", "scope_1", "stationary_combustion_natural_gas",
                 "mmBtu", 53.06, "kgCO2 per mmBtu (CO2 only)",
                 f"{EPA_PDF} Table 1 Stationary Combustion: Natural Gas "
                 "53.06 kg CO2 per mmBtu"),
                ("EPA-ELEC-US", "scope_2", "purchased_electricity_us_average",
                 "kWh", round(771.5 * 0.45359237 / 1000, 6),
                 "kgCO2 per kWh (CO2 only)",
                 f"{EPA_PDF} Table 6 Electricity (eGRID2023): US Average "
                 "total output 771.5 lb CO2 per MWh = 0.349947 kg CO2 "
                 "per kWh (771.5 x 0.45359237 / 1000)"),
                ("EPA-ELEC-ERCT", "scope_2",
                 "purchased_electricity_ercot_alternative",
                 "kWh", round(738.0 * 0.45359237 / 1000, 6),
                 "kgCO2 per kWh (CO2 only)",
                 f"{EPA_PDF} Table 6 Electricity (eGRID2023): ERCT "
                 "ERCOT All total output 738.0 lb CO2 per MWh = "
                 "0.334751 kg CO2 per kWh (738.0 x 0.45359237 / 1000); "
                 "regional alternative to US average, not additive"),
            ]
            bundle = {
                "_label": "Cited EPA emission factors supplied; NO activity "
                          "data on record (activity_amount null) - "
                          "emissions total unavailable, not zero",
                "activity": [{
                    "id": fid, "scope": scope, "category": cat,
                    "period": "no-activity-supplied",
                    "activity_amount": None, "activity_unit": unit,
                    "factor": factor, "factor_unit": funit,
                    "factor_source": cite,
                } for fid, scope, cat, unit, factor, funit, cite in factors],
                "resources": [], "goals": [], "disclosures": [],
            }
            p = r.write("esg.json", bundle)
            out = r.cli("sustainability-esg-agent", "-m", "esg",
                        "report", p, "--format", "json")
            em = out.get("emissions", {})
            topics = out.get("disclosures", {}).get("topics", [])
            return {
                "cited_factors_supplied": em.get("record_count", len(factors)),
                "activity_records_with_amount": em.get("included_count", 0),
                "records_excluded_missing_activity":
                    len(em.get("excluded", [])),
                "vehicles_on_record_no_mileage": 1,
                "resource_records": out.get("resources", {})
                                       .get("record_count", 0),
                "goals": out.get("goals", {}).get("goal_count", 0),
                "disclosure_topics": len(topics),
                "disclosures_done": sum(
                    1 for t in topics
                    if (t.get("status") or {}).get("value") == "done"),
            }
        attempt("sustainability-esg-agent",
                "EPA GHG Emission Factors Hub 2025 cited factors "
                "(gasoline 8.78, diesel 10.21 kgCO2/gal Table 2; natural "
                "gas 53.06 kgCO2/mmBtu Table 1; electricity eGRID2023 "
                "US 771.5 / ERCT 738.0 lbCO2/MWh Table 6); Erik activity "
                "honest empty -- Altima on record, no mileage/fuel/kWh, "
                "so total unavailable, not zero",
                esg)

        # 4 zk-concepts: labeled synthetic circuit, check + cost
        def zk():
            path = os.path.join(WS, "zk-concepts-agent", "examples",
                                "synthetic_circuit.json")
            with open(path) as f:
                circuit = json.load(f)
            if circuit.get("_synthetic") is not True:
                raise Missing("example circuit not labeled _synthetic")
            chk = r.cli("zk-concepts-agent", "-m", "zkconcepts",
                        "check", "examples/synthetic_circuit.json")
            cost = r.cli("zk-concepts-agent", "-m", "zkconcepts", "cost",
                         "--mul-gates", str(chk.get("mul_gates", 0)),
                         "--add-gates", str(chk.get("add_gates", 0)))
            return {
                "synthetic_circuits_supplied": 1,
                "gates": chk.get("gate_count", 0),
                "mul_gates": chk.get("mul_gates", 0),
                "add_gates": chk.get("add_gates", 0),
                "witness_satisfied": 1 if chk.get("satisfied") else 0,
                "failing_gates": len(chk.get("failing_gates", [])),
                "estimated_constraints":
                    cost.get("estimated_constraints", 0),
                "proofs_generated": 0,
            }
        attempt("zk-concepts-agent",
                "SYNTHETIC supplied example only: "
                "zk-concepts-agent/examples/synthetic_circuit.json "
                "(_synthetic=true, out=x^2+x+5, x=3) run check+cost; "
                "no real witness, proof_generated=false",
                zk)

    return results


if __name__ == "__main__":
    rows = run()
    for row in rows:
        print(f"{row['agent']}: {'OK' if row['ok'] else 'NOT-OK'} "
              f"{row['summary']}" + (f" error={row['error']}"
                                     if row["error"] else ""))
        print(f"  source: {row['source']}")
    print(f"total={len(rows)} ok={sum(r['ok'] for r in rows)} "
          f"not_ok={sum(not r['ok'] for r in rows)}")
