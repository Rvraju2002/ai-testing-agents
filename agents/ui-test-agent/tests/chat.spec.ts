import { expect, test } from "@playwright/test";
import { ChatPage } from "../pages/ChatPage.ts";

test.describe("Chatbot interactions (positive)", () => {
  let chat: ChatPage;

  test.beforeEach(async ({ page }) => {
    chat = new ChatPage(page);
    await chat.goto();
  });

  test("answers a pricing question with the correct price", async () => {
    const reply = await chat.ask("How much does the Pro plan cost?");
    expect(reply).toContain("$12 per user per month");
    await expect(chat.userMessages.last()).toHaveText("How much does the Pro plan cost?");
  });

  test("answers a storage question", async () => {
    const reply = await chat.ask("How much storage do I get?");
    expect(reply).toContain("5 GB");
    expect(reply).toContain("1 TB");
  });

  test("Enter key sends the message", async ({ page }) => {
    await chat.type("What security do you offer?");
    await page.keyboard.press("Enter");
    await expect(chat.botMessages.last()).toContainText("AES-256");
  });

  test("off-topic question gets an honest 'I don't know'", async () => {
    const reply = await chat.ask("What is the capital of France?");
    expect(reply).toContain("I don't know");
  });

  test("keeps conversation history across turns", async () => {
    await chat.ask("pricing?");
    await chat.ask("storage?");
    await chat.ask("support hours?");
    await expect(chat.userMessages).toHaveCount(3);
    await expect(chat.botMessages).toHaveCount(3);
  });

  test("clear button resets the conversation", async () => {
    await chat.ask("pricing?");
    await chat.clearButton.click();
    await expect(chat.userMessages).toHaveCount(0);
    await expect(chat.botMessages).toHaveCount(0);
  });

  test("input is cleared and counter reset after sending", async () => {
    await chat.ask("refund policy?");
    await expect(chat.input).toHaveValue("");
    await expect(chat.counter).toHaveText("0 / 500");
  });
});

test.describe("Known bugs (expected to fail until fixed)", () => {
  // BUG-001 (docs/qa/bug-reports): the UI sends the whole history, the API caps it at 50 items,
  // so message 27 fails. test.fail() keeps CI green and flips to red once the bug is fixed.
  test.fail("BUG-001: a conversation keeps working past 26 messages", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    for (let i = 1; i <= 27; i++) {
      await chat.send("pricing");
      await expect(chat.botMessages.or(chat.errorBanner).nth(0)).toBeVisible();
      await expect(chat.sendButton).toBeEnabled();
    }
    await expect(chat.errorBanner).toBeHidden();
    await expect(chat.botMessages).toHaveCount(27);
  });
});
