"""Median warm end-to-end request times, in process. No running server required."""

from statistics import median
from time import perf_counter

from fastapi.testclient import TestClient

from .api import app


def profile():
    with TestClient(app) as client:
        for path in [
            "overview",
            "records?sort=expected",
            "records?scope=exceptions&sort=gap",
            "records?q=abf",
            "records?sort=date&page=4500",
            "records?state=Open",
            "records?scope=unusual",
        ]:
            times = []
            for _ in range(6):
                start = perf_counter()
                response = client.get("/api/" + path)
                response.raise_for_status()
                times.append(1000 * (perf_counter() - start))
            print(path, round(median(times[1:]), 2), "ms")


if __name__ == "__main__":
    profile()
