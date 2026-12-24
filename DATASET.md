# Olist source

[Olist, Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), accessed 2026-12-24, is anonymised marketplace activity from Brazil. [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) requires attribution and noncommercial use, plus share-alike for adaptations. Keep the archive and database local. The software licence does not relicense these records.

Run `python -m outturn.acquire` to download and verify the public archive. If Kaggle requests authentication, use its official download flow and put the unchanged ZIP at `.local/olist.zip`. An upstream revision requires a fresh schema and checksum review. No credentials are stored.

The data links orders, items and payment sequences. There are no independent settlement statements, processor fees, payment timestamps, refund amounts, merchant rules or verified fraud labels. Amounts use the single BRL convention for this Brazilian source.
