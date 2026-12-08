# ServiceNow artefacts

Create these in your scoped app on the PDI.

## Table: `u_quantum_certificate`

Add these columns in addition to the system fields (`sys_created_on`, `sys_created_by`, `sys_updated_on`, `sys_updated_by`, `sys_mod_count`, and `u_number`).

| Column | Type | Max length / notes |
|---|---|---|
| `u_record_key` | String | 80, mandatory, **Unique** |
| `u_source` | String | 40 — `tls_scan`, `simulated_internal`, `demo_synthetic_pqc` |
| `u_exposure` | String | 40 — `internet-facing` / `internal` |
| `u_criticality` | String | 40 — `high` / `medium` / `low` |
| `u_owner` | String | 80 — task assignment group name |
| `u_hostname` | String | 255 |
| `u_port` | Integer | |
| `u_subject` | String | 500 |
| `u_issuer` | String | 500 |
| `u_algorithm` | String | 40 |
| `u_key_size` | Integer | |
| `u_signature_algorithm` | String | 80 |
| `u_valid_from` | Date/Time | |
| `u_valid_to` | Date/Time | |
| `u_days_to_expiry` | Integer | Negative means expired |
| `u_quantum_status` | Choice | `quantum-vulnerable`, `safe`, `unknown` |
| `u_risk_score` | Integer | 0–100 |
| `u_priority` | Choice | `high`, `medium`, `low` |
| `u_recommended_action` | String | 500 |
| `u_last_scanned` | Date/Time | |
| `u_scan_status` | Choice | `ok`, `error`, `demo_synthetic` |
| `u_error` | String | 1000 |

The CSV has `u_scan_status = demo_synthetic` for the five synthetic records. Add that choice value or leave the field as a plain String.

## Import

Create a new **Load Data** import set, for example `Quantum Cert Load v2`, because the CSV now has four new columns. Transform map target: `u_quantum_certificate`. Auto-map matching fields and tick **Coalesce** on `u_record_key`.

## Business Rule

Create an after insert/update Advanced Business Rule from `business_rule.js`.

## Reports

Run `create_reports.js` in **Scripts - Background** with scope Global. It creates four reports. Then add data visualisations to the Platform Analytics dashboard as described in the main README.
