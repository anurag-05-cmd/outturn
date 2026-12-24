"""Immutable source rows and content-addressed rule runs."""

import csv
import re
import sqlite3
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from io import TextIOWrapper
from zipfile import ZipFile

from .acquire import ARCHIVE, HOME, SHA, URL, verify

SCHEMA = """
CREATE TABLE IF NOT EXISTS imports(
 digest TEXT PRIMARY KEY, url TEXT, imported TEXT, seconds REAL, currency TEXT CHECK(currency='BRL')
);
CREATE TABLE IF NOT EXISTS orders(id TEXT, customer TEXT, status TEXT, purchased TEXT);
CREATE TABLE IF NOT EXISTS items(id TEXT, seq INTEGER, product TEXT, seller TEXT, price INTEGER, freight INTEGER);
CREATE TABLE IF NOT EXISTS payments(id TEXT, seq INTEGER, method TEXT, installments INTEGER, amount INTEGER);
CREATE INDEX IF NOT EXISTS by_order ON orders(id);
CREATE INDEX IF NOT EXISTS by_item ON items(id,seq);
CREATE INDEX IF NOT EXISTS by_payment ON payments(id,seq);
CREATE TABLE IF NOT EXISTS results(
 id TEXT PRIMARY KEY, purchased TEXT, status TEXT, expected INTEGER, paid INTEGER,
 delta INTEGER, lines INTEGER, terms INTEGER, parts INTEGER, methods TEXT, reason TEXT, priority INTEGER
);
CREATE INDEX IF NOT EXISTS by_purchase ON results(purchased DESC,id);
CREATE INDEX IF NOT EXISTS by_reason ON results(reason);
CREATE INDEX IF NOT EXISTS by_paid ON results(paid);
CREATE INDEX IF NOT EXISTS by_expected ON results(expected DESC,id);
CREATE INDEX IF NOT EXISTS by_gap ON results(abs(delta) DESC,id) WHERE priority>0;
CREATE INDEX IF NOT EXISTS by_method ON payments(method);
CREATE TABLE IF NOT EXISTS runs(
 number INTEGER PRIMARY KEY, at TEXT, source TEXT REFERENCES imports(digest), rule TEXT,
 fingerprint TEXT, seconds REAL, total INTEGER, matched INTEGER, mismatch INTEGER, exposure INTEGER
);
CREATE TABLE IF NOT EXISTS reviews(
 event INTEGER PRIMARY KEY, id TEXT REFERENCES results(id), run INTEGER REFERENCES runs(number),
 at TEXT, state TEXT, note TEXT
);
CREATE INDEX IF NOT EXISTS history ON reviews(id,event DESC);
CREATE TABLE IF NOT EXISTS indicators(id TEXT PRIMARY KEY, robust REAL, isolation REAL, flag INTEGER, driver TEXT);
CREATE TABLE IF NOT EXISTS experiment(name TEXT PRIMARY KEY, payload TEXT);
"""


@contextmanager
def connect(path=None):
    HOME.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(path or HOME / "outturn.db", timeout=20)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def cents(s):
    if not re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,2})?", s):
        raise ValueError("invalid BRL amount")
    whole, _, fraction = s.partition(".")
    return int(whole) * 100 + int(fraction.ljust(2, "0"))


def key(s):
    if not re.fullmatch("[a-f0-9]{32}", s):
        raise ValueError("invalid reference")
    return s


def count(s, minimum=1):
    if not re.fullmatch("[0-9]{1,5}", s) or int(s) < minimum:
        raise ValueError("invalid sequence or installment count")
    return int(s)


def label(s):
    if not re.fullmatch("[a-z_]{1,32}", s):
        raise ValueError("invalid category")
    return s


def timestamp(s):
    t = datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
    return t.isoformat(timespec="seconds")


SOURCES = {
    "orders": (
        "orders",
        "customer_id order_status order_purchase_timestamp",
        (key, label, timestamp),
    ),
    "items": (
        "order_items",
        "order_item_id product_id seller_id price freight_value",
        (count, key, key, cents, cents),
    ),
    "payments": (
        "order_payments",
        "payment_sequential payment_type payment_installments payment_value",
        (count, label, lambda s: count(s, 0), cents),
    ),
}


def records(stream, table):
    _, cols, convert = SOURCES[table]
    reader = csv.DictReader(stream, strict=True)
    fields = reader.fieldnames or []
    if len(set(fields)) != len(fields) or not {"order_id", *cols.split()} <= set(fields):
        raise ValueError(f"{table}: missing or repeated header")
    for row in reader:
        try:
            if None in row or None in row.values():
                raise ValueError("ragged row")
            yield (
                key(row["order_id"]),
                *(fn(row[col]) for col, fn in zip(cols.split(), convert, strict=True)),
            )
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{table} line {reader.line_num}: {exc}") from exc


