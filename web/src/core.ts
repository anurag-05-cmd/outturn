export type Order = {
  id: string;
  purchased: string;
  status: string;
  expected: number | null;
  paid: number | null;
  delta: number | null;
  parts: number;
  lines: number;
  terms: number;
  methods: string;
  reason: string;
  priority: number;
  state: string;
};
export type Run = {
  number: number;
  at: string;
  total: number;
  matched: number;
  mismatch: number;
  exposure: number;
  seconds: number;
  fingerprint: string;
};
export type Overview = {
  runs: Run[];
  source: { imported: string; digest: string; seconds: number };
  methods: { method: string; n: number }[];
  counts: { reason: string; n: number }[];
  cloud: boolean;
  lines: number;
};
export type Doc = {
  key: string;
  title: string;
  url: string;
  note: string;
  quote: string;
  score: number;
  accessed: string;
};
export type Detail = {
  record: Order;
  items: {
    seq: number;
    product: string;
    seller: string;
    price: number;
    freight: number;
  }[];
  payments: {
    seq: number;
    method: string;
    installments: number;
    amount: number;
  }[];
  history: {
    event: number;
    at: string;
    run: number;
    state: string;
    note: string;
  }[];
  anomaly: null | {
    driver: string;
    flag: number;
    robust: number;
    isolation: number;
  };
  candidates: {
    id: string;
    paid: number;
    score: number;
    multiplicity: number;
  }[];
  facts: Record<string, string>;
  docs: Doc[];
};
export const fmt = (n: number) => n.toLocaleString("en-US");
export const pct = (n: number) => (100 * n).toFixed(2) + "%";
export function money(n: number | null, signed = false) {
  return n == null
    ? "—"
    : (n < 0 ? "−" : signed && n > 0 ? "+" : "") +
        "R$ " +
        fmt(Math.trunc(Math.abs(n) / 100)) +
        "." +
        String(Math.abs(n) % 100).padStart(2, "0");
}
export const date = (s: string, time = false) =>
  s
    ? new Date(s).toLocaleString("en-GB", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        ...(time ? { hour: "2-digit", minute: "2-digit" } : {}),
      })
    : "—";
export const human = (s: string) =>
  s ? s[0].toUpperCase() + s.slice(1).replaceAll("_", " ") : "—";
export const short = (s: string) => s.slice(0, 8) + "…" + s.slice(-4);
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(
    "/api/" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Outturn": "local" },
          body: JSON.stringify(body),
        },
  );
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new Error(
      typeof data?.detail === "string"
        ? data.detail
        : "Request failed. Check the local application and retry.",
    );
  }
  return response.json();
}
export function message(e: unknown) {
  return e instanceof Error ? e.message : "Request failed";
}
