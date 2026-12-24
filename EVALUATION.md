# Evaluation

## Scope

The actual reconciliation baseline uses known order IDs. It found 98,089 equal totals, 576 unequal totals, 775 missing item groups and one missing payment group. The experiment below asks a different question. If the link between a charge total and an already grouped payment total is hidden, how often can the correct group be recovered?

The archive contains 98,665 complete comparisons. Customer-grouped random splits (seed 73) assign 59,171 orders to training, 19,736 to validation and 19,758 to testing. A second GroupShuffleSplit partitions development customers. Each partition has its own candidate pool. Customer identity is used only for partitioning. The source order key defines the known links and grouping, then drops out of blocking and scoring. There is no date, sequence ordinal, order ID, seller ID or customer ID in the feature matrix. No source value is edited.

## Retrieval and ranking

Shuffle payment positions reproducibly before sorting totals. For each expected total, binary search the insertion point, consider at most eight neighbors per side, then keep the eight smallest gaps. Cost is O(n log n + nk log k) with fixed k=8. Large exact ties can exclude the correct payment. Candidate recall on test is **95.63%** (18,894 of 19,758). Equal scores use stable retrieval order for top-k metrics only. A tied leader always abstains for decisions.

Each training pair has seven features. For expected x, payment y and d = |x − y| in centavos, use log(1+d), d/max(x,y,1), exact equality, log(1+count of y in the pool), log(1+x), log(1+y) and the number of retrieved candidates sharing the nearest gap. These use only amount information available to each side. Common values are weak identifiers. A missed positive stays missed, including in training.

The deterministic comparator accepts exactly one equal payment total. StandardScaler and class-balanced logistic regression learn a linear ranking. A balanced depth-six decision tree with at least 100 pairs per leaf tests nonlinear splits. Both fit on training pairs only. Scores are uncalibrated. Validation maximizes coverage subject to at least 99% precision over a fixed 13-point grid, breaking ties by precision then cutoff. If no point qualifies, abstain everywhere. The explicit equality comparator uses cutoff 1.

Both learned models selected 0 because even unique low-score leaders met the aggregate validation criterion. This is a weakness of that criterion. Logistic validation precision rose from 99.54% to 99.84% at 0.1 while coverage dropped from 37.65% to 37.37%. Those are validation observations. We retained the original selection for test reporting. None of these scores can post a reconciliation or change a payment link.

## Held-out results

| Model | Precision | Recall | F1 | Coverage | Wrong / all | Pair AP | Top 1 | Top 3 | Wrong links |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Unique exact | 99.66% | 37.19% | 54.22% | 37.32% | 0.127% | 31.35% | 56.08% | 83.61% | 25 |
| Logistic | 99.42% | 37.38% | 54.42% | 37.59% | 0.218% | 77.64% | 56.08% | 83.61% | 43 |
| Tree | 99.54% | 37.36% | 54.40% | 37.53% | 0.172% | 74.89% | 56.08% | 83.61% | 34 |

Precision divides correct automatic proposals by accepted proposals. Recall divides correct proposals by all test orders, including blocking misses and abstentions. Coverage counts all proposals, including wrong ones. False reconciliation rate here divides wrong proposals by all test orders. Among accepted proposals, the error fraction is one minus precision. F1 is the harmonic mean. Pair average precision is the step-weighted precision-recall area over retrieved pairs. The UI matrix covers only those pairs. Empty decision sets display zero precision by convention.

Logistic regression proposed 7,385 correct links and 43 wrong ones. The comparator found 7,348 correct and 25 wrong. Pair ranking improved more than top-1 identity recovery because a model can rank rare amounts above ambiguous ones across orders without distinguishing equal totals within an order. For example, a true payment of R$190.81 for R$168.83 in charges lost to a different, equal-amount payment. The evaluation view links representative ties, misses and wrong leaders to source rows. These small differences do not establish superior business value.

## Unsupervised and lexical evaluation

The descriptive anomaly pass uses all complete orders. Variables are expected total, payment total, maximum installments, payment count and absolute difference. A robust baseline takes the largest absolute deviation from each median divided by max(1, 1.4826 × MAD). This floor handles zero spread. A 100-tree Isolation Forest fits log-transformed values. Use the negative sample score so larger is more unusual.

The 99th-percentile cutoffs include ties. Isolation flagged 990 orders and the robust rule flagged 988. Isolation score quantiles at 50%, 90% and 99% were 0.425, 0.525 and 0.664. Jaccard overlap was 39.69% between methods and 62.32% for isolation seeds 73 and 74. The driver shown is the robust feature with the largest deviation, not an attribution of the forest. Seed sensitivity cautions against treating the tail as a stable operational label. No verified anomaly or fraud outcomes exist.

BM25 uses k1=1.2 and b=0.75 over eight short documents. Twelve hand-checked query-to-passage mappings live in `outturn/retrieval.py`. Recall@3 = 11/12 and MRR = 0.917. The broad query “what explains a difference” missed its currency passage. This small authored set is a regression check, not evidence of general question answering quality. The optional Gemini integration was tested with controlled responses only.

## Reproduction and resource use

From a prepared checkout, run `.\.venv\Scripts\python.exe -m tests.reproduce` on NTFS and `.\.venv\Scripts\python.exe -m outturn.benchmark`. The first uses a temporary database and a hard link to the verified archive. It checks the fingerprint, thresholds, model metrics, split sizes and anomaly results against the working store. The second times six in-process requests per route and reports the median after the first.

On Windows with Python 3.14.7, scikit-learn 1.10.0 and two numerical threads, an independent repeat took 11.60 s to ingest, 10.72 s for the first run including commit, and 12.60 s for training and evaluation. Peak process working set was 305.4 MiB. Test blocking plus feature construction took 82.9 ms. The test feature matrix occupied 8.44 MiB. Batch scoring took 22.9 ms for logistic regression and 29.2 ms for the tree over 158,064 pairs. The exact comparator reads an existing feature column.

Median overview latency fell from 94 to 40 ms, default ledger from 56 to 12 ms and largest-gap queue from 58 to 9 ms after indexing payment methods, descending charges and the partial exception gap ordering. Substring search took 34 ms and deep date pagination 46 ms. Outlier filtering varied from 55 to 61 ms. A local Chromium workflow measured 353 ms from navigation to the first 20 rows. These are individual laptop measurements with cache and load effects. They exclude network acquisition and are not service guarantees.
