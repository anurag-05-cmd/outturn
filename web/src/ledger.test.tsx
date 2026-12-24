// @vitest-environment jsdom
import { afterEach, expect, test, vi } from "vitest";
import {
  fireEvent,
  render,
  screen,
  cleanup,
  waitFor,
} from "@testing-library/react";
import { money, type Overview } from "./core";
import { Ledger } from "./main";
const info = {
  runs: [{ number: 1, matched: 1, total: 2, exposure: 3 }],
  methods: [{ method: "voucher", n: 1 }],
  counts: [],
} as unknown as Overview;
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
test("centavos and missing totals", () => {
  expect(money(-123456, true)).toBe("−R$ 1,234.56");
  expect(money(1, true)).toBe("+R$ 0.01");
  expect(money(null)).toBe("—");
});
test("empty and filtered ledger", async () => {
  const fetcher = vi.fn(
    async () => new Response(JSON.stringify({ rows: [], count: 0 })),
  );
  vi.stubGlobal("fetch", fetcher);
  render(<Ledger queue={false} open={() => {}} revision={0} info={info} />);
  await screen.findByText(/No orders/);
  fireEvent.click(screen.getByText("Filters"));
  fireEvent.change(screen.getByLabelText("Payment method"), {
    target: { value: "voucher" },
  });
  await waitFor(() =>
    expect(fetcher).toHaveBeenCalledWith(
      expect.stringContaining("method=voucher"),
      {},
    ),
  );
  fireEvent.click(screen.getByText("Clear filters"));
  await waitFor(() =>
    expect(fetcher).toHaveBeenLastCalledWith(
      expect.stringContaining("method=&"),
      {},
    ),
  );
});
test("request errors provide retry", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockRejectedValueOnce(new Error("Offline"))
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ rows: [], count: 0 })),
      ),
  );
  render(<Ledger queue={true} open={() => {}} revision={0} info={info} />);
  await screen.findByText(/Offline/);
  fireEvent.click(screen.getByText("Retry"));
  await screen.findByText(/No orders/);
});
