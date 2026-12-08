#!/usr/bin/env python3
"""Generate clearly labelled synthetic records for the portfolio demo.

Two records show post-quantum ("safe") certificates so the dashboard has a
mix. Three records simulate an internal certificate source to show that the
model is multi-source. None of these are real discovered assets.
"""

import json
from datetime import datetime, timedelta, timezone

from cert_scanner import priority_for, recommended_action, score_risk

OUTPUT = "demo_extra_records.json"
NOW = datetime.now(timezone.utc)


def make(record_key, hostname, port, source, algorithm, key_size, signature,
         status, days, exposure, criticality, owner, subject, issuer):
    base = 0 if status == "safe" else 50
    score = score_risk(base, key_size, algorithm, days, exposure, criticality)
    return {
        "record_key": record_key,
        "source": source,
        "hostname": hostname,
        "port": port,
        "exposure": exposure,
        "criticality": criticality,
        "owner": owner,
        "subject": subject,
        "issuer": issuer,
        "algorithm": algorithm,
        "key_size": key_size,
        "signature_algorithm": signature,
        "valid_from": (NOW - timedelta(days=365)).isoformat(),
        "valid_to": (NOW + timedelta(days=days)).isoformat(),
        "days_to_expiry": days,
        "quantum_status": status,
        "risk_score": score,
        "priority": priority_for(score),
        "recommended_action": recommended_action(status, days),
        "last_scanned": NOW.isoformat(),
        "scan_status": "demo_synthetic",
        "error": "",
    }


records = [
    make("demo-pqc-ml-dsa.example:443", "demo-pqc-ml-dsa.example", 443,
         "demo_synthetic_pqc", "ML-DSA-44", None, "ML-DSA-44", "safe", 300,
         "internet-facing", "medium", "unassigned",
         "CN=demo-pqc-ml-dsa.example", "CN=Synthetic PQC Demo CA"),
    make("demo-pqc-slh-dsa.example:443", "demo-pqc-slh-dsa.example", 443,
         "demo_synthetic_pqc", "SLH-DSA-SHA2-128s", None, "SLH-DSA-SHA2-128s",
         "safe", 400, "internal", "low", "unassigned",
         "CN=demo-pqc-slh-dsa.example", "CN=Synthetic PQC Demo CA"),
    make("internal-pki-app01.corp:443", "internal-pki-app01.corp", 443,
         "simulated_internal", "RSA", 2048, "sha256WithRSAEncryption",
         "quantum-vulnerable", 120, "internal", "high", "Service Desk",
         "CN=internal-pki-app01.corp", "CN=Corp Internal CA"),
    make("internal-pki-app02.corp:8443", "internal-pki-app02.corp", 8443,
         "simulated_internal", "ECDSA-secp256r1", 256, "ecdsa-with-SHA256",
         "quantum-vulnerable", 200, "internal", "medium", "Service Desk",
         "CN=internal-pki-app02.corp", "CN=Corp Internal CA"),
    make("internal-pki-db01.corp:443", "internal-pki-db01.corp", 443,
         "simulated_internal", "RSA", 4096, "sha256WithRSAEncryption",
         "quantum-vulnerable", 45, "internal", "high", "Service Desk",
         "CN=internal-pki-db01.corp", "CN=Corp Internal CA"),
]

with open(OUTPUT, "w") as fh:
    json.dump(records, fh, indent=2)
    fh.write("\n")

print(f"Wrote {len(records)} synthetic records to {OUTPUT}")
