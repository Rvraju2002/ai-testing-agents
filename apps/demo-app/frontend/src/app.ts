export {};

type Role = "user" | "assistant";

interface HistoryItem {
  role: Role;
  content: string;
}

interface ChatResponse {
  reply: string;
  context: string[];
  mode: "demo" | "real";
}

const MAX_LENGTH = 500;

function el<T extends HTMLElement>(testId: string): T {
  const found = document.querySelector<T>(`[data-testid="${testId}"]`);
  if (!found) throw new Error(`Missing element: ${testId}`);
  return found;
}

const form = el<HTMLFormElement>("chat-form");
const input = el<HTMLTextAreaElement>("chat-input");
const sendButton = el<HTMLButtonElement>("send-button");
const clearButton = el<HTMLButtonElement>("clear-button");
const list = el<HTMLElement>("message-list");
const errorBanner = el<HTMLElement>("error-banner");
const counter = el<HTMLElement>("char-counter");
const modeBadge = el<HTMLElement>("mode-badge");

const history: HistoryItem[] = [];

function showError(message: string): void {
  errorBanner.textContent = message;
  errorBanner.hidden = false;
}

function clearError(): void {
  errorBanner.textContent = "";
  errorBanner.hidden = true;
}

function updateCounter(): void {
  const length = input.value.length;
  counter.textContent = `${length} / ${MAX_LENGTH}`;
  counter.classList.toggle("counter--over", length > MAX_LENGTH);
}

function addMessage(role: Role, text: string): HTMLElement {
  document.querySelector('[data-testid="empty-state"]')?.remove();
  const bubble = document.createElement("div");
  bubble.className = `msg msg--${role === "user" ? "user" : "bot"}`;
  bubble.dataset.testid = role === "user" ? "message-user" : "message-bot";
  bubble.textContent = text;
  list.appendChild(bubble);
  list.scrollTop = list.scrollHeight;
  return bubble;
}

function validate(message: string): string | null {
  if (!message.trim()) return "Please enter a message.";
  if (message.length > MAX_LENGTH) return `Message is too long (max ${MAX_LENGTH} characters).`;
  return null;
}

function isChatResponse(value: unknown): value is ChatResponse {
  const v = value as ChatResponse;
  return typeof v === "object" && v !== null && typeof v.reply === "string" && Array.isArray(v.context);
}

async function sendMessage(message: string): Promise<void> {
  clearError();
  const problem = validate(message);
  if (problem) {
    showError(problem);
    return;
  }

  addMessage("user", message.trim());
  input.value = "";
  updateCounter();
  sendButton.disabled = true;
  const typing = addMessage("assistant", "Assistant is typing…");
  typing.classList.add("msg--typing");
  typing.dataset.testid = "typing-indicator";

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: message.trim(), history }),
    });
    if (!response.ok) {
      throw new Error(`Server error (${response.status}). Please try again.`);
    }
    let data: unknown;
    try {
      data = await response.json();
    } catch {
      throw new Error("Received an invalid response from the server.");
    }
    if (!isChatResponse(data)) {
      throw new Error("Received an invalid response from the server.");
    }
    typing.remove();
    addMessage("assistant", data.reply);
    history.push({ role: "user", content: message.trim() }, { role: "assistant", content: data.reply });
  } catch (err) {
    typing.remove();
    // fetch() rejects with a TypeError when the network/server is unreachable.
    const networkFailure = err instanceof TypeError || !(err instanceof Error) || !err.message;
    showError(networkFailure ? "Network error. Please try again." : (err as Error).message);
  } finally {
    sendButton.disabled = false;
    input.focus();
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  void sendMessage(input.value);
});

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

input.addEventListener("input", updateCounter);

clearButton.addEventListener("click", () => {
  history.length = 0;
  list.innerHTML = "";
  clearError();
});

async function loadMode(): Promise<void> {
  try {
    const response = await fetch("/api/health");
    const data = (await response.json()) as { mode: string };
    modeBadge.textContent = `${data.mode} mode`;
  } catch {
    modeBadge.textContent = "offline";
  }
}

void loadMode();
updateCounter();
