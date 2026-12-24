# Olist source

[Olist, Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), accessed 2026-12-24, is anonymised marketplace activity from Brazil. [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) requires attribution and noncommercial use, plus share-alike for adaptations. Keep the archive and database local. The software licence does not relicense these records.

Run `python -m outturn.acquire` to download and verify the public archive. If Kaggle requests authentication, use its official download flow and put the unchanged ZIP at `.local/olist.zip`. An upstream revision requires a fresh schema and checksum review. No credentials are stored.

The data links orders, items and payment sequences. There are no independent settlement statements, processor fees, payment timestamps, refund amounts, merchant rules or verified fraud labels. Amounts use the single BRL convention for this Brazilian source.

## Projections and provenance

The download contained nine CSV files. The archive SHA-256 was `967e41e04fc306fe604e2a693f488995a8b41e5047418f8a5c8e4abd6deca784`. The importer reads these CSV members from the verified ZIP.

| File | Purpose |
| --- | --- |
| olist_orders_dataset.csv | Source order, customer key, purchase timestamp and lifecycle status |
| olist_order_items_dataset.csv | Sequence, product, seller, price and freight |
| olist_order_payments_dataset.csv | Sequence, payment method, installments and payment value |
| olist_customers_dataset.csv | Customer identity for split isolation, read only during training |

Geolocation, reviews, product descriptions, seller geography and category translations are excluded. Purchase times are normalized to ISO strings without inventing an offset. Audit times use UTC and display in local time. A missing association produces an exception. Malformed fields in the selected financial columns fail validation rather than silently becoming zero. Screenshots show transformed source information, including shortened references, aggregate values and classifications.

## Documentation library

The 2026-12-24 offline snapshot in [retrieval.py](outturn/retrieval.py) stores source URLs, titles, short attributed excerpts with formatting normalized, original explanatory notes and relevance judgments. Public visibility does not grant a blanket licence to republish provider manuals. The excerpts remain attributable to their owners, outside the code licence. Follow the original links for current guidance.

- Stripe covers [currency units](https://docs.stripe.com/currencies), [request retries](https://docs.stripe.com/api/idempotent_requests), [partial authorization](https://docs.stripe.com/payments/partial-authorization) and [payout reconciliation](https://docs.stripe.com/reports/payout-reconciliation).
- Adyen covers [reference fields](https://docs.adyen.com/platforms/prepare-reports), [settlement details](https://docs.adyen.com/reporting/settlement-reconciliation/transaction-level/settlement-details-report/) and [payment lifecycle accounting](https://docs.adyen.com/reporting/invoice-reconciliation/payment-accounting-report).
- Olist supplies the multi-item order context. No provider documentation is treated as an Olist policy.

## Dependencies and assets

Python packages are pinned in requirements.txt and browser packages in web/package-lock.json. FastAPI, Pydantic, React and Vite use MIT terms. NumPy, pandas and scikit-learn use BSD terms. D3 scales and shapes use ISC terms, Lucide uses ISC with additional upstream notices, and Inter uses the SIL Open Font License. Playwright uses Apache-2.0. Keep upstream notices when redistributing bundled assets. The supplied Outturn PNG was a 2172 × 724 RGBA image. The web wordmark and icon are crops of its original pixels. The software licence grants no independent branding rights.
