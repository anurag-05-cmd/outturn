"""Small, auditable BM25 index. Quotations are short attributed excerpts.
Notes are original summaries. No processor text defines Olist policy."""

import re
from collections import Counter
from math import log

ACCESSED = "2026-12-24"
DOCS = [
    (
        "units",
        "Stripe · Supported currencies",
        "https://docs.stripe.com/currencies",
        "All API requests expect amount values in the currency’s minor unit",
        "Compare payment amounts in the same currency and denomination. Check rounding when differences are small.",
    ),
    (
        "retry",
        "Stripe · Idempotent requests",
        "https://docs.stripe.com/api/idempotent_requests",
        "safely retrying requests without accidentally performing the same operation twice",
        "An idempotency key protects retries from duplicate operations. A repeated row alone cannot establish a duplicate charge.",
    ),
    (
        "partial",
        "Stripe · Partial authorization",
        "https://docs.stripe.com/payments/partial-authorization",
        "request approval for a portion of the originally requested amount",
        "A partial payment can leave a remaining balance. Look for other payment methods before interpreting a shortfall.",
    ),
    (
        "batch",
        "Stripe · Payout reconciliation report",
        "https://docs.stripe.com/reports/payout-reconciliation",
        "Reconcile each payout with the batch of transactions it settles.",
        "An itemized payout report lists transactions in a batch. Order records alone cannot prove settlement.",
    ),
    (
        "reference",
        "Adyen · Prepare the reports",
        "https://docs.adyen.com/platforms/prepare-reports",
        "Adyen includes these references to help you correctly identify and match each entry.",
        "Check missing or ambiguous references. A merchant reference and a processor identifier have different origins. Check reporting periods and time zones.",
    ),
    (
        "details",
        "Adyen · Settlement details report",
        "https://docs.adyen.com/reporting/settlement-reconciliation/transaction-level/settlement-details-report/",
        "Use report to reconcile your settlements on a transaction level.",
        "Transaction details are needed to investigate settlement costs. Olist does not supply those reports.",
    ),
    (
        "lines",
        "Olist · Brazilian E-Commerce Public Dataset",
        "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce",
        "An order might have multiple items.",
        "Check missing order items, seller references, price and freight before comparing the order total. Multiple sellers can fulfill one order.",
    ),
    (
        "lifecycle",
        "Adyen · Payment accounting report",
        "https://docs.adyen.com/reporting/invoice-reconciliation/payment-accounting-report",
        "Payments lifecycle status changes, events, and modifications",
        "Payment status and modifications can require separate accounting events. Do not infer a refund from order status alone.",
    ),
]
QUERIES = [
    ("missing order items and freight", "lines"),
    ("duplicate retry operation", "retry"),
    ("currency amount precision", "units"),
    ("unclear merchant identifier", "reference"),
    ("remaining card balance", "partial"),
    ("itemized payout batch", "batch"),
    ("status changes in accounting", "lifecycle"),
    ("transaction settlement costs", "details"),
    ("price per seller", "lines"),
    ("avoiding repeated charges", "retry"),
    ("identifier for payment", "reference"),
    ("what explains a difference", "units"),
]


def words(text):
    return [
        t
        for t in re.findall("[a-z]+", text.lower())
        if len(t) > 2 and t not in {"the", "and", "for", "with", "can", "from"}
    ]


INDEX = [Counter(words(" ".join((title, quote, note)))) for _, title, _, quote, note in DOCS]
AVG = sum(c.total() for c in INDEX) / len(INDEX)


def search(query, k=3):
    matches = []
    for (key, title, url, quote, note), doc in zip(DOCS, INDEX, strict=True):
        score = 0
        for token in set(words(query)):
            df = sum(token in row for row in INDEX)
            freq = doc[token]
            score += (
                log(1 + (len(INDEX) - df + 0.5) / (df + 0.5))
                * freq
                * 2.2
                / (freq + 1.2 * (0.25 + 0.75 * doc.total() / AVG))
            )
        if score:
            matches.append(
                dict(
                    key=key,
                    title=title,
                    url=url,
                    quote=quote,
                    note=note,
                    score=round(score, 4),
                    accessed=ACCESSED,
                )
            )
    return sorted(matches, key=lambda row: -row["score"])[:k]


def benchmark():
    ranks = []
    for query, target in QUERIES:
        keys = [r["key"] for r in search(query, len(DOCS))]
        ranks.append(keys.index(target) + 1 if target in keys else 0)
    return dict(
        n=len(ranks),
        ranks=ranks,
        recall3=sum(0 < r <= 3 for r in ranks) / len(ranks),
        mrr=sum(1 / r if r else 0 for r in ranks) / len(ranks),
    )


if __name__ == "__main__":
    print(benchmark())
