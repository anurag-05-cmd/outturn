import { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  Database,
  History,
  Play,
  Search,
  SlidersHorizontal,
  Layers3,
  CircleCheck,
  CircleAlert,
  Scale,
  ChartNoAxesCombined,
  ScanSearch,
  Columns2,
  CreditCard,
  Barcode,
  Ticket,
  LoaderCircle,
  Check,
  RotateCcw,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";
import {
  api,
  date,
  fmt,
  human,
  message,
  money,
  pct,
  short,
  type Order,
  type Overview,
} from "./core";
import { Investigation } from "./Investigation";
import { Evaluation } from "./Evaluation";

import { Modal, Result } from "./shared";
function Method({ row }: { row: Order }) {
  const first = row.methods?.split(",")[0];
  const Icon =
    first === "boleto" ? Barcode : first === "voucher" ? Ticket : CreditCard;
  return first ? (
    <span className="method" title={row.methods}>
      <Icon />
      {human(first)}
      {row.methods.split(",").length > 1
        ? " +" + (row.methods.split(",").length - 1)
        : ""}
    </span>
  ) : (
    <>—</>
  );
}
export function Ledger({
  info,
  queue,
  open,
  revision,
}: {
  info: Overview;
  queue: boolean;
  open: (id: string) => void;
  revision: number;
}) {
  const run = info.runs[0];
  const [q, setQ] = useState(""),
    [term, setTerm] = useState(""),
    [scope, setScope] = useState(queue ? "exceptions" : "all"),
    [filters, setFilters] = useState(false);
  const [method, setMethod] = useState(""),
    [reason, setReason] = useState(""),
    [state, setState] = useState("");
  const [sort, setSort] = useState(queue ? "gap" : "expected"),
    [direction, setDir] = useState("desc"),
    [page, setPage] = useState(1);
  const [result, setResult] = useState<{ rows: Order[]; count: number }>(),
    [err, setErr] = useState(""),
    [loading, setLoading] = useState(true),
    [retry, setRetry] = useState(0);
  const search = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (q === term) return;
    const t = setTimeout(() => {
      setTerm(q);
      setPage(1);
    }, 220);
    return () => clearTimeout(t);
  }, [q, term]);
  useEffect(() => {
    function focus(e: KeyboardEvent) {
      if (
        e.key === "/" &&
        search.current?.offsetParent &&
        !document.querySelector("dialog[open]") &&
        document.activeElement !== search.current
      ) {
        e.preventDefault();
        search.current?.focus();
      }
    }
    window.addEventListener("keydown", focus);
    return () => window.removeEventListener("keydown", focus);
  }, []);
  useEffect(() => {
    let active = true;
    setLoading(true);
    setErr("");
    api<{ rows: Order[]; count: number }>(
      "records?" +
        new URLSearchParams({
          q: term,
          scope,
          reason,
          method,
          state,
          sort,
          direction,
          page: String(page),
        }),
    )
      .then((data) => {
        if (active) setResult(data);
      })
      .catch((e) => {
        if (active) setErr(message(e));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [
    term,
    scope,
    reason,
    method,
    state,
    sort,
    direction,
    page,
    revision,
    retry,
  ]);
  const count = result?.count ?? 0;
  const pages = Math.ceil(count / 20);
  const tabs = queue
    ? [
        ["", "All exceptions"],
        ["Open", "Open"],
        ["In review", "In review"],
        ["Resolved", "Resolved"],
      ]
    : [
        ["all", "All orders"],
        ["matched", "Reconciled"],
        ["exceptions", "Exceptions"],
        ["unusual", "Outliers"],
      ];
  const columns = [
    ["order", "Order ID"],
    ["date", "Purchase date"],
    ["", "Payment method"],
    ["expected", "Order total"],
    ["paid", "Paid"],
    ["delta", "Difference"],
    ["reason", queue ? "Exception" : "Result"],
    ...(queue
      ? [
          ["priority", "Priority"],
          ["", "Status"],
        ]
      : []),
  ];
  function reset() {
    setQ("");
    setTerm("");
    setMethod("");
    setReason("");
    setState("");
    setScope(queue ? "exceptions" : "all");
    setPage(1);
  }
  return (
    <>
      {!queue && (
        <section className="metrics" aria-label="Run summary">
          <div>
            <span>
              <Layers3 />
              Total orders
            </span>
            <strong>{fmt(run.total)}</strong>
          </div>
          <div>
            <span>
              <CircleCheck className="green" />
              Reconciled
            </span>
            <strong>
              {fmt(run.matched)}{" "}
              <small className="green">{pct(run.matched / run.total)}</small>
            </strong>
          </div>
          <div>
            <span>
              <CircleAlert className="amber" />
              Exceptions
            </span>
            <strong>
              {fmt(run.total - run.matched)}{" "}
              <small>{pct(1 - run.matched / run.total)}</small>
            </strong>
          </div>
          <div title="Sum of absolute differences for orders with both totals">
            <span>
              <Scale />
              Absolute difference
            </span>
            <strong>{money(run.exposure)}</strong>
          </div>
        </section>
      )}
      <section className="ledger">
        <div className="tools">
          <div className="tabs">
            {tabs.map(([id, name]) => (
              <button
                key={id}
                aria-pressed={(queue ? state : scope) === id}
                onClick={() => {
                  if (queue) setState(id);
                  else setScope(id);
                  setReason("");
                  setPage(1);
                }}
              >
                {name}
              </button>
            ))}
          </div>
          <div className="actions">
            <label className="query">
              <Search />
              <input
                aria-label="Search order ID"
                type="search"
                maxLength={64}
                placeholder="Search order ID"
                ref={search}
                value={q}
                onChange={(e) => setQ(e.target.value)}
              />
              {!q && <kbd>/</kbd>}
            </label>
            <button
              aria-expanded={filters}
              onClick={() => setFilters(!filters)}
            >
              <SlidersHorizontal />
              Filters
              {(method || reason) &&
                " · " + (Number(!!method) + Number(!!reason))}
            </button>
          </div>
        </div>
        {filters && (
          <div className="filters">
            <label>
              Payment method
              <select
                value={method}
                onChange={(e) => {
                  setMethod(e.target.value);
                  setPage(1);
                }}
              >
                <option value="">All methods</option>
                {info.methods.map((m) => (
                  <option key={m.method} value={m.method}>
                    {human(m.method)}
                  </option>
                ))}
              </select>
            </label>
            {scope !== "matched" && (
              <label>
                Result
                <select
                  value={reason}
                  onChange={(e) => {
                    setReason(e.target.value);
                    setPage(1);
                  }}
                >
                  <option value="">All results</option>
                  {info.counts
                    .filter(
                      (x) =>
                        scope !== "exceptions" || x.reason !== "Reconciled",
                    )
                    .map((x) => (
                      <option key={x.reason}>{x.reason}</option>
                    ))}
                </select>
              </label>
            )}
            <button className="plain" onClick={reset}>
              <RotateCcw />
              Reset
            </button>
          </div>
        )}
        {scope === "unusual" && (
          <p className="hint">
            Highest 1% by Isolation Forest score among orders with both totals.
            Flags indicate unusual patterns only.
          </p>
        )}
        <div className="scroll" aria-busy={loading}>
          <table>
            <thead>
              <tr>
                {columns.map(([key, name], i) => (
                  <th
                    key={name}
                    className={i >= 3 && i <= 5 ? "num" : ""}
                    aria-sort={
                      key === sort
                        ? direction === "desc"
                          ? "descending"
                          : "ascending"
                        : undefined
                    }
                  >
                    {key ? (
                      <button
                        onClick={() => {
                          setSort(key);
                          setDir(
                            key === sort && direction === "desc"
                              ? "asc"
                              : "desc",
                          );
                          setPage(1);
                        }}
                      >
                        {name}
                        {sort === key ? (
                          direction === "desc" ? (
                            <ArrowDown />
                          ) : (
                            <ArrowUp />
                          )
                        ) : (
                          <ArrowUpDown />
                        )}
                      </button>
                    ) : (
                      name
                    )}
                  </th>
                ))}
                <th aria-label="Inspect" />
              </tr>
            </thead>
            <tbody>
              {!err &&
                result?.rows.map((row) => (
                  <tr key={row.id} onClick={() => open(row.id)}>
                    <td>
                      <button
                        title={row.id}
                        className="ref"
                        aria-label={"Investigate " + row.id}
                      >
                        {short(row.id)}
                      </button>
                    </td>
                    <td>{date(row.purchased)}</td>
                    <td>
                      <Method row={row} />
                    </td>
                    <td className="num">{money(row.expected)}</td>
                    <td className="num">{money(row.paid)}</td>
                    <td className={"num " + (row.delta ? "red" : "muted")}>
                      {money(row.delta, true)}
                    </td>
                    <td>
                      <Result reason={row.reason} />
                    </td>
                    {queue && (
                      <>
                        <td>{row.priority === 2 ? "High" : "Normal"}</td>
                        <td>{row.state}</td>
                      </>
                    )}
                    <td>
                      <ChevronRight />
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        {loading && !result ? (
          <div className="blank">Loading orders…</div>
        ) : err ? (
          <div role="alert" className="blank">
            {err}
            <button onClick={() => setRetry(retry + 1)}>Retry</button>
          </div>
        ) : !count ? (
          <div className="blank">
            No orders match these filters.
            <button onClick={reset}>Clear filters</button>
          </div>
        ) : (
          <footer>
            <span aria-live="polite">
              {loading
                ? "Updating…"
                : fmt((page - 1) * 20 + 1) +
                  "–" +
                  fmt(Math.min(count, page * 20)) +
                  " of " +
                  fmt(count) +
                  " orders"}
            </span>
            <div className="actions">
              <button
                disabled={page <= 1}
                aria-label="Previous page"
                onClick={() => setPage(page - 1)}
              >
                <ChevronLeft />
              </button>
              Page {fmt(page)} of {fmt(pages)}
              <button
                aria-label="Next page"
                disabled={page >= pages}
                onClick={() => setPage(page + 1)}
              >
                <ChevronRight />
              </button>
            </div>
          </footer>
        )}
      </section>
    </>
  );
}

const nav = [
  ["Reconciliation", Columns2],
  ["Exceptions", CircleAlert],
  ["Investigation", ScanSearch],
  ["Model evaluation", ChartNoAxesCombined],
] as const;
function App() {
  const [hash, setHash] = useState(location.hash),
    [info, setInfo] = useState<Overview>(),
    [dialog, setDialog] = useState(""),
    [pending, setPending] = useState(""),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [revision, setRevision] = useState(0);
  const [index, ref] = hash.slice(1).split("/");
  const page = [1, 2, 3].includes(Number(index)) ? Number(index) : 0;
  const [selected, setSelected] = useState(
    ref || sessionStorage.getItem("case") || "",
  );
  const [back, setBack] = useState("0");
  function refresh() {
    setError("");
    api<Overview>("overview")
      .then(setInfo)
      .catch((e) => setError(message(e)));
  }
  useEffect(() => {
    refresh();
    function change() {
      setHash(location.hash);
      window.scrollTo(0, 0);
    }
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  useEffect(() => {
    if (!notice) return;
    const t = setTimeout(() => setNotice(""), 5000);
    return () => clearTimeout(t);
  }, [notice]);
  function open(id: string) {
    if (page !== 2) setBack(String(page));
    sessionStorage.setItem("case", id);
    setSelected(id);
    location.hash = "2/" + id;
  }
  async function execute(action: string) {
    setPending(action);
    setDialog("");
    setError("");
    try {
      await api(action, {});
      refresh();
      setRevision((x) => x + 1);
      setNotice(
        action === "runs"
          ? "Reconciliation complete. Results verified against the original run."
          : "Archive verified. This dataset is already imported.",
      );
    } catch (e) {
      setError(message(e));
    } finally {
      setPending("");
    }
  }
  const run = info?.runs[0];
  return (
    <>
      <div className="top">
        <div className="wrap bar">
          <a className="brand" href="#0">
            <img alt="Outturn" src="/outturn.png" />
          </a>
          <nav>
            {nav.map(([name, Icon], i) => (
              <a
                aria-label={name}
                aria-current={page === i ? "page" : undefined}
                href={"#" + i + (i === 2 && selected ? "/" + selected : "")}
                key={name}
              >
                <Icon />
                <span>{name}</span>
              </a>
            ))}
          </nav>
          <button
            className="plain dataset"
            disabled={!info}
            onClick={() => setDialog("Data source")}
          >
            <Database />
            Olist Brazil
            <ChevronDown />
          </button>
        </div>
      </div>
      <main className="wrap">
        {error && (
          <div role="alert" className="error">
            {error}
            <button onClick={refresh}>Reload</button>
          </div>
        )}
        {notice && (
          <div role="status" className="notice">
            <Check />
            {notice}
          </div>
        )}
        {!info || !run ? (
          !error && <div className="blank">Loading reconciliation…</div>
        ) : (
          <>
            <header className="page">
              <div>
                <h1>{nav[page][0]}</h1>
                <p>
                  {page === 0
                    ? "Run #" +
                      run.number +
                      "  ·  " +
                      date(run.at, true) +
                      "  ·  BRL"
                    : page === 1
                      ? fmt(run.total - run.matched) +
                        " exceptions  ·  " +
                        fmt(run.mismatch) +
                        " amount mismatches  ·  " +
                        fmt(run.total - run.matched - run.mismatch) +
                        " incomplete records"
                      : page === 2
                        ? "Order and payment evidence"
                        : "Identifier-withheld matching experiment"}
                </p>
              </div>
              <div className="actions">
                {page === 0 && (
                  <>
                    <button onClick={() => setDialog("Run history")}>
                      <History />
                      Run history
                    </button>
                    <button
                      className="primary"
                      disabled={!!pending}
                      onClick={() => execute("runs")}
                    >
                      {pending ? <LoaderCircle className="spin" /> : <Play />}
                      {pending ? "Processing…" : "Run reconciliation"}
                    </button>
                  </>
                )}
                {page === 2 && (
                  <a className="button" href={"#" + back}>
                    Back to{" "}
                    {back === "1"
                      ? "exceptions"
                      : back === "3"
                        ? "evaluation"
                        : "reconciliation"}
                    <ArrowRight />
                  </a>
                )}
              </div>
            </header>
            {[0, 1].map((i) => (
              <div key={i} hidden={page !== i}>
                {(page === i || (page === 2 && Number(back) === i)) && (
                  <Ledger
                    info={info}
                    queue={i === 1}
                    open={open}
                    revision={revision}
                  />
                )}
              </div>
            ))}
            {page === 2 && (
              <Investigation
                key={ref || selected}
                id={ref || selected}
                open={open}
                cloud={info.cloud}
                changed={() => setRevision((r) => r + 1)}
              />
            )}
            {page === 3 && <Evaluation open={open} />}
            {dialog && (
              <Modal title={dialog} close={() => setDialog("")}>
                {dialog === "Data source" ? (
                  <>
                    <h3>Brazilian E-Commerce Public Dataset by Olist</h3>
                    <p>Local import · BRL · CC BY-NC-SA 4.0</p>
                    <dl>
                      <dt>Orders</dt>
                      <dd>{fmt(run.total)}</dd>
                      <dt>Order items</dt>
                      <dd>{fmt(info.lines)}</dd>
                      <dt>Payment rows</dt>
                      <dd>{fmt(info.methods.reduce((n, m) => n + m.n, 0))}</dd>
                      <dt>Imported</dt>
                      <dd>{date(info.source.imported, true)}</dd>
                    </dl>
                    <p>Archive SHA-256</p>
                    <code>{info.source.digest}</code>
                    <p>
                      Re-import checks the pinned local archive and skips
                      duplicate rows.
                    </p>
                    <button
                      disabled={!!pending}
                      onClick={() => execute("import")}
                    >
                      Verify and re-import
                    </button>
                  </>
                ) : (
                  <>
                    <p>
                      Up to 50 recent runs on the same Olist archive. Identical
                      results share a fingerprint.
                    </p>
                    {info.runs.map((r) => (
                      <div className="run" key={r.number}>
                        <b>#{r.number}</b>
                        <span>{date(r.at, true)}</span>
                        <span>{fmt(r.matched)} matched</span>
                        <span>{r.seconds.toFixed(2)} s</span>
                        <code title={r.fingerprint}>
                          {r.fingerprint.slice(0, 8)}
                        </code>
                      </div>
                    ))}
                  </>
                )}
              </Modal>
            )}
          </>
        )}
      </main>
    </>
  );
}
const root = document.getElementById("root");
if (root) createRoot(root).render(<App />);
