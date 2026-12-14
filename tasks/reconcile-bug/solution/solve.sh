#!/bin/bash
cat > /app/reconcile.py << 'PYEOF'
#!/usr/bin/env python3
"""Summarize a CSV of payment transactions as JSON.

Usage: python reconcile.py <input.csv>
"""
import csv
import json
import math
import sys
from datetime import datetime, timezone


def parse_row(row):
    """Return a cleaned transaction dict, or None if the row is malformed."""
    try:
        tx_id = row["tx_id"].strip()
        timestamp = row["timestamp"].strip()
        amount = float(row["amount"])
        status = row["status"].strip().upper()
        when = datetime.fromisoformat(timestamp)
    except (KeyError, ValueError, AttributeError):
        return None
    if not tx_id or not math.isfinite(amount):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return {"tx_id": tx_id, "when": when, "amount": amount, "status": status}


def load_transactions(path):
    """Keep one row per tx_id: the one with the latest instant (ties: later row)."""
    latest = {}
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            tx = parse_row(row)
            if tx is None:
                continue
            prev = latest.get(tx["tx_id"])
            if prev is None or tx["when"] >= prev["when"]:
                latest[tx["tx_id"]] = tx
    return list(latest.values())


def summarize(transactions):
    total = 0.0
    valid = 0
    failed = 0
    for tx in transactions:
        if tx["status"] == "VALID":
            total += tx["amount"]
            valid += 1
        elif tx["status"] == "FAILED":
            failed += 1
    return {
        "total_valid_amount": round(total, 2),
        "valid_count": valid,
        "failed_count": failed,
    }


def main():
    if len(sys.argv) != 2:
        print("usage: reconcile.py <input.csv>", file=sys.stderr)
        return 1
    try:
        transactions = load_transactions(sys.argv[1])
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summarize(transactions)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
PYEOF
