#!/usr/bin/env python3
"""Quantum-readiness certificate scanner.

Connects to TLS endpoints, reads the leaf certificate, classifies its
public-key / signature algorithm against post-quantum transition guidance
(NIST IR 8547), and emits JSON records shaped for ServiceNow import.

Usage:
    python cert_scanner.py example.com github.com:443
    python cert_scanner.py --file domains.txt --output results.json
"""

import argparse
import json
import socket
import ssl
import sys
import time
from datetime import datetime, timezone

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import ec, ed448, ed25519, rsa

DEFAULT_PORT = 443
DEFAULT_TIMEOUT = 15.0
DEFAULT_RETRIES = 2

PQC_OID_PREFIX = "2.16.840.1.101.3.4.3."
PQC_MIN_SUFFIX = 17  # ML-DSA (17+) and SLH-DSA (20+) signature OIDs

# Demo metadata. All scanned targets are public TLS endpoints, so exposure is
# internet-facing by default. Criticality is hard-coded for a few known hosts
# to show how CMDB context would enrich the score in production.
EXPOSURE_OVERRIDES = {}
CRITICALITY_OVERRIDES = {
    "australia.gov.au": "high",
    "commbank.com.au": "high",
    "abc.net.au": "high",
    "wikipedia.org": "low",
}
OWNER_OVERRIDES = {
    "australia.gov.au": "Service Desk",
    "commbank.com.au": "Service Desk",
    "abc.net.au": "Service Desk",
}


def exposure_for(host):
    return EXPOSURE_OVERRIDES.get(host, "internet-facing")


def criticality_for(host):
    return CRITICALITY_OVERRIDES.get(host, "medium")


def owner_for(host):
    return OWNER_OVERRIDES.get(host, "unassigned")


def parse_target(target):
    if target.startswith("["):
        host, _, rest = target[1:].partition("]")
        port = int(rest.lstrip(":")) if rest.lstrip(":") else DEFAULT_PORT
        return host, port
    if target.count(":") == 1:
        host, port = target.split(":")
        return host, int(port)
    return target, DEFAULT_PORT


def fetch_der_certificate(host, port, timeout):
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE  # read expired/self-signed certs too
    with socket.create_connection((host, port), timeout=timeout) as sock:
        with context.wrap_socket(sock, server_hostname=host) as tls:
            return tls.getpeercert(binary_form=True)


def is_pqc_signature(cert):
    dotted = cert.signature_algorithm_oid.dotted_string
    if not dotted.startswith(PQC_OID_PREFIX):
        return False
    return int(dotted.rsplit(".", 1)[1]) >= PQC_MIN_SUFFIX


def describe_public_key(key):
    if isinstance(key, rsa.RSAPublicKey):
        return "RSA", key.key_size
    if isinstance(key, ec.EllipticCurvePublicKey):
        return f"ECDSA-{key.curve.name}", key.curve.key_size
    if isinstance(key, ed25519.Ed25519PublicKey):
        return "Ed25519", 256
    if isinstance(key, ed448.Ed448PublicKey):
        return "Ed448", 448
    return type(key).__name__, None


def classify(cert, algorithm):
    if is_pqc_signature(cert):
        return "safe", 0
    if algorithm.startswith(("RSA", "ECDSA", "Ed")):
        return "quantum-vulnerable", 50
    return "unknown", 30


def score_risk(base, key_size, algorithm, days_to_expiry, exposure, criticality):
    score = base
    if days_to_expiry < 0:
        score += 30
    elif days_to_expiry <= 90:
        score += 25
    elif days_to_expiry <= 180:
        score += 15
    elif days_to_expiry <= 365:
        score += 5
    if algorithm == "RSA" and key_size is not None and key_size < 3072:
        score += 10
    if exposure == "internet-facing":
        score += 5
    if criticality == "high":
        score += 10
    elif criticality == "medium":
        score += 5
    return min(score, 100)


