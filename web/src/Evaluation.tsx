import { useEffect, useState } from "react";
import { scaleLinear } from "d3-scale";
import { line } from "d3-shape";
import { api, date, fmt, message, money, pct, short } from "./core";

type Point = {
  precision: number;
  recall: number;
  coverage: number;
  threshold: number;
};
type Model = Point & {
  name: string;
  ms: number;
  f1: number;
  top1: number;
  top3: number;
  wrong: number;
  ap: number;
  false_rate: number;
  matrix: number[][];
  curve: Point[];
};
type Report = {
  models: Model[];
  seconds: number;
  sklearn: string;
  at: string;
  seed: number;
  splits: number[];
  k: number;
  retrieval: number;
  feature_mb: number;
  block_ms: number;
  names: string[];
  weights: number[];
  importance: number[];
  errors: {
    id: string;
    kind: string;
    leader: number;
    expected: number;
    paid: number;
  }[];
  anomaly: {
    n: number;
    flags: number;
    robust_flags: number;
    agreement: number;
    stability: number;
    quantiles: number[];
  };
  retrieval_test: { n: number; recall3: number; mrr: number };
};
function Curve({ model }: { model: Model }) {
  const [index, select] = useState(
    Math.max(
      0,
      model.curve.findIndex((p) => p.threshold === model.threshold),
    ),
  );
  const x = scaleLinear()
    .domain([0, model.curve.length - 1])
    .range([40, 510]);
  const y = scaleLinear().domain([0, 1]).range([155, 15]);
  const pt = model.curve[index];
  return (
    <>
      <h2>Validation thresholds</h2>
      <p>
        Precision and recall at each score cutoff. Tied leaders always abstain.
      </p>
      <div className="legend">
        <span>Precision {pct(pt.precision)}</span>
        <span>Recall {pct(pt.recall)}</span>
      </div>
      <svg
        role="img"
        aria-label="Validation precision and recall by score threshold"
        viewBox="0 0 530 188"
      >
        {[0, 0.25, 0.5, 0.75, 1].map((t) => (
          <g key={t}>
            <path d={"M40 " + y(t) + " H510"} stroke="#e4e4e7" />
            <text x="0" y={y(t) + 4}>
              {t * 100}%
            </text>
          </g>
        ))}
        {(["precision", "recall"] as const).map((k, i) => (
          <path
            key={k}
            d={line<Point>()
              .x((_, j) => x(j))
              .y((p) => y(p[k]))(model.curve)!}
            fill="none"
            stroke={i ? "#118166" : "#2457d6"}
            strokeWidth={2.5}
          />
        ))}
        {model.curve.map((p, i) => (
          <text key={i} textAnchor="middle" x={x(i)} y="177">
            {p.threshold}
          </text>
        ))}
        <path
          d={"M" + x(index) + " 8 V156"}
          stroke="#18181b"
          strokeDasharray="3 3"
        />
      </svg>
      <input
        aria-label="Threshold"
        type="range"
        min={0}
        max={model.curve.length - 1}
        value={index}
        onChange={(e) => select(+e.target.value)}
      />
      <p>
        Cutoff {pt.threshold} · Validation coverage {pct(pt.coverage)} ·
        Selected {model.threshold ?? "none"}
      </p>
    </>
  );
}
export function Evaluation({ open }: { open: (id: string) => void }) {
  const [report, set] = useState<Report>(),
    [index, select] = useState(1),
    [err, error] = useState("");
  useEffect(() => {
    api<Report>("evaluation")
      .then(set)
      .catch((e) => error(message(e)));
  }, []);
  if (!report)
    return <div className="blank">{err || "Reading evaluation…"}</div>;
  const r = report,
    m = r.models[index],
    a = r.anomaly,
    b = r.retrieval_test;
  return (
    <div className="stack eval">
      <section>
        <header>
          <h2>Held-out results</h2>
          <small>
            scikit-learn {r.sklearn} · Seed {r.seed} · {date(r.at, true)}
          </small>
        </header>
        <p>
          Grouped by customer · {fmt(r.splits[0])} training / {fmt(r.splits[1])}{" "}
          validation / {fmt(r.splits[2])} test orders · Candidate recall @{r.k}{" "}
          <b>{pct(r.retrieval)}</b>
        </p>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Matcher",
                  "Precision",
                  "Recall",
                  "F1",
                  "Coverage",
                  "Top 1",
                  "Top 3",
                  "Pair AP",
                  "Wrong",
                  "Batch",
                ].map((h, i) => (
                  <th className={i ? "num" : ""} key={h}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {r.models.map((row, i) => (
                <tr
                  key={row.name}
                  className={i === index ? "selected" : ""}
                  onClick={() => select(i)}
                >
                  <td>
                    <button aria-pressed={i === index} className="plain">
                      {row.name}
                    </button>
                  </td>
                  {[
                    row.precision,
                    row.recall,
                    row.f1,
                    row.coverage,
                    row.top1,
                    row.top3,
                    row.ap,
                  ].map((v, j) => (
                    <td className="num" key={j}>
                      {pct(v)}
                    </td>
                  ))}
                  <td className="num">{row.wrong}</td>
                  <td className="num">{row.ms.toFixed(2)} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p>
          Choose a row to inspect its cutoff and errors. The source identifiers
          are intact. Only the experiment hides them. Amount collisions limit
          coverage.
        </p>
      </section>
      <div className="split">
        <section>
          <Curve key={m.name} model={m} />
        </section>
        <section>
          <h2>{m.name}</h2>
          <p>
            Retrieved pairs · True class in rows, accepted decision in columns
          </p>
          <table>
            <thead>
              <tr>
                <th>Actual</th>
                <th>Rejected</th>
                <th>Accepted</th>
              </tr>
            </thead>
            <tbody>
              {m.matrix.map((row, i) => (
                <tr key={i}>
                  <td>{i ? "Linked" : "Unlinked"}</td>
                  <td>{fmt(row[0])}</td>
                  <td>{fmt(row[1])}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>
            Wrong decisions affect {pct(m.false_rate)} of test orders. Retrieval
            misses reduce order recall and are outside this pair matrix.
          </p>
          <small>
            Blocking and features {r.block_ms.toFixed(1)} ms · Feature matrix{" "}
            {r.feature_mb.toFixed(2)} MiB
          </small>
        </section>
      </div>
      <div className="split">
        <section>
          <h2>Logistic ranking errors</h2>
          <p>
            Compare the known payment with the leading amount. Equal amounts can
            belong to different orders.
          </p>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Order</th>
                  <th>Failure</th>
                  <th>Expected</th>
                  <th>Known</th>
                  <th>Leader</th>
                </tr>
              </thead>
              <tbody>
                {r.errors.map((e) => (
                  <tr key={e.id + e.kind}>
                    <td>
                      <button className="ref" onClick={() => open(e.id)}>
                        {short(e.id)}
                      </button>
                    </td>
                    <td>{e.kind}</td>
                    <td>{money(e.expected)}</td>
                    <td>{money(e.paid)}</td>
                    <td>{money(e.leader)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
        <section>
          <h2>Feature analysis</h2>
          <table>
            <thead>
              <tr>
                <th>Feature</th>
                <th className="num">Logistic β</th>
                <th className="num">Tree share</th>
              </tr>
            </thead>
            <tbody>
              {r.names.map((name, i) => (
                <tr key={name}>
                  <td>{name}</td>
                  <td className="num">{r.weights[i].toFixed(3)}</td>
                  <td className="num">{pct(r.importance[i])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </div>
      <div className="split">
        <section>
          <h2>Anomaly stability</h2>
          <p>
            Of {fmt(a.n)} comparable orders, Isolation Forest flagged{" "}
            {fmt(a.flags)} and robust deviation flagged {fmt(a.robust_flags)} at
            the 99th percentile. Jaccard overlap was {pct(a.agreement)} between
            methods and {pct(a.stability)} across isolation seeds. No fraud
            labels are available.
          </p>
          <small>
            Isolation scores · Median {a.quantiles[0].toFixed(3)} · P90{" "}
            {a.quantiles[1].toFixed(3)} · P99 {a.quantiles[2].toFixed(3)}
          </small>
        </section>
        <section>
          <h2>Document retrieval</h2>
          <p>BM25 · {b.n} manually grounded queries</p>
          <dl>
            <dt>Recall @3</dt>
            <dd>{pct(b.recall3)}</dd>
            <dt>Mean reciprocal rank</dt>
            <dd>{b.mrr.toFixed(3)}</dd>
          </dl>
        </section>
      </div>
    </div>
  );
}
