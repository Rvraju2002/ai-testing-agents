import { expect, test } from "@playwright/test";
import { ChatPage } from "../pages/ChatPage.ts";

test.describe("Smoke & navigation", () => {
  test("page loads with title and heading", async ({ page }) => {
    await page.goto("/");
    await expect(page).toHaveTitle("Acme Cloud Assistant");
    await expect(page.getByRole("heading", { name: "Acme Cloud Assistant" })).toBeVisible();
  });

  test("all required UI elements are present", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    const missing = await chat.missingElements();
    expect(missing, `Missing UI elements: ${missing.join(", ")}`).toEqual([]);
  });

  test("initial state: empty conversation, counter at zero, demo mode", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    await expect(chat.emptyState).toBeVisible();
    await expect(chat.counter).toHaveText("0 / 500");
    await expect(chat.modeBadge).toHaveText(/demo mode/i);
    await expect(chat.errorBanner).toBeHidden();
  });

  test("health endpoint is reachable from the browser context", async ({ request }) => {
    const response = await request.get("/api/health");
    expect(response.ok()).toBeTruthy();
    expect(await response.json()).toMatchObject({ status: "ok" });
  });
});