def priority_for(score):
    if score >= 75:
        return "high"
    if score >= 50:
        return "medium"
    return "low"


def recommended_action(status, days_to_expiry):
    if status == "safe":
        return "No action. Monitor renewal."
    if days_to_expiry < 0:
        return "Certificate expired. Replace now and reissue with a PQC-capable CA when available."
    if status == "quantum-vulnerable":
        return "Plan migration to a post-quantum certificate at next renewal."
    return "Manual review required. Algorithm not recognised."


def build_record(host, port, cert_der):
    cert = x509.load_der_x509_certificate(cert_der)
    now = datetime.now(timezone.utc)
    days_to_expiry = (cert.not_valid_after_utc - now).days

    try:
        algorithm, key_size = describe_public_key(cert.public_key())
    except Exception:
        algorithm, key_size = "unparsed", None

    status, base = classify(cert, algorithm)
    exposure = exposure_for(host)
    criticality = criticality_for(host)
    score = score_risk(base, key_size, algorithm, days_to_expiry, exposure, criticality)

    return {
        "record_key": f"{host}:{port}",
        "source": "tls_scan",
        "hostname": host,
        "port": port,
        "exposure": exposure,
        "criticality": criticality,
        "owner": owner_for(host),
        "subject": cert.subject.rfc4514_string(),
        "issuer": cert.issuer.rfc4514_string(),
        "algorithm": algorithm,
        "key_size": key_size,
        "signature_algorithm": cert.signature_algorithm_oid._name,
        "valid_from": cert.not_valid_before_utc.isoformat(),
        "valid_to": cert.not_valid_after_utc.isoformat(),
        "days_to_expiry": days_to_expiry,
        "quantum_status": status,
        "risk_score": score,
        "priority": priority_for(score),
        "recommended_action": recommended_action(status, days_to_expiry),
        "last_scanned": now.isoformat(),
        "scan_status": "ok",
        "error": "",
    }


def error_record(host, port, message):
    now = datetime.now(timezone.utc).isoformat()
    return {
        "record_key": f"{host}:{port}",
        "source": "tls_scan",
        "hostname": host,
        "port": port,
        "exposure": "internet-facing",
        "criticality": "low",
        "owner": "unassigned",
        "subject": "",
        "issuer": "",
        "algorithm": "",
        "key_size": None,
        "signature_algorithm": "",
        "valid_from": "",
        "valid_to": "",
        "days_to_expiry": None,
        "quantum_status": "unknown",
        "risk_score": 0,
        "priority": "low",
        "recommended_action": "Investigate connection failure.",
        "last_scanned": now,
        "scan_status": "error",
        "error": message,
    }


def scan_target(target, timeout, retries):
    host, port = parse_target(target)
    last_error = ""
    for attempt in range(retries + 1):
        try:
            der = fetch_der_certificate(host, port, timeout)
            return build_record(host, port, der)
        except (OSError, ssl.SSLError, ValueError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt < retries:
                time.sleep(1)
    return error_record(host, port, last_error)


def load_targets(args):
    targets = list(args.targets)
    if args.file:
        with open(args.file) as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#"):
                    targets.append(line)
    return targets


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("targets", nargs="*", help="host or host:port")
    parser.add_argument("--file", help="text file with one host or host:port per line")
    parser.add_argument("--output", help="write JSON to this file instead of stdout")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="seconds per connection attempt")
    parser.add_argument("--retries", type=int, default=DEFAULT_RETRIES)
    args = parser.parse_args()

    targets = load_targets(args)
    if not targets:
        parser.error("no targets given")

    records = [scan_target(t, args.timeout, args.retries) for t in targets]
    payload = json.dumps(records, indent=2)

    if args.output:
        with open(args.output, "w") as fh:
            fh.write(payload + "\n")
        print(f"Scanned {len(records)} target(s) -> {args.output}", file=sys.stderr)
    else:
        print(payload)


if __name__ == "__main__":
    main()
