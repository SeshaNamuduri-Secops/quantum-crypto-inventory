# Quantum-Ready Crypto Inventory

A portfolio prototype that discovers TLS certificates, scores them for quantum risk, stores them in a ServiceNow CMDB table, and automatically creates prioritised migration tasks.

> **Scope note:** This is a lab/portfolio project, not production commercial work. It is the **TLS slice of a larger cryptographic bill of materials (CBOM)**: it inventories public TLS certificates only, not a complete CBOM. It does not cover internal servers, code-level crypto, containers, cloud services, HSMs, or non-TLS uses of RSA/ECC.

## Problem statement

Quantum computers will eventually break today's public-key cryptography (RSA, ECDSA, EdDSA, DH/ECDH). NIST finalised [IR 8547](https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf) in October 2026: quantum-vulnerable public-key algorithms are **deprecated after 2030** and **disallowed after 2035**, at every approved key size. Earlier deadlines apply to sensitive US federal systems under EO 14412 and OMB M-26-15 (PQC key establishment by end of 2030, signatures by end of 2031, TLS 1.3 by 2 January 2030). The project brief also cites ASD/ACSC guidance for Australian organisations: a refined PQC transition plan by end of 2026 and a move away from traditional asymmetric crypto by 2030. Verify the ASD dates against the primary ACSC source before using them in an interview.

Most organisations still lack a basic cryptographic inventory, which is the "locate" step of ASD's LATICE framework. You cannot migrate what you cannot find.

## What this project demonstrates

- **Python:** TLS certificate discovery and parsing with `ssl`, `socket`, and `cryptography`.
- **ServiceNow data modelling:** a custom table with 18 fields and a coalesced unique key.
- **Integration:** CSV export loaded with Import Sets and a Transform Map. A Table API client is included as an alternative.
- **Automation:** a Business Rule that creates prioritised `task` records on insert/update and avoids duplicates.
- **Visibility:** classic reports plus a Platform Analytics dashboard with three elements.
- **Security context:** PQC status, expiry-driven risk scoring, and NIST-aligned migration actions.

## Architecture

```mermaid
flowchart LR
    A[domains.txt] --> B[cert_scanner.py]
    B --> C[sample_output.json]
    C --> D[export_csv.py]
    D --> E[quantum_certificates.csv]
    E --> F[ServiceNow Load Data]
    F --> G[Transform Map - coalesce on u_record_key]
    G --> H[u_quantum_certificate table]
    H --> I[Business Rule: create task]
    I --> J[task records]
    H --> K[Reports and Dashboard]
    J --> K
```

## Risk logic

The Python scanner and the ServiceNow record must agree on the same fields.

| Field | Rule |
|---|---|
| `quantum_status = safe` | Certificate signature algorithm is a PQC algorithm (ML-DSA / SLH-DSA OID family). Base score 0. |
| `quantum_status = quantum-vulnerable` | RSA, ECDSA, Ed25519 or Ed448. Base score 50. |
| `quantum_status = unknown` | Unrecognised algorithm or scan error. Base score 30. |
| Expired | +30 |
| ≤ 90 days to expiry | +25 |
| ≤ 180 days to expiry | +15 |
| ≤ 365 days to expiry | +5 |
| RSA key size < 3072 bits | +10 |
| Final score | Capped at 100 |
| Priority | `high` ≥ 75, `medium` ≥ 50, else `low` |

The Business Rule creates a task only when priority is `high`. Task priority is `1 - Critical` when days-to-expiry ≤ 90, otherwise `2 - High`. Duplicate protection searches active tasks whose short description contains the record key.

This scoring is illustrative. A production model would also factor in CI criticality from the CMDB, internet exposure, data sensitivity, and whether the certificate is used for authentication or encryption.

## Files

| File | Purpose |
|---|---|
| `cert_scanner.py` | Scans hosts and emits JSON. |
| `domains.txt` | Target list, one host or `host:port` per line. |
| `sample_output.json` | Saved results from a 17-host demo run. |
| `export_csv.py` | Converts scanner JSON to the ServiceNow import CSV. |
| `quantum_certificates.csv` | Import-ready CSV with 17 rows. |
| `import_to_servicenow.py` | Optional Table API upsert client. Uses `SN_INSTANCE`, `SN_USER`, `SN_PASSWORD`. |
| `requirements.txt` | Python dependencies. |
| `screenshots/` | Add PNGs of the table, tasks, reports, and dashboard. |

## How to run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python3 cert_scanner.py --file domains.txt --output results.json --timeout 15 --retries 1
python3 export_csv.py results.json quantum_certificates.csv
```

## How to load into ServiceNow

1. Create a scoped application and the `u_quantum_certificate` table with the 18 fields listed in the code.
2. Mark `u_record_key` as **Unique** and use it as the coalesce field.
3. Open **Load Data**, upload `quantum_certificates.csv`, with header row 1.
4. Create a Transform Map targeting `u_quantum_certificate`; auto-map matching fields and coalesce on `u_record_key`.
5. Run the transform. Re-running updates existing rows instead of creating duplicates.
6. Create the Business Rule that generates migration tasks.
7. Create reports and add data visualisations to the dashboard.

The Table API route is included for completeness. On this PDI, basic authentication was rejected, so the CSV/Import Set path was used for the working demo. A production build would use OAuth and a dedicated integration user with least-privilege roles.

## Demo metrics

| Metric | Value |
|---|---|
| Hosts scanned | 17 |
| Scan time | Approximately 100 seconds at 15-second timeout |
| Records in CMDB table | 17 |
| Quantum-vulnerable | 17 (100%) |
| Safe | 0 |
| Tasks created by background script | 15 |
| Tasks after Business Rule test | 16 |
| Transform errors | 0 |

## Screenshots

| View | Screenshot |
|---|---|
| CMDB certificate record | ![Certificate record](screenshots/cmdb_record.png) |
| Import transform history | ![Transform history](screenshots/transform_history.png) |
| Migration tasks | ![Migration tasks](screenshots/tasks.png) |
| Business Rule | ![Business Rule](screenshots/business_rule.png) |
| Classic reports | ![Reports](screenshots/reports.png) |
| Dashboard | ![Dashboard](screenshots/dashboard.png) |

## Limitations

- Public TLS endpoints only. No internal servers, code-level crypto, HSMs, or non-TLS uses of RSA/ECC.
- A certificate does not reveal the negotiated key exchange. Hybrid/PQC key-exchange support is not inventoried here.
- Status is based on the certificate's own key/signature algorithm. Most public sites are still RSA or ECDSA, so a near-100% vulnerable result is expected.
- Scoring is deliberately simple. Real prioritisation would also use data sensitivity, CMDB CI criticality, and internet exposure.
- ServiceNow's paid Certificate Inventory and Management plugin (`sn_disco_certmgmt`) is not used, because it is not reliably available on a free PDI. This project complements that capability rather than replacing it.

## Possible next layer

Quantum migration is not only about certificates. The same discovery pattern could be extended to an SBOM/dependency layer: detecting crypto libraries such as OpenSSL and BouncyCastle in deployed software, mapping them to applications in the CMDB, and adding them to the same risk-and-task pipeline.

## References

- NIST IR 8547, *Transition to Post-Quantum Cryptography Standards* (final, October 2026).
- NIST FIPS 203 (ML-KEM), FIPS 204 (ML-DSA), FIPS 205 (SLH-DSA).
- Executive Order 14412 and OMB Memorandum M-26-15 for the accelerated US federal deadlines.
- ASD/ACSC PQC guidance and the LATICE framework — cite the primary ACSC publication directly.
