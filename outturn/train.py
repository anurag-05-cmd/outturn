"""Reproducible grouped linkage experiment and descriptive anomaly analysis."""

import json
from time import perf_counter
from zipfile import ZipFile

import numpy as np
import pandas as pd
from sklearn import __version__
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

from .acquire import ARCHIVE, verify
from .db import connect, now
from .matching import NAMES, SEED, K, pairs, rank, report, select, sweep


def split(frame):
    def cut(df, size):
        splitter = GroupShuffleSplit(test_size=size, n_splits=1, random_state=SEED)
        a, b = next(splitter.split(df, groups=df.customer_unique_id))
        return df.iloc[a], df.iloc[b]

    dev, test = cut(frame, 0.2)
    train, val = cut(dev, 0.25)
    return train, val, test


def anomalies(db, frame):
    names = ["Order total", "Payment total", "Installments", "Payment count", "Absolute gap"]
    raw = frame[["expected", "paid", "terms", "parts", "delta"]].abs().to_numpy(dtype=float)
    center = np.median(raw, axis=0)
    scale = np.median(np.abs(raw - center), axis=0) * 1.4826
    robust = np.abs(raw - center) / np.maximum(scale, 1)
    score = robust.max(axis=1)

    def fit(seed):
        return (
            -IsolationForest(n_estimators=100, random_state=seed, n_jobs=1)
            .fit(np.log1p(raw))
            .score_samples(np.log1p(raw))
        )

    isolation = fit(SEED)

    def tail(x):
        return x >= np.quantile(x, 0.99)

    def overlap(a, b):
        return float((a & b).sum() / (a | b).sum())

    flags = tail(isolation)
    rows = (
        (ref, float(z), float(i), int(flag), names[int(driver)])
        for ref, z, i, flag, driver in zip(
            frame.id, score, isolation, flags, robust.argmax(axis=1), strict=True
        )
    )
    db.execute("DELETE FROM indicators")
    db.executemany("INSERT INTO indicators VALUES(?,?,?,?,?)", rows)
    return dict(
        n=len(frame),
        flags=int(flags.sum()),
        robust_flags=int(tail(score).sum()),
        quantiles=np.quantile(isolation, [0.5, 0.9, 0.99, 1]).tolist(),
        robust_quantiles=np.quantile(score, [0.5, 0.9, 0.99, 1]).tolist(),
        agreement=overlap(flags, tail(score)),
        stability=overlap(flags, tail(fit(SEED + 1))),
    )


def data(db):
    verify(ARCHIVE)
    with ZipFile(ARCHIVE) as z, z.open("olist_customers_dataset.csv") as f:
        customers = pd.read_csv(f, usecols=["customer_id", "customer_unique_id"], dtype=str)
    for col in customers:
        if not customers[col].str.fullmatch("[0-9a-f]{32}", na=False).all():
            raise ValueError("Malformed customer mapping")
    rows = pd.read_sql_query(
        """SELECT r.id,o.customer customer_id,expected,paid,terms,parts,delta
        FROM results r JOIN orders o USING(id) WHERE delta IS NOT NULL ORDER BY r.id""",
        db,
    )
    frame = rows.merge(customers, on="customer_id", how="left", validate="many_to_one")
    if frame.customer_unique_id.isna().any():
        raise ValueError("Incomplete customer groups")
    return frame


def train(db):
    start = perf_counter()
    frame = data(db)
    train, val, test = split(frame)
    X, y, _, _ = pairs(train)
    vx, vy, _, _ = pairs(val)
    logistic = make_pipeline(
        StandardScaler(),
        LogisticRegression(class_weight="balanced", max_iter=500, random_state=SEED),
    )
    tree = DecisionTreeClassifier(
        max_depth=6, min_samples_leaf=100, class_weight="balanced", random_state=SEED
    )
    models = {"Unique exact": None, "Logistic regression": logistic, "Decision tree": tree}

    def score(model, x):
        pred = x[:, 2] if model is None else model.predict_proba(x)[:, 1]
        return pred.reshape(-1, K)

    curves = {}
    thresholds = {}
    for name, model in models.items():
        if model is not None:
            model.fit(X, y.ravel())
        curves[name] = sweep(score(model, vx), vy)
        thresholds[name] = 1 if model is None else select(curves[name])
    tx, ty, amounts, elapsed = pairs(test)
    models_report = []
    for name, model in models.items():
        t = perf_counter()
        scores = score(model, tx)
        ms = (perf_counter() - t) * 1000
        models_report.append(
            dict(name=name, ms=ms, curve=curves[name], **report(scores, ty, thresholds[name]))
        )
    idx, hits, _, unique = rank(score(logistic, tx), ty)
    errors = []
    for kind, mask in [
        ("Outside block", ~ty.any(axis=1)),
        ("Tied leaders", ~unique),
        ("Wrong leader", unique & ~hits[:, 0]),
    ]:
        for j in np.flatnonzero(mask)[:2]:
            row = test.iloc[j]
            errors.append(
                dict(
                    kind=kind,
                    id=row.id,
                    expected=int(row.expected),
                    paid=int(row.paid),
                    leader=int(amounts[j, idx[j, 0]]),
                )
            )
    result = dict(
        at=now(),
        sklearn=__version__,
        seed=SEED,
        k=K,
        splits=list(map(len, [train, val, test])),
        retrieval=float(ty.any(axis=1).mean()),
        block_ms=elapsed * 1000,
        feature_mb=tx.nbytes / 1024**2,
        models=models_report,
        errors=errors,
        names=NAMES,
        weights=logistic[1].coef_[0].tolist(),
        importance=tree.feature_importances_.tolist(),
        anomaly=anomalies(db, frame),
        seconds=perf_counter() - start,
    )
    params = dict(
        weights=result["weights"],
        mean=logistic[0].mean_.tolist(),
        scale=logistic[0].scale_.tolist(),
        intercept=float(logistic[1].intercept_[0]),
        threshold=thresholds["Logistic regression"],
    )
    for name, content in [("report", result), ("logistic", params)]:
        db.execute(
            "INSERT OR REPLACE INTO experiment VALUES(?,?)",
            (name, json.dumps(content, allow_nan=False)),
        )
    return result


if __name__ == "__main__":
    with connect() as db:
        result = train(db)
        for row in result["models"]:
            row.pop("curve")
        print(json.dumps(result, indent=2))
