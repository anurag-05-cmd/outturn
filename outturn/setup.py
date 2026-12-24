"""Initialize exactly once. An interrupted setup can resume at a phase boundary."""

from .acquire import acquire
from .db import connect, ingest, reconcile


def initialize():
    acquire()
    with connect() as db:
        if ingest(db):
            print("Validated Olist import")
    with connect() as db:
        if not db.execute("SELECT 1 FROM runs").fetchone():
            print(reconcile(db))
    with connect() as db:
        if not db.execute("SELECT 1 FROM experiment WHERE name='report'").fetchone():
            from .train import train

            print("Training and evaluating")
            report = train(db)
            print("Experiment completed in", report["seconds"], "seconds")


if __name__ == "__main__":
    initialize()
