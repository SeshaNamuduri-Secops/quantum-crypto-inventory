#!/usr/bin/env python3
"""Upsert scanner results into the ServiceNow table u_quantum_certificate.

Each record is matched on u_record_key (hostname:port). Existing rows are
updated, new hosts are created, so repeat scans never duplicate rows.

Credentials come from environment variables, never from the command line:
    SN_INSTANCE   e.g. https://devXXXXX.service-now.com
    SN_USER       integration user, e.g. your_integration_user
    SN_PASSWORD   that user's password

Usage:
    python import_to_servicenow.py results.json
    python import_to_servicenow.py results.json --dry-run
"""

import argparse
import base64
import json
import os
import ssl
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

import certifi

TABLE = "u_quantum_certificate"
SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())

FIELD_MAP = {
    "record_key": "u_record_key",
    "source": "u_source",
    "exposure": "u_exposure",
    "criticality": "u_criticality",
    "owner": "u_owner",
    "hostname": "u_hostname",
    "port": "u_port",
    "subject": "u_subject",
    "issuer": "u_issuer",
    "algorithm": "u_algorithm",
    "key_size": "u_key_size",
    "signature_algorithm": "u_signature_algorithm",
    "valid_from": "u_valid_from",
    "valid_to": "u_valid_to",
    "days_to_expiry": "u_days_to_expiry",
    "quantum_status": "u_quantum_status",
    "risk_score": "u_risk_score",
    "priority": "u_priority",
    "recommended_action": "u_recommended_action",
    "last_scanned": "u_last_scanned",
    "scan_status": "u_scan_status",
    "error": "u_error",
}

DATETIME_FIELDS = {"valid_from", "valid_to", "last_scanned"}


def to_servicenow_datetime(iso_value):
    """ISO 8601 with offset -> 'yyyy-MM-dd HH:mm:ss' in UTC, as the Table API expects."""
    if not iso_value:
        return ""
    parsed = datetime.fromisoformat(iso_value)
    return parsed.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def to_payload(record):
    payload = {}
    for source, target in FIELD_MAP.items():
        value = record.get(source)
        if source in DATETIME_FIELDS:
            value = to_servicenow_datetime(value)
        elif value is None:
            value = ""
        payload[target] = value
    return payload


class ServiceNowClient:
    def __init__(self, instance, user, password):
        self.base = instance.rstrip("/") + f"/api/now/table/{TABLE}"
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        self.headers = {
            "Authorization": f"Basic {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def _request(self, method, url, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers=self.headers)
        with urllib.request.urlopen(req, timeout=30, context=SSL_CONTEXT) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else {}

    def find_sys_id(self, record_key):
        query = urllib.parse.urlencode({
            "sysparm_query": f"u_record_key={record_key}",
            "sysparm_fields": "sys_id",
            "sysparm_limit": 1,
        })
        result = self._request("GET", f"{self.base}?{query}")
        rows = result.get("result", [])
        return rows[0]["sys_id"] if rows else None

    def upsert(self, payload):
        sys_id = self.find_sys_id(payload["u_record_key"])
        if sys_id:
            self._request("PATCH", f"{self.base}/{sys_id}", payload)
            return "updated"
        self._request("POST", self.base, payload)
        return "created"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("results", help="JSON file produced by cert_scanner.py")
    parser.add_argument("--dry-run", action="store_true", help="print payloads without calling ServiceNow")
    args = parser.parse_args()

    with open(args.results) as fh:
        records = json.load(fh)
    payloads = [to_payload(r) for r in records]

    if args.dry_run:
        print(json.dumps(payloads, indent=2))
        print(f"\n{len(payloads)} record(s) would be upserted into {TABLE}", file=sys.stderr)
        return

    instance = os.environ.get("SN_INSTANCE")
    user = os.environ.get("SN_USER")
    password = os.environ.get("SN_PASSWORD")
    if not all([instance, user, password]):
        sys.exit("Set SN_INSTANCE, SN_USER and SN_PASSWORD environment variables first.")

    client = ServiceNowClient(instance, user, password)
    counts = {"created": 0, "updated": 0, "failed": 0}
    for payload in payloads:
        key = payload["u_record_key"]
        try:
            outcome = client.upsert(payload)
            counts[outcome] += 1
            print(f"{outcome:8} {key}")
        except urllib.error.HTTPError as exc:
            counts["failed"] += 1
            print(f"failed   {key}: HTTP {exc.code} {exc.reason}", file=sys.stderr)
        except urllib.error.URLError as exc:
            counts["failed"] += 1
            print(f"failed   {key}: {exc.reason}", file=sys.stderr)

    print(f"\nDone. created={counts['created']} updated={counts['updated']} failed={counts['failed']}")


if __name__ == "__main__":
    main()
