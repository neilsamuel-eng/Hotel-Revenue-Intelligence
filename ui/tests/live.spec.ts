import { execFile } from "node:child_process";
import { resolve } from "node:path";
import { promisify } from "node:util";
import { expect, test } from "@playwright/test";

test("TLS advisor uses real SSE, scoped invites, quota and explicit simulated approval", async ({
  page,
  browser,
  baseURL,
}) => {
  const owner = process.env.HOTEL_BROWSER_OWNER,
    other = process.env.HOTEL_BROWSER_OTHER;
  test.skip(
    !owner || !other,
    "Requires a local serving stack and fresh invitations.",
  );
  test.setTimeout(100000);
  await page.goto("/advisor/");
  await expect(page.getByRole("combobox", { name: "Hotel" })).toHaveCount(0);
  expect(
    (
      await page.request.post("/api/investigations", {
        data: { question: "Conference investigation", stay: "2017-09-01" },
      })
    ).status(),
  ).toBe(401);
  await page.getByRole("button", { name: "Live invite" }).click();
  await page.getByLabel("Invitation token").fill(owner!);
  const sessionResponse = page.waitForResponse((response) =>
    response.url().endsWith("/api/sessions"),
  );
  await page.getByRole("button", { name: "Open live advisor" }).click();
  const session = (await (await sessionResponse).json()) as {
    csrf_token: string;
  };
  const cookie = (await page.context().cookies()).find(
    (c) => c.name === "__Host-hotel-session",
  );
  expect(cookie).toMatchObject({
    secure: true,
    httpOnly: true,
    sameSite: "Strict",
  });
  const investigation = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/investigations") &&
      response.status() === 201,
  );
  await page.getByRole("button", { name: "Investigate", exact: true }).click();
  const { investigation_id: id } = (await (await investigation).json()) as {
    investigation_id: string;
  };
  await expect(
    page.getByRole("heading", { name: "Ready for approval" }),
  ).toBeVisible({ timeout: 65000 });
  await expect(
    page.getByText("Planning: local deterministic workflow"),
  ).toBeVisible();
  await expect(page.getByText("Check hotel policies")).toBeVisible();
  await expect(
    page.getByText("Confirmed reservations keep their original rate.", {
      exact: false,
    }),
  ).toBeVisible();
  const counterpart = await browser.newContext({
    baseURL,
    ignoreHTTPSErrors: true,
  });
  try {
    expect(
      (
        await counterpart.request.post("/api/sessions", {
          data: { token: other },
        })
      ).status(),
    ).toBe(200);
    expect(
      (
        await counterpart.request.get("/api/investigations/" + id + "/events")
      ).status(),
    ).toBe(404);
  } finally {
    await counterpart.close();
  }
  await promisify(execFile)(
    "docker",
    [
      "compose",
      "-f",
      "compose.serving.yaml",
      "--env-file",
      "data/local/serving.env",
      "restart",
      "advisor-api",
    ],
    { cwd: resolve(process.cwd(), ".."), timeout: 30000 },
  );
  await expect
    .poll(
      async () => {
        try {
          return (await page.request.get("/api/health")).status();
        } catch {
          return 0;
        }
      },
      { timeout: 30000 },
    )
    .toBe(200);
  await page.getByRole("button", { name: "Approve simulated update" }).click();
  await expect(
    page.getByRole("heading", { name: "Simulation applied" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Rollback simulated update" }).click();
  await expect(
    page.getByRole("heading", { name: "Simulation rolled back" }),
  ).toBeVisible();
  for (let i = 0; i < 5; i++) {
    const response = await page.request.post("/api/investigations", {
      headers: { "X-CSRF-Token": session.csrf_token },
      data: {
        question: "Policy: what is the cancellation deadline?",
        stay: "2017-09-01",
      },
    });
    expect(response.status()).toBe(i < 4 ? 201 : 429);
  }
});
