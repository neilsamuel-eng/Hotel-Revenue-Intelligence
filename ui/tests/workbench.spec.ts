import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("static workbench filters, decision controls and recorded replay need zero backend calls", async ({
  page,
}) => {
  const backend: string[] = [];
  const errors: string[] = [];
  const missing: string[] = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (
      url.pathname.startsWith("/api/") ||
      !["127.0.0.1", "localhost"].includes(url.hostname)
    )
      backend.push(url.pathname);
  });
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("response", (response) => {
    if (response.status() >= 400) missing.push(response.url());
  });
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Revenue overview", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("img", { name: "Daily room revenue area chart" }),
  ).toBeVisible();
  await page.screenshot({
    path: "../data/local/workbench-desktop.png",
    fullPage: true,
  });
  const initial = await page
    .getByText("Observed room charges")
    .locator("..")
    .innerText();
  await page.getByRole("combobox", { name: "Hotel" }).selectOption("resort");
  await expect(page.getByText("Resort Hotel · August 2017")).toBeVisible();
  expect(
    await page.getByText("Observed room charges").locator("..").innerText(),
  ).not.toEqual(initial);
  await page
    .getByRole("combobox", { name: "Reporting month" })
    .selectOption("2017-07");
  await expect(page.getByText("Resort Hotel · July 2017")).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export CSV" }).click();
  expect((await download).suggestedFilename()).toBe("resort-2017-07.csv");
  await page.getByRole("link", { name: "Open decision center" }).click();
  await page.getByRole("button", { name: "Cancellation shock" }).click();
  await expect(
    page.getByRole("button", { name: "Cancellation shock" }),
  ).toHaveAttribute("aria-pressed", "true");
  const slider = page.getByRole("slider").first();
  await slider.focus();
  await slider.press("End");
  await expect(slider).toHaveValue("200");
  await page
    .getByRole("link", { name: "Review the recorded advisor investigation" })
    .click();
  await page.getByRole("button", { name: "Play guided replay" }).click();
  await expect(
    page.getByRole("heading", { name: "Simulation applied" }),
  ).toBeVisible();
  await expect(
    page
      .getByText("Confirmed reservations keep their original rate.", {
        exact: false,
      })
      .first(),
  ).toBeVisible();
  await page.getByRole("button", { name: "Live invite" }).click();
  await expect(page.getByLabel("Invitation token")).toBeVisible();
  expect(backend).toEqual([]);
  expect(errors).toEqual([]);
  expect(missing).toEqual([]);
});

test("mobile navigation, calendar details and automated accessibility", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  expect(
    await page.locator("body").evaluate((element) => element.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await page.getByRole("button", { name: "Toggle navigation" }).click();
  await page.getByRole("link", { name: "Pricing Calendar" }).click();
  await expect(
    page.getByRole("heading", { name: "Pricing calendar", exact: true }),
  ).toBeVisible();
  await page.locator(".calendar button").first().click();
  await expect(page.getByRole("heading", { name: "2017-08-01" })).toBeVisible();
  const scan = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
    .analyze();
  expect(
    scan.violations.map((item) => ({
      id: item.id,
      nodes: item.nodes.map((node) => node.target),
    })),
  ).toEqual([]);
  await page.screenshot({
    path: "../data/local/workbench-mobile.png",
    fullPage: true,
  });
});
test("automated accessibility across the public routes", async ({ page }) => {
  for (const path of [
    "/",
    "/demand/",
    "/pricing/",
    "/decisions/",
    "/advisor/",
    "/evidence/",
  ]) {
    await page.goto(path);
    const report = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(
      report.violations.map((item) => ({
        id: item.id,
        nodes: item.nodes.map((node) => node.target),
      })),
      path,
    ).toEqual([]);
  }
});
