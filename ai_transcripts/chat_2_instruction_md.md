I'm writing a task instruction file (instruction.md) for an AI agent. The agent
will be dropped into a Docker container with a Python script at /app/reconcile.py
that doesn't match a spec, and must fix it. Write instruction.md using only the
spec below. Describe the input, output and business rules precisely and
unambiguously. Do not hint at what might be wrong, and do not mention any
implementation details, function names or line numbers.

Spec:
- Usage: python /app/reconcile.py <input.csv>
- Input CSV columns: tx_id,timestamp,amount,status. Timestamp is ISO-8601 and
  may have a UTC offset (e.g. +05:30 or Z). Status is VALID, PENDING or FAILED.
- Output: one line of JSON to stdout:
  {"total_valid_amount": float, "valid_count": int, "failed_count": int}
- Skip malformed rows (missing tx_id, non-numeric amount, unparseable timestamp).
- Duplicate tx_id: keep the row with the latest actual instant in time (not
  string comparison). No offset means UTC. Equal instants: later row in the
  file wins.
- After dedup: VALID rows add to total and valid_count; FAILED rows add to
  failed_count; PENDING rows are ignored.
- Round total to 2 decimals.
- Wrong argument count or unreadable file: error to stderr, non-zero exit.

markdown
# Task: Fix the Transaction Reconciliation Script

The script `/app/reconcile.py` does not behave according to the specification below. Modify it so that it conforms exactly to this specification.

## Usage

```
python /app/reconcile.py <input.csv>
```

The script takes exactly one argument: the path to an input CSV file.

## Input

A CSV file with a header row and the following columns:

| Column      | Description                                                                 |
|-------------|-----------------------------------------------------------------------------|
| `tx_id`     | Transaction identifier (string)                                             |
| `timestamp` | ISO-8601 timestamp. May carry a UTC offset (e.g. `+05:30`) or `Z`; may also have no offset. |
| `amount`    | Decimal number                                                              |
| `status`    | One of `VALID`, `PENDING`, `FAILED`                                         |

## Output

On success, print exactly one line of JSON to stdout, and exit with status 0:

```
{"total_valid_amount": <float>, "valid_count": <int>, "failed_count": <int>}
```

- `total_valid_amount` is a float rounded to 2 decimal places.
- `valid_count` and `failed_count` are integers.

## Business Rules

Apply the rules in the following order.

### 1. Skip malformed rows

A row is malformed, and must be ignored entirely (as if it did not exist in the file), if any of the following is true:

- `tx_id` is missing (empty).
- `amount` is not a valid number.
- `timestamp` cannot be parsed as an ISO-8601 timestamp.

Malformed rows take no part in any later step, including deduplication.

### 2. Deduplicate by `tx_id`

When multiple remaining rows share the same `tx_id`, keep exactly one of them:

- Keep the row whose timestamp represents the latest actual instant in time. Timestamps must be compared as instants, after taking any UTC offset into account, not as strings. For example, `2024-01-01T10:00:00+05:30` is the instant `2024-01-01T04:30:00Z`, which is earlier than `2024-01-01T05:00:00Z`.
- A timestamp with no UTC offset is interpreted as UTC.
- If two rows for the same `tx_id` have exactly equal instants, the row that appears later in the file is kept.

### 3. Aggregate

Using only the rows that remain after deduplication:

- Rows with status `VALID` add their `amount` to the total and increment `valid_count` by 1.
- Rows with status `FAILED` increment `failed_count` by 1.
- Rows with status `PENDING` are ignored.

### 4. Rounding

Round `total_valid_amount` to 2 decimal places.

## Error Handling

- If the script is invoked with the wrong number of arguments (anything other than exactly one), it must write an error message to stderr and exit with a non-zero status.
- If the input file cannot be read, it must write an error message to stderr and exit with a non-zero status.

In both error cases, nothing should be written to stdout.


