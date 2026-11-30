# Interview guide

1. **Why reject both duplicates?** Without provenance, selecting the first duplicate arbitrarily could keep the wrong commercial record. A person should resolve the conflict upstream.
2. **Why count overlapping errors?** Quality rule counts help engineers fix each cause; the total excluded row count avoids double-counting individual records.
3. **Why use SQLite and pandas?** pandas expresses row-level validation clearly; SQL demonstrates auditable GROUP BY and CASE logic and mirrors business reporting systems.
4. **What is RFM?** Recency, frequency and monetary value. These are simplified rule-based groups, not trained predictions.
5. **How would this scale?** Load validated batches into persistent SQL tables, track data freshness, unit-test contracts, avoid exposing customer PII, and monitor issue trends.
6. **What can't you claim?** No production CRM integration, no real segmentation lift, no GDPR compliance certification, and no evidence that the author's skills were independently assessed.
