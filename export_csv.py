#!/usr/bin/env python3
"""Convert scanner JSON into the CSV used by the ServiceNow Import Set."""

import argparse
import csv

from import_to_servicenow import FIELD_MAP, to_payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", help="JSON file produced by cert_scanner.py")
    parser.add_argument("output", help="CSV file to write")
    args = parser.parse_args()

    with open(args.results) as fh:
        import json
        records = json.load(fh)

    columns = list(FIELD_MAP.values())
    with open(args.output, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        for record in records:
            writer.writerow(to_payload(record))

    print(f"Wrote {len(records)} rows to {args.output}")


if __name__ == "__main__":
    main()
