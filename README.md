# Quantum-Ready Crypto Inventory

A portfolio prototype that discovers TLS certificates, scores them for quantum risk, stores them in a ServiceNow CMDB table, and automatically creates prioritised migration tasks.

## What this is / What this is not

**What this is:** the TLS discovery slice of a cryptographic inventory. It finds public TLS certificates, scores them, writes them to a ServiceNow CMDB table, and drives migration tasks. It also includes clearly labelled synthetic records that demonstrate a post-quantum "safe" outcome and a second, internal certificate source.

**What this is not:** a complete cryptographic bill of materials (CBOM), production commercial work, or a replacement for ServiceNow Certificate Inventory and Management. A full CBOM would also cover software libraries (OpenSSL, BouncyCastle), code-level crypto, containers, cloud services, HSMs, internal servers, and non-TLS uses of RSA/ECC.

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

| Input | Rule | Why |
|---|---|---|
| `quantum_status = safe` | PQC signature (ML-DSA / SLH-DSA OID family). Base 0. | Only a post-quantum signature removes the Shor's-algorithm risk. |
| `quantum_status = quantum-vulnerable` | RSA, ECDSA, Ed25519 or Ed448. Base 50. | All are deprecated under NIST IR 8547 after 2030, at every key size. |
| `quantum_status = unknown` | Unrecognised algorithm or scan error. Base 30. | Needs review, but shouldn't outrank a known vulnerable cert. |
| Expired | +30 | Already non-compliant and urgent. |
| ≤ 90 days to expiry | +25 | Renewal is the natural migration window. |
| ≤ 180 days to expiry | +15 | Time to plan a change. |
| ≤ 365 days to expiry | +5 | Visible but not immediate. |
| RSA < 3072 bits | +10 | Weakest classical strength in scope. Key size does **not** change quantum status. |
| Internet-facing | +5 | Higher exposure. |
| Criticality high / medium | +10 / +5 | Illustrative CMDB context. |
| Final score | Capped at 100 | Keeps the field as a simple 0–100 integer. |
| Priority | `high` ≥ 75, `medium` ≥ 50, else `low` | Only high-priority rows create tasks, so the queue stays usable. |

The Business Rule creates a task only when priority is `high`. Task priority is `1 - Critical` when days-to-expiry ≤ 90, otherwise `2 - High`. Duplicate protection searches active tasks whose short description contains the record key.

This scoring is illustrative. A production model would also factor in data sensitivity, whether the certificate is used for authentication or encryption, and live CI criticality from the CMDB instead of the hard-coded demo overrides.

## Files

| File | Purpose |
|---|---|
| `cert_scanner.py` | Scans hosts and emits JSON with risk context fields. |
| `domains.txt` | Target list, one host or `host:port` per line. |
| `sample_output.json` | Saved results from the 17-host real scan. |
| `generate_demo_records.py` | Generates clearly labelled synthetic PQC and internal records. |
| `demo_extra_records.json` | Five synthetic demo records: two safe, three simulated internal. |
| `export_csv.py` | Converts scanner JSON to CSV. `--include-demo` appends the synthetic records. |
| `quantum_certificates.csv` | Import-ready CSV with 22 rows and 22 columns. |
| `import_to_servicenow.py` | Optional Table API upsert client. Uses `SN_INSTANCE`, `SN_USER`, `SN_PASSWORD`. |
| `servicenow/` | Table columns, Business Rule, one-shot setup, report creation and import repair scripts. |
| `requirements.txt` | Python dependencies. |
| `screenshots/` | Demo screenshots. These show the initial 17-host scan, before the synthetic records were added. |

