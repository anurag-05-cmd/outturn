# Architecture

## One local process

The production Vite build and JSON API share a loopback FastAPI process. The browser renders at most 20 orders per ledger page. SQLite uses WAL, foreign keys and a connection per unit of work. Model training runs as a separate foreground command. There is no background worker, remote database, embedding store or inference daemon. Indexed SQLite delivered the required interactive queries on this dataset, so a second analytical engine would duplicate work.

## Data and audit boundaries

| Relation | Grain and invariants |
| --- | --- |
| imports | One pinned SHA-256, provider URL, UTC import time, BRL and elapsed time |
| orders | Source order ID, source customer ID, order status and local purchase time |
| items | Order ID + item sequence, product, seller, price and freight in integer centavos |
| payments | Order ID + payment sequence, method, installments and centavos |
| results | One row per union of source order IDs. Calculated amounts, signed difference, method list, counts, classification and triage priority |
| runs | Each execution stores a source digest, rule version, result fingerprint, execution time and aggregates |
| reviews | Append-only API events linked to a result and a run, including state, UTC time and analyst note |
| indicators | Scores and statistical driver by comparable order |
| experiment | Current JSON report and logistic parameters. Training replaces the pair and indicators in one transaction |

Raw tables allow repeated keys so the classifier can inspect them. The import validates fields before insertion, runs inside a write transaction and rejects the whole import on malformed input. A header mismatch, extra cell, truncated row, malformed amount or invalid ID stops initialization. The dataset archive remains the original record for fields outside the projections. The importer reads it directly without expanding untrusted paths.

## Reconciliation

1. Build one group per order and source sequence. Detect conflicting payloads before exact duplicates. Do this separately for items and payments.
2. Sum price plus freight for every line. Sum each payment row once. Installment count describes the payment and never multiplies its value.
3. Join both groups to the union of references. Rule precedence is conflicting keys, duplicate keys, missing order, missing items, missing payment, nonzero difference, equality. Unreliable comparisons have a null difference. Preserve a measured mismatch even for a cancelled order. Status alone cannot establish a refund.
4. Compute paid minus expected in BRL centavos. Absolute exposure sums individual absolute differences. The queue gives missing items normal priority and other exceptions high priority as a display heuristic.
5. Stream the ordered result rows through SHA-256. With one immutable dataset and rule version, identical runs can safely share result rows. Drift aborts the run. For a new source or rule version, retain the original store and initialize a separate database.

A review requires confirmation and a note. A write lock serializes events and the latest event number acts as an optimistic concurrency check. Reconciliation never clears these decisions. Resolving a case changes workflow state only. The original mismatch still contributes to the run.

## Investigations

The detail endpoint reads a single SQLite snapshot. It returns original items and payments, the calculation, decision timeline, anomaly indicators and eight nearest payment groups via two indexed amount ranges. Logistic scoring uses saved means, scales, coefficients and intercept. No pickle is loaded. The live pool spans all comparable orders, so its scores are exploratory and differ from evaluation on isolated splits.

A deterministic template selects the next check from the rule outcome. BM25 ranks attributed documentation for that outcome, with a separate free-text search. Public processor notes provide context. The optional Gemini route selects a cited extractive summary from existing facts. See [security](SECURITY.md) for trust boundaries.

## Code map

- `outturn/acquire.py`, `db.py` and `setup.py` handle acquisition, SQL rules and resumable initialization.
- `matching.py` and `train.py` implement blocking, validation, supervised evaluation and anomaly scores.
- `api.py`, `evidence.py`, `retrieval.py` and `cloud.py` serve the queue and investigation tools.
- `web/src` contains the ledger, evidence and evaluation views. Hash routes preserve direct links to orders. Inter is bundled locally. D3 scales and paths draw the threshold series.
- `tests` covers backend behavior and reproducibility. `web/e2e` uses a separate SQLite snapshot on port 8477.
