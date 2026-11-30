"""Synthetic CRM data quality validation and explainable customer segmentation."""
from __future__ import annotations

import argparse
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ('order_id', 'customer_id', 'order_date', 'amount_eur', 'region')


def generate_orders(count: int = 600, seed: int = 42, as_of: str = '2026-11-30') -> pd.DataFrame:
    """Generate fictitious transactions. Customer IDs do not identify real people."""
    if count < 1:
        raise ValueError('count must be positive')
    rng = random.Random(seed)
    cutoff = date.fromisoformat(as_of)
    rows = []
    for i in range(count):
        rows.append({
            'order_id': f'O{i+1:05d}', 'customer_id': f'C{rng.randrange(1, 151):04d}',
            'order_date': str(cutoff - timedelta(days=rng.randrange(0, 366))),
            'amount_eur': round(rng.uniform(15, 210), 2),
            'region': rng.choice(['Berlin', 'Brandenburg', 'Hamburg', 'Other']),
        })
    # Deliberately introduce deterministic anomalies to demonstrate validation.
    if count >= 5:
        rows[1]['order_id'] = rows[0]['order_id']
        rows[2]['amount_eur'] = -20.0
        rows[3]['order_date'] = str(cutoff + timedelta(days=5))
        rows[4]['region'] = ''
    return pd.DataFrame(rows, columns=list(REQUIRED))


def audit_orders(data: pd.DataFrame, as_of: str = '2026-11-30') -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return valid rows, rejected rows with reasons, and aggregate audit table.

    Invalid values are rejected conservatively. Duplicate order IDs reject every
    colliding row rather than arbitrarily choosing a winner.
    """
    missing = set(REQUIRED) - set(data.columns)
    if missing:
        raise ValueError(f'Missing columns: {sorted(missing)}')
    frame = data[list(REQUIRED)].copy().reset_index(drop=True)
    dates = pd.to_datetime(frame['order_date'], errors='coerce', format='%Y-%m-%d')
    amounts = pd.to_numeric(frame['amount_eur'], errors='coerce')
    reasons = pd.Series('', index=frame.index, dtype='object')
    rules = {
        'duplicate_order_id': frame['order_id'].duplicated(keep=False),
        'missing_identifier': frame['order_id'].isna() | frame['customer_id'].isna() | frame['order_id'].astype('string').str.strip().eq('') | frame['customer_id'].astype('string').str.strip().eq(''),
        'invalid_date': dates.isna() | dates.gt(pd.Timestamp(as_of)),
        'invalid_amount': amounts.isna() | amounts.le(0),
        'missing_region': frame['region'].isna() | frame['region'].astype('string').str.strip().eq(''),
    }
    for name, mask in rules.items():
        mask = mask.fillna(True)
        reasons.loc[mask] = reasons.loc[mask].apply(lambda prior: f'{prior};{name}' if prior else name)
    rejected = frame.loc[reasons.ne('')].copy()
    rejected['rejection_reason'] = reasons.loc[reasons.ne('')]
    valid = frame.loc[reasons.eq('')].copy()
    valid['amount_eur'] = amounts.loc[reasons.eq('')].astype(float)
    audit = pd.DataFrame([{'rule': rule, 'affected_rows': int(mask.fillna(True).sum())} for rule, mask in rules.items()])
    audit.loc[len(audit)] = {'rule': 'total_rejected_rows', 'affected_rows': len(rejected)}
    return valid, rejected, audit


def segment_customers(valid: pd.DataFrame, as_of: str = '2026-11-30') -> pd.DataFrame:
    """Calculate transparent RFM-inspired segments in SQLite."""
    date.fromisoformat(as_of)
    if valid.empty:
        return pd.DataFrame(columns=['customer_id', 'order_count', 'total_spend_eur', 'recency_days', 'segment'])
    with sqlite3.connect(':memory:') as db:
        valid.to_sql('valid_orders', db, index=False)
        query = (ROOT / 'sql' / 'customer_segments.sql').read_text(encoding='utf-8')
        return pd.read_sql_query(query, db, params={'as_of': as_of})


def run_pipeline(source: Path | None, output: Path, as_of: str = '2026-11-30', count: int = 600) -> dict:
    if source is None:
        data = generate_orders(count=count, as_of=as_of)
        provenance = 'seeded synthetic generator'
    else:
        data = pd.read_csv(source, dtype={'order_id': 'string', 'customer_id': 'string', 'region': 'string'})
        provenance = str(source)
    valid, rejected, audit = audit_orders(data, as_of)
    segments = segment_customers(valid, as_of)
    output.mkdir(parents=True, exist_ok=True)
    valid.to_csv(output / 'valid_orders.csv', index=False)
    rejected.to_csv(output / 'rejected_orders.csv', index=False)
    audit.to_csv(output / 'quality_summary.csv', index=False)
    segments.to_csv(output / 'customer_segments.csv', index=False)
    return {'source': provenance, 'input_rows': len(data), 'valid_rows': len(valid),
            'rejected_rows': len(rejected), 'segmented_customers': len(segments),
            'segments': segments['segment'].value_counts().to_dict()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, help='Optional CSV matching README schema')
    parser.add_argument('--output', type=Path, default=ROOT / 'outputs')
    parser.add_argument('--as-of', default='2026-11-30')
    parser.add_argument('--count', type=int, default=600)
    args = parser.parse_args()
    print(run_pipeline(args.input, args.output, args.as_of, args.count))


if __name__ == '__main__':
    main()
