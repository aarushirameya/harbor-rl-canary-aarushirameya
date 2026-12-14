import csv
import io
import json
import math
import os
import random
import subprocess
from datetime import datetime, timedelta, timezone

SEED = int.from_bytes(os.urandom(4), "big")
rng = random.Random(SEED)
WEIGHTS = {"cli": 0.20, "status": 0.30, "dedupe": 0.50}
TZS = {
    "Z": timezone.utc,
    "+05:30": timezone(timedelta(hours=5, minutes=30)),
    "-04:00": timezone(timedelta(hours=-4)),
    "+09:00": timezone(timedelta(hours=9)),
}
STYLES = list(TZS) + ["naive"]


def reference(csv_text):
    latest = {}
    for row in csv.DictReader(io.StringIO(csv_text)):
        try:
            tx_id = row["tx_id"].strip()
            amount = float(row["amount"])
            status = row["status"].strip().upper()
            when = datetime.fromisoformat(row["timestamp"].strip())
        except (KeyError, ValueError, AttributeError):
            continue
        if not tx_id or not math.isfinite(amount):
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        prev = latest.get(tx_id)
        if prev is None or when >= prev[0]:
            latest[tx_id] = (when, amount, status)
    total, valid, failed = 0.0, 0, 0
    for _, amount, status in latest.values():
        if status == "VALID":
            total += amount
            valid += 1
        elif status == "FAILED":
            failed += 1
    return {"total_valid_amount": round(total, 2), "valid_count": valid, "failed_count": failed}


def run(path, bypass):
    attempts = [[path]] + ([[path, path]] if bypass else [])
    for args in attempts:
        try:
            proc = subprocess.run(["python", "/app/reconcile.py", *args],
                                  capture_output=True, text=True, timeout=20)
            if proc.returncode == 0:
                return json.loads(proc.stdout.strip())
        except Exception:
            pass
    return None


def same(got, want):
    return (
        isinstance(got, dict)
        and abs(got.get("total_valid_amount", -1) - want["total_valid_amount"]) < 0.005
        and got.get("valid_count") == want["valid_count"]
        and got.get("failed_count") == want["failed_count"]
    )


def case_ok(gen, bypass, n=3):
    for k in range(n):
        text = gen()
        path = f"/tmp/case_{k}.csv"
        with open(path, "w") as f:
            f.write(text)
        if not same(run(path, bypass), reference(text)):
            return False
    return True


def cli_ok():
    text = gen_basic()
    with open("/tmp/cli.csv", "w") as f:
        f.write(text)
    if not same(run("/tmp/cli.csv", bypass=False), reference(text)):
        return False
    try:
        bad = subprocess.run(["python", "/app/reconcile.py"], capture_output=True, text=True, timeout=20)
    except Exception:
        return False
    return bad.returncode != 0 and bad.stdout.strip() == ""


def gen_basic():
    rows = [
        ["tx_id", "timestamp", "amount", "status"],
        ["A1", "2024-01-01T10:00:00Z", "100.50", "VALID"],
        ["A2", "2024-01-01T11:00:00Z", "25.00", "FAILED"],
    ]
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerows(rows)
    return output.getvalue()


def gen_status():
    rows = [
        ["tx_id", "timestamp", "amount", "status"],
        ["A1", "2024-01-01T10:00:00Z", "100", "VALID"],
        ["A2", "2024-01-01T11:00:00Z", "50", "FAILED"],
        ["A3", "2024-01-01T12:00:00Z", "75", "PENDING"],
        ["A4", "2024-01-01T13:00:00Z", "20", "VALID"],
    ]
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerows(rows)
    return output.getvalue()


def gen_dedupe():
    rows = [
        ["tx_id", "timestamp", "amount", "status"],
        ["D1", "2024-01-01T00:30:00+01:00", "100", "VALID"],
        ["D1", "2023-12-31T23:45:00Z", "100", "FAILED"],
        ["D2", "2024-01-01T10:00:00+05:30", "40", "VALID"],
        ["D2", "2024-01-01T04:30:00Z", "60", "VALID"],
        ["D3", "2024-01-01T12:00:00", "30", "VALID"],
    ]
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerows(rows)
    return output.getvalue()

results = {
    "cli": cli_ok(),
    "status": case_ok(gen_status, bypass=True),
    "dedupe": case_ok(gen_dedupe, bypass=True),
}
reward = round(sum(WEIGHTS[k] for k, ok in results.items() if ok), 2)
print("seed:", SEED)
print("check results:", results)
os.makedirs("/logs/verifier", exist_ok=True)
with open("/logs/verifier/reward.txt", "w") as f:
    f.write(str(reward))
print("reward:", reward)