## How to run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python3 cert_scanner.py --file domains.txt --output results.json --timeout 15 --retries 1
python3 generate_demo_records.py
python3 export_csv.py results.json quantum_certificates.csv --include-demo
```

Without `--include-demo`, the CSV contains only the 17 real scan results. With it, five clearly labelled synthetic records are appended: two post-quantum "safe" certificates and three simulated internal certificates. The synthetic records have `u_source` values `demo_synthetic_pqc` and `simulated_internal`.

## How to load into ServiceNow

1. Create a scoped application and the `u_quantum_certificate` table. `servicenow/README.md` lists all 22 fields, including the four context fields: `u_source`, `u_exposure`, `u_criticality`, and `u_owner`.
2. Mark `u_record_key` as **Unique** and use it as the coalesce field.
3. Open **Load Data**, upload `quantum_certificates.csv`, with header row 1. Because the CSV now has new columns, create a new import set, for example `Quantum Cert Load v2`.
4. Create a Transform Map targeting `u_quantum_certificate`; auto-map matching fields and coalesce on `u_record_key`.
5. Run the transform. On a fresh PDI this inserts 22 rows. Re-running updates existing rows instead of creating duplicates; the transform history shows 0 inserts and 22 updates.
6. Create the Business Rule from `servicenow/business_rule.js`. It assigns tasks to the group named in `u_owner` when that group exists.
7. Create the four reports from `servicenow/create_reports.js`. On a Platform Analytics dashboard, add the equivalent content as **Data visualization** elements: status, expiring list, tasks, and algorithm breakdown. Classic reports cannot be placed directly on a Platform Analytics dashboard.

The Table API route is included for completeness. On this PDI, basic authentication was rejected, so the CSV/Import Set path was used for the working demo. A production build would use OAuth and a dedicated integration user with least-privilege roles.

## Demo metrics

| Metric | Value |
|---|---|
| Real hosts scanned | 17 |
| Scan time | Approximately 100 seconds at 15-second timeout |
| Synthetic demo records | 5 (2 safe PQC, 3 simulated internal) |
| CSV rows | 22 |
| Final CMDB rows | 22 |
| Quantum-vulnerable | 20 |
| Safe | 2 |
| High priority | 18 |
| Tasks created by background script | 15 |
| Tasks after Business Rule test | 16 |
| Final migration tasks | 18 |
| Transform errors | 0 |

**Re-import proof:** run the transform a second time. The history shows 0 inserts and 22 updates, and the task count stays the same because duplicate protection matches on `u_record_key`.

## Screenshots

| View | Screenshot |
|---|---|
| CMDB list — final 22 records | ![CMDB list final](screenshots/cmdb_table_final.png) |
| CMDB certificate record | ![Certificate record](screenshots/cmdb_record.png) |
| Import transform history | ![Transform history](screenshots/transform_history.png) |
| Migration tasks — final 18 tasks | ![Migration tasks final](screenshots/tasks_final.png) |
| Migration tasks | ![Migration tasks](screenshots/tasks.png) |
| Business Rule | ![Business Rule](screenshots/business_rule.png) |
| Classic reports | ![Reports](screenshots/reports.png) |
| Dashboard | ![Dashboard](screenshots/dashboard.png) |

## Limitations

- Real discovery covers public TLS endpoints only. Internal certificates are **simulated**, clearly labelled, and included to show the multi-source shape of the problem.
- No code-level crypto, software libraries, containers, cloud services, HSMs, or non-TLS uses of RSA/ECC.
- A certificate does not reveal the negotiated key exchange. Hybrid/PQC key-exchange support is not inventoried here.
- Status is based on the certificate's own key/signature algorithm. Most public sites are still RSA or ECDSA, so a near-100% vulnerable result is expected without the synthetic safe records.
- Scoring and ownership are deliberately simple. `u_exposure`, `u_criticality` and `u_owner` are demo metadata, not live CMDB lookups.
- ServiceNow's paid Certificate Inventory and Management plugin (`sn_disco_certmgmt`) is not used, because it is not reliably available on a free PDI. This project complements that capability rather than replacing it.

## Possible next layer

Quantum migration is not only about certificates. The same discovery pattern could be extended to an SBOM/dependency layer: detecting crypto libraries such as OpenSSL and BouncyCastle in deployed software, mapping them to applications in the CMDB, and adding them to the same risk-and-task pipeline.

## References

- NIST IR 8547, *Transition to Post-Quantum Cryptography Standards* (final, October 2026).
- NIST FIPS 203 (ML-KEM), FIPS 204 (ML-DSA), FIPS 205 (SLH-DSA).
- Executive Order 14412 and OMB Memorandum M-26-15 for the accelerated US federal deadlines.
- ASD/ACSC PQC guidance and the LATICE framework — cite the primary ACSC publication directly.
