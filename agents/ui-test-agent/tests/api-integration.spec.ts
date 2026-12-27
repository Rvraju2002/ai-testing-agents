import { expect, test } from "@playwright/test";
import { ChatPage } from "../pages/ChatPage.ts";

test.describe("API integration from the UI", () => {
  let chat: ChatPage;

  test.beforeEach(async ({ page }) => {
    chat = new ChatPage(page);
    await chat.goto();
  });

  test("sends message and conversation history in the request payload", async ({ page }) => {
    await chat.ask("pricing?");
    const requestPromise = page.waitForRequest((r) => r.url().endsWith("/api/chat"));
    await chat.send("storage?");
    const payload = (await requestPromise).postDataJSON();
    expect(payload.message).toBe("storage?");
    expect(payload.history).toHaveLength(2);
    expect(payload.history[0]).toEqual({ role: "user", content: "pricing?" });
  });

  test("real backend failure (HTTP 500) shows a friendly error", async () => {
    await chat.send("please crash the server");
    await expect(chat.errorBanner).toHaveText("Server error (500). Please try again.");
    await expect(chat.botMessages).toHaveCount(0);
  });

  test("mocked 503 from the API is surfaced to the user", async ({ page }) => {
    await page.route("**/api/chat", (route) => route.fulfill({ status: 503, body: "down" }));
    await chat.send("pricing?");
    await expect(chat.errorBanner).toHaveText("Server error (503). Please try again.");
  });

  test("malformed JSON response is handled gracefully", async ({ page }) => {
    await page.route("**/api/chat", (route) =>
      route.fulfill({ status: 200, contentType: "application/json", body: "{not json" }),
    );
    await chat.send("pricing?");
    await expect(chat.errorBanner).toHaveText("Received an invalid response from the server.");
  });

  test("response missing the 'reply' field is rejected", async ({ page }) => {
    await page.route("**/api/chat", (route) =>
      route.fulfill({ status: 200, json: { answer: "wrong shape" } }),
    );
    await chat.send("pricing?");
    await expect(chat.errorBanner).toHaveText("Received an invalid response from the server.");
  });

  test("network failure shows a network error", async ({ page }) => {
    await page.route("**/api/chat", (route) => route.abort("connectionrefused"));
    await chat.send("pricing?");
    await expect(chat.errorBanner).toHaveText("Network error. Please try again.");
  });

  test("send button is disabled and typing indicator shown while waiting", async ({ page }) => {
    let release!: () => void;
    const gate = new Promise<void>((resolve) => (release = resolve));
    await page.route("**/api/chat", async (route) => {
      await gate;
      await route.continue();
    });
    await chat.send("pricing?");
    await expect(chat.sendButton).toBeDisabled();
    await expect(chat.typingIndicator).toBeVisible();
    release();
    await expect(chat.botMessages.last()).toContainText("$12");
    await expect(chat.sendButton).toBeEnabled();
    await expect(chat.typingIndicator).toHaveCount(0);
  });
});
