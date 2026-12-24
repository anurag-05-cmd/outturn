import { test, expect } from "@playwright/test";

test("verify import, reconcile, investigate and persist a decision", async ({
  page,
}) => {
  const failures: string[] = [];
  page.on("pageerror", (e) => failures.push(e.message));
  const start = Date.now();
  await page.goto("/");
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  const tab = (name: string) => page.getByRole("link", { name, exact: true });
  await expect(page.locator(".ledger tbody tr")).toHaveCount(20, {
    timeout: 15000,
  });
  console.log("Initial 20 rows (ms)", Date.now() - start);
  await button("Olist Brazil").click();
  await expect(page.getByText("103,886")).toBeVisible();
  await button("Verify and re-import").click();
  await expect(page.getByText(/Archive verified/)).toBeVisible({
    timeout: 20000,
  });
  await button("Run reconciliation").click();
  await expect(page.getByText(/Reconciliation complete/)).toBeVisible({
    timeout: 30000,
  });
  await button("Run history").click();
  await expect(page.locator(".run").first()).toContainText("98,089 matched");
  await page.keyboard.press("Escape");
  await tab("Exceptions").click();
  await expect(page.locator(".ledger tbody tr").first()).toContainText(
    "182.81",
  );
  await page.locator(".ledger tbody tr").first().getByRole("button").click();
  await expect(page.getByText("Matching candidates")).toBeVisible();
  await expect(page.getByText("Statistical indicators")).toBeVisible();
  await expect(
    page
      .locator("section")
      .filter({ has: page.getByText("Matching candidates") })
      .locator("tbody tr"),
  ).toHaveCount(8);
  await page.getByLabel("Search documentation").fill("duplicate retry");
  await button("Search sources").click();
  await expect(page.getByText("Stripe · Idempotent requests")).toBeVisible();
  await button("Resolve exception").click();
  await expect(button("Confirm decision")).toBeDisabled();
  await page
    .getByLabel("Review note")
    .fill("Automated review on a disposable database");
  await button("Confirm decision").click();
  await expect(button("Reopen exception")).toBeVisible();
  await page.reload();
  await expect(
    page.getByText("Automated review on a disposable database"),
  ).toBeVisible();
  await tab("Exceptions").click();
  await button("Resolved").click();
  await expect(page.locator(".ledger tbody tr").first()).toContainText(
    "Resolved",
  );
  await tab("Model evaluation").click();
  await expect(page.getByText("99.66%", { exact: true })).toBeVisible();
  await button("Decision tree").click();
  await page.getByLabel("Threshold", { exact: true }).press("End");
  await expect(page.getByText(/Cutoff 1 ·/)).toBeVisible();
  expect(failures).toEqual([]);
});

test("filter, sort, page, use keyboard search and recover from no matches", async ({
  page,
}) => {
  await page.goto("/");
  const btn = (name: string) => page.getByRole("button", { name, exact: true });
  await btn("Next page").click();
  await expect(page.getByText(/21–40 of/)).toBeVisible();
  await btn("Previous page").click();
  await btn("Purchase date").click();
  await expect(page.locator(".ledger tbody tr").first()).toContainText(
    "Missing items",
  );
  await btn("Filters").click();
  await page.getByLabel("Payment method").selectOption("credit_card");
  await expect(page.locator(".ledger tbody tr").first()).toContainText(
    "Credit card",
  );
  await page.keyboard.press("/");
  await expect(page.getByRole("searchbox")).toBeFocused();
  await page.keyboard.type("no such order");
  await btn("Clear filters").click();
  await btn("Outliers").click();
  await expect(page.getByText(/of 990 orders/)).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(() => document.body.scrollWidth <= innerWidth),
  ).toBe(true);
});
