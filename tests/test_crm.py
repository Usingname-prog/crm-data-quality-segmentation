from pathlib import Path

import pandas as pd
import pytest

from src.crm import audit_orders, generate_orders, run_pipeline, segment_customers


def test_generator_is_deterministic_and_has_synthetic_anomalies():
    a, b = generate_orders(30, 7), generate_orders(30, 7)
    pd.testing.assert_frame_equal(a, b)
    valid, rejected, audit = audit_orders(a)
    assert len(valid) + len(rejected) == 30
    assert len(rejected) == 5
    assert audit.loc[audit.rule.eq('duplicate_order_id'), 'affected_rows'].iloc[0] == 2


def test_multiple_errors_are_rejected_and_audited():
    frame = pd.DataFrame([
        {'order_id': '1', 'customer_id': 'C1', 'order_date': '2026-01-01', 'amount_eur': 10, 'region': 'Berlin'},
        {'order_id': '2', 'customer_id': 'C2', 'order_date': '2027-01-01', 'amount_eur': -1, 'region': ''},
    ])
    valid, rejected, audit = audit_orders(frame)
    assert len(valid) == 1
    assert len(rejected) == 1
    assert set(rejected.iloc[0].rejection_reason.split(';')) == {'invalid_date', 'invalid_amount', 'missing_region'}
    assert audit.iloc[-1].affected_rows == 1


def test_duplicate_ids_reject_all_conflicting_rows():
    frame = generate_orders(3)
    frame.loc[1, 'order_id'] = frame.loc[0, 'order_id']
    _, rejected, audit = audit_orders(frame)
    assert len(rejected) == 2
    assert audit.iloc[0].affected_rows == 2


def test_segmentation_thresholds_and_spend():
    frame = pd.DataFrame([
        ['1', 'A', '2026-11-01', 100, 'Berlin'],
        ['2', 'A', '2026-11-02', 100, 'Berlin'],
        ['3', 'A', '2026-11-03', 100, 'Berlin'],
        ['4', 'B', '2026-10-01', 50, 'Berlin'],
        ['5', 'B', '2026-10-02', 50, 'Berlin'],
        ['6', 'C', '2026-01-01', 300, 'Berlin'],
    ], columns=['order_id', 'customer_id', 'order_date', 'amount_eur', 'region'])
    valid, _, _ = audit_orders(frame)
    result = segment_customers(valid).set_index('customer_id')
    assert result.loc['A', 'segment'] == 'Champions'
    assert result.loc['A', 'total_spend_eur'] == 300
    assert result.loc['B', 'segment'] == 'Loyal'
    assert result.loc['C', 'segment'] == 'At risk'


def test_missing_columns_raise_clear_error():
    with pytest.raises(ValueError, match='Missing columns'):
        audit_orders(pd.DataFrame({'order_id': ['1']}))


def test_empty_valid_set_yields_no_segments():
    data = generate_orders(1)
    data['amount_eur'] = -1
    valid, _, _ = audit_orders(data)
    assert segment_customers(valid).empty


def test_end_to_end_exports(tmp_path: Path):
    output = tmp_path / 'export'
    summary = run_pipeline(None, output, count=40)
    assert summary['input_rows'] == 40
    assert summary['rejected_rows'] == 5
    assert summary['segmented_customers'] > 0
    assert set(p.name for p in output.iterdir()) == {
        'valid_orders.csv', 'rejected_orders.csv', 'quality_summary.csv', 'customer_segments.csv'}
    assert len(pd.read_csv(output / 'customer_segments.csv')) == summary['segmented_customers']
