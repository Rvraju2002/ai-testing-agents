import { expect, type Locator, type Page } from "@playwright/test";

/** Page Object for the Acme Cloud chat UI. Tests talk to this, never to raw selectors. */
export class ChatPage {
  readonly page: Page;
  readonly input: Locator;
  readonly sendButton: Locator;
  readonly clearButton: Locator;
  readonly messageList: Locator;
  readonly userMessages: Locator;
  readonly botMessages: Locator;
  readonly typingIndicator: Locator;
  readonly errorBanner: Locator;
  readonly counter: Locator;
  readonly modeBadge: Locator;
  readonly emptyState: Locator;

  /** Elements the UI contract requires; used to report anything missing in one go. */
  static readonly REQUIRED_TEST_IDS = [
    "chat-input",
    "send-button",
    "clear-button",
    "message-list",
    "char-counter",
    "mode-badge",
  ] as const;

  constructor(page: Page) {
    this.page = page;
    this.input = page.getByTestId("chat-input");
    this.sendButton = page.getByTestId("send-button");
    this.clearButton = page.getByTestId("clear-button");
    this.messageList = page.getByTestId("message-list");
    this.userMessages = page.getByTestId("message-user");
    this.botMessages = page.getByTestId("message-bot");
    this.typingIndicator = page.getByTestId("typing-indicator");
    this.errorBanner = page.getByTestId("error-banner");
    this.counter = page.getByTestId("char-counter");
    this.modeBadge = page.getByTestId("mode-badge");
    this.emptyState = page.getByTestId("empty-state");
  }

  async goto(): Promise<void> {
    await this.page.goto("/");
    await expect(this.modeBadge).not.toHaveText("…");
  }

  /** Returns the test ids of required elements that are not visible. */
  async missingElements(): Promise<string[]> {
    const missing: string[] = [];
    for (const id of ChatPage.REQUIRED_TEST_IDS) {
      if (!(await this.page.getByTestId(id).isVisible())) missing.push(id);
    }
    return missing;
  }

  async type(message: string): Promise<void> {
    await this.input.fill(message);
  }

  async send(message: string): Promise<void> {
    await this.type(message);
    await this.sendButton.click();
  }

  /** Sends a message and waits for the bot's reply to appear; returns the reply text. */
  async ask(message: string): Promise<string> {
    const before = await this.botMessages.count();
    await this.send(message);
    await expect(this.botMessages).toHaveCount(before + 1);
    return (await this.botMessages.last().textContent()) ?? "";
  }

  async lastBotReply(): Promise<Locator> {
    return this.botMessages.last();
  }
}
