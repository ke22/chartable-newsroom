"""
Dataset QA service.

Runs deterministic checks on uploaded CSV data before it can be used in a chart.
Returns a QAReport; a failed report blocks chart rendering.
"""

import csv
import io
from typing import Any


def run_qa(csv_bytes: bytes, data_contract: dict[str, Any]) -> dict[str, Any]:
    required_fields: list[str] = data_contract.get("required_fields", [])
    measures: list[dict[str, Any]] = data_contract.get("measures", [])
    measure_names = [m["name"] for m in measures]

    reader = csv.DictReader(io.StringIO(csv_bytes.decode("utf-8-sig")))
    rows = list(reader)
    headers = reader.fieldnames or []

    errors: list[str] = []
    warnings: list[str] = []
    null_counts: dict[str, int] = {h: 0 for h in headers}
    numeric_errors: list[str] = []

    # Check required fields present in headers
    for field in required_fields:
        if field not in headers:
            errors.append(f"Required field '{field}' missing from CSV headers")

    row_count = len(rows)
    if row_count == 0:
        errors.append("CSV contains no data rows")

    for i, row in enumerate(rows, start=2):
        # Null / empty value tracking
        for col, val in row.items():
            if val is None or str(val).strip() == "":
                null_counts[col] = null_counts.get(col, 0) + 1

        # Numeric validation for measure columns
        for mname in measure_names:
            raw = row.get(mname, "")
            if raw is None or str(raw).strip() == "":
                continue
            try:
                float(str(raw).replace(",", ""))
            except ValueError:
                numeric_errors.append(f"Row {i}: '{mname}' is not numeric: {raw!r}")

    if numeric_errors:
        errors.extend(numeric_errors[:10])
        if len(numeric_errors) > 10:
            errors.append(f"... and {len(numeric_errors) - 10} more numeric errors")

    # Warn on high null rates
    for col, count in null_counts.items():
        if row_count > 0 and count / row_count > 0.3:
            warnings.append(f"Column '{col}' is >30% null ({count}/{row_count} rows)")

    checks = [
        {"name": "required_fields", "passed": not any("missing" in e for e in errors)},
        {"name": "non_empty", "passed": row_count > 0},
        {"name": "numeric_measures", "passed": len(numeric_errors) == 0},
        {"name": "null_rate", "passed": len(warnings) == 0},
    ]

    return {
        "passed": len(errors) == 0,
        "checks": checks,
        "errors": errors,
        "warnings": warnings,
        "row_count": row_count,
        "null_counts": null_counts,
    }