def ingest(db, path=ARCHIVE):
    start = time.perf_counter()
    verify(path)
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript(SCHEMA)
    db.execute("BEGIN IMMEDIATE")
    if db.execute("SELECT 1 FROM imports WHERE digest=?", (SHA,)).fetchone():
        return False
    with ZipFile(path) as z:
        for table, (basename, _, types) in SOURCES.items():
            info = z.getinfo(f"olist_{basename}_dataset.csv")
            if info.file_size > 64 * 1024**2:
                raise ValueError("Source too large")
            with TextIOWrapper(z.open(info), encoding="utf-8-sig", newline="") as data:
                marks = ",".join("?" for _ in range(len(types) + 1))
                db.executemany(f"INSERT INTO {table} VALUES({marks})", records(data, table))
            if not db.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone():
                raise ValueError(f"Empty {table}")
    db.execute(
        "INSERT INTO imports VALUES(?,?,?,?, 'BRL')", (SHA, URL, now(), time.perf_counter() - start)
    )
    return True


# Group before joining so split tenders never multiply order lines.
RULES = """
WITH
o AS (SELECT id,min(purchased) purchased,min(status) status,count(*) n,
 count(distinct json_array(customer,status,purchased)) variants FROM orders GROUP BY id),
i AS (SELECT id,seq,min(price+freight) amount,count(*) n,
 count(distinct json_array(product,seller,price,freight)) variants FROM items GROUP BY id,seq),
p AS (SELECT id,seq,min(amount) amount,min(method) method,min(installments) terms,count(*) n,
 count(distinct json_array(method,installments,amount)) variants FROM payments GROUP BY id,seq),
a AS (SELECT id,sum(amount) expected,count(*) lines,max(n) n,max(variants) variants FROM i GROUP BY id),
b AS (SELECT id,sum(amount) paid,max(terms) terms,count(*) parts,group_concat(distinct method) methods,
 max(n) n,max(variants) variants FROM p GROUP BY id),
refs AS (SELECT id FROM orders UNION SELECT id FROM items UNION SELECT id FROM payments),
joined AS (
 SELECT refs.id,purchased,status,expected,paid,lines,terms,parts,methods,
 CASE WHEN o.variants>1 OR a.variants>1 OR b.variants>1 THEN 'Ambiguous'
 WHEN o.n>1 OR a.n>1 OR b.n>1 THEN 'Duplicate'
 WHEN o.n IS NULL THEN 'Missing order'
 WHEN lines IS NULL THEN 'Missing items'
 WHEN parts IS NULL THEN 'Missing payment'
 WHEN paid<>expected THEN 'Amount mismatch'
 ELSE 'Reconciled' END reason
 FROM refs LEFT JOIN o USING(id) LEFT JOIN a USING(id) LEFT JOIN b USING(id))
SELECT id,purchased,status,
 CASE WHEN reason NOT IN ('Ambiguous','Duplicate') THEN expected END,
 CASE WHEN reason NOT IN ('Ambiguous','Duplicate') THEN paid END,
 CASE WHEN reason IN ('Reconciled','Amount mismatch') THEN paid-expected END,
 lines,terms,parts,methods,reason,
 CASE WHEN reason='Reconciled' THEN 0 WHEN reason='Missing items' THEN 1 ELSE 2 END
 FROM joined ORDER BY id
"""


def reconcile(db):
    start = time.perf_counter()
    db.execute("BEGIN IMMEDIATE")
    digest = sha256()
    first = not db.execute("SELECT 1 FROM runs").fetchone()

    def rows():
        for row in db.execute(RULES):
            digest.update(repr(tuple(row)).encode())
            yield row

    if first:
        db.executemany("INSERT INTO results VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", rows())
    else:
        for _ in rows():
            pass
        if digest.hexdigest() != db.execute("SELECT fingerprint FROM runs LIMIT 1").fetchone()[0]:
            raise ValueError(
                "Source or rule drift. Preserve this database and initialize a fresh one."
            )
    db.execute(
        """INSERT INTO runs(at,source,rule,fingerprint,seconds,total,matched,mismatch,exposure)
    SELECT ?,?, 'brl-v1',?,?,count(*),sum(reason='Reconciled'),sum(reason='Amount mismatch'),
    coalesce(sum(abs(delta)),0) FROM results""",
        (now(), SHA, digest.hexdigest(), time.perf_counter() - start),
    )
    return dict(db.execute("SELECT * FROM runs ORDER BY number DESC LIMIT 1").fetchone())


if __name__ == "__main__":
    with connect() as db:
        print("Imported", ingest(db))
    with connect() as db:
        print(reconcile(db))
        print(dict(db.execute("SELECT reason,count(*) FROM results GROUP BY reason")))
        print(dict(db.execute("SELECT * FROM imports").fetchone()))
