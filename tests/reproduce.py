"""Rerun the real experiment, detecting score drift. No edits to the live store."""

import json
import os
import tempfile
from pathlib import Path
from time import perf_counter


def peak_mib():
    if os.name == "nt":
        import ctypes as c

        # PROCESS_MEMORY_COUNTERS starts with two DWORDs and PeakWorkingSetSize.
        buf = (c.c_size_t * 12)()
        handle = c.c_void_p(-1)
        if not c.windll.psapi.GetProcessMemoryInfo(handle, c.byref(buf), c.sizeof(buf)):
            raise OSError("Cannot query working set")
        return buf[1] / 1024**2
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def stable(report):
    return (
        [{k: v for k, v in row.items() if k != "ms"} for row in report["models"]],
        report["anomaly"],
        report["splits"],
        report["retrieval"],
    )


if __name__ == "__main__":
    root = Path(".local").resolve()
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        os.environ["OUTTURN_HOME"] = tmp
        from outturn.acquire import ARCHIVE
        from outturn.db import connect, ingest, reconcile
        from outturn.train import train

        ARCHIVE.hardlink_to(root / "olist.zip")
        with connect(root / "outturn.db") as original:
            baseline = json.loads(
                original.execute("SELECT payload FROM experiment WHERE name='report'").fetchone()[0]
            )
            fingerprint = original.execute("SELECT fingerprint FROM runs LIMIT 1").fetchone()[0]
        start = perf_counter()
        with connect() as db:
            ingest(db)
        print("Import", perf_counter() - start)
        start = perf_counter()
        with connect() as db:
            current = reconcile(db)
            assert current["fingerprint"] == fingerprint
        print("Rules", perf_counter() - start)
        with connect() as db:
            result = train(db)
            assert stable(result) == stable(baseline)
        print("Training", result["seconds"], "Peak process MiB", peak_mib())
        print("Identical fingerprint, metrics, thresholds, split sizes and anomaly summaries")
        print("Blocking", result["block_ms"], "Scoring", [m["ms"] for m in result["models"]])
        print(
            "Validation",
            [
                (row["threshold"], round(row["precision"], 5), round(row["coverage"], 5))
                for row in result["models"][1]["curve"]
            ],
        )
