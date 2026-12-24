"""Investigation facts are derived only from the selected, immutable order."""

import json

import numpy as np

from .matching import K, features
from .retrieval import search

ACTIONS = {
    "Amount mismatch": (
        "Review the payment sequences and verify the difference. Escalate if the source cannot explain it.",
        "amount currency partial payment balance order items",
    ),
    "Missing items": (
        "Inspect the source for missing item rows. The order value cannot be established.",
        "missing order items seller freight",
    ),
    "Missing payment": (
        "Check the associated payment reference before drawing conclusions about collection.",
        "missing payment reference identifier",
    ),
    "Missing order": (
        "Locate the source order before comparing totals.",
        "missing order reference",
    ),
    "Duplicate": (
        "Verify repeated sequence keys before including any duplicate amounts.",
        "duplicate retry operation",
    ),
    "Ambiguous": (
        "Compare conflicting source rows and verify the reference.",
        "ambiguous merchant references",
    ),
    "Reconciled": (
        "No amount review required. Matching totals cannot establish settlement.",
        "order items payment payout batch",
    ),
}


def candidates(db, expected):
    if expected is None:
        return []
    # Two index ranges, bounded to eight on each side. No order reference in the score.
    rows = []
    for op, direction in [("<", "DESC"), (">=", "ASC")]:
        rows.extend(
            db.execute(
                f"""SELECT id,paid FROM results WHERE paid {op} ?
          AND delta IS NOT NULL ORDER BY paid {direction} LIMIT ?""",
                (expected, K),
            ).fetchall()
        )
    nearest = sorted(rows, key=lambda row: abs(row["paid"] - expected))[:K]
    if not nearest:
        return []
    params = db.execute("SELECT payload FROM experiment WHERE name='logistic'").fetchone()
    if not params:
        return []
    p = json.loads(params[0])
    counts = [
        db.execute(
            "SELECT count(*) FROM results WHERE paid=? AND delta IS NOT NULL", (row["paid"],)
        ).fetchone()[0]
        for row in nearest
    ]
    amounts = [row["paid"] for row in nearest]
    x = features(np.array([expected]), np.array([amounts]), np.array([counts]))
    z = ((x - p["mean"]) / p["scale"]) @ p["weights"] + p["intercept"]
    scores = 1 / (1 + np.exp(-z.clip(-700, 700)))
    return sorted(
        [
            dict(id=row["id"], paid=row["paid"], score=float(s), multiplicity=n)
            for row, s, n in zip(nearest, scores, counts, strict=True)
        ],
        key=lambda r: -r["score"],
    )


def summary(detail):
    r = detail["record"]
    action, query = ACTIONS[r["reason"]]
    if r["reason"] == "Amount mismatch":
        query = (
            "currency minor unit amount differences order items reference"
            if r["delta"] > 0
            else "partial payment remaining balance currency amount"
        )
    docs = search(query)
    facts = {"result": r["reason"] + ".", "action": action}
    if r["delta"] is not None:
        diff = abs(r["delta"])
        gap = f"R$ {diff // 100:,}.{diff % 100:02}"
        direction = "above" if r["delta"] > 0 else "below"
        facts["amount"] = (
            "Item prices plus freight equal payments."
            if not diff
            else f"Payments are {gap} {direction} item prices plus freight."
        )
    else:
        facts["amount"] = "Insufficient evidence for a reliable difference."
    if detail["anomaly"] and detail["anomaly"]["flag"]:
        facts["signal"] = "The isolation score is in the highest percentile of comparable orders."
    if (
        len(detail["candidates"]) >= 2
        and detail["candidates"][0]["score"] == detail["candidates"][1]["score"]
    ):
        facts["tie"] = "Multiple payment groups share the leading score. Verify the reference."
    return dict(facts=facts, docs=docs)
