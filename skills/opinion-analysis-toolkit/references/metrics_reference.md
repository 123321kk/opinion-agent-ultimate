# Metrics reference

## Risk score

The bundled script computes a bounded 0-100 score from four ingredients:

- negative ratio
- cross-platform spread
- burst signal
- controversy score (positive vs negative imbalance)

This score is a triage aid, not a legal or PR judgment.

## Topic clusters

The default clusters are deterministic keyword-rule buckets:

- official-response
- complaint-rights
- product-quality
- price-experience
- amplification
- other

Replace or extend them if your domain uses stable terminology.
