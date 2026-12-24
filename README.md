<img src="web/public/outturn.png" alt="Outturn" width="215">

# Order-to-payment reconciliation

Outturn compares item prices and freight against the sum of payments linked to each order. An analyst can inspect a difference, check source rows, consult documentation and record a decision without changing financial data.

![Reconciliation ledger with real Olist totals](docs/ledger.png)

## Start on Windows

Use 64-bit Python 3.14, Node.js 22.14 or a newer supported LTS, npm, Git and PowerShell 7. The optional uv installer accelerates dependency setup. From a new checkout run the last command below.

```powershell
git clone https://github.com/anurag-05-cmd/outturn.git Outturn
Set-Location Outturn
.\Start.ps1
```

Open [127.0.0.1:8476](http://127.0.0.1:8476). Ctrl+C stops the foreground server. The first run creates a virtual environment, installs locked dependencies, builds the UI, downloads the official Olist ZIP, verifies its digest, imports the source tables, runs reconciliation and trains the models. Later launches reuse the store and build. The core works offline after setup. No Gemini key, Docker, GPU or database service is required.

| Task | Command from the repository root |
| --- | --- |
| Prepare without serving | `.\Start.ps1 -NoLaunch` |
| Launch again | `.\Start.ps1` |
| Refresh dependencies and rebuild | `.\Start.ps1 -Refresh -NoLaunch` |
| Retrain and evaluate | `.\Start.ps1 -Train -NoLaunch` |
| Run lint, Python, frontend and Chromium workflows | `.\Start.ps1 -Test -NoLaunch` |
| Independently reimport and verify the benchmark | `.\.venv\Scripts\python.exe -m tests.reproduce` |
| Time local API queries | `.\.venv\Scripts\python.exe -m outturn.benchmark` |
| Check retrieval judgments | `.\.venv\Scripts\python.exe -m outturn.retrieval` |

The first browser test needs internet to install Chromium. Test writes use a dedicated database on port 8477. GitHub Actions runs the data-independent tests, lint and production build. Local verification additionally runs the real import, a full reconciliation and the browser workflows. See [data acquisition](DATASET.md) for provider issues and [security](SECURITY.md) before enabling optional cloud inference.

## Working with the ledger

1. Use **Run reconciliation** to recompute the rules. Run history retains the execution time and fingerprint. Press `/` to search an order ID. Filter by result or payment method.
2. Open [Exceptions](docs/exceptions.png) to review the largest absolute differences first. Missing amounts display a dash. Use the column headings to change ordering.
3. Open an [Investigation](docs/investigation.png) to inspect the arithmetic, payment sequences, advisory candidates, outlier scores and cited guidance. A confirmation and a note are required to resolve or reopen a case.
4. Open [Model evaluation](docs/evaluation.png) to compare matchers, change validation cutoffs and trace errors back to the source rows.

## Measured results

[Olist's Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) supplied 99,441 orders, 112,650 item rows and 103,886 payment rows. Exact ID reconciliation found 98,089 equal totals (98.64%), 576 mismatches with R$3,271.95 in absolute differences, 775 orders missing item rows and one missing a payment. These findings describe source consistency. The archive cannot establish settlement or fraud.

For a separate experiment, hide known links while preserving real payment groups. Binary-search blocking recovered 95.63% of true groups within eight candidates on 19,758 held-out orders. The unique-amount baseline reached 99.66% precision at 37.32% coverage. Logistic regression reached 99.42% at 37.59%, with 43 wrong links versus 25. That trade-off is why matching remains advisory.

Python and SQLite implement exact arithmetic, transactional imports and auditable runs. Pandas, NumPy and scikit-learn implement grouped evaluation, ranking and Isolation Forest. FastAPI serves the React, TypeScript and Vite client. A small BM25 index supports offline investigation. Read the [architecture](ARCHITECTURE.md), [experiment report](EVALUATION.md) and [limitations](LIMITATIONS.md).

## Rights

The [MIT licence](LICENSE) covers original software. Olist data and its transformed displays in the screenshots are credited to Olist and shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The repository contains no raw archive. Third-party passages, brand assets and dependencies retain their respective rights. See [provenance and notices](DATASET.md).
