# SWYNEX Task 1 — Clean transaction records

This project cleans the supplied simulated retail transactions and preserves the original input.

## Results

| Measure | Result |
| --- | ---: |
| Source records | 525 |
| Retained records | 483 |
| Exact duplicate copies excluded | 25 |
| Remaining invalid records quarantined | 17 |
| Retained non-returned records | 444 |
| Non-returned sales in source price units | 699,180 |

The 17 quarantined records include 10 invalid dates and 8 missing prices, with one record affected by both. The source contains 25 IDs that each occur twice. Nine source records had category labels normalized.

The [clean CSV](retail-sales-clean.csv) contains 483 unique order IDs. The [quality log](quality-log.csv) records every source row and its disposition. The [validation results](validation-results.csv) record seven observed checks, including missing and empty inputs, duplicate removal, invalid dates, missing prices and row-count reconciliation.

## Run the workflow

Use Python 3.11 or later. The script uses only the standard library.

```sh
python3 clean_transactions.py retail-sales-raw.csv output
```

The script checks the source schema, trims surrounding whitespace, standardizes the four observed category labels, validates dates and unit prices, and inspects repeated order IDs. Each log record maps to a source data record, starting at 1 after the header. For retained rows with `returned = 0`, `non_returned_sales` is quantity multiplied by unit price. This field is blank for returns.

## Decisions and limitations

- The supplied dictionary describes `order_id` as a text identifier. The workflow assumes one transaction per ID and preserves case and leading zeros.
- Dates use ISO date or date-time syntax. Missing or invalid dates lead to exclusion. Time zones are preserved where supplied.
- Blank, negative, nonnumeric or nonfinite unit prices lead to exclusion. Zero is retained. Missing prices are never imputed because imputation would affect later margin analysis.
- The first copy of each identical normalized record determines the disposition. Later copies are counted as exact duplicates even if they share the first copy’s data defects. If distinct valid records share an ID, those records are excluded pending clarification. No such conflicts occurred in the supplied dataset.
- The checks cover the brief’s target fields and missing order IDs. The sales calculation uses the supplied quantity and return status as recorded. Region, quantity, unit cost and return status require separate validation before broader profitability calculations.
