"""Loopback-only application. Mutations require same-origin custom headers."""

import json
import os
from typing import Literal

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .acquire import ROOT
from .cloud import choose
from .db import connect, ingest, now, reconcile
from .evidence import candidates, summary
from .retrieval import benchmark, search

load_dotenv(ROOT / ".env")
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method != "GET":
        length = request.headers.get("content-length", "")
        if (
            not length.isdigit()
            or len(length) > 5
            or int(length) > 4096
            or "transfer-encoding" in request.headers
        ):
            return JSONResponse({"detail": "Body exceeds limit"}, 413)
        if request.headers.get("x-outturn") != "local" or request.headers.get(
            "origin", str(request.base_url).rstrip("/")
        ) != str(request.base_url).rstrip("/"):
            return JSONResponse({"detail": "Use the local workspace"}, 403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
    )
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response


def allrows(db, sql, args=()):
    return [dict(row) for row in db.execute(sql, args)]


def one(db, sql, args=()):
    row = db.execute(sql, args).fetchone()
    if not row:
        raise HTTPException(404, "Record unavailable")
    return dict(row)


def experiment(db, name):
    return json.loads(one(db, "SELECT payload FROM experiment WHERE name=?", (name,))["payload"])


@app.get("/api/overview")
def overview():
    with connect() as db:
        source = one(db, "SELECT * FROM imports")
        return dict(
            source=source,
            runs=allrows(db, "SELECT * FROM runs ORDER BY number DESC LIMIT 50"),
            counts=allrows(
                db, "SELECT reason,count(*) n FROM results GROUP BY reason ORDER BY n DESC"
            ),
            methods=allrows(
                db, "SELECT method,count(*) n FROM payments GROUP BY method ORDER BY n DESC"
            ),
            lines=one(db, "SELECT count(*) n FROM items")["n"],
            cloud=bool(os.getenv("GEMINI_API_KEY") and os.getenv("GEMINI_MODEL")),
        )


@app.post("/api/import")
def check_archive():
    with connect() as db:
        try:
            return {"imported": ingest(db)}
        except (OSError, ValueError) as exc:
            raise HTTPException(400, "Check the local Kaggle ZIP and run setup.") from exc


@app.post("/api/runs")
def run():
    with connect() as db:
        try:
            return reconcile(db)
        except ValueError as exc:
            raise HTTPException(409, "Source or rule changed. Check the original import.") from exc


@app.get("/api/evaluation")
def evaluation():
    with connect() as db:
        return dict(**experiment(db, "report"), retrieval_test=benchmark())


JOIN = """ FROM results r
 LEFT JOIN reviews h ON h.event=(SELECT max(event) FROM reviews WHERE id=r.id) """
SORT = {
    "date": "r.purchased",
    "order": "r.id",
    "expected": "r.expected",
    "paid": "r.paid",
    "delta": "r.delta",
    "reason": "r.reason",
    "priority": "r.priority",
    "gap": "abs(r.delta)",
}


@app.get("/api/records")
def records(
    q: str = Query("", max_length=64),
    scope: Literal["all", "matched", "exceptions", "unusual"] = "all",
    reason: str = Query("", max_length=32),
    method: str = Query("", max_length=32),
    state: Literal["", "Open", "In review", "Resolved"] = "",
    sort: str = "date",
    direction: Literal["asc", "desc"] = "desc",
    page: int = Query(1, ge=1, le=100000),
    size: int = Query(20, ge=1, le=100),
):
    if sort not in SORT:
        raise HTTPException(400, "Unknown column")
    tests = []
    args = []
    if scope == "matched":
        tests.append("r.priority=0")
    if scope == "exceptions":
        tests.append("r.priority>0")
    if scope == "unusual":
        tests.append("r.id IN (SELECT id FROM indicators WHERE flag=1)")
    for value, expr in [
        (q.strip().lower(), "instr(r.id,?)>0"),
        (reason, "r.reason=?"),
        (method, "instr(','||r.methods||',',','||?||',')>0"),
        (state, "coalesce(h.state,'Open')=? AND r.priority>0"),
    ]:
        if value:
            tests.append(expr)
            args.append(value)
    where = (" WHERE " + " AND ".join(tests)) if tests else ""
    with connect() as db:
        db.execute("BEGIN")
        count = db.execute(
            "SELECT count(*)" + (JOIN if state else " FROM results r ") + where, args
        ).fetchone()[0]
        rows = allrows(
            db,
            "SELECT r.*,coalesce(h.state,'Open') state"
            + JOIN
            + where
            + f" ORDER BY {SORT[sort]} {direction} NULLS LAST,r.id LIMIT ? OFFSET ?",
            [*args, size, size * (page - 1)],
        )
        return dict(rows=rows, count=count)


def record(db, ref):
    return one(db, "SELECT * FROM results WHERE id=?", (ref,))


def history(db, ref):
    return allrows(db, "SELECT * FROM reviews WHERE id=? ORDER BY event DESC", (ref,))


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
    state: Literal["In review", "Resolved", "Open"]
    note: str = Field(min_length=3, max_length=500)
    confirmed: bool
    version: int = Field(ge=0)


@app.post("/api/records/{ref}/review")
def review(ref: str, decision: Review):
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if not record(db, ref)["priority"] or not decision.confirmed:
            raise HTTPException(400, "Confirm an exception decision first")
        events = history(db, ref)
        latest = events[0] if events else {"event": 0, "state": "Open"}
        if latest["event"] != decision.version or latest["state"] == decision.state:
            raise HTTPException(409, "Decision has changed. Refresh this investigation.")
        db.execute(
            """INSERT INTO reviews(id,run,at,state,note)
        VALUES(?,(SELECT max(number) FROM runs),?,?,?)""",
            (ref, now(), decision.state, decision.note),
        )
        return history(db, ref)


@app.get("/api/records/{ref}")
def detail(ref: str):
    with connect() as db:
        db.execute("BEGIN")
        result = dict(
            record=record(db, ref),
            history=history(db, ref),
            items=allrows(db, "SELECT * FROM items WHERE id=? ORDER BY seq", (ref,)),
            payments=allrows(db, "SELECT * FROM payments WHERE id=? ORDER BY seq", (ref,)),
            anomaly=next(iter(allrows(db, "SELECT * FROM indicators WHERE id=?", (ref,))), None),
        )

        result["candidates"] = candidates(db, result["record"]["expected"])
        return dict(**result, **summary(result))


@app.get("/api/search")
def documentation(q: str = Query(min_length=1, max_length=100)):
    return search(q)


@app.post("/api/records/{ref}/assist")
def assist(ref: str):
    case = detail(ref)
    try:
        return choose(case)
    except (KeyError, ValueError, IndexError, TypeError, httpx.HTTPError) as exc:
        raise HTTPException(503, "No verified cloud summary. Use the local evidence.") from exc


dist = ROOT / "web" / "dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True))
