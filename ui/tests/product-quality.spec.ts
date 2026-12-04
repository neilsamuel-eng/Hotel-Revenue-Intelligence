import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("ML diagnostics and architecture are usable on mobile", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/models/");
  await expect(page.getByRole("heading", { name: "Machine Learning Insights", exact: true }).last()).toBeVisible();
  await page.getByRole("button", { name: "Precision–recall", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Precision–recall", exact: true })).toBeVisible();
  await page.getByLabel("Lead time").selectOption("120");
  await expect(page.getByText("estimated cancellation risk")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(391);
  expect((await new AxeBuilder({page}).withTags(["wcag2a","wcag2aa","wcag21a","wcag21aa"]).analyze()).violations).toEqual([]);
  await page.goto("/evidence/");
  await page.getByRole("button", { name: "Agent and MCP", exact: true }).click();
  await expect(page.getByText("Selected specialists execute in parallel", {exact:false})).toBeVisible();
  await expect(page.getByRole("heading", { name: "Product walkthroughs" })).toBeVisible();
});