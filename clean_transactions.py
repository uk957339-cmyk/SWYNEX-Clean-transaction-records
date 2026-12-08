"""Clean the SWYNEX retail CSV and write a row-level quality log."""

import argparse
import csv
from collections import Counter
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path


FIELDS = (
    "order_id", "date", "region", "category",
    "quantity", "unit_price", "unit_cost", "returned",
)
CANONICAL_CATEGORIES = {
    category.casefold(): category
    for category in ("Accessories", "Electronics", "Home", "Office")
}


def normalize_date(value):
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        return datetime.fromisoformat(value).isoformat()


def validate(row):
    issues = []
    if not row["order_id"]:
        issues.append("missing_order_id")
    try:
        row["date"] = normalize_date(row["date"])
    except ValueError:
        issues.append("invalid_date")
    if not row["unit_price"]:
        issues.append("missing_unit_price")
    else:
        try:
            price = Decimal(row["unit_price"])
            if not price.is_finite() or price < 0:
                issues.append("invalid_unit_price")
        except InvalidOperation:
            issues.append("invalid_unit_price")
    return issues


def clean(source, output):
    with source.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if not set(FIELDS).issubset(fields) or len(fields) != len(set(fields)):
            raise ValueError("Expected unique headers and all eight SWYNEX fields.")
        rows = []
        for record, original in enumerate(reader, 1):
            if None in original or any(value is None for value in original.values()):
                raise ValueError(f"CSV record {record} has the wrong number of fields.")
            row = {key: value.strip() for key, value in original.items()}
            row["category"] = CANONICAL_CATEGORIES.get(
                row["category"].casefold(), row["category"]
            )
            changes = []
            if row["category"] != original["category"]:
                changes.append("category_normalized")
            rows.append((record, row, validate(row), changes))

    id_counts = Counter(row["order_id"] for _, row, _, _ in rows if row["order_id"])
    groups = {}
    for _, row, issues, _ in rows:
        if not issues:
            groups.setdefault(row["order_id"], set()).add(tuple(row.values()))

    output.mkdir(parents=True, exist_ok=True)
    clean_path = output / "retail-sales-clean.csv"
    log_path = output / "quality-log.csv"
    if source.resolve() in {clean_path.resolve(), log_path.resolve()}:
        raise ValueError("Choose an output folder that keeps the source CSV intact.")
    kept_ids = set()
    seen_rows = set()
    with clean_path.open("w", encoding="utf-8", newline="") as clean_stream, \
         log_path.open("w", encoding="utf-8", newline="") as log_stream:
        clean_writer = csv.DictWriter(clean_stream, fieldnames=[*fields, "non_returned_sales"])
        log_writer = csv.writer(log_stream)
        clean_writer.writeheader()
        log_writer.writerow(("source_record", "order_id", "disposition", "findings"))
        for record, row, issues, changes in rows:
            order_id = row["order_id"]
            findings = [*issues, *changes]
            if id_counts[order_id] > 1:
                findings.append("duplicate_order_id")
            signature = tuple(row.values())
            if signature in seen_rows:
                disposition = "excluded_exact_duplicate"
            elif issues:
                disposition = "excluded_invalid"
            elif len(groups[order_id]) > 1:
                disposition = "excluded_conflicting_duplicate"
            else:
                disposition = "kept"
                kept_ids.add(order_id)
                sales = ""
                if row["returned"] == "0":
                    sales = format(Decimal(row["quantity"]) * Decimal(row["unit_price"]), "f")
                clean_writer.writerow({**row, "non_returned_sales": sales})
            seen_rows.add(signature)
            log_writer.writerow((record, order_id, disposition, "|".join(findings)))
    print(f"Input {len(rows)} | Kept {len(kept_ids)} | Excluded {len(rows) - len(kept_ids)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    clean(args.source, args.output)
