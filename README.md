# CRM Data Quality & Customer Segmentation

This AI-assisted portfolio project audits CRM transaction exports, isolates invalid orders and segments customers using reproducible business rules. The example uses synthetic orders.

## Business problem

CRM analyses can be misleading when duplicates, missing fields, invalid payments, or future dates enter the source data. The pipeline documents quality issues and excludes invalid orders before calculating customer value and recency metrics.

## Data and provenance

The default dataset consists of **600 fully synthetic orders** for fictitious customer IDs, generated deterministically with Python's seeded `random` module (`seed=42`). Five rows have intentionally planted anomalies: two duplicate order IDs, one negative amount, one future order date and one blank region. There are **no names, emails, addresses or live API connections**. No external source or license is needed for this synthetic data.

## Install and run

Python 3.11+:

```bash
python -m pip install -r requirements.txt
python -m pytest -q
python -m src.crm
```

Optional: `python -m src.crm --input path/to/orders.csv --as-of 2026-11-30 --output outputs`.

An input CSV needs columns `order_id, customer_id, order_date, amount_eur, region`; dates are ISO `YYYY-MM-DD`, and `amount_eur` must be positive. **Do not upload real customer records to public repositories.** Local input files and generated exports are gitignored.

## Outputs

| File | Purpose |
| --- | --- |
| `outputs/quality_summary.csv` | Rule-level issue counts and total rejected rows |
| `outputs/rejected_orders.csv` | Excluded records and semicolon-separated reasons |
| `outputs/valid_orders.csv` | Clean records used for metrics |
| `outputs/customer_segments.csv` | Customer-level orders, total spend, recency and segment |

### Business definitions

- **Recency** = calendar days between `--as-of` and the latest valid order.
- **Frequency** = count of valid orders per customer.
- **Monetary** = sum of positive order amounts in EUR (tax/refunds unavailable).
- **Champions**: recency ≤60 days, ≥3 orders, spend ≥€250.
- **Loyal**: recency ≤90 days and ≥2 orders, unless already Champions.
- **At risk**: last order more than 180 days ago.
- **Developing**: all remaining valid customers.

The segments use an ordered set of business rules in [customer_segments.sql](sql/customer_segments.sql). Every row that shares a duplicate order ID is quarantined because the source data provides no basis for choosing the authoritative record.

## Architecture

[The Python pipeline](src/crm.py) generates or loads orders, applies pandas validation and exports valid and rejected records. [The SQLite query](sql/customer_segments.sql) aggregates spend and recency from valid orders and applies the segment rules.

## Example results

With the default seed and cutoff of 2026-11-30, the pipeline processed 600 synthetic orders. It accepted 595, quarantined five and assigned 146 customers to segments (63 Champions, 33 Developing, 30 Loyal and 20 At risk).

## Testing

[The test suite](tests/test_crm.py) covers deterministic data, error flags, SQL classification, missing columns, empty sets and an end-to-end export. [GitHub Actions](.github/workflows/tests.yml) runs the suite and the pipeline.

## Limitations and improvements

The project cannot validate whether an order is truly paid, whether a customer opted into marketing, or whether refunds affect spend. There is no consent management, PII processing, marketing campaign execution or live CRM integration. Quality counts can overlap across rules; the total rejected row count deduplicates those overlaps. Possible extensions include configurable business thresholds, multi-currency conversion, incremental loads and a local Power BI dashboard.
