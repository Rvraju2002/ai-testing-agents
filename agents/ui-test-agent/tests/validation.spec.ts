import { expect, test } from "@playwright/test";
import { ChatPage } from "../pages/ChatPage.ts";

test.describe("Form validation (negative & boundary)", () => {
  let chat: ChatPage;

  test.beforeEach(async ({ page }) => {
    chat = new ChatPage(page);
    await chat.goto();
  });

  test("empty message shows a validation error and sends nothing", async ({ page }) => {
    let chatCalls = 0;
    page.on("request", (r) => r.url().endsWith("/api/chat") && chatCalls++);
    await chat.sendButton.click();
    await expect(chat.errorBanner).toHaveText("Please enter a message.");
    await expect(chat.userMessages).toHaveCount(0);
    expect(chatCalls).toBe(0);
  });

  test("whitespace-only message is rejected", async () => {
    await chat.send("    ");
    await expect(chat.errorBanner).toHaveText("Please enter a message.");
  });

  test("501 characters is rejected and counter turns red", async () => {
    await chat.type("x".repeat(501));
    await expect(chat.counter).toHaveText("501 / 500");
    await expect(chat.counter).toHaveClass(/counter--over/);
    await chat.sendButton.click();
    await expect(chat.errorBanner).toContainText("too long");
    await expect(chat.userMessages).toHaveCount(0);
  });

  test("exactly 500 characters is accepted (boundary)", async () => {
    await chat.type("x".repeat(500));
    await expect(chat.counter).toHaveText("500 / 500");
    await expect(chat.counter).not.toHaveClass(/counter--over/);
    await chat.ask("x".repeat(500));
    await expect(chat.errorBanner).toBeHidden();
  });

  test("validation error clears on the next valid message", async () => {
    await chat.sendButton.click();
    await expect(chat.errorBanner).toBeVisible();
    await chat.ask("pricing?");
    await expect(chat.errorBanner).toBeHidden();
  });

  test("unicode and emoji input is handled", async () => {
    const reply = await chat.ask("Pricing? 💰 ¿Cuánto cuesta?");
    expect(reply).toContain("$12");
  });
});
