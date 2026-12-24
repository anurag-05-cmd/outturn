from io import StringIO

import pytest

from outturn.acquire import ARCHIVE, SHA
from outturn.db import SCHEMA, cents, connect, ingest, reconcile, records


@pytest.mark.parametrize(
    ("value", "expected"), [("0", 0), ("0.01", 1), ("19.9", 1990), ("123.45", 12345)]
)
def test_centavos(value, expected):
    assert cents(value) == expected


@pytest.mark.parametrize("value", ["12.345", "-1", "1e9", "NaN", "", "1,00"])
def test_bad_amounts(value):
    with pytest.raises(ValueError):
        cents(value)


def test_schema():
    with pytest.raises(ValueError, match="header"):
        list(records(StringIO("order_id,amount"), "payments"))
    with pytest.raises(ValueError, match="line 2"):
        list(
            records(
                StringIO(
                    "order_id,payment_sequential,payment_type,payment_installments,payment_value\ninvalid,1,voucher,1,1"
                ),
                "payments",
            )
        )


def test_rules():
    with connect(":memory:") as db:
        db.executescript(SCHEMA)
        db.execute("INSERT INTO imports VALUES(?,'test','',0,'BRL')", (SHA,))
        for i in range(6):
            db.execute("INSERT INTO orders VALUES(?,?,?,?)", (str(i), "test", "test", "test"))
        for i in [0, 1, 2, 3, 4, 6]:
            db.execute("INSERT INTO items VALUES(?,1,'p','s',99,1)", (str(i),))
        db.execute("INSERT INTO items VALUES('0',2,'p','s',5,5)")
        for i, seq, amount in [
            (0, 1, 40),
            (0, 2, 70),
            (1, 1, 101),
            (2, 1, 100),
            (2, 1, 100),
            (3, 1, 100),
            (3, 1, 99),
            (5, 1, 10),
        ]:
            db.execute("INSERT INTO payments VALUES(?,?,'voucher',1,?)", (str(i), seq, amount))
        db.commit()
        first = reconcile(db)
        db.commit()
        assert reconcile(db)["fingerprint"] == first["fingerprint"]
        rows = db.execute("SELECT * FROM results ORDER BY id").fetchall()
        assert [r["reason"] for r in rows] == [
            "Reconciled",
            "Amount mismatch",
            "Duplicate",
            "Ambiguous",
            "Missing payment",
            "Missing items",
            "Missing order",
        ]
        assert rows[0]["paid"] == 110 and rows[1]["delta"] == 1
        assert all(r["delta"] is None for r in rows[2:])


@pytest.mark.skipif(not ARCHIVE.exists(), reason="requires Kaggle download")
def test_import(tmp_path):
    path = tmp_path / "copy.db"
    with connect(path) as db:
        assert ingest(db)
    with connect(path) as db:
        assert not ingest(db)
        assert db.execute("SELECT count(*) FROM orders").fetchone()[0] == 99441
