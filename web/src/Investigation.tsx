import { useState, useEffect } from "react";
import { ExternalLink, Copy, Search, ArrowRight, Check } from "lucide-react";
import {
  api,
  date,
  human,
  message,
  money,
  short,
  type Detail,
  type Doc,
  type Order,
} from "./core";
import { Modal, Result } from "./shared";

function References({ docs }: { docs: Doc[] }) {
  const [found, setFound] = useState<Doc[]>(),
    [query, setQuery] = useState(""),
    [err, setErr] = useState("");
  return (
    <section>
      <h2>Reference library</h2>
      <p>
        Processor guidance is context only. Olist merchant policies are unknown.
      </p>
      <form
        className="actions"
        onSubmit={async (e) => {
          e.preventDefault();
          setErr("");
          try {
            setFound(await api<Doc[]>("search?q=" + encodeURIComponent(query)));
          } catch (e) {
            setErr(message(e));
          }
        }}
      >
        <input
          required
          maxLength={100}
          aria-label="Search documentation"
          placeholder="Search documentation"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            setFound(undefined);
          }}
        />
        <button aria-label="Search sources">
          <Search />
        </button>
      </form>
      {err && <p role="alert">{err}</p>}
      {found?.length === 0 && <p>No matching passages.</p>}
      {(found ?? docs).map((d) => (
        <div key={d.key} className="doc">
          <a href={d.url} target="_blank" rel="noreferrer">
            {d.title} <ExternalLink />
          </a>
          <blockquote>“{d.quote}”</blockquote>
          <p>{d.note}</p>
          <small>
            BM25 {d.score.toFixed(2)} · Retrieved {d.accessed}
          </small>
        </div>
      ))}
    </section>
  );
}
export function Investigation({
  id,
  open,
  cloud,
  changed,
}: {
  id: string;
  open: (id: string) => void;
  cloud: boolean;
  changed: () => void;
}) {
  const [data, set] = useState<Detail>(),
    [err, error] = useState(""),
    [choice, choose] = useState(""),
    [note, edit] = useState(""),
    [busy, wait] = useState(false),
    [copied, copy] = useState(false),
    [suggest, setSuggest] = useState<string>("");
  const [remote, assist] = useState<{
    summary?: string;
    citation?: string;
    abstained?: boolean;
  }>();
  const url = "records/" + encodeURIComponent(id);
  useEffect(() => {
    let active = true;
    if (id)
      api<Detail>(url)
        .then((d) => {
          if (active) set(d);
        })
        .catch((e) => error(message(e)));
    else
      api<{ rows: Order[] }>("records?scope=exceptions&sort=gap&size=1")
        .then((d) => setSuggest(d.rows[0]?.id))
        .catch((e) => error(message(e)));
    return () => {
      active = false;
    };
  }, [id, url]);
  if (!id)
    return (
      <section className="blank">
        {err ||
          "Choose an order in the ledger or start with the largest difference."}
        {suggest && (
          <button className="primary" onClick={() => open(suggest)}>
            Investigate {short(suggest)}
            <ArrowRight />
          </button>
        )}
        <a href="#1">View exception queue</a>
      </section>
    );
  if (!data) return <div className="blank">{err || "Loading evidence…"}</div>;
  const {
    record: r,
    history,
    items,
    payments,
    facts,
    anomaly,
    candidates,
  } = data;
  const state = history[0]?.state ?? "Open";
  async function save() {
    if (!data) return;
    wait(true);
    error("");
    try {
      const history = await api<Detail["history"]>(url + "/review", {
        note,
        state: choice,
        confirmed: true,
        version: data.history[0]?.event ?? 0,
      });
      set({ ...data, history });
      edit("");
      choose("");
      changed();
    } catch (e) {
      error(message(e));
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <div className="casehead">
        <strong>Order</strong>
        <code>{r.id}</code>
        <button
          className="plain"
          aria-label="Copy reference"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(r.id);
              copy(true);
              setTimeout(() => copy(false), 1800);
            } catch {
              error("Select and copy the order ID manually.");
            }
          }}
        >
          {copied ? <Check /> : <Copy />}
        </button>
        <Result reason={r.reason} />
        <span>
          {date(r.purchased, true)} · {human(r.status)}
        </span>
      </div>
      {err && (
        <p className="error" role="alert">
          {err}
        </p>
      )}
      <div className="split">
        <div className="stack">
          <section>
            <h2>Amount comparison</h2>
            <div className="equation">
              <div>
                Payments<b>{money(r.paid)}</b>
              </div>
              −
              <div>
                Items + freight<b>{money(r.expected)}</b>
              </div>
              =
              <div>
                Difference
                <b className={r.delta ? "red" : ""}>{money(r.delta, true)}</b>
              </div>
            </div>
            <h3>Order items ({items.length})</h3>
            {items.length ? (
              <div className="scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Line</th>
                      <th>Product</th>
                      <th>Seller</th>
                      <th className="num">Price</th>
                      <th className="num">Freight</th>
                    </tr>
                  </thead>
                  <tbody>
                    {items.map((i, n) => (
                      <tr key={n}>
                        <td>{i.seq}</td>
                        <td title={i.product}>
                          <code>{short(i.product)}</code>
                        </td>
                        <td title={i.seller}>
                          <code>{short(i.seller)}</code>
                        </td>
                        <td className="num">{money(i.price)}</td>
                        <td className="num">{money(i.freight)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p>No associated item rows.</p>
            )}
            <h3>Payments ({payments.length})</h3>
            {payments.length ? (
              <div className="scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Sequence</th>
                      <th>Method</th>
                      <th>Installments</th>
                      <th className="num">Amount</th>
                    </tr>
                  </thead>
                  <tbody>
                    {payments.map((p, n) => (
                      <tr key={n}>
                        <td>{p.seq}</td>
                        <td>{human(p.method)}</td>
                        <td>{p.installments}</td>
                        <td className="num">{money(p.amount)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p>No associated payment rows.</p>
            )}
          </section>
          <section>
            <h2>Matching candidates</h2>
            <p>
              Logistic ranking with identifiers withheld. Scores are
              uncalibrated. These payments already have source links and cannot
              be reassigned.
            </p>
            {candidates.length ? (
              <>
                <p>
                  {facts.tie ||
                    (candidates[0].score < 0.1
                      ? "Weak evidence. Verify the source identifier before relying on any candidate."
                      : "Check the source identifier before relying on any candidate.")}
                </p>
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Linked order</th>
                        <th className="num">Payment</th>
                        <th className="num">Gap</th>
                        <th className="num">Same total</th>
                        <th className="num">Score</th>
                      </tr>
                    </thead>
                    <tbody>
                      {candidates.map((c) => (
                        <tr key={c.id}>
                          <td>
                            {c.id === id ? (
                              "This order"
                            ) : (
                              <button
                                className="ref"
                                title={c.id}
                                onClick={() => open(c.id)}
                              >
                                {short(c.id)}
                              </button>
                            )}
                          </td>
                          <td className="num">{money(c.paid)}</td>
                          <td className="num">
                            {money(c.paid - r.expected!, true)}
                          </td>
                          <td className="num">{c.multiplicity}</td>
                          <td className="num">
                            {c.score < 0.0001
                              ? c.score.toExponential(2)
                              : c.score.toFixed(4)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            ) : (
              <p>No reliable order value for candidate retrieval.</p>
            )}
          </section>
          <section>
            <h2>Statistical indicators</h2>
            {anomaly ? (
              <>
                <dl>
                  <dt>Isolation score</dt>
                  <dd>
                    {anomaly.isolation.toFixed(4)} ·{" "}
                    {anomaly.flag ? "Flagged" : "Below cutoff"}
                  </dd>
                  <dt>Largest robust deviation</dt>
                  <dd>
                    {anomaly.driver} · {anomaly.robust.toFixed(2)}
                  </dd>
                </dl>
                <p>
                  Deviation is a separate statistical comparison. Neither
                  measure establishes fraud.
                </p>
              </>
            ) : (
              <p>Both totals are required for scoring.</p>
            )}
          </section>
        </div>
        <aside className="stack">
          <section>
            <h2>Investigation summary</h2>
            <small>Local rules · Item and payment rows</small>
            <p>
              {facts.amount} {facts.signal}
            </p>
            <strong>{facts.action}</strong>
            {data.docs[0] && (
              <p>
                Related guidance ·{" "}
                <a href={data.docs[0].url} target="_blank" rel="noreferrer">
                  {data.docs[0].title}
                </a>
                <br />
                {data.docs[0].note}
              </p>
            )}
            {cloud && (
              <>
                <p>
                  Send anonymised calculation facts and reference keys to Gemini
                  for a cited selection.
                </p>
                <button
                  disabled={busy}
                  onClick={async () => {
                    wait(true);
                    error("");
                    try {
                      assist(await api(url + "/assist", {}));
                    } catch (e) {
                      error(message(e));
                    } finally {
                      wait(false);
                    }
                  }}
                >
                  Request Gemini summary
                </button>
              </>
            )}
            {remote && (
              <p>
                Gemini · {remote.abstained ? "Abstained" : remote.summary}{" "}
                {remote.citation && (
                  <a href={data.docs[0].url} target="_blank" rel="noreferrer">
                    {data.docs[0].title}
                  </a>
                )}
              </p>
            )}
          </section>
          {!!r.priority && (
            <section>
              <header>
                <h2>Analyst review</h2>
                <b>{state}</b>
              </header>
              <p>
                Record a decision without changing the original financial
                records.
              </p>
              <div className="actions">
                {state !== "Resolved" ? (
                  <>
                    {state === "Open" && (
                      <button onClick={() => choose("In review")}>
                        Start review
                      </button>
                    )}
                    <button
                      className="primary"
                      onClick={() => choose("Resolved")}
                    >
                      Resolve exception
                    </button>
                  </>
                ) : (
                  <button onClick={() => choose("Open")}>
                    Reopen exception
                  </button>
                )}
              </div>
              <h3>Decision history</h3>
              {!history.length && <p>No decisions yet.</p>}
              {history.map((h) => (
                <div key={h.event} className="doc">
                  <b>{h.state}</b>
                  <p>{h.note}</p>
                  <small>
                    {date(h.at, true)} · Run #{h.run}
                  </small>
                </div>
              ))}
            </section>
          )}
          <References docs={data.docs} />
        </aside>
      </div>
      {choice && (
        <Modal title="Confirm decision" close={() => choose("")}>
          <p>
            Change {short(id)} from {state} to {choice}. This note stays in the
            local history.
          </p>
          <label>
            Review note
            <textarea
              autoFocus
              maxLength={500}
              value={note}
              onChange={(e) => edit(e.target.value)}
            />
          </label>
          {err && <p role="alert">{err}</p>}
          <div className="actions">
            <button onClick={() => choose("")}>Cancel</button>
            <button
              disabled={busy || note.trim().length < 3}
              className="primary"
              onClick={save}
            >
              Confirm decision
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
